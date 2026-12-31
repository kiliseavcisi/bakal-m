// Kalıcı yükleme kuyruğu. Saf mantık: depolama, dosya ve yükleme dışarıdan verilir (test edilebilir).
import { backoffMs } from './backoff.ts';
import { ApiError } from './api.ts';
import type { UploadResult } from './api.ts';

export const MAX_BYTES = 10 * 1024 * 1024;
export const MAX_ITEMS = 50;
export const CLOSED_WAIT_MS = 3600_000; // büro yeni belge alamıyor: fotoğraf saklanır, saatte bir denenir (docs/ABONELIK_V7.md §2I)
export const STORAGE_KEY = 'upload-queue-v1';

export type ItemState = 'pending' | 'uploading' | 'done' | 'failed';
export interface QueueItem {
  id: string;
  uri: string; // uygulamanın kalıcı klasöründeki kopya
  mime: string;
  size: number;
  requestId: number | null;
  kind?: 'z'; // kasa gün sonu raporu; eski kayıtlarda yok = fatura
  state: ItemState;
  attempts: number;
  nextAt: number; // ms; bu zamandan önce denenmez
  createdAt: number;
  error?: string;
  duplicate?: boolean;
  documentId?: number;
}
export interface KeyValueStorage { getItem(k: string): Promise<string | null>; setItem(k: string, v: string): Promise<void> }
export interface FileOps {
  copyIn(srcUri: string, id: string, ext: string): Promise<string>;
  remove(uri: string): Promise<void>;
}
export type UploadFn = (item: QueueItem) => Promise<UploadResult>;

const ALLOWED: Record<string, string> = { 'image/jpeg': 'jpg', 'image/png': 'png' };

export function validateImage(mime: string | undefined, size: number | undefined): string | null {
  const m = (mime ?? '').toLowerCase();
  if (m === 'image/heic' || m === 'image/heif') return 'HEIC biçimi desteklenmiyor; kamerayla çekin veya JPEG/PNG seçin';
  if (!ALLOWED[m]) return 'Yalnız JPEG veya PNG fotoğraf yüklenebilir';
  if (size === undefined || !Number.isFinite(size) || size <= 0) return 'Dosya boyutu okunamadı';
  if (size > MAX_BYTES) return 'Dosya 10 MB üstünde; daha düşük çözünürlükte çekin';
  return null;
}

/** Hata → karar: yeniden dene / kalıcı hata / oturum bitti. */
export function classifyError(e: unknown): 'retry' | 'fail' | 'auth' {
  if (!(e instanceof ApiError)) return 'retry';
  if (e.status === 401) return 'auth';
  if (e.status === 0 || e.status >= 500 || e.status === 402 || e.status === 408 || e.status === 429) return 'retry';
  return 'fail';
}

export class UploadQueue {
  private items: QueueItem[] = [];
  private inFlight = false;
  private paused: 'auth' | null = null;
  private listeners = new Set<() => void>();
  private seq = 0;

  private readonly storage: KeyValueStorage;
  private readonly files: FileOps;
  private readonly upload: UploadFn;
  private readonly now: () => number;
  private readonly rand: () => number;

  constructor(storage: KeyValueStorage, files: FileOps, upload: UploadFn, now: () => number = Date.now, rand: () => number = Math.random) {
    this.storage = storage;
    this.files = files;
    this.upload = upload;
    this.now = now;
    this.rand = rand;
  }

  onChange(fn: () => void): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }
  private emit(): void { for (const l of this.listeners) l(); }
  private async persist(): Promise<void> { await this.storage.setItem(STORAGE_KEY, JSON.stringify(this.items)); }

  /** Açılışta: diskten yükle; yarım kalan 'uploading' → 'pending' (uygulama yükleme ortasında kapanmış olabilir). */
  async load(): Promise<void> {
    const raw = await this.storage.getItem(STORAGE_KEY);
    let parsed: unknown = [];
    try { parsed = raw ? JSON.parse(raw) : []; } catch { parsed = []; }
    this.items = (Array.isArray(parsed) ? parsed : []).filter((x): x is QueueItem => !!x && typeof (x as QueueItem).id === 'string' && typeof (x as QueueItem).uri === 'string')
      .map((x) => (x.state === 'uploading' ? { ...x, state: 'pending' as ItemState } : x));
    this.paused = null;
    await this.persist();
    this.emit();
  }

  list(): QueueItem[] { return this.items.map((x) => ({ ...x })); }
  pendingCount(): number { return this.items.filter((x) => x.state === 'pending' || x.state === 'uploading').length; }
  isPausedForAuth(): boolean { return this.paused === 'auth'; }
  resumeAfterLogin(): void { this.paused = null; this.emit(); }

  async add(srcUri: string, mime: string | undefined, size: number | undefined, requestId: number | null, kind?: 'z'): Promise<QueueItem> {
    const bad = validateImage(mime, size);
    if (bad) throw new Error(bad);
    if (this.items.filter((x) => x.state !== 'done').length >= MAX_ITEMS) throw new Error('Kuyruk dolu; önce bekleyen yüklemeleri tamamlayın');
    const id = `${this.now().toString(36)}-${(this.seq++).toString(36)}-${Math.floor(this.rand() * 1e6).toString(36)}`;
    const m = (mime as string).toLowerCase();
    const uri = await this.files.copyIn(srcUri, id, ALLOWED[m] as string); // kopya başarısızsa istisna: kuyruğa girmez
    const item: QueueItem = { id, uri, mime: m, size: size as number, requestId, ...(kind ? { kind } : {}), state: 'pending', attempts: 0, nextAt: 0, createdAt: this.now() };
    this.items.push(item);
    try { await this.persist(); } catch (e) {
      this.items.pop();
      await this.files.remove(uri).catch(() => undefined);
      throw new Error('Kuyruk kaydedilemedi (depolama dolu olabilir)');
    }
    this.emit();
    return { ...item };
  }

  /** Sıradaki uygun işi bir kez dener. Tek yükleyici kilidi: eşzamanlı çağrı hiçbir şey yapmaz. */
  async processOnce(): Promise<'idle' | 'busy' | 'paused' | 'uploaded' | 'retry' | 'failed' | 'auth'> {
    if (this.inFlight) return 'busy';
    if (this.paused === 'auth') return 'paused';
    const t = this.now();
    const item = this.items.find((x) => x.state === 'pending' && x.nextAt <= t);
    if (!item) return 'idle';
    this.inFlight = true;
    item.state = 'uploading';
    item.attempts += 1;
    this.emit();
    try {
      await this.persist();
      const r = await this.upload({ ...item });
      item.state = 'done';
      item.duplicate = r.duplicate;
      item.documentId = r.documentId;
      item.error = undefined;
      await this.persist();
      await this.files.remove(item.uri).catch(() => undefined); // yerel kopya artık gereksiz
      this.emit();
      return 'uploaded';
    } catch (e) {
      const kind = classifyError(e);
      const msg = e instanceof Error ? e.message : 'Bilinmeyen hata';
      if (kind === 'auth') { item.state = 'pending'; item.attempts -= 1; this.paused = 'auth'; }
      else if (kind === 'fail') { item.state = 'failed'; item.error = msg; }
      else { item.state = 'pending'; item.error = msg; item.nextAt = this.now() + (e instanceof ApiError && e.status === 402 ? CLOSED_WAIT_MS : backoffMs(item.attempts, this.rand)); }
      await this.persist().catch(() => undefined);
      this.emit();
      return kind === 'auth' ? 'auth' : kind === 'fail' ? 'failed' : 'retry';
    } finally {
      this.inFlight = false;
    }
  }

  /** Uygun tüm işleri sırayla dener (ağ geri gelince / uygulama öne gelince). */
  async drain(): Promise<void> {
    for (let i = 0; i < MAX_ITEMS * 2; i++) {
      const r = await this.processOnce();
      if (r === 'idle' || r === 'busy' || r === 'paused' || r === 'auth') return;
    }
  }

  /** Başarısız işi kullanıcı isteğiyle yeniden kuyruğa al. */
  async retry(id: string): Promise<void> {
    const it = this.items.find((x) => x.id === id && x.state === 'failed');
    if (!it) return;
    it.state = 'pending'; it.nextAt = 0; it.error = undefined;
    await this.persist();
    this.emit();
  }
  /** Kullanıcı kaldırır (yalnız failed/done/pending; yüklenmekte olan kaldırılamaz). */
  async remove(id: string): Promise<void> {
    const it = this.items.find((x) => x.id === id);
    if (!it || it.state === 'uploading') return;
    this.items = this.items.filter((x) => x.id !== id);
    await this.persist();
    await this.files.remove(it.uri).catch(() => undefined);
    this.emit();
  }
  async clearDone(): Promise<void> {
    this.items = this.items.filter((x) => x.state !== 'done');
    await this.persist();
    this.emit();
  }
  /** Bir sonraki denemeye kalan en kısa süre (ms), iş yoksa null. */
  nextDelay(): number | null {
    const t = this.now();
    const p = this.items.filter((x) => x.state === 'pending');
    if (!p.length) return null;
    return Math.max(0, Math.min(...p.map((x) => x.nextAt)) - t);
  }
}
