// docs/KASA_KLASORU_V8.md §3'teki hata kataloğunun denemeleri.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { appendFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, statSync, symlinkSync, truncateSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkCompany, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { AppError, openDb } from '../src/db/db.ts';
import { LIMITS, TillWatcher, dismissInbox, getFolder, importInbox, intake, listInbox, previewInbox, removeFolder, setFolder, tidy, waitingCount } from '../src/services/kasa-klasor.ts';
import type { InboxItem, WatchOptions } from '../src/services/kasa-klasor.ts';
import { undoSalesImport } from '../src/services/satis-kaynak.ts';
import { createSale, listSales } from '../src/services/sales.ts';
import { reconcileLedger, setPeriodLock } from '../src/services/ledger.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { overview } from '../src/services/closing.ts';
import { createServer } from 'node:http';
import { createUser } from '../src/services/auth.ts';
import { createApp } from '../src/server.ts';

const T = '2026-12-29', HEAD = 'Data;Nr. Z;Arka;Total 18%;Total 8%;Kesh;Kartelë;Totali;TVSH\n';
const line = (d: number, gross = 118): string => `${d}.12.2026;${300 + d};1;${gross},00;0,00;${gross},00;0,00;${gross},00;${gross === 118 ? '18,00' : '36,00'}\n`;
const code = (c: string) => (e: unknown): boolean => e instanceof AppError && e.code === c;
const folder = (): string => mkdtempSync(join(tmpdir(), 'kasa-'));
interface Box extends Ctx { co: number; dir2: string; w: TillWatcher; at: { t: number }; look: () => Promise<void>; put: (n: string, s: string) => void; list: (today?: string) => Promise<InboxItem[]>; ok: (id: number, today?: string, key?: string) => ReturnType<typeof importInbox> }
function box(o: WatchOptions = {}, since = '2026-12-01'): Box {
  const c = setup(), co = mkCompany(c, 'Dükkân', '811111111'), dir2 = folder(), at = { t: 0 }; setFolder(c.db, c.userId, co, dir2, since, [c.dir], T);
  const w = new TillWatcher(c.db, { clock: () => at.t, today: () => T, ...o });
  return { ...c, co, dir2, w, at, look: async () => { await w.scan(); at.t += LIMITS.stableMs; await w.scan(); }, put: (n, s) => writeFileSync(join(dir2, n), s), list: async (today = T) => (await listInbox(c.db, co, today)).waiting,
    ok: async (id, today = T, key) => { const p = await previewInbox(c.db, co, id, {}, today); assert.ok(p.preview); return importInbox(c.db, c.userId, co, id, { mode: 'daily', mapping: p.mapping, fmt: 'auto', expectedNew: p.preview.fresh, expectedTotal: p.preview.freshTotal, zeroBox: '', paidAccountCode: '' }, key, today); } };
}
const live = (b: Box): number => (listSales(b.db, b.co, '2026-12') as Array<{ void: number }>).filter((x) => !x.void).length;
const first = async (b: Box): Promise<InboxItem> => { const l = await b.list(); assert.equal(l.length, 1); return l[0] as InboxItem; };

test('klasör: dosya kendiliğinden gelir ama onaysız deftere geçmez; onayla yazılır, klasördeki dosya aynı kalır', async () => {
  const b = box(); b.put('z.csv', HEAD + line(14) + line(15)); const before = statSync(join(b.dir2, 'z.csv'));
  await b.look(); assert.equal(live(b), 0); const x = await first(b); assert.equal(x.kind, 'first');
  assert.equal(overview(b.db, '2026-12', T).companies[0]?.kasa, 1);
  const r = await b.ok(x.id); assert.equal(r.added, 2); assert.equal(r.total, 23600); assert.equal(live(b), 2); assert.equal(waitingCount(b.db, b.co), 0);
  assert.deepEqual(readdirSync(b.dir2), ['z.csv']); const after = statSync(join(b.dir2, 'z.csv')); assert.equal(after.mtimeMs, before.mtimeMs); assert.equal(after.size, before.size);
  assert.equal(reconcileLedger(b.db, b.co).ok, true); assert.equal(verifyAuditChain(b.db, b.co).ok, true);
});
test('klasör: yarım dosya beklenir; süre saate değil geçen süreye bakar; okurken değişen bırakılır', async () => {
  const b = box(); b.put('z.csv', HEAD + line(14)); await b.w.scan(); b.at.t += LIMITS.stableMs - 1; await b.w.scan(); assert.equal(waitingCount(b.db, b.co), 0); assert.equal(b.w.status(b.co).settling, 1);
  appendFileSync(join(b.dir2, 'z.csv'), line(15)); b.at.t += 5; await b.w.scan(); assert.equal(waitingCount(b.db, b.co), 0); // büyüdü: süre baştan
  b.at.t += LIMITS.stableMs; await b.w.scan(); assert.equal(waitingCount(b.db, b.co), 1);
  const c = box({ io: { readdir: async (p) => readdirSync(p), lstat: async (p) => statSync(p), readFile: async (p) => { const d = readFileSync(p); appendFileSync(p, line(20)); return d; } } }); c.put('z.csv', HEAD + line(14)); await c.look(); assert.equal(waitingCount(c.db, c.co), 0);
  const e = box(); e.put('bos.csv', ''); await e.look(); assert.equal(waitingCount(e.db, e.co), 0);
});
test('klasör: düzen hatırlanır; düzen değişti ise yeniden sorulur', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); await b.ok((await first(b)).id);
  b.put('b.csv', HEAD + line(15)); await b.look(); const x = await first(b); assert.equal(x.kind, 'ready'); assert.equal(x.days, 1); assert.equal(x.total, 11800); assert.equal((await previewInbox(b.db, b.co, x.id, {}, T)).known, true); await b.ok(x.id);
  b.put('c.csv', `Shënim;${HEAD}${`;${line(16)}`}`); await b.look(); assert.equal((await first(b)).kind, 'first');
});
test('klasör: ilk onaydaki %0 nedeni ve tahsilat hesabı sonraki dosyada önerilir', async () => {
  const b = box(), h = 'Data;Total 18%;Total 0%\n'; b.put('a.csv', `${h}14.12.2026;118,00;10,00\n`); await b.look(); const x = await first(b), p = await previewInbox(b.db, b.co, x.id, {}, T); assert.equal(p.zeroBox, '');
  const go = (zeroBox: string) => importInbox(b.db, b.userId, b.co, x.id, { mode: 'daily', mapping: p.mapping, fmt: 'auto', expectedNew: 1, expectedTotal: 12800, zeroBox, paidAccountCode: '1010' }, undefined, T);
  await assert.rejects(go(''), AppError); assert.equal(live(b), 0); assert.equal(waitingCount(b.db, b.co), 1); await go('9');
  b.put('b.csv', `${h}15.12.2026;118,00;10,00\n`); await b.look(); const q = await previewInbox(b.db, b.co, (await first(b)).id, {}, T); assert.equal(q.zeroBox, '9'); assert.equal(q.pay, '1010');
});
test('klasör: aynı ad, başka gün → ikisi de bekler; büyüyen dosya eskisinin yerine geçer', async () => {
  const b = box(); b.put('z.csv', HEAD + line(13)); await b.look(); await b.ok((await first(b)).id);
  b.put('z.csv', HEAD + line(14)); await b.look(); b.put('z.csv', HEAD + line(15)); await b.look(); assert.equal(waitingCount(b.db, b.co), 2); // onaylanmamış 14'ü kaybolmaz
  b.put('z.csv', HEAD + line(14) + line(15) + line(16)); await b.look(); const x = await first(b); assert.equal(x.days, 3);
  await b.ok(x.id); b.put('z.csv', HEAD + line(14) + line(15) + line(16) + line(17)); await b.look(); const y = await first(b); assert.equal(y.days, 1); assert.equal(y.total, 11800); await b.ok(y.id); assert.equal(live(b), 5);
  const u = box(); u.put('z.csv', HEAD + line(14)); await u.look(); u.put('z.csv', HEAD + line(14) + line(15)); await u.look(); assert.equal(waitingCount(u.db, u.co), 2); // tanınmayan düzende eskisi kapatılmaz
});
test('klasör: aynı içerik ikinci kez alınmaz; tamamı kayıtlı dosya kendiliğinden kapanır', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); await b.ok((await first(b)).id); b.put('kopya.csv', HEAD + line(14)); await b.look(); assert.equal(waitingCount(b.db, b.co), 0);
  b.put('ayni-gun.csv', HEAD + line(14) + 'Totali;;;118,00;;;;118,00;\n'); await b.look(); assert.equal(waitingCount(b.db, b.co), 0); assert.equal(live(b), 1);
  assert.equal((b.db.prepare("SELECT COUNT(*) AS n FROM sale_inbox WHERE state = 'empty' AND data IS NULL").get() as { n: number }).n, 1);
});
test('klasör: çakışan gün: fotoğraftan girilmiş ya da tutarı değişmiş gün alınmaz ve gösterilir', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); await b.ok((await first(b)).id); b.put('b.csv', HEAD + line(14, 236)); await b.look(); const x = await first(b); assert.equal(x.kind, 'check'); assert.equal(x.days, 0);
  await assert.rejects(b.ok(x.id), code('SALES_KNOWN')); assert.equal(live(b), 1);
  createSale(b.db, b.userId, b.co, { kind: 'daily', customerName: '', customerTaxId: '', docNo: '', date: '2026-12-20', priceMode: 'gross', paidAccountCode: '1010', lines: [{ description: '', amountCents: 5000, vatPercent: 18 }] }, T);
  dismissInbox(b.db, b.userId, b.co, x.id, true); b.put('c.csv', HEAD + line(20)); await b.look(); assert.equal((await first(b)).kind, 'check');
});
test('klasör: başlangıç gününden önceki günler alınmaz', async () => {
  const b = box({}, '2026-12-15'); b.put('a.csv', HEAD + line(14) + line(15)); await b.look(); const r = await b.ok((await first(b)).id); assert.equal(r.added, 1); assert.equal(live(b), 1);
  b.put('b.csv', HEAD + line(10)); await b.look(); assert.equal(waitingCount(b.db, b.co), 0); assert.equal(live(b), 1);
});
test('klasör: bugünün günü alınmaz, dosya ertesi güne kadar bekler', async () => {
  const b = box(), h = 'Data;Total 18%\n'; b.put('a.csv', `${h}28.12.2026;118,00\n29.12.2026;118,00\n`); await b.look(); const x = await first(b), p = await previewInbox(b.db, b.co, x.id, {}, T);
  const go = (today: string) => importInbox(b.db, b.userId, b.co, x.id, { mode: 'daily', mapping: p.mapping, fmt: 'auto', expectedNew: 1, expectedTotal: 11800, zeroBox: '', paidAccountCode: '1010' }, undefined, today);
  await go(T); assert.equal((await first(b)).kind, 'later'); await go('2026-12-30'); assert.equal(waitingCount(b.db, b.co), 0); assert.equal(live(b), 2);
});
test('klasör: başka firma: dosyadaki vergi numarası ya da aynı içerik başka firmadaysa alınmaz', async () => {
  const b = box(), o = mkCompany(b, 'Öteki', '822222222'); b.put('a.csv', `Raporti i shitjeve 822222222;;;;;;;;\n${HEAD}${line(14)}`); await b.look(); const x = await first(b); assert.equal(x.kind, 'other'); assert.match(x.why, /Öteki/);
  await assert.rejects(previewInbox(b.db, b.co, x.id, {}, T), code('OTHER_COMPANY')); dismissInbox(b.db, b.userId, b.co, x.id, true);
  b.put('b.csv', `Raporti 811111111;;;;;;;;\n${HEAD}${line(14)}`); await b.look(); assert.equal((await first(b)).kind, 'first');
  const same = readFileSync(join(b.dir2, 'b.csv')); await intake(b.db, o, 'b.csv', same, T); assert.equal((await listInbox(b.db, o, T)).waiting[0]?.kind, 'other');
  const id = (await listInbox(b.db, o, T)).waiting[0]?.id as number; await assert.rejects(previewInbox(b.db, b.co, id, {}, T), code('NOT_FOUND')); // öteki firmanın dosyası bu firmadan açılmaz
});
test('klasör: bozuk ve büyük dosya, okunamayan tür ötekileri durdurmaz ve bildirilir; bağlantı izlenmez', async () => {
  const b = box(); b.put('bozuk.xlsx', 'değil'); b.put('rapor.xls', 'x'); b.put('~$a.xlsx', 'x'); b.put('iyi.csv', HEAD + line(14)); b.put('dev.csv', 'x'); truncateSync(join(b.dir2, 'dev.csv'), 5 * 1024 * 1024 + 1); mkdirSync(join(b.dir2, 'alt.csv'));
  const out = join(folder(), 'gizli.csv'); writeFileSync(out, HEAD + line(20)); symlinkSync(out, join(b.dir2, 'link.csv')); await b.look();
  const l = await b.list(); assert.deepEqual(l.map((x) => [x.filename, x.kind]).sort(), [['bozuk.xlsx', 'error'], ['iyi.csv', 'first']]); const n = b.w.status(b.co).notes.join(' '); assert.match(n, /rapor\.xls/); assert.match(n, /dev\.csv: 5 MB/);
});
test('klasör yok: sorun görünür, geri gelince kendiliğinden sürer', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); renameSync(b.dir2, `${b.dir2}-x`); await b.w.scan(); assert.match(b.w.status(b.co).problem, /Klasör bulunamıyor/); renameSync(`${b.dir2}-x`, b.dir2); await b.look(); assert.equal(b.w.status(b.co).problem, ''); assert.equal(waitingCount(b.db, b.co), 1);
});
test('klasör: takılan klasör programı bekletmez, ikinci istek gitmez', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] }); let calls = 0; const b = box({ io: { readdir: () => { calls++; return new Promise(() => {}); }, lstat: async (p) => statSync(p), readFile: async (p) => readFileSync(p) } });
  const s = b.w.scan(); t.mock.timers.tick(LIMITS.timeoutMs); await s; assert.match(b.w.status(b.co).problem, /yanıt vermiyor/); await b.w.scan(); assert.equal(calls, 1);
});
test('klasör: tek tarama: üst üste çağrı aynı taramayı bekler', async () => { let n = 0; const b = box({ io: { readdir: async (p) => { n++; return readdirSync(p); }, lstat: async (p) => statSync(p), readFile: async (p) => readFileSync(p) } }); await Promise.all([b.w.scan(), b.w.scan(), b.w.scan()]); assert.equal(n, 1); });
test('klasör: sınır: 500 dosya, 200 bekleyen', async () => {
  const b = box(); for (let i = 0; i < 505; i++) b.put(`f${i}.csv`, `${HEAD}${line(14)};${i}\n`); await b.look(); assert.equal(waitingCount(b.db, b.co), LIMITS.waiting); const n = b.w.status(b.co).notes.join(' '); assert.match(n, /505 dosya var/); assert.match(n, /200 dosya onay bekliyor/);
});
test('klasör: çift onay bir kez yazar; değişen toplam reddedilir', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); const x = await first(b), p = await previewInbox(b.db, b.co, x.id, {}, T), go = (total: number, key?: string) => importInbox(b.db, b.userId, b.co, x.id, { mode: 'daily', mapping: p.mapping, fmt: 'auto', expectedNew: 1, expectedTotal: total, zeroBox: '', paidAccountCode: '' }, key, T);
  await assert.rejects(go(11900), code('CHANGED')); const [r1, r2] = await Promise.all([go(11800, 'anahtar-0001'), go(11800, 'anahtar-0001')]); assert.deepEqual(r1, r2); await assert.rejects(go(11800, 'anahtar-0002'), code('FILE_HANDLED')); assert.equal(live(b), 1);
});
test('klasör: geri alınca dosya yeniden bekler ve yeniden alınabilir; kilitli ayda hiçbiri', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14) + line(15)); await b.look(); const x = await first(b), r = await b.ok(x.id); setPeriodLock(b.db, b.userId, b.co, '2026-12', true); assert.throws(() => undoSalesImport(b.db, b.userId, b.co, r.batchId)); assert.equal(waitingCount(b.db, b.co), 0); setPeriodLock(b.db, b.userId, b.co, '2026-12', false);
  undoSalesImport(b.db, b.userId, b.co, r.batchId); assert.equal(live(b), 0); const y = await first(b); assert.equal(y.id, x.id); assert.equal(y.days, 2); await b.ok(y.id); assert.equal(live(b), 2);
});
test('klasör: yok say ve yeniden aç; kopya süresi dolunca bırakılır, geri alınırsa klasörden yeniden gelir', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); const x = await first(b); dismissInbox(b.db, b.userId, b.co, x.id, true); await b.look(); assert.equal(waitingCount(b.db, b.co), 0); assert.throws(() => dismissInbox(b.db, b.userId, b.co, x.id, true), code('FILE_HANDLED')); dismissInbox(b.db, b.userId, b.co, x.id, false);
  const r = await b.ok(x.id); await tidy(b.db, b.co, T, Date.now() + 61 * 86_400_000); await assert.rejects(previewInbox(b.db, b.co, x.id, {}, T), code('FILE_GONE')); undoSalesImport(b.db, b.userId, b.co, r.batchId); assert.equal(waitingCount(b.db, b.co), 0); b.w.forget(b.co); await b.look(); assert.equal((await first(b)).id, x.id);
});
test('klasör kuralları: göreli yol, olmayan, dosya, kök, veri klasörü, başka firmanın klasörü reddedilir', () => {
  const c = setup(), a = mkCompany(c, 'A'), z = mkCompany(c, 'Z'), d = folder(), f = join(d, 'x.csv'); writeFileSync(f, ''); const set = (co: number, p: string, s = '2026-12-01') => () => setFolder(c.db, c.userId, co, p, s, [c.dir], T); mkdirSync(join(c.dir, 'ic'));
  assert.throws(set(a, 'kasa'), code('BAD_FOLDER')); assert.throws(set(a, join(d, 'yok')), code('NO_FOLDER')); assert.throws(set(a, f), code('NO_FOLDER')); assert.throws(set(a, '/'), code('FOLDER_ROOT')); assert.throws(set(a, c.dir), code('FOLDER_FORBIDDEN')); assert.throws(set(a, join(c.dir, 'ic')), code('FOLDER_FORBIDDEN')); assert.throws(set(a, tmpdir()), code('FOLDER_FORBIDDEN')); assert.throws(set(a, d, '2027-01-01'), code('FUTURE_DATE')); assert.throws(set(a, d, 'x'), code('BAD_DATE'));
  set(a, `"${d}"`)(); assert.equal(getFolder(c.db, a)?.since, '2026-12-01'); const ln = join(folder(), 'l'); symlinkSync(d, ln); assert.throws(set(z, ln), code('FOLDER_TAKEN')); removeFolder(c.db, c.userId, a); set(z, ln)(); assert.equal(getFolder(c.db, a), null); assert.equal((c.db.prepare('SELECT count(*) AS n FROM sale_folders').get() as { n: number }).n, 2); /* satır silinmez */
});
test('klasör: abonelik bittiyse taranmaz', async () => { let on = false; const b = box({ writable: () => on }); b.put('a.csv', HEAD + line(14)); await b.look(); assert.equal(waitingCount(b.db, b.co), 0); on = true; await b.look(); assert.equal(waitingCount(b.db, b.co), 1); });
test('klasör: yeniden başlatma: aynı dosya ikinci kez girmez; eski veritabanına sütun eklenir', async () => {
  const b = box(); b.put('a.csv', HEAD + line(14)); await b.look(); const w2 = new TillWatcher(b.db, { clock: () => b.at.t, today: () => T }); await w2.scan(); b.at.t += LIMITS.stableMs; await w2.scan(); assert.equal(waitingCount(b.db, b.co), 1);
  const p = join(folder(), 'eski.db'), d = openDb(p); d.exec('ALTER TABLE sale_batches DROP COLUMN inbox_id; DROP TABLE sale_inbox;'); d.close(); const e = openDb(p); assert.ok((e.prepare("SELECT name FROM pragma_table_info('sale_batches')").all() as Array<{ name: string }>).some((x) => x.name === 'inbox_id')); e.close();
});
test('klasör uçları: ayar yalnız bu bilgisayardan; klasör → tarama → önizleme → çift onay tek kayıt → geri al; başka firmanın dosyası görünmez', async (t) => {
  const c = setup(), co = mkCompany(c, 'Dükkân', '811111111'), other = mkCompany(c, 'Öteki', '822222222'), dir = folder(), at = { t: 0 };
  createUser(c.db, 'k@test.example', 'K', 'parola-123456'); const till = new TillWatcher(c.db, { clock: () => at.t });
  const app = createApp(c.db, { dataDir: c.dir, secret: Buffer.from('s'.repeat(32)), till }), server = createServer((q, r) => void app(q, r)); await new Promise<void>((r) => server.listen(0, '127.0.0.1', r)); t.after(() => server.close());
  let token = ''; const call = async (method: string, path: string, body?: unknown, extra: Record<string, string> = {}): Promise<{ status: number; json: any }> => { const r = await fetch(`http://127.0.0.1:${(server.address() as { port: number }).port}/api${path}`, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...extra }, ...(body === undefined ? {} : { body: JSON.stringify(body) }) }); return { status: r.status, json: await r.json() }; };
  token = (await call('POST', '/login', { email: 'k@test.example', password: 'parola-123456' })).json.token; const base = `/companies/${co}/kasa`;
  assert.equal((await call('POST', `${base}/folder`, { path: dir, since: '2026-12-01' }, { 'X-Forwarded-For': '203.0.113.5' })).status, 403); assert.equal((await call('GET', base)).json.folder, null);
  assert.equal((await call('POST', `${base}/folder`, { path: dir, since: '2026-12-01' })).status, 200);
  writeFileSync(join(dir, 'z.csv'), HEAD + line(14) + line(15)); await call('POST', `${base}/scan`, {}); at.t += LIMITS.stableMs; await call('POST', `${base}/scan`, {});
  const l = (await call('GET', base)).json; assert.equal(l.waitingCount, 1); const id = l.waiting[0].id as number;
  assert.equal((await call('POST', `/companies/${other}/kasa/files/${id}/preview`, {})).status, 404); assert.equal((await call('POST', `/companies/${other}/kasa/files/${id}/dismiss`, {})).status, 404);
  const p = (await call('POST', `${base}/files/${id}/preview`, {})).json; assert.equal(p.preview.fresh, 2);
  const body = { mode: p.mode, mapping: p.mapping, moneyFormat: p.moneyFormat, expectedNew: p.preview.fresh, expectedTotal: p.preview.freshTotal }, key = { 'Idempotency-Key': 'kasa-deneme-0001' };
  const [a, b] = await Promise.all([call('POST', `${base}/files/${id}/import`, body, key), call('POST', `${base}/files/${id}/import`, body, key)]); assert.ok([a, b].some((x) => x.json.added === 2), JSON.stringify([a, b]));
  assert.equal((listSales(c.db, co, '2026-12') as unknown[]).length, 2); assert.equal((await call('GET', base)).json.waitingCount, 0);
  const batch = [a, b].find((x) => x.json.added === 2)?.json.batchId; assert.equal((await call('POST', `/companies/${co}/sales/batches/${batch}/undo`, {})).status, 200); assert.equal((await call('GET', base)).json.waitingCount, 1);
});
