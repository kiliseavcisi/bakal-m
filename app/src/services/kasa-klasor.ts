// Kasa klasörünü izleme (docs/KASA_KLASORU_V8.md). Klasördeki dosyaya yazılmaz; deftere yalnız importInbox (muhasebeci onayı) yazar.
import { createHash } from 'node:crypto';
import { realpathSync, statSync } from 'node:fs';
import { lstat, readFile, readdir } from 'node:fs/promises';
import { dirname, extname, isAbsolute, join, sep } from 'node:path';
import { gunzipSync, gzipSync } from 'node:zlib';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, once, tx } from '../db/db.ts';
import { isValidDate, todayLocalDate } from '../core/dates.ts';
import type { MoneyFormat } from '../core/money.ts';
import { findSalesHeader } from '../core/satis-dosya.ts';
import type { SalesField, SalesMode } from '../core/satis-dosya.ts';
import { SALES_FIELDS, autoMap, normalizeHeader, validateMapping } from '../import/mapping.ts';
import type { Mapping } from '../import/mapping.ts';
import { MAX_FILE_BYTES, readTable } from '../import/table.ts';
import type { Table } from '../import/table.ts';
import { appendAudit } from './audit.ts';
import { importSales, previewSales } from './satis-kaynak.ts';
import type { SalesPreview } from './satis-kaynak.ts';

export const LIMITS = { files: 500, waiting: 200, stableMs: 15_000, timeoutMs: 15_000, stuck: 2, keepDays: 60, tickMs: 60_000 };
const READABLE = new Set(['.xlsx', '.csv', '.txt']);
/** Kasa programının bırakabileceği ama okuyamadığımız türler; ötekiler (kısayol, resim) sessizce atlanır. */
const UNREADABLE = new Set(['.xls', '.pdf', '.xml', '.json', '.dbf', '.ods', '.zip', '.html', '.htm']);
const TEMP = /^(~|\.)|\.(tmp|part|partial|crdownload|download)$|^desktop\.ini$/i;

// ---- Klasör kaydı ----
export interface Folder { companyId: number; path: string; since: string }
const real = (p: string): string => { let x = p; for (;;) { try { return realpathSync(x) + p.slice(x.length); } catch { const up = dirname(x); if (up === x) return p; x = up; } } };
const keyOf = (p: string): string => { const x = p.normalize('NFC').replace(/[\\/]+$/, ''); return process.platform === 'win32' || process.platform === 'darwin' ? x.toLowerCase() : x; };
const inside = (a: string, b: string): boolean => a === b || a.startsWith(b + sep);
export const getFolder = (db: DB, companyId: number): Folder | null => (db.prepare('SELECT company_id AS companyId, path, since_day AS since FROM sale_folders WHERE company_id = ? AND path_key IS NOT NULL').get(companyId) as unknown as Folder | undefined) ?? null;

/** forbidden: programın veri ve yedek klasörleri. */
export function setFolder(db: DB, userId: number, companyId: number, path: string, since: string, forbidden: readonly string[], today = todayLocalDate()): Folder {
  const bad = (code: string, m: string): never => { throw new AppError(422, code, m); };
  const p = path.trim().replace(/^"(.*)"$/, '$1'); // Windows'un "Yol olarak kopyala"sı tırnak ekler
  if (!p || p.length > 400 || p.includes('\0') || !isAbsolute(p)) bad('BAD_FOLDER', 'Klasörün tam yolunu yazın');
  if (!isValidDate(since)) bad('BAD_DATE', 'Tarih geçersiz');
  if (since > today) bad('FUTURE_DATE', 'Başlangıç günü gelecekte olamaz');
  let full = '';
  try { full = realpathSync(p); if (!statSync(full).isDirectory()) throw new Error('dir'); } catch { bad('NO_FOLDER', 'Klasör bulunamadı ya da açılamıyor'); }
  if (dirname(full) === full) bad('FOLDER_ROOT', 'Diskin tamamı izlenemez; bir klasör seçin');
  const k = keyOf(full); if (forbidden.some((f) => { const x = keyOf(real(f)); return inside(k, x) || inside(x, k); })) bad('FOLDER_FORBIDDEN', 'Programın veri ya da yedek klasörü seçilemez');
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const other = db.prepare('SELECT c.name FROM sale_folders f JOIN companies c ON c.id = f.company_id WHERE f.path_key = ? AND f.company_id <> ?').get(k, companyId) as { name: string } | undefined;
    if (other) throw new AppError(409, 'FOLDER_TAKEN', `Bu klasör başka bir firmada kullanılıyor: ${other.name}`);
    db.prepare('INSERT INTO sale_folders (company_id, path, path_key, since_day, created_by, created_at) VALUES (?,?,?,?,?,?) ON CONFLICT(company_id) DO UPDATE SET path = excluded.path, path_key = excluded.path_key, since_day = excluded.since_day, created_by = excluded.created_by, created_at = excluded.created_at').run(companyId, full, k, since, userId, nowIso());
    appendAudit(db, companyId, 'TILL_FOLDER_SET', { by: userId, path: full, since });
    return { companyId, path: full, since };
  });
}
export function removeFolder(db: DB, userId: number, companyId: number): void {
  tx(db, () => { if (Number(db.prepare("UPDATE sale_folders SET path = '', path_key = NULL WHERE company_id = ? AND path_key IS NOT NULL").run(companyId).changes)) appendAudit(db, companyId, 'TILL_FOLDER_REMOVED', { by: userId }); });
}

// ---- Bekleyen dosyalar ----
interface Row { id: number; companyId: number; filename: string; sha256: string; data: Uint8Array | null; state: string }
interface Profile { mode: SalesMode; mapping: Mapping<SalesField>; fmt: MoneyFormat; zeroBox: string; pay: string }
interface Opened { raw: Table; table: Table; offset: number; found: boolean; sig: string; buf: Buffer }
const rowOf = (db: DB, companyId: number, id: number): Row => {
  const r = db.prepare('SELECT id, company_id AS companyId, filename, sha256, data, state FROM sale_inbox WHERE id = ? AND company_id = ?').get(id, companyId) as unknown as Row | undefined;
  if (!r) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı'); return r;
};
const sha = (b: Buffer): string => createHash('sha256').update(b).digest('hex');
async function openRow(r: Row): Promise<Opened> {
  if (r.data === null) throw new AppError(409, 'FILE_GONE', 'Dosyanın kopyası artık saklanmıyor; klasördeki dosyayı elle yükleyin');
  const buf = gunzipSync(r.data, { maxOutputLength: MAX_FILE_BYTES }); if (sha(buf) !== r.sha256) throw new AppError(500, 'FILE_BROKEN', 'Saklanan kopya bozuk; dosyayı elle yükleyin');
  const raw = await readTable(buf, r.filename, true), h = findSalesHeader(raw);
  return { raw, ...h, buf, sig: createHash('sha256').update(JSON.stringify(h.table.headers.map(normalizeHeader))).digest('hex') };
}
function profileOf(db: DB, companyId: number, sig: string): Profile | null {
  const p = db.prepare('SELECT mode, mapping, money_format AS fmt, zero_box AS zeroBox, pay_code AS pay FROM sale_profiles WHERE company_id = ? AND header_sig = ?').get(companyId, sig) as { mode: SalesMode; mapping: string; fmt: MoneyFormat; zeroBox: string; pay: string } | undefined;
  return p ? { ...p, mapping: JSON.parse(p.mapping) as Mapping<SalesField> } : null;
}
/** Dosya başka firmanınsa adı: başlık üstündeki yazılarda onun vergi numarası var ya da aynı içerik onda da bekliyor/işlenmiş. */
function otherCompany(db: DB, r: Row, o: Opened): string | null {
  const own = (db.prepare('SELECT tax_id_norm AS t FROM companies WHERE id = ?').get(r.companyId) as { t: string }).t;
  const top = [o.raw.headers, ...o.raw.rows.map((x) => x.map((c) => c.s))].slice(0, o.offset - 1).flat().join(' '), nums = new Set(top.match(/\d{8,13}/g) ?? []);
  if (!nums.has(own)) for (const x of nums) { const c = db.prepare('SELECT name FROM companies WHERE tax_id_norm = ? AND id <> ? AND deleted_at IS NULL').get(x, r.companyId) as { name: string } | undefined; if (c) return c.name; }
  return (db.prepare("SELECT c.name FROM sale_inbox i JOIN companies c ON c.id = i.company_id WHERE i.sha256 = ? AND i.company_id <> ? AND i.state IN ('waiting','done') ORDER BY i.id LIMIT 1").get(r.sha256, r.companyId) as { name: string } | undefined)?.name ?? null;
}

export interface InboxItem { id: number; filename: string; foundAt: string; kind: 'ready' | 'first' | 'later' | 'check' | 'other' | 'error'; days: number; total: number; from: string; to: string; mode: SalesMode; why: string }
const since = (db: DB, companyId: number): string => getFolder(db, companyId)?.since ?? '';
async function evaluate(db: DB, r: Row, foundAt: string, today: string): Promise<InboxItem & { over: boolean }> {
  const base = { id: r.id, filename: r.filename, foundAt, days: 0, total: 0, from: '', to: '', mode: 'daily' as SalesMode, why: '', over: false };
  try {
    const o = await openRow(r), other = otherCompany(db, r, o); if (other !== null) return { ...base, kind: 'other', why: `Bu dosya başka bir firmanın görünüyor: ${other}` };
    const p = profileOf(db, r.companyId, o.sig); if (!p) return { ...base, kind: 'first' };
    const v = previewSales(db, r.companyId, o.table, o.offset, p.mapping, p.fmt, p.mode, today, since(db, r.companyId)), x = { ...base, mode: p.mode, days: v.fresh, total: v.freshTotal, from: v.from, to: v.to };
    if (v.errors.length) return { ...x, kind: 'error', why: v.errors[0] as string };
    if (v.fresh) return { ...x, kind: 'ready' };
    if (v.counts.conflict || v.counts.locked) return { ...x, kind: 'check', why: v.counts.conflict ? 'Kayıtlı satışlardan farklı' : 'Ay kilitli' };
    return v.counts.today ? { ...x, kind: 'later', why: 'Gün bitmedi, yarın alın' } : { ...x, kind: 'check', over: true };
  } catch (e) { if (!(e instanceof AppError)) console.error('[kasa] dosya değerlendirilemedi:', (e as Error).name); return { ...base, kind: 'error', why: e instanceof AppError ? e.message : 'Dosya okunamadı' }; }
}
const waitingRows = (db: DB, companyId: number, limit: number): Array<Row & { foundAt: string }> => db.prepare("SELECT id, company_id AS companyId, filename, sha256, data, state, found_at AS foundAt FROM sale_inbox WHERE company_id = ? AND state = 'waiting' ORDER BY id DESC LIMIT ?").all(companyId, limit) as unknown as Array<Row & { foundAt: string }>;
export const waitingCount = (db: DB, companyId: number): number => (db.prepare("SELECT COUNT(*) AS n FROM sale_inbox WHERE company_id = ? AND state = 'waiting'").get(companyId) as { n: number }).n;
export async function listInbox(db: DB, companyId: number, today = todayLocalDate()): Promise<{ waiting: InboxItem[]; waitingCount: number; handled: unknown[] }> {
  const waiting: InboxItem[] = []; for (const r of waitingRows(db, companyId, 50)) { const { over: _o, ...x } = await evaluate(db, r, r.foundAt, today); waiting.push(x); }
  return { waiting, waitingCount: waitingCount(db, companyId), handled: db.prepare("SELECT i.id, i.filename, i.state, i.found_at AS foundAt, i.handled_at AS handledAt, i.data IS NOT NULL AS kept, (SELECT COALESCE(SUM(b.sale_count),0) FROM sale_batches b WHERE b.inbox_id = i.id AND b.undone_at IS NULL) AS sales FROM sale_inbox i WHERE i.company_id = ? AND i.state <> 'waiting' ORDER BY COALESCE(i.handled_at, i.found_at) DESC, i.id DESC LIMIT 50").all(companyId) };
}
/** Alınacak hiçbir şeyi kalmayan (hepsi kayıtlı ya da başlangıçtan önce) dosyaları kapatır, süresi dolan kopyaları bırakır. */
export async function tidy(db: DB, companyId: number, today = todayLocalDate(), now = Date.now()): Promise<void> {
  for (const r of waitingRows(db, companyId, LIMITS.waiting)) if ((await evaluate(db, r, r.foundAt, today)).over) db.prepare("UPDATE sale_inbox SET state = 'empty', data = NULL, handled_at = ? WHERE id = ? AND state = 'waiting'").run(nowIso(), r.id);
  db.prepare("UPDATE sale_inbox SET data = NULL WHERE company_id = ? AND state IN ('done','dismissed') AND data IS NOT NULL AND handled_at < ?").run(companyId, new Date(now - LIMITS.keepDays * 86_400_000).toISOString());
}

export interface InboxChoice { mode?: SalesMode; mapping?: unknown; fmt?: MoneyFormat }
async function resolve(db: DB, companyId: number, id: number, c: InboxChoice) {
  const r = rowOf(db, companyId, id), o = await openRow(r), other = otherCompany(db, r, o); if (other !== null) throw new AppError(409, 'OTHER_COMPANY', `Bu dosya başka bir firmanın görünüyor: ${other}`);
  const p = profileOf(db, companyId, o.sig), am = autoMap(o.table.headers, SALES_FIELDS), mode = c.mode ?? p?.mode ?? 'daily'; let mapping: Mapping<SalesField> = p && p.mode === mode ? p.mapping : am.mapping;
  if (c.mapping !== undefined) try { mapping = validateMapping(c.mapping, SALES_FIELDS, o.table.headers.length); } catch (e) { throw new AppError(400, 'BAD_MAPPING', (e as Error).message); }
  return { r, o, p, am, mode, mapping, fmt: c.fmt ?? p?.fmt ?? ('auto' as MoneyFormat), chosen: c.mapping !== undefined || (p !== null && p.mode === mode) };
}
export async function previewInbox(db: DB, companyId: number, id: number, c: InboxChoice, today = todayLocalDate()): Promise<Record<string, unknown> & { preview: SalesPreview | null }> {
  const x = await resolve(db, companyId, id, c), blank = !x.chosen && (!x.o.found || x.am.missingRequired.length > 0 || x.am.ambiguous.length > 0);
  return { id, filename: x.r.filename, state: x.r.state, known: x.p !== null, mode: x.mode, moneyFormat: x.fmt, zeroBox: x.p?.zeroBox ?? '', pay: x.p?.pay ?? '', headers: x.o.table.headers, mapping: x.mapping, ambiguous: blank ? x.am.ambiguous : [], missingRequired: blank ? x.am.missingRequired : [], fields: SALES_FIELDS,
    preview: blank ? null : previewSales(db, companyId, x.o.table, x.o.offset, x.mapping, x.fmt, x.mode, today, since(db, companyId)) };
}
/** Muhasebecinin onayı: satışlar tek işlemde yazılır, dosya düzeni hatırlanır. Eşleme onayda açıkça gelir; tahmin edilenle yazılmaz. */
export async function importInbox(db: DB, userId: number, companyId: number, id: number, c: Required<InboxChoice> & { expectedNew: number; expectedTotal: number; zeroBox: string; paidAccountCode: string }, key: string | undefined, today = todayLocalDate()): Promise<{ batchId: number; added: number; total: number }> {
  const x = await resolve(db, companyId, id, c);
  const out = once(db, userId, key, () => tx(db, () => {
    if (rowOf(db, companyId, id).state !== 'waiting') throw new AppError(409, 'FILE_HANDLED', 'Bu dosya zaten işlendi ya da kapatıldı');
    const o = { expectedNew: c.expectedNew, expectedTotal: c.expectedTotal, zeroBox: c.zeroBox, paidAccountCode: c.paidAccountCode, since: since(db, companyId), inboxId: id };
    const later = previewSales(db, companyId, x.o.table, x.o.offset, x.mapping, x.fmt, x.mode, today, o.since).counts.today > 0;
    const r = importSales(db, userId, companyId, x.o.table, x.o.offset, x.mapping, x.fmt, x.mode, x.r.filename, x.o.buf, o, today);
    db.prepare('INSERT INTO sale_profiles (company_id, header_sig, mode, mapping, money_format, zero_box, pay_code, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(company_id, header_sig) DO UPDATE SET mode = excluded.mode, mapping = excluded.mapping, money_format = excluded.money_format, zero_box = CASE WHEN excluded.zero_box = \'\' THEN zero_box ELSE excluded.zero_box END, pay_code = CASE WHEN excluded.pay_code = \'\' THEN pay_code ELSE excluded.pay_code END, created_by = excluded.created_by, created_at = excluded.created_at')
      .run(companyId, x.o.sig, x.mode, JSON.stringify(x.mapping), x.fmt, c.zeroBox, c.paidAccountCode, userId, nowIso());
    if (!later) db.prepare("UPDATE sale_inbox SET state = 'done', handled_at = ?, handled_by = ? WHERE id = ?").run(nowIso(), userId, id); // bitmemiş gün varsa yarın yine görünsün
    return r;
  }));
  await tidy(db, companyId, today).catch((e: unknown) => console.error('[kasa] kapatma:', (e as Error).name)); // kayıt yapıldı; temizlik hatası onayı bozmaz
  return out;
}
export function dismissInbox(db: DB, userId: number, companyId: number, id: number, on: boolean): void {
  tx(db, () => {
    const r = rowOf(db, companyId, id);
    if (on ? r.state !== 'waiting' : r.state !== 'dismissed') throw new AppError(409, 'FILE_HANDLED', 'Bu dosya zaten işlendi ya da kapatıldı');
    if (!on && r.data === null) throw new AppError(409, 'FILE_GONE', 'Dosyanın kopyası artık saklanmıyor; klasördeki dosyayı elle yükleyin');
    db.prepare('UPDATE sale_inbox SET state = ?, handled_at = ?, handled_by = ? WHERE id = ?').run(on ? 'dismissed' : 'waiting', on ? nowIso() : null, on ? userId : null, id);
    appendAudit(db, companyId, on ? 'TILL_FILE_DISMISSED' : 'TILL_FILE_REOPENED', { by: userId, id, sha256: r.sha256 });
  });
}

/** Yeni içerik bekleyenlere girer. Dönüş: girdi mi, zaten var mı, yer mi yok. */
export async function intake(db: DB, companyId: number, filename: string, buf: Buffer, today = todayLocalDate()): Promise<'added' | 'known' | 'full'> {
  const h = sha(buf), name = filename.slice(0, 200), data = gzipSync(buf);
  const id = tx(db, () => {
    const old = db.prepare('SELECT id, state FROM sale_inbox WHERE company_id = ? AND sha256 = ?').get(companyId, h) as { id: number; state: string } | undefined;
    if (old && old.state !== 'replaced') return 0;
    if (waitingCount(db, companyId) >= LIMITS.waiting) return -1;
    if (old) { db.prepare("UPDATE sale_inbox SET state = 'waiting', data = ?, filename = ?, found_at = ?, handled_at = NULL, handled_by = NULL WHERE id = ?").run(data, name, nowIso(), old.id); return old.id; }
    return Number(db.prepare('INSERT INTO sale_inbox (company_id, filename, sha256, size, data, found_at) VALUES (?,?,?,?,?,?)').run(companyId, name, h, buf.length, data, nowIso()).lastInsertRowid);
  });
  if (id <= 0) return id ? 'full' : 'known';
  // Aynı adlı eski bekleyen, yalnız bütün günleri yenisinde varsa kapanır; okunamayan ya da tanınmayan dosyada ikisi de bekler
  const keys = async (r: Row): Promise<Set<string> | null> => { try { const o = await openRow(r), p = profileOf(db, companyId, o.sig); if (!p) return null; const v = previewSales(db, companyId, o.table, o.offset, p.mapping, p.fmt, p.mode, today); return v.errors.length || v.sample.length < Object.values(v.counts).reduce((a, b) => a + b, 0) ? null : new Set(v.sample.map((g) => g.key)); } catch { return null; } };
  const same = waitingRows(db, companyId, LIMITS.waiting).filter((r) => r.id !== id && r.filename === name);
  if (same.length) { const mine = await keys(rowOf(db, companyId, id)); if (mine) for (const r of same) { const k = await keys(r); if (k && [...k].every((x) => mine.has(x))) db.prepare("UPDATE sale_inbox SET state = 'replaced', data = NULL, handled_at = ? WHERE id = ? AND state = 'waiting'").run(nowIso(), r.id); } }
  return 'added';
}

// ---- İzleyici ----
export interface FolderStatus { checkedAt: string | null; problem: string; notes: string[]; newest: string | null; settling: number }
interface Io { readdir(p: string): Promise<string[]>; lstat(p: string): Promise<{ size: number; mtimeMs: number; isFile(): boolean }>; readFile(p: string): Promise<Buffer> }
export interface WatchOptions { writable?: () => boolean; io?: Io; clock?: () => number; today?: () => string }
export class TillWatcher {
  private readonly db: DB; private readonly o: Required<WatchOptions>;
  private readonly st = new Map<number, FolderStatus>();
  private readonly seen = new Map<string, { mark: string; at: number; taken: boolean }>(); // yol → son görülen boyut/zaman
  private readonly busy = new Set<number>(); // yanıt vermeyen klasörler
  private running: Promise<void> | null = null; private tidied = new Map<number, string>();
  constructor(db: DB, o: WatchOptions = {}) { this.db = db; this.o = { writable: () => true, io: { readdir, lstat, readFile }, clock: () => performance.now(), today: () => todayLocalDate(), ...o }; }
  status(companyId: number): FolderStatus { return this.st.get(companyId) ?? { checkedAt: null, problem: '', notes: [], newest: null, settling: 0 }; }
  /** Klasör değişince eski bilgi kalmasın; "Şimdi bak" da daha önce alınmış dosyaları yeniden denetletir. */
  forget(companyId: number): void { this.st.delete(companyId); for (const [k, v] of this.seen) if (k.startsWith(`${companyId}|`) && v.taken) this.seen.delete(k); }
  scan(): Promise<void> { this.running ??= this.all().finally(() => { this.running = null; }); return this.running; }
  private async all(): Promise<void> {
    const rows = this.db.prepare('SELECT f.company_id AS companyId, f.path, f.since_day AS since FROM sale_folders f JOIN companies c ON c.id = f.company_id WHERE c.deleted_at IS NULL AND f.path_key IS NOT NULL ORDER BY f.company_id').all() as unknown as Folder[];
    if (!rows.length || !this.o.writable()) return;
    for (const f of rows) {
      const prev = this.status(f.companyId), fail = (problem: string): void => { this.st.set(f.companyId, { ...prev, problem }); };
      if (this.busy.has(f.companyId) || this.busy.size >= LIMITS.stuck) { fail('Klasör yanıt vermiyor; bağlantıyı kontrol edin'); continue; }
      this.busy.add(f.companyId); let timer: NodeJS.Timeout | undefined, late = false;
      const work = this.one(f, () => late).then((s) => { if (!late) this.st.set(f.companyId, s); }, (e: unknown) => { if (!late) fail(problemOf(e)); }).finally(() => this.busy.delete(f.companyId));
      await Promise.race([work, new Promise<void>((r) => { timer = setTimeout(() => { late = true; fail('Klasör yanıt vermiyor; bağlantıyı kontrol edin'); r(); }, LIMITS.timeoutMs); })]); clearTimeout(timer);
    }
  }
  private async one(f: Folder, late: () => boolean): Promise<FolderStatus> {
    const io = this.o.io, notes: string[] = [], names = (await io.readdir(f.path)).filter((n) => !TEMP.test(n)); let settling = 0, added = 0;
    const unread = names.filter((n) => UNREADABLE.has(extname(n).toLowerCase())); if (unread.length) notes.push(`${unread.length} dosya okunamayan türde (${(unread[0] as string).slice(0, 80)}); kasa programından Excel (.xlsx) ya da CSV alın.`);
    const files: Array<{ n: string; size: number; m: number }> = [];
    for (const n of names) if (READABLE.has(extname(n).toLowerCase())) { if (late()) break; try { const s = await io.lstat(join(f.path, n)); if (s.isFile()) files.push({ n, size: s.size, m: s.mtimeMs }); } catch { /* bu arada silinmiş */ } }
    files.sort((a, b) => b.m - a.m || a.n.localeCompare(b.n)); if (files.length > LIMITS.files) notes.push(`Klasörde ${files.length} dosya var; yalnız en yeni ${LIMITS.files} dosyaya bakıldı.`);
    const pick = files.slice(0, LIMITS.files).reverse(), here = new Set(pick.map((x) => `${f.companyId}|${join(f.path, x.n)}`)); // eskiden yeniye: aynı adlı sürümler sırayla girsin
    for (const k of this.seen.keys()) if (k.startsWith(`${f.companyId}|`) && !here.has(k)) this.seen.delete(k);
    for (const x of pick) {
      if (late()) break; // geciken tarama artık sonuç yazmaz
      const p = join(f.path, x.n), k = `${f.companyId}|${p}`, mark = `${x.size}|${x.m}`, was = this.seen.get(k), now = this.o.clock();
      if (x.size > MAX_FILE_BYTES) { notes.push(`${x.n.slice(0, 80)}: 5 MB sınırını aşıyor`); continue; }
      if (!was || was.mark !== mark) { this.seen.set(k, { mark, at: now, taken: false }); settling++; continue; }
      if (was.taken) continue; if (now - was.at < LIMITS.stableMs || x.size === 0) { settling++; continue; }
      let buf: Buffer; try { buf = await io.readFile(p); const s = await io.lstat(p); if (`${s.size}|${s.mtimeMs}` !== mark || buf.length !== s.size) { this.seen.delete(k); settling++; continue; } } catch { notes.push(`${x.n.slice(0, 80)}: açılamadı, yeniden denenecek`); continue; }
      const cur = getFolder(this.db, f.companyId); if (late() || !this.o.writable() || cur?.path !== f.path) break; // okurken klasör değişmiş ya da abonelik bitmiş olabilir
      const r = await intake(this.db, f.companyId, x.n, buf, this.o.today()); if (r === 'full') { notes.push(`${LIMITS.waiting} dosya onay bekliyor; yenileri onlar bitince alınır.`); break; }
      was.taken = true; if (r === 'added') added++;
    }
    if (!late() && (added || this.tidied.get(f.companyId) !== this.o.today())) { await tidy(this.db, f.companyId, this.o.today()); this.tidied.set(f.companyId, this.o.today()); }
    return { checkedAt: nowIso(), problem: '', notes, newest: files[0] ? new Date(files[0].m).toISOString() : null, settling };
  }
}
function problemOf(e: unknown): string {
  const c = (e as NodeJS.ErrnoException).code ?? ''; if (!c) console.error('[kasa] tarama:', (e as Error).name);
  return c === 'ENOENT' || c === 'ENOTDIR' ? 'Klasör bulunamıyor; taşınmış, silinmiş ya da bağlantı kopmuş olabilir' : c === 'EACCES' || c === 'EPERM' ? 'Klasörü açma izni yok' : 'Klasöre ulaşılamıyor; bağlantıyı kontrol edin';
}
