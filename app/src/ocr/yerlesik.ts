// Belge okuma girişi (docs/OKUMA_MOTORU_V1.md): metinli PDF → doğrudan; resim ve taranmış PDF → yerel motor (iş parçacığında). Ağ KULLANILMAZ.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { Worker } from 'node:worker_threads';
import { AppError } from '../db/db.ts';
import type { Extraction, Extractor } from './index.ts';
import { parseInvoiceFields } from './alanlar.ts';
import type { Own, Part } from './alanlar.ts';
import type { Page, RawImage } from './motor.ts';
import { TesseractExtractor, serialize } from './tesseract.ts';

export const MODEL_DIR = join(import.meta.dirname, '..', '..', 'modeller');
const SHA = { 'bul.onnx': '090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f', 'tani.onnx': '6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884' };
export const modelsOk = (dir: string): boolean => Object.entries(SHA).every(([n, h]) => existsSync(join(dir, n)) && createHash('sha256').update(readFileSync(join(dir, n))).digest('hex') === h);
const FAILED = (): AppError => new AppError(502, 'OCR_FAILED', 'Belge okunamadı; elle giriş yapın');
const TIMEOUT = (): AppError => new AppError(504, 'OCR_TIMEOUT', 'Okuma çok uzun sürdü; elle giriş yapın');

/** Sayfaları alt alta dizer. */
const stack = (pages: Page[]): Part[] => { let y = 0; return pages.flatMap((p) => { const o = y; y += p.h; return p.pieces.map((q) => ({ ...q, y: q.y + o })); }); };

/** PDF'in ilk 3 sayfası: gerçek metin (konumlu) ve sayfadaki en büyük resim. */
export async function readPdf(pdf: Buffer, timeoutMs = 30_000): Promise<{ text: Part[]; images: RawImage[] }> {
  const { getDocument, OPS, VerbosityLevel } = await import('pdfjs-dist/legacy/build/pdf.mjs');
  const task = getDocument({ data: new Uint8Array(pdf), useSystemFonts: false, disableFontFace: true, verbosity: VerbosityLevel.ERRORS, stopAtErrors: false, isOffscreenCanvasSupported: false, wasmUrl: join(import.meta.dirname, '..', '..', 'node_modules', 'pdfjs-dist', 'wasm') + '/' });
  let timer: ReturnType<typeof setTimeout> | undefined;
  const work = async (): Promise<{ text: Part[]; images: RawImage[] }> => {
    const doc = await task.promise; const text: Part[] = [], images: RawImage[] = []; let off = 0;
    for (let p = 1; p <= Math.min(doc.numPages, 3); p++) {
      const page = await doc.getPage(p), H = page.view[3] as number; const items = (await page.getTextContent()).items as Array<{ str?: string; transform?: number[]; width?: number; height?: number }>;
      for (const it of items.slice(0, 5000)) if (it.str?.trim() && it.transform) { const h = it.height || Math.abs(it.transform[3] as number) || 10; text.push({ text: it.str.trim(), conf: 0.97, x: it.transform[4] as number, y: off + H - (it.transform[5] as number) - h, w: it.width || it.str.length * h / 2, h }); }
      off += H;
      if (text.length < 4) {
        const ops = await page.getOperatorList(); let best: RawImage | null = null;
        for (const [i, fn] of ops.fnArray.entries()) if (fn === OPS.paintImageXObject) {
          const id = (ops.argsArray[i] as [string])[0], store = id.startsWith('g_') ? page.commonObjs : page.objs;
          const im = await new Promise<{ data?: Uint8ClampedArray; width: number; height: number; kind?: number } | null>((r) => { store.get(id, r); });
          if (im?.data && im.width * im.height > (best ? best.w * best.h : 40_000)) { const n = im.width * im.height, ch = im.kind === 3 ? 4 : im.kind === 2 ? 3 : 1; best = { w: im.width, h: im.height, ch, data: im.kind === 1 ? bits(im.data, im.width, im.height) : im.data }; if (n > 60e6) best = null; }
        }
        if (best) images.push(best);
      }
    }
    return { text, images };
  };
  try { return await Promise.race([work(), new Promise<never>((_, rej) => { timer = setTimeout(() => rej(TIMEOUT()), timeoutMs); })]); }
  catch (e) { if (e instanceof AppError) throw e; throw new AppError(422, 'PDF_UNREADABLE', 'PDF okunamadı (bozuk veya parolalı olabilir); elle giriş yapın'); }
  finally { clearTimeout(timer); void task.destroy().catch(() => undefined); }
}
/** 1 bitlik siyah-beyaz tarama → gri. */
function bits(d: Uint8ClampedArray, w: number, h: number): Uint8Array { const o = new Uint8Array(w * h), s = (w + 7) >> 3; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) o[y * w + x] = ((d[y * s + (x >> 3)] as number) >> (7 - (x & 7))) & 1 ? 255 : 0; return o; }

/** Yan yana duran PDF kelimelerini tek parçaya birleştirir (sütun aralığı korunur). */
export function joinWords(ps: Part[]): Part[] {
  const s = [...ps].sort((a, b) => Math.abs((a.y as number) - (b.y as number)) < 3 ? (a.x as number) - (b.x as number) : (a.y as number) - (b.y as number)), out: Part[] = [];
  for (const p of s) { const q = out.at(-1), gap = q ? (p.x as number) - (q.x as number) - (q.w as number) : 0; if (q && Math.abs((q.y as number) - (p.y as number)) < 3 && gap > -2 && gap < 0.6 * (p.h as number)) { q.text += (gap > 0.08 * (p.h as number) ? ' ' : '') + p.text; q.w = (p.x as number) + (p.w as number) - (q.x as number); } else out.push({ ...p }); }
  return out;
}

export class YerelMotor {
  private worker: Worker | null = null; private idle: ReturnType<typeof setTimeout> | undefined; private checked = false; private seq = 0;
  private readonly dir: string; private readonly timeoutMs: number; private readonly idleMs: number;
  constructor(dir = MODEL_DIR, timeoutMs = 120_000, idleMs = 120_000) { this.dir = dir; this.timeoutMs = timeoutMs; this.idleMs = idleMs; }
  close(): void { clearTimeout(this.idle); const w = this.worker; this.worker = null; void w?.terminate(); }
  read(pages: Array<Buffer | RawImage>): Promise<Page[]> {
    return serialize(async () => {
      if (!this.checked && !modelsOk(this.dir)) throw new AppError(503, 'OCR_UNAVAILABLE', 'Okuma modelleri bulunamadı; elle giriş yapın'); this.checked = true; clearTimeout(this.idle);
      const w = this.worker ??= new Worker(new URL('./isci.ts', import.meta.url), { workerData: this.dir, stdout: false, stderr: false }); w.ref(); const id = ++this.seq;
      try {
        return await new Promise<Page[]>((res, rej) => {
          const t = setTimeout(() => { off(); this.close(); rej(TIMEOUT()); }, this.timeoutMs);
          const msg = (m: { id: number; out?: Page[]; err?: boolean }): void => { if (m.id !== id) return; off(); if (m.out) res(m.out); else { rej(FAILED()); } }, dead = (): void => { off(); this.close(); rej(FAILED()); };
          const off = (): void => { clearTimeout(t); w.off('message', msg); w.off('error', dead); w.off('exit', dead); };
          w.on('message', msg); w.on('error', dead); w.on('exit', dead); w.postMessage({ id, pages });
        });
      } finally { if (this.worker) { this.worker.unref(); this.idle = setTimeout(() => this.close(), this.idleMs); this.idle.unref(); } }
    });
  }
}

/** Sıra: metinli PDF → yerel motor → (modeller yoksa) bilgisayarda kurulu Tesseract → elle giriş. */
export class AutoExtractor implements Extractor {
  readonly name = 'otomatik'; readonly engines = ['yerel-motor', 'pdf-metin']; // yedek Tesseract sonucu, modeller gelince yeniden okunur
  private readonly motor: Pick<YerelMotor, 'read'>; private readonly backup: Extractor;
  constructor(motor: Pick<YerelMotor, 'read'> = new YerelMotor(), backup: Extractor = new TesseractExtractor()) { this.motor = motor; this.backup = backup; }
  async extract(data: Buffer, mime: string, own?: Own): Promise<Extraction | null> {
    let pages: Array<Buffer | RawImage> = [data];
    if (mime === 'application/pdf') {
      const { text, images } = await readPdf(data);
      if (text.length >= 4) return { engine: 'pdf-metin', version: '2', fields: parseInvoiceFields(joinWords(text), own) };
      if (!images.length) throw new AppError(422, 'OCR_EMPTY', 'PDF içinde okunacak yazı bulunamadı; elle giriş yapın'); pages = images;
    }
    let out: Page[];
    try { out = await this.motor.read(pages); }
    catch (e) { if (!(e instanceof AppError) || e.code !== 'OCR_UNAVAILABLE') throw e; return this.backup.extract(data, mime, own); }
    const parts = stack(out); if (!parts.length) throw new AppError(422, 'OCR_EMPTY', 'Metin okunamadı; daha net, düz ve iyi aydınlatılmış fotoğraf isteyin');
    return { engine: 'yerel-motor', version: '1', fields: parseInvoiceFields(parts, own) };
  }
}
