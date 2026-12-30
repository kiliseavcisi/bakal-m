// Fatura, iade belgesi ve teklif (docs/FATURA_TEKLIF_STOK_V8.md §4)
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { registerHooks } from 'node:module';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { calcLine, creditShare, formatDecimal, issuedLate, parseDecimal } from '../src/core/fatura.ts';
import { openDb } from '../src/db/db.ts';
import { createCompany } from '../src/services/companies.ts';
import { voidEntry } from '../src/services/corrections.ts';
import { getIssued, getQuote, ibanOk, issueCredit, issueInvoice, knownCustomers, listIssued, listQuotes, previewCredit, previewIssue, saveQuote, saveSettings, setQuoteStatus, settingsView } from '../src/services/fatura.ts';
import type { CreditInput, IssueInput, Issued } from '../src/services/fatura.ts';
import { setPeriodLock } from '../src/services/ledger.ts';
import { createSale, salesBook } from '../src/services/sales.ts';
import { vatReturn } from '../src/services/closing.ts';
import { itemState, manualMove, saveItem } from '../src/services/stok.ts';
import { createApp } from '../src/server.ts';
import { setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';

const T = '2026-12-20', SET = { vatNo: '330123456', bankName: 'Banka', iban: '', prefix: '', firstNo: 1, dueDays: 15, note: '' };
const code = (c: string) => (e: unknown): boolean => { assert.equal((e as { code?: string }).code, c, (e as Error).message); return true; };
function firm(c: Ctx, o: { vat?: boolean; address?: string; name?: string; taxId?: string; ready?: boolean } = {}): number {
  const id = createCompany(c.db, c.userId, { name: o.name ?? 'Alfa Sh.p.k.', taxId: o.taxId ?? '810000001', vat: o.vat ?? true, address: o.address ?? 'Rr. Agim Ramadani 1, Prishtinë', email: '', phone: '' });
  if (o.ready !== false) saveSettings(c.db, c.userId, id, SET, T); return id;
}
const line = (o = {}) => ({ itemId: null, description: 'Shërbim', unit: 'copë', qtyMilli: 1000, priceE4: 1_000_000, discountBp: 0, vatPercent: 18, zeroBox: '', zeroNote: '', ...o });
const inv = (o: Partial<IssueInput> = {}): IssueInput => ({ date: T, supplyDate: T, dueDate: '', customer: { kind: 'business', name: 'Beta Sh.p.k.', taxId: '810000002', vatNo: '', address: 'Prizren' }, priceMode: 'net', lines: [line()], note: '', paidAccountCode: '', couponNo: '', quoteId: null, quoteRev: null, ...o });
const cut = (c: Ctx, co: number, i: IssueInput, today = T): Issued => { const p = previewIssue(c.db, co, i, today); return issueInvoice(c.db, c.userId, co, i, { expectedTotal: p.total, acks: p.warnings.map((w) => w.code) }, today); };
const credit = (c: Ctx, co: number, id: number, i: Partial<CreditInput>, today = T): Issued => { const x: CreditInput = { date: T, mode: 'return', reason: 'mal geri geldi', restock: true, paidAccountCode: '', couponNo: '', lines: [], ...i }; const p = previewCredit(c.db, co, id, x, today); return issueCredit(c.db, c.userId, co, id, x, { expectedTotal: p.total, acks: p.warnings.map((w) => w.code) }, today); };
const doc = (c: Ctx, co: number, id: number) => getIssued(c.db, co, id) as { number: string; seller: { name: string }; lines: Array<{ id: number; zeroNote: string }>; total: number; vat: number };
const count = (c: Ctx, t: string): number => (c.db.prepare(`SELECT COUNT(*) AS n FROM ${t}`).get() as { n: number }).n;
const codes = (c: Ctx, co: number, i: IssueInput, today = T): string[] => previewIssue(c.db, co, i, today).warnings.map((w) => w.code);

test('fatura: sayı okuma', () => {
  const v = (s: string, d = 3) => { const r = parseDecimal(s, d); return r.ok ? r.n : r.error; };
  assert.equal(v('1,5'), 1500); assert.equal(v('1.5'), 1500); assert.equal(v('1.250,5'), 1_250_500); assert.equal(v('0,125'), 125); assert.equal(v('1.250.000'), 1_250_000_000); assert.equal(v('2,3456', 4), 23456);
  for (const s of ['1.250', '', '-1', 'abc', '1,2,3', '1,', '12.34,5', '1,2345', '1e5', '99999999999999999']) assert.equal(typeof v(s), 'string', s);
  assert.equal(formatDecimal(1500, 3), '1,5'); assert.equal(formatDecimal(25000, 4, 2), '2,50'); assert.equal(formatDecimal(-50, 3), '-0,05');
});
test('fatura: hesap', () => {
  assert.deepEqual(calcLine({ qtyMilli: 3000, priceE4: 1000, discountBp: 0, vatPercent: 18 }, 'net'), { amount: 30, net: 30, vat: 5, total: 35, unitNetE4: 1000 });
  assert.equal(calcLine({ qtyMilli: 1500, priceE4: 23_333, discountBp: 1000, vatPercent: 8 }, 'net').net, 315); // 1,5 × 2,3333 × 0,9 = 3,1499…
  const g = calcLine({ qtyMilli: 1000, priceE4: 1_180_000, discountBp: 0, vatPercent: 18 }, 'gross'); assert.deepEqual([g.net, g.vat, g.unitNetE4], [10_000, 1800, 1_000_000]);
  assert.throws(() => calcLine({ qtyMilli: 1e12, priceE4: 1e12, discountBp: 0, vatPercent: 18 }, 'net'));
  assert.equal(issuedLate('2026-11-30', '2026-12-14'), false); assert.equal(issuedLate('2026-11-01', '2026-12-15'), true); assert.equal(issuedLate('2026-12-01', '2027-01-14'), false);
  assert.ok(ibanOk('GB82WEST12345698765432')); assert.ok(!ibanOk('GB82WEST12345698765433'));
});
test('fatura: kesilince satış, KDV ve alacak tek kez yazılır; iade düşer', () => {
  const c = setup(), co = firm(c), r = cut(c, co, inv({ lines: [line(), line({ vatPercent: 8, priceE4: 500_000 }), line({ vatPercent: 0, zeroBox: '11', priceE4: 200_000 })] }));
  assert.equal(r.number, '2026-0001'); assert.equal(r.total, 11_800 + 5400 + 2000); assert.equal(count(c, 'sales'), 1); assert.equal(vatReturn(c.db, co, '2026-12').outputVat, 2200);
  const b = salesBook(c.db, co, '2026-12').rows[0]; assert.equal(b?.no, '2026-0001'); assert.equal(b?.buyerId, '810000002'); assert.match(doc(c, co, r.id).lines[2]?.zeroNote ?? '', /neni 31/);
  const l = doc(c, co, r.id).lines[0]?.id as number; const k = credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 500 }] }); assert.equal(k.number, 'NK-2026-0001'); assert.equal(k.total, 5900); assert.equal(count(c, 'sales'), 2);
  assert.equal((listIssued(c.db, co, '2026-12') as Array<{ credited: number; kind: string }>).find((x) => x.kind === 'invoice')?.credited, 5900); assert.equal(knownCustomers(c.db, co)[0]?.address, 'Prizren');
});
test('fatura: eksik satıcı bilgisi', () => {
  const c = setup(), a = firm(c, { ready: false }), b = firm(c, { address: '', taxId: '810000009', name: 'B' });
  assert.throws(() => previewIssue(c.db, a, inv(), T), (e: Error) => code('SELLER_MISSING')(e) && /KDV numarası/.test(e.message)); assert.throws(() => previewIssue(c.db, b, inv(), T), code('SELLER_MISSING')); assert.deepEqual(settingsView(c.db, b, T).missing, ['adres']);
});
test('fatura: eksik alıcı', () => {
  const c = setup(), co = firm(c), cu = inv().customer;
  for (const [x, k] of [[{ taxId: '' }, 'CUSTOMER_TAX'], [{ name: ' ' }, 'CUSTOMER'], [{ address: '' }, 'CUSTOMER_ADDRESS']] as const) assert.throws(() => previewIssue(c.db, co, inv({ customer: { ...cu, ...x } }), T), code(k));
});
test('fatura: tarih', () => {
  const c = setup(), co = firm(c); assert.throws(() => previewIssue(c.db, co, inv({ date: '2026-12-21' }), T), code('FUTURE_DATE')); assert.throws(() => previewIssue(c.db, co, inv({ date: '2026-12-10', supplyDate: '2026-12-11' }), T), code('SUPPLY_LATER')); assert.throws(() => previewIssue(c.db, co, inv({ dueDate: '2026-12-01' }), T), code('BAD_DUE'));
  cut(c, co, inv()); assert.throws(() => previewIssue(c.db, co, inv({ date: '2026-12-19', supplyDate: '2026-12-19' }), T), code('BEFORE_LAST'));
  cut(c, co, inv({ supplyDate: '2026-11-28' })); assert.equal((c.db.prepare('SELECT period FROM sales ORDER BY id DESC LIMIT 1').get() as { period: string }).period, '2026-11'); // KDV teslim ayına
});
test('fatura: numara atlamaz', () => {
  const c = setup(), co = firm(c); cut(c, co, inv()); assert.throws(() => issueInvoice(c.db, c.userId, co, inv(), { expectedTotal: 1, acks: [] }, T), code('CHANGED')); assert.throws(() => issueInvoice(c.db, c.userId, co, inv({ lines: [] }), { expectedTotal: 1, acks: [] }, T));
  assert.equal(cut(c, co, inv()).number, '2026-0002'); const b = firm(c, { taxId: '810000005', name: 'B' }); assert.equal(cut(c, b, inv()).number, '2026-0001');
});
test('fatura: yarım kalan işlem', () => {
  const c = setup(), co = firm(c); c.db.exec("CREATE TRIGGER t_kir BEFORE INSERT ON issued_lines BEGIN SELECT RAISE(ABORT, 'kesildi'); END"); assert.throws(() => cut(c, co, inv()), /kesildi/);
  assert.equal(count(c, 'sales') + count(c, 'issued_docs') + count(c, 'journal_entries'), 0); c.db.exec('DROP TRIGGER t_kir'); assert.equal(cut(c, co, inv()).number, '2026-0001');
});
test('fatura: yeni yıl', () => { const c = setup(), co = firm(c); cut(c, co, inv()); assert.equal(cut(c, co, inv({ date: '2027-01-05', supplyDate: '2026-12-30' }), '2027-01-05').number, '2027-0001'); });
test('fatura: başlangıç numarası', () => {
  const c = setup(), co = firm(c); saveSettings(c.db, c.userId, co, { ...SET, firstNo: 48, prefix: 'a-' }, T); assert.equal(settingsView(c.db, co, T).next, 'A-2026-0048'); assert.equal(cut(c, co, inv()).number, 'A-2026-0048');
  assert.throws(() => saveSettings(c.db, c.userId, co, { ...SET, firstNo: 1 }, T), code('SERIES_STARTED')); saveSettings(c.db, c.userId, co, { ...SET, firstNo: 48, prefix: 'A-', dueDays: 30 }, T); assert.equal(cut(c, co, inv()).number, 'A-2026-0049');
  assert.throws(() => saveSettings(c.db, c.userId, co, { ...SET, firstNo: 48, prefix: 'NK-' }, T), code('BAD_PREFIX')); assert.throws(() => saveSettings(c.db, c.userId, co, { ...SET, iban: 'XK00' }, T), code('BAD_IBAN'));
});
test('fatura: numara çakışması', () => {
  const c = setup(), co = firm(c); createSale(c.db, c.userId, co, { kind: 'invoice', customerName: 'X', customerTaxId: '', docNo: '2026-0001', date: T, priceMode: 'net', lines: [{ description: '', amountCents: 100, vatPercent: 18 }] }, T);
  assert.throws(() => previewIssue(c.db, co, inv(), T), code('NUMBER_TAKEN')); saveSettings(c.db, c.userId, co, { ...SET, firstNo: 2 }, T); assert.equal(cut(c, co, inv()).number, '2026-0002');
});
test('fatura: uyarılar', () => {
  const c = setup(), co = firm(c), person = { ...inv().customer, kind: 'person' as const, taxId: '' };
  assert.deepEqual(codes(c, co, inv()), []); assert.deepEqual(codes(c, co, inv({ customer: person })), ['CONSUMER']); assert.deepEqual(codes(c, co, inv({ customer: person, couponNo: '77' })), ['NO_Z']);
  assert.deepEqual(codes(c, co, inv({ customer: person, paidAccountCode: '1010', lines: [line({ priceE4: 20_000_000 })] })), ['CONSUMER', 'CASH_LIMIT']); assert.deepEqual(codes(c, co, inv({ supplyDate: '2026-11-02' })), ['LATE']);
  assert.throws(() => issueInvoice(c.db, c.userId, co, inv({ customer: person }), { expectedTotal: 11_800, acks: [] }, T), code('CONFIRM')); assert.equal(count(c, 'issued_docs'), 0);
  cut(c, co, inv()); assert.deepEqual(codes(c, co, inv()), ['SIMILAR']);
  createSale(c.db, c.userId, co, { kind: 'daily', customerName: '', customerTaxId: '', docNo: '1', date: T, priceMode: 'gross', lines: [{ description: '', amountCents: 5000, vatPercent: 18 }], paidAccountCode: '1010' }, T); assert.deepEqual(codes(c, co, inv({ customer: { ...inv().customer, taxId: '9' } })), ['Z_DAY']);
  const it = saveItem(c.db, c.userId, co, null, { code: '', name: 'Kafe', unit: 'kg', vatPercent: 18, priceE4: 0, track: true }, T); assert.ok(codes(c, co, inv({ lines: [line({ itemId: it })] })).includes(`STOCK:${it}`));
});
test('fatura: kuponlu fatura deftere girmez', () => {
  const c = setup(), co = firm(c), it = saveItem(c.db, c.userId, co, null, { code: '', name: 'Kafe', unit: 'kg', vatPercent: 18, priceE4: 0, track: true }, T); manualMove(c.db, c.userId, co, { itemId: it, date: '2026-12-01', kind: 'opening', qty: 5000, cost: 5000, note: '' }, T);
  const r = cut(c, co, inv({ couponNo: '77', lines: [line({ itemId: it })] })); assert.equal(r.entryNo, null); assert.equal(count(c, 'sales'), 0); assert.equal(count(c, 'journal_entries'), 0); assert.equal(itemState(c.db, it).qty, 4000);
  const l = doc(c, co, r.id).lines[0]?.id as number; assert.throws(() => credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1000 }] }), code('COUPON_REQUIRED')); credit(c, co, r.id, { couponNo: '78', lines: [{ lineId: l, qtyMilli: 1000 }] }); assert.equal(count(c, 'sales'), 0); assert.equal(itemState(c.db, it).qty, 5000);
});
test('fatura: iptal edilemez', () => {
  const c = setup(), co = firm(c), r = cut(c, co, inv()); const e = (c.db.prepare('SELECT entry_id AS e FROM sales').get() as { e: number }).e;
  assert.throws(() => voidEntry(c.db, c.userId, co, e, 'yanlış'), code('ISSUED_DOC')); assert.throws(() => c.db.exec(`UPDATE issued_docs SET total_cents = 1 WHERE id = ${r.id}`), /immutable/); assert.throws(() => c.db.exec('DELETE FROM issued_lines'), /immutable/);
});
test('fatura: toplam değişti', () => { const c = setup(), co = firm(c); assert.throws(() => issueInvoice(c.db, c.userId, co, inv(), { expectedTotal: 11_799, acks: [] }, T), code('CHANGED')); });
test('fatura: kilitli ay', () => { const c = setup(), co = firm(c); setPeriodLock(c.db, c.userId, co, '2026-11', true); assert.throws(() => previewIssue(c.db, co, inv({ supplyDate: '2026-11-20' }), T), code('PERIOD_LOCKED')); assert.equal(cut(c, co, inv()).number, '2026-0001'); });
test('fatura: mükellef olmayan', () => {
  const c = setup(), co = firm(c, { vat: false }); assert.throws(() => previewIssue(c.db, co, inv(), T), code('NOT_VAT_REGISTERED')); const r = cut(c, co, inv({ lines: [line({ vatPercent: 0 })] })); assert.equal(doc(c, co, r.id).vat, 0); assert.match(doc(c, co, r.id).lines[0]?.zeroNote ?? '', /nuk është i regjistruar/);
});
test('fatura: sınırlar', () => {
  const c = setup(), co = firm(c); const no = (l: object[], k: string) => assert.throws(() => previewIssue(c.db, co, inv({ lines: l as never }), T), code(k));
  no([], 'BAD_LINES'); no(Array.from({ length: 101 }, () => line()), 'BAD_LINES'); no([line({ qtyMilli: 0 })], 'LINE_NUMBERS'); no([line({ qtyMilli: 1e12, priceE4: 1e12 })], 'LINE_BIG'); no([line({ priceE4: 0 })], 'LINE_NONPOSITIVE'); no([line({ vatPercent: 0 })], 'ZERO_REASON'); no([line({ vatPercent: 17 })], 'BAD_RATE'); no([line({ discountBp: 10_000 })], 'LINE_NUMBERS');
  assert.equal(cut(c, co, inv({ lines: Array.from({ length: 100 }, () => line()) })).total, 1_180_000);
});
test('fatura: başka firma', () => {
  const c = setup(), a = firm(c), b = firm(c, { taxId: '810000005', name: 'B' }), r = cut(c, a, inv()), it = saveItem(c.db, c.userId, a, null, { code: '', name: 'K', unit: 'kg', vatPercent: 18, priceE4: 0, track: true }, T);
  assert.throws(() => getIssued(c.db, b, r.id), code('NOT_FOUND')); assert.throws(() => previewIssue(c.db, b, inv({ lines: [line({ itemId: it })] }), T), code('NOT_FOUND')); assert.throws(() => credit(c, b, r.id, { lines: [{ lineId: 1, qtyMilli: 1 }] }), code('NOT_FOUND'));
});
test('fatura: eski veritabanı', () => {
  const c = setup(), p = join(c.dir, 'eski.db'); openDb(p).close(); const old = new DatabaseSync(p); for (const t of ['stock_valuations', 'stock_setup', 'stock_moves', 'issued_lines', 'issued_docs', 'quotes', 'items', 'invoice_settings']) old.exec(`DROP TABLE ${t}`); old.close();
  const db = openDb(p); assert.equal((db.prepare('SELECT COUNT(*) AS n FROM issued_docs').get() as { n: number }).n, 0); db.close();
});

// ---- Kâğıt ----
registerHooks({ resolve: (s, c, next) => (/^\/[a-z0-9-]+\.js$/.test(s) && c.parentURL?.includes('/public/') ? next(new URL(`../public${s}`, import.meta.url).href, c) : next(s, c)) });
class El { kids: unknown[] = []; className = ''; style = {}; append(...x: unknown[]) { this.kids.push(...x); } setAttribute() {} addEventListener() {} get text(): string { return this.kids.map((k) => (k instanceof El ? k.text : String(k))).join(' '); } }
Object.assign(globalThis, { Node: El, document: { createElement: () => new El(), createTextNode: (s: string) => { const e = new El(); e.kids = [s]; return e; } } });
const { paper } = (await import(new URL('../public/fatura-kagit.js', import.meta.url).href)) as { paper: (d: unknown, kind: string, second: string) => El };
test('fatura: kâğıt o günkü bilgilerle', () => {
  const c = setup(), co = firm(c), r = cut(c, co, inv()); c.db.prepare("UPDATE companies SET name = 'Yeni Ad', address = 'Başka' WHERE id = ?").run(co); assert.equal(doc(c, co, r.id).seller.name, 'Alfa Sh.p.k.');
  const t = paper(getIssued(c.db, co, r.id), 'invoice', '').text; for (const x of ['Alfa Sh.p.k.', '810000001', '330123456', 'Beta Sh.p.k.', '810000002', 'Prizren', '2026-0001', '20.12.2026', 'Data e furnizimit', '100,00', '18%', '18,00', '118,00 EUR']) assert.ok(t.includes(x), x);
  assert.ok(!t.includes('Invoice')); assert.ok(paper(getIssued(c.db, co, r.id), 'invoice', 'en').text.includes('Invoice'));
});
test('fatura: kâğıtta fiskal öğe yok', () => {
  const c = setup(), co = firm(c), r = cut(c, co, inv()), t = paper(getIssued(c.db, co, r.id), 'invoice', 'tr').text; assert.match(t, /nuk është kupon fiskal/); assert.doesNotMatch(t.replace(/nuk është kupon fiskal|not a fiscal|fiskal kupon değildir/g, ''), /kupon fiskal|QR|NUIS|SEF/i);
  const q = saveQuote(c.db, c.userId, co, null, null, { ...inv(), validUntil: '2027-01-20' }, T), qt = paper(getQuote(c.db, co, q.id), 'quote', '').text; assert.match(qt, /Kjo ofertë nuk është faturë/); assert.ok(qt.includes('OF-2026-0001'));
});

// ---- İade ----
test('iade: kuruş kalmaz', () => {
  for (const pct of [18, 8]) for (const net of [1, 7, 100, 333, 9999]) { const o = { net, vat: Math.round((net * pct) / 100), pct }; let d = { net: 0, vat: 0 }; const step = Math.max(1, Math.floor(net / 7)); while (d.net < net) { const s = creditShare(o, d, Math.min(step, net - d.net)); assert.ok(s.vat >= 0); d = { net: d.net + s.net, vat: d.vat + s.vat }; } assert.deepEqual(d, { net: o.net, vat: o.vat }); }
  const c = setup(), co = firm(c), r = cut(c, co, inv({ lines: [line({ qtyMilli: 3000, priceE4: 3333 })] })), l = doc(c, co, r.id).lines[0]?.id as number; let sum = 0; for (let k = 0; k < 3; k++) sum += credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1000 }] }).total; assert.equal(sum, r.total); assert.equal(vatReturn(c.db, co, '2026-12').payable, 0);
});
test('iade: fazlası', () => {
  const c = setup(), co = firm(c), r = cut(c, co, inv()), l = doc(c, co, r.id).lines[0]?.id as number; assert.throws(() => credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1001 }] }), code('OVER_CREDIT')); assert.throws(() => credit(c, co, r.id, { mode: 'price', lines: [{ lineId: l, netCents: 10_001 }] }), code('OVER_CREDIT'));
  credit(c, co, r.id, { mode: 'price', lines: [{ lineId: l, netCents: 4000 }] }); assert.throws(() => credit(c, co, r.id, { mode: 'price', lines: [{ lineId: l, netCents: 6001 }] }), code('OVER_CREDIT')); assert.equal(credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1000 }] }).total, 7080); assert.throws(() => credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1 }] }), code('OVER_CREDIT'));
  assert.throws(() => credit(c, co, r.id, { reason: '', lines: [{ lineId: l, qtyMilli: 1 }] }), code('REASON_REQUIRED')); assert.throws(() => credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 1 }, { lineId: l, qtyMilli: 1 }] }));
});
test('iade: tam iade', () => {
  const c = setup(), co = firm(c), it = saveItem(c.db, c.userId, co, null, { code: '', name: 'Kafe', unit: 'kg', vatPercent: 18, priceE4: 0, track: true }, T); manualMove(c.db, c.userId, co, { itemId: it, date: '2026-12-01', kind: 'opening', qty: 5000, cost: 5000, note: '' }, T);
  const r = cut(c, co, inv({ lines: [line({ itemId: it, qtyMilli: 2000 })] })), l = doc(c, co, r.id).lines[0]?.id as number; assert.deepEqual([itemState(c.db, it).qty, itemState(c.db, it).value], [3000, 3000]);
  const k = credit(c, co, r.id, { lines: [{ lineId: l, qtyMilli: 2000 }] }); assert.equal(k.total, r.total); assert.deepEqual([itemState(c.db, it).qty, itemState(c.db, it).value], [5000, 5000]); assert.throws(() => credit(c, co, k.id, { lines: [{ lineId: l, qtyMilli: 1 }] }), code('NOT_INVOICE'));
  assert.throws(() => credit(c, co, r.id, { date: '2026-12-19', lines: [{ lineId: l, qtyMilli: 1 }] }), code('BEFORE_INVOICE'));
});

// ---- Teklif ----
const quote = (o = {}) => ({ ...inv(), validUntil: '2027-01-20', ...o });
test('teklif: bir kez', () => {
  const c = setup(), co = firm(c), q = saveQuote(c.db, c.userId, co, null, null, quote({ customer: { ...inv().customer, taxId: '', address: '' } }), T); assert.equal(count(c, 'journal_entries'), 0); const i = inv({ quoteId: q.id, quoteRev: 1 }), r = cut(c, co, i); assert.equal(getQuote(c.db, co, q.id).invoice?.number, r.number); assert.throws(() => cut(c, co, i), code('QUOTE_CLOSED')); assert.throws(() => setQuoteStatus(c.db, c.userId, co, q.id, 'open'), code('QUOTE_CLOSED'));
  const o = saveQuote(c.db, c.userId, co, null, null, quote({ date: '2026-12-01', validUntil: '2026-12-10' }), T); assert.ok(codes(c, co, inv({ quoteId: o.id, quoteRev: 1 })).includes('QUOTE_EXPIRED')); assert.equal((listQuotes(c.db, co, T)[0] as { expired: number }).expired, 1);
});
test('teklif: sürüm', () => {
  const c = setup(), co = firm(c), q = saveQuote(c.db, c.userId, co, null, null, quote(), T); assert.equal(saveQuote(c.db, c.userId, co, q.id, 1, quote({ lines: [line({ qtyMilli: 2000 })] }), T).rev, 2); assert.throws(() => saveQuote(c.db, c.userId, co, q.id, 1, quote(), T), code('CHANGED')); assert.throws(() => cut(c, co, inv({ quoteId: q.id, quoteRev: 1 })), code('CHANGED')); assert.equal(getQuote(c.db, co, q.id).total, 23_600);
  setQuoteStatus(c.db, c.userId, co, q.id, 'rejected'); assert.throws(() => saveQuote(c.db, c.userId, co, q.id, 3, quote(), T), code('QUOTE_CLOSED'));
});

// ---- Uçlar ----
test('fatura: çift tıklama', async () => {
  const c = setup(), co = firm(c), srv = createServer((q, r) => void app(q, r)), app = createApp(c.db, { dataDir: c.dir, secret: c.secret }); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', r)); after(() => srv.close());
  const base = `http://127.0.0.1:${(srv.address() as { port: number }).port}/api`; const req = async (m: string, p: string, tok = '', b?: unknown, key = '') => { const r = await fetch(base + p, { method: m, headers: { 'Content-Type': 'application/json', ...(tok ? { Authorization: `Bearer ${tok}` } : {}), ...(key ? { 'Idempotency-Key': key } : {}) }, body: b === undefined ? undefined : JSON.stringify(b) }); return { s: r.status, j: (await r.json()) as any }; };
  const tok = (await req('POST', '/login', '', { email: 'a@test.example', password: 'parola-123456' })).j.token as string, D = '2026-12-20';
  const b = { date: D, supplyDate: D, dueDate: '', priceMode: 'net', note: '', customer: inv().customer, lines: [{ itemId: null, description: 'Kafe', unit: 'kg', qty: '1,5', price: '10', discount: '', vatPercent: 18 }], paidAccountCode: '', couponNo: '' };
  const p = await req('POST', `/companies/${co}/issued/preview`, tok, b); assert.equal(p.s, 200, JSON.stringify(p.j)); assert.equal(p.j.total, 1770); const acks = p.j.warnings.map((w: { code: string }) => w.code), body = { ...b, expectedTotal: 1770, acks }, key = 'a'.repeat(32);
  const [x, y] = await Promise.all([req('POST', `/companies/${co}/issued`, tok, body, key), req('POST', `/companies/${co}/issued`, tok, body, key)]); assert.equal(x.s, 201, JSON.stringify(x.j)); assert.equal(y.j.id, x.j.id); assert.equal(count(c, 'issued_docs'), 1);
  assert.equal((await req('POST', `/companies/${co}/issued/preview`, tok, { ...b, lines: [{ ...b.lines[0], qty: '1.250' }] })).j.error.code, 'BAD_NUMBER'); assert.equal((await req('GET', `/companies/${co}/issued`)).s, 401);
  for (const g of ['invoice-settings', 'invoice-customers', 'issued?period=2026-12', `issued/${x.j.id}`, 'quotes', 'items', 'stock?date=2026-12-20', 'stock/purchases?period=2026-12', 'stock/valuation?date=2026-11-30']) assert.equal((await req('GET', `/companies/${co}/${g}`, tok)).s, 200, g);
});
