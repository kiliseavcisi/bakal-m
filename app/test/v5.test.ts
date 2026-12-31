// docs/SATIS_VE_ATK_V5.md §3'teki hata kataloğunun denemeleri (satış alma). ATK penceresi: desktop/test/atk.test.cjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { jpeg, mkCompany, mkSession, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { findSalesHeader, parseRate, parseSales } from '../src/core/satis-dosya.ts';
import type { SalesMode } from '../src/core/satis-dosya.ts';
import { SALES_FIELDS, autoMap } from '../src/import/mapping.ts';
import { readTable } from '../src/import/table.ts';
import { AppError, once, openDb } from '../src/db/db.ts';
import { dailyAsInput, dailyGaps, importSales, listSaleBatches, previewSales, recordDaily, undoSalesImport } from '../src/services/satis-kaynak.ts';
import { createSale, listSales } from '../src/services/sales.ts';
import type { SaleInput } from '../src/services/sales.ts';
import { currentStatus, extractDocument, listDocuments, uploadDocument } from '../src/services/documents.ts';
import { voidEntry } from '../src/services/corrections.ts';
import { reconcileLedger, setPeriodLock, trialBalance } from '../src/services/ledger.ts';
import { prepareFiling } from '../src/services/atk.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { parseZ, readFields } from '../src/ocr/z.ts';
import { AutoExtractor, MODEL_DIR, modelsOk } from '../src/ocr/yerlesik.ts';
import type { Extractor } from '../src/ocr/index.ts';

const T = '2026-12-29';
const code = (c: string) => (e: unknown): boolean => e instanceof AppError && e.code === c;
const open = async (csv: string) => { const buf = Buffer.from(csv); const f = findSalesHeader(await readTable(buf, 'kasa.csv', true)); return { ...f, buf, map: autoMap(f.table.headers, SALES_FIELDS).mapping }; };
const parse = async (csv: string, mode: SalesMode = 'daily', vat = true) => { const f = await open(csv); return parseSales(f.table, f.offset, f.map, 'auto', mode, vat, T); };
const load = async (c: Ctx, co: number, csv: string, o: { mode?: SalesMode; zero?: string; pay?: string; n?: number; total?: number; today?: string } = {}) => {
  const f = await open(csv), mode = o.mode ?? 'daily', p = previewSales(c.db, co, f.table, f.offset, f.map, 'auto', mode, o.today ?? T);
  return { p, run: () => importSales(c.db, c.userId, co, f.table, f.offset, f.map, 'auto', mode, 'kasa.csv', f.buf, { expectedNew: o.n ?? p.fresh, expectedTotal: o.total ?? p.freshTotal, zeroBox: o.zero ?? '', paidAccountCode: o.pay ?? '1010' }, o.today ?? T) };
};
const bal = (c: Ctx, co: number, k: string): number => { const r = (trialBalance(c.db, co) as unknown as { rows: Array<{ code: string; debit: number; credit: number; balance?: number }> }).rows.find((x) => x.code === k); return r ? (r.balance ?? r.debit - r.credit) : 0; };
const z = (o: Partial<SaleInput['daily'] & object> & { date?: string; g18?: number; ack?: boolean } = {}): SaleInput => ({ kind: 'daily', customerName: '', customerTaxId: '', docNo: '', date: o.date ?? '2026-12-14', priceMode: 'gross', paidAccountCode: '1010', acknowledgePossibleDuplicate: o.ack ?? false, lines: [{ description: '', amountCents: o.g18 ?? 11800, vatPercent: 18 }], daily: { register: o.register ?? '', zNo: o.zNo ?? '', cashCents: o.cashCents, cardCents: o.cardCents, documentId: o.documentId } });
const rows = (s: string) => s.trim().split('\n').map((text) => ({ text: text.trim(), conf: 0.95 }));

const SAMPLE = readFileSync(new URL('../samples/kasa-satis.csv', import.meta.url), 'utf-8');

test('dosya: örnek kasa dosyası günlere ayrılır, toplam satırı atlanır, nakit ve kart ayrı hesaba girer', async () => {
  const c = setup(), co = mkCompany(c, 'A', '811111111'); const { p, run } = await load(c, co, SAMPLE);
  assert.deepEqual(p.errors, []); assert.equal(p.fresh, 4); assert.equal(p.freshTotal, 528000); assert.equal(p.needsPay, false); assert.equal(p.needsZero, false);
  const r = run(); assert.equal(r.added, 4); assert.equal(bal(c, co, '1010'), 359200); assert.equal(bal(c, co, '1020'), 168800);
  const s = listSales(c.db, co, '2026-12') as Array<{ no: string; vat: number }>; assert.deepEqual(s.map((x) => x.no), ['K1 Z0346', 'K1 Z0345', 'K1 Z0344', 'K1 Z0343']); assert.equal(s.reduce((a, x) => a + x.vat, 0), 78000);
  assert.equal((await load(c, co, SAMPLE)).p.counts.same, 4); await assert.rejects(async () => (await load(c, co, SAMPLE)).run(), code('SALES_KNOWN'));
  assert.deepEqual(reconcileLedger(c.db, co).problems, []); assert.equal(verifyAuditChain(c.db, co).ok, true);
});
test('dosya: fiş satırları güne toplanır; oran harfle, yüzdeyle ve ondalıkla tanınır', async () => {
  const p = await parse('Data;Norma TVSH;Totali;TVSH;Pagesa\n14.12.2026 09:10;E;11,80;1,80;Kesh\n14.12.2026 10:00;18%;23,60;3,60;Kartelë\n14.12.2026 11:00;0,08;10,80;0,80;Kesh\nTotali;;46,20;6,20;');
  assert.deepEqual(p.errors, []); const g = p.groups[0]; assert.deepEqual(g?.gross, { 18: 3540, 8: 1080 }); assert.equal(g?.cash, 2260); assert.equal(g?.card, 2360); assert.equal(g?.rows, 3);
  for (const [s, r] of [['E', 18], ['Norma D', 8], ['A', 0], ['C', 0], ['%8', 8], ['18.00', 18], ['0.18', 18], ['0,08', 8], ['0', 0]] as const) assert.equal(parseRate({ s }), r, s);
  for (const s of ['B', '16', '20%', '', 'x', '0,18%']) assert.equal(parseRate({ s }), null, s);
  assert.match((await parse('Data;Norma;Totali\n14.12.2026;B;10,00')).errors[0] ?? '', /Satır 2: KDV oranı tanınmadı/);
});
test('dosya: oran çıkarma yalnız tek sonuç varsa; karışık ve küçük tutarda durur', async () => {
  const ok = await parse('Data;Totali;TVSH\n14.12.2026;118,00;18,00\n14.12.2026;108,00;8,00'); assert.deepEqual(ok.groups[0]?.gross, { 18: 11800, 8: 10800 });
  assert.match((await parse('Data;Totali;TVSH\n14.12.2026;226,00;26,00')).errors[0] ?? '', /karışık/);
  assert.match((await parse('Data;Totali;TVSH\n14.12.2026;0,10;0,01')).errors[0] ?? '', /tek değil/);
  assert.match((await parse('Data;Totali\n14.12.2026;118,00')).errors[0] ?? '', /oranı belli değil/);
  const long = await parse('Data;Neto;TVSH;Totali\n14.12.2026;10,1695;1,8305;12,00'); assert.deepEqual(long.groups[0]?.gross, { 18: 1200 }); // kasa programı çok ondalık yazar
});
test('dosya: iptal atlanır, artı tutarlı iade ve eksi iptal reddedilir, iade günü düşürür', async () => {
  const H = 'Data;Norma;Totali;Statusi\n14.12.2026;18%;118,00;Shitje\n';
  const a = await parse(`${H}14.12.2026;18%;59,00;Anuluar`); assert.equal(a.groups[0]?.total, 11800); assert.ok(a.warnings.some((w) => /1 iptal/.test(w)));
  assert.match((await parse(`${H}14.12.2026;18%;59,00;Kthim`)).errors[0] ?? '', /iade satırı artı/); assert.match((await parse(`${H}14.12.2026;18%;-59,00;Anuluar`)).errors[0] ?? '', /iptal satırı eksi/);
  assert.equal((await parse(`${H}14.12.2026;18%;-59,00;Kthim`)).groups[0]?.total, 5900); assert.match((await parse(`${H}14.12.2026;18%;-200,00;Kthim`)).errors[0] ?? '', /iadeler satışı aşıyor/);
});
test('dosya: KDV sağlaması yanlış sütunu yakalar, küçük yuvarlama farkını not eder', async () => {
  assert.match((await parse('Data;Total 18%;TVSH\n14.12.2026;100,00;18,00')).errors[0] ?? '', /KDV tutmuyor/); // KDV'siz tutar dahil sanılmış
  const p = await parse('Data;Norma;Totali;TVSH\n' + Array.from({ length: 40 }, () => '14.12.2026;18%;0,99;0,15').join('\n')); assert.deepEqual(p.errors, []); assert.match(p.groups[0]?.note ?? '', /yuvarlama/); assert.equal(p.groups[0]?.total, 3960);
});
test('dosya: para birimi, bozuk tarih, gelecek tarih, belirsiz sayı → hiçbir satır alınmaz', async () => {
  for (const [csv, re] of [['Data;Norma;Totali;Valuta\n14.12.2026;18%;10,00;USD', /para birimi/], ['Data;Norma;Totali\n14.13.2026;18%;10,00', /tarih okunamadı/], ['Data;Norma;Totali\n14.12.2027;18%;10,00', /gelecekte/], ['Data;Norma;Totali\n14.12.2026;18%;abc', /tutar okunamadı/]] as const) { const p = await parse(csv); assert.match(p.errors[0] ?? '', re); assert.equal(p.groups.length, 0); }
  assert.equal((await parse('Data;Norma;Totali\n14.12.2026;18%;1.234')).needFormat, true);
});
test('dosya: %0 satışın nedeni seçilmeden alınmaz; hata olursa hiçbir gün yazılmaz', async () => {
  const c = setup(), co = mkCompany(c, 'A'); const csv = 'Data;Total 18%;Total 0%\n14.12.2026;118,00;0\n15.12.2026;118,00;50,00'; const { p, run } = await load(c, co, csv); assert.equal(p.needsZero, true); assert.equal(p.needsPay, true); assert.ok(p.warnings.some((w) => /KDV dahil olduğunu/.test(w)));
  assert.throws(run, code('ZERO_REASON')); assert.equal(listSales(c.db, co, '2026-12').length, 0); assert.equal(listSaleBatches(c.db, co).length, 0);
  await assert.rejects(async () => (await load(c, co, csv, { zero: '9', pay: '' })).run(), code('PAY')); assert.equal((await load(c, co, csv, { zero: '9' })).run().added, 2);
});
test('dosya: KDV mükellefi değil firmada KDV reddedilir, oransız satış %0 alınır', async () => {
  assert.match((await parse('Data;Norma;Totali\n14.12.2026;18%;10,00', 'daily', false)).errors[0] ?? '', /mükellefi değil/); assert.deepEqual((await parse('Data;Totali\n14.12.2026;10,00', 'daily', false)).groups[0]?.gross, { 0: 1000 });
});
test('dosya: bugün alınmaz, Z numarası varsa alınır; kilitli ay ve çakışan gün atlanır', async () => {
  const c = setup(), co = mkCompany(c, 'A'); setPeriodLock(c.db, c.userId, co, '2026-11', true); createSale(c.db, c.userId, co, z({ date: '2026-12-14', zNo: '7' }), T);
  const { p } = await load(c, co, 'Data;Total 18%\n30.11.2026;118,00\n14.12.2026;118,00\n15.12.2026;118,00\n29.12.2026;118,00'); assert.deepEqual(p.sample.map((g) => g.state), ['locked', 'same', 'new', 'today']);
  assert.equal((await load(c, co, 'Data;Nr. Z;Total 18%\n29.12.2026;12;118,00')).p.fresh, 1); assert.equal((await load(c, co, 'Data;Total 18%\n14.12.2026;200,00')).p.counts.conflict, 1);
  assert.equal((await load(c, co, 'Data;Nr. Z;Total 18%\n16.12.2026;7;118,00')).p.counts.conflict, 1);
  assert.match((await parse('Data;Nr. Z;Arka;Total 18%\n14.12.2026;1;1;10,00\n14.12.2026;;;10,00')).errors[0] ?? '', /aynı gün iki kez/); assert.equal((await parse('Data;Nr. Z;Arka;Total 18%\n14.12.2026;1;1;10,00\n14.12.2026;1;2;10,00')).groups.length, 2);
});
test('dosya: faturalar belge numarasıyla toplanır, eksi fatura iadedir, kasa günü uyarısı çıkar', async () => {
  const c = setup(), co = mkCompany(c, 'A', '811111111'); createSale(c.db, c.userId, co, z({ date: '2026-12-14', zNo: '7' }), T);
  const csv = 'Data;Nr. Faturës;Blerësi;NUI;Norma;Totali\n14.12.2026;F-1;Alfa Shpk;810000001;18%;118,00\n14.12.2026;F-1;Alfa Shpk;810000001;8%;54,00\n15.12.2026;F-2;Beta Shpk;810000002;18%;236,00\n16.12.2026;K-1;Beta Shpk;810000002;18%;-118,00';
  const { p, run } = await load(c, co, csv, { mode: 'invoice', pay: '' }); assert.deepEqual(p.errors, []); assert.equal(p.fresh, 3); assert.equal(p.freshTotal, 29000); assert.ok(p.warnings.some((w) => /1 faturanın gününde kasa satışı/.test(w)));
  run(); const s = listSales(c.db, co, '2026-12') as Array<{ kind: string; no: string; total: number; paid: number }>; assert.deepEqual(s.filter((x) => x.kind !== 'daily').map((x) => [x.kind, x.no, x.total, x.paid]), [['credit_note', 'K-1', -11800, 0], ['invoice', 'F-2', 23600, 0], ['invoice', 'F-1', 17200, 0]]);
  assert.equal((await load(c, co, csv, { mode: 'invoice' })).p.counts.same, 3); assert.match((await parse(csv.replace('15.12.2026;F-2', '15.12.2026;F-1'), 'invoice')).errors[0] ?? '', /iki ayrı fatura/);
  assert.match((await parse('Data;Nr. Faturës;Blerësi;Norma;Totali\n14.12.2026;;X;18%;10,00', 'invoice')).errors[0] ?? '', /numarası boş/);
});
test('dosya: geri al bütün satışları ters çevirir, kilitli ay varsa hiçbirini; çift istek bir kez yazar', async () => {
  const c = setup(), co = mkCompany(c, 'A'); const { run } = await load(c, co, SAMPLE); const a = once(c.db, c.userId, 'anahtar-1', run), b = once(c.db, c.userId, 'anahtar-1', run); assert.deepEqual(a, b); assert.equal(listSales(c.db, co, '2026-12').length, 4);
  setPeriodLock(c.db, c.userId, co, '2026-12', true); assert.throws(() => undoSalesImport(c.db, c.userId, co, a.batchId)); assert.equal(listSaleBatches(c.db, co).length, 1); setPeriodLock(c.db, c.userId, co, '2026-12', false);
  assert.throws(() => undoSalesImport(c.db, c.userId, mkCompany(c, 'B'), a.batchId), code('NOT_FOUND')); assert.equal(undoSalesImport(c.db, c.userId, co, a.batchId).voided, 4); assert.equal(bal(c, co, '1010'), 0); assert.throws(() => undoSalesImport(c.db, c.userId, co, a.batchId), code('ALREADY_UNDONE')); assert.equal((await load(c, co, SAMPLE)).p.fresh, 4);
});
test('dosya: önizlemeden sonra değişen kayıt alınmaz; sınırlar', async () => {
  const c = setup(), co = mkCompany(c, 'A'); await assert.rejects(async () => (await load(c, co, SAMPLE, { n: 3 })).run(), code('CHANGED')); await assert.rejects(async () => (await load(c, co, SAMPLE, { total: 1 })).run(), code('CHANGED')); assert.equal(listSales(c.db, co, '2026-12').length, 0);
  const d = (i: number): string => new Date(Date.UTC(2024, 0, 1 + i)).toISOString().slice(0, 10); assert.match((await parse('Data;Total 18%\n' + Array.from({ length: 370 }, (_, i) => `${d(i)};10,00`).join('\n'))).errors[0] ?? '', /366/);
});

test('mükerrer: aynı gün ikinci kayıt durur; iki kasa ve işaretli ikinci Z geçer, aynı numara hiç geçmez', () => {
  const c = setup(), co = mkCompany(c, 'A'); createSale(c.db, c.userId, co, z({ register: '1', zNo: '10' }), T);
  assert.throws(() => createSale(c.db, c.userId, co, z({ register: '1', zNo: '11', g18: 5000 }), T), code('POSSIBLE_DUPLICATE')); assert.throws(() => createSale(c.db, c.userId, co, z({ zNo: '99', g18: 5000 }), T), code('POSSIBLE_DUPLICATE'));
  createSale(c.db, c.userId, co, z({ register: '2', zNo: '10' }), T); createSale(c.db, c.userId, co, z({ register: '1', zNo: '11', g18: 5000, ack: true }), T);
  assert.throws(() => createSale(c.db, c.userId, co, z({ register: '01', zNo: '10', date: '2026-12-20', ack: true }), T), code('DUPLICATE_SALE')); // 01 ile 1 aynı kasa sayılır
  assert.throws(() => createSale(c.db, c.userId, co, z({ register: '1', zNo: '10', date: '2026-12-20', ack: true }), T), code('DUPLICATE_SALE'));
  assert.throws(() => createSale(c.db, c.userId, co, z({ date: '2026-12-21', zNo: '12', cashCents: 5000, cardCents: 5000 }), T), code('PAY_SPLIT'));
});
test('z: belge bir kez kullanılır; iptal edilince incelemeye döner ve form eski değerlerle dolar', () => {
  const c = setup(), co = mkCompany(c, 'A'), s = mkSession(c, co); const d = uploadDocument(c.db, c.dir, co, s, jpeg(1), null, undefined, 'z').documentId;
  const r = recordDaily(c.db, c.userId, co, z({ register: '1', zNo: '0343', documentId: d, cashCents: 10000, cardCents: 1800 }), { acknowledgeX: false }, T); assert.equal(currentStatus(c.db, d), 'ONAYLANDI');
  const l = listDocuments(c.db, co)[0] as Record<string, unknown>; assert.equal(l.z, true); assert.equal(l.totalText, '118.00'.replace('.', ',')); assert.equal(l.saleId, r.saleId);
  assert.throws(() => recordDaily(c.db, c.userId, co, z({ register: '1', zNo: '0344', date: '2026-12-15', documentId: d }), { acknowledgeX: false }, T), code('BAD_STATE'));
  assert.throws(() => createSale(c.db, c.userId, co, z({ register: '1', zNo: '0344', date: '2026-12-15', documentId: d }), T), /already used/); assert.throws(() => c.db.prepare('UPDATE sale_sources SET z_no = 1').run(), /immutable/);
  assert.equal(voidEntry(c.db, c.userId, co, r.entryId, 'yanlış tutar').documentId, d); assert.equal(currentStatus(c.db, d), 'INCELEMEDE');
  const p = dailyAsInput(c.db, co, d) as { zNo: string; cash: number; lines: Array<{ gross: number }> }; assert.equal(p.zNo, '0343'); assert.equal(p.cash, 10000); assert.equal(p.lines[0]?.gross, 11800);
  recordDaily(c.db, c.userId, co, z({ register: '1', zNo: '0343', documentId: d, g18: 12000 }), { acknowledgeX: false }, T); assert.throws(() => recordDaily(c.db, c.userId, mkCompany(c, 'B'), z({ documentId: d }), { acknowledgeX: false }, T), code('NOT_FOUND'));
});
test('z: X raporu işaretlenmeden deftere geçmez', async () => {
  const c = setup(), co = mkCompany(c, 'A'), s = mkSession(c, co), d = uploadDocument(c.db, c.dir, co, s, jpeg(2), null).documentId;
  const ex: Extractor = { name: 'deneme', async extract(_b, _m, own) { return { engine: 'deneme', version: '1', fields: readFields(rows('RAPORT X\nData: 14.12.2026\nTotali 118,00'), own) }; } }; await extractDocument(c.db, c.dir, co, d, ex);
  const f = (x: boolean) => () => recordDaily(c.db, c.userId, co, z({ documentId: d }), { acknowledgeX: x }, T); assert.throws(f(false), code('X_REPORT')); assert.equal(currentStatus(c.db, d), 'INCELEMEDE'); f(true)();
});
test('z: girilmeyen gün ve atlanan numara listelenir', () => {
  const c = setup(), co = mkCompany(c, 'A'); for (const [d, n] of [['2026-12-24', '10'], ['2026-12-25', '11'], ['2026-12-27', '14']] as const) createSale(c.db, c.userId, co, z({ date: d, zNo: n, register: '1' }), T);
  assert.deepEqual(dailyGaps(c.db, co, '2026-12', T), { days: ['2026-12-26', '2026-12-28'], numbers: [{ register: '1', missing: [12, 13] }] }); assert.deepEqual(dailyGaps(c.db, co, '2026-11', T), { days: [], numbers: [] });
});

const Z1 = `
RESTORANT DEMO SH.P.K.
NUI 811111111
Nr. PEF: AB12345678
RAPORT DITOR FISKAL Z 0343
Data: 14.12.2026  23:41
Numri i kuponave 86
Kesh 900,00
Kartelë 388,00
Kthimet 12,00
Para në arkë 1.050,00
Norma A e TVSH-së 0%
Qarkullimi pa TVSH 0,00
Norma E e TVSH-së 18%
Qarkullimi pa TVSH 1.000,00
Shuma e TVSH-së 180,00
Qarkullimi me TVSH 1.180,00
Norma D e TVSH-së 8%
Qarkullimi pa TVSH 100,00
Shuma e TVSH-së 8,00
Qarkullimi me TVSH 108,00
Totali ditor pa TVSH 1.100,00
Totali ditor TVSH 188,00
Totali ditor me TVSH 1.288,00
Totalet nga fiskalizimi
Qarkullimi pa TVSH 350.000,00
TVSH 61.000,00
Qarkullimi me TVSH 411.000,00
PEF i fshirë`;
const v = (F: ReturnType<typeof parseZ>, k: string): string | undefined => F[k]?.value;
test('z: tam rapor okunur, birikimli toplam ve arkadaki para alınmaz', () => {
  const F = parseZ(rows(Z1)); assert.deepEqual(['docType', 'zNo', 'register', 'date', 'g18', 'g8', 'g0', 'vat18', 'vat8', 'total', 'cash', 'card', 'returns'].map((k) => v(F, k)), ['z', '0343', 'AB12345678', '2026-12-14', '1.180,00', '108,00', undefined, '180,00', '8,00', '1.288,00', '900,00', '388,00', '12,00'].map((x) => x?.replace(/^(\d)\.(\d{3})/, F.g18?.value.includes('.') ? '$1.$2' : '$1$2')));
  for (const k of ['g18', 'g8', 'total', 'cash', 'card']) assert.ok((F[k]?.confidence ?? 0) >= 0.9 && !F[k]?.suspicious, k);
});
test('z: başka firmanın numarası okunur; kasa sırası seri numarasından önce gelir', () => { const F = parseZ(rows(Z1.replace('Data:', 'Arka nr. 1\nData:'))); assert.equal(v(F, 'taxId'), '811111111'); assert.equal(v(F, 'register'), '1'); });
test('z: yapay fotoğraf yerel motorla okunur', { skip: modelsOk(MODEL_DIR) ? false : 'okuma modelleri yok' }, async () => {
  const F = (await new AutoExtractor().extract(readFileSync(new URL('../samples/z-raport-ornek.jpg', import.meta.url)), 'image/jpeg', {}))?.fields ?? {}; assert.deepEqual(['docType', 'zNo', 'register', 'date', 'g18', 'g8', 'total', 'cash', 'card'].map((k) => v(F, k)), ['z', '0347', '1', '2026-12-18', '1.416,00', '108,00', '1.524,00', '1.024,00', '500,00']);
});
test('z: tablo biçimi ve yalnız harfli oran; harften bulunan oran işaretlenir', () => {
  const F = parseZ(rows('RAPORTI Z NR 57\nArka nr 2\n14/12/2026\nGrupi Neto TVSH Bruto\nE 1000,00 180,00 1180,00\nD 100,00 8,00 108,00\nGJITHSEJ 1100,00 188,00 1288,00\nPara te gatshme 1288,00')); assert.equal(v(F, 'zNo'), '57'); assert.equal(v(F, 'register'), '2'); assert.match(v(F, 'g18') ?? '', /1\.?180,00/); assert.match(v(F, 'total') ?? '', /1\.?288,00/); assert.ok((F.g18?.confidence ?? 1) < 0.6);
  const P = parseZ(rows('RAPORTI Z 58\nData 15.12.2026\nTVSH 18%   1000,00   180,00   1180,00\nTotali 1180,00')); assert.ok((P.g18?.confidence ?? 0) >= 0.9); assert.match(v(P, 'g18') ?? '', /1\.?180,00/);
});
test('z: bozuk rakam işaretlenir, eksik değer uydurulmaz', () => {
  const F = parseZ(rows(Z1.replace('Qarkullimi me TVSH 1.180,00', 'Qarkullimi me TVSH 1.780,00'))); assert.equal(F.g18?.suspicious, true); assert.equal(F.total?.suspicious, true);
  const E = parseZ(rows('RAPORT DITOR FISKAL Z 0344\nData: 15.12.2026')); assert.deepEqual(Object.keys(E).sort(), ['date', 'docType', 'zNo']);
});
test('z: alış fişi Z sanılmaz; telefondan Z diye gelen belge Z okunur', () => {
  const kupon = rows('KEDS SH.A.\nNUI 810999888\nFatura Nr: E-7781\nData: 14.12.2026\nNeto 100,00\nTVSH 18% 18,00\nTotali 118,00'); assert.equal(readFields(kupon).docType, undefined); assert.equal(readFields(kupon).invoiceNo?.value, 'E-7781'); assert.ok((readFields(kupon, { hint: 'z' }).docType?.confidence ?? 1) < 0.5); assert.equal(readFields(rows(Z1)).docType?.value, 'z');
});
test('geçiş: V4 veritabanına sütun eklenir, işaretsiz yükleme çalışır', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'v4-')), 'm.db'); openDb(p).close(); const old = new DatabaseSync(p); old.exec('ALTER TABLE documents DROP COLUMN hint; DROP TABLE sale_sources; DROP TABLE sale_batches;'); old.close();
  const db = openDb(p); assert.ok((db.prepare("SELECT name FROM pragma_table_info('documents')").all() as Array<{ name: string }>).some((x) => x.name === 'hint')); db.prepare('SELECT * FROM sale_sources').all(); db.close(); openDb(p).close();
});
test('ATK satış defterine Z numarası ve kasa ile girer', async () => {
  const c = setup(), co = mkCompany(c, 'A', '811111111'); (await load(c, co, SAMPLE)).run(); const f = prepareFiling(c.db, co, 'sales', '2026-12', '2027-01-05'); assert.deepEqual(f.errors, []); assert.equal(f.rows[0]?.text[1], 'K1 Z0343'); assert.equal(f.totals['30'], 78000);
});
