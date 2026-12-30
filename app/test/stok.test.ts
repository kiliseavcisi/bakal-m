// Stok (docs/FATURA_TEKLIF_STOK_V8.md §3D-3E, §4)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { replay } from '../src/core/stok.ts';
import type { Move, MoveKind } from '../src/core/stok.ts';
import { changeVatRule, voidEntry } from '../src/services/corrections.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import { setPeriodLock } from '../src/services/ledger.ts';
import { addMove, archiveItem, cancelMove, itemMoves, itemState, manualMove, postValuation, previewValuation, saveItem, setStockAccount, stockCsv, stockFromInvoice, stockList, stockPurchases } from '../src/services/stok.ts';
import { mkCompany, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';

const T = '2026-12-20', code = (c: string) => (e: unknown): boolean => { assert.equal((e as { code?: string }).code, c, (e as Error).message); return true; };
const item = (c: Ctx, co: number, name = 'Kafe', o = {}): number => saveItem(c.db, c.userId, co, null, { code: '', name, unit: 'kg', vatPercent: 18, priceE4: 0, track: true, ...o }, T);
const buy = (c: Ctx, co: number, net: number, date = '2026-11-10', rule = 'deductible', no = `F${net}`) => { const vat = Math.round(net * 0.18); return approveInvoice(c.db, c.userId, co, { supplierName: 'Tedarik', supplierTaxId: '811', invoiceNo: no, date, lines: [{ description: 'Kafe', netCents: net, vatPercent: 18 }], statedVatCents: vat, statedTotalCents: net + vat, vatTreatment: rule, expenseAccountCode: '5010' }); };
const move = (c: Ctx, co: number, itemId: number, kind: string, date: string, qty: number, cost: number | null = null, note = 'kırıldı') => manualMove(c.db, c.userId, co, { itemId, kind, date, qty, cost, note }, T);
const bal = (c: Ctx, co: number, a: string): number => (c.db.prepare('SELECT COALESCE(SUM(j.debit_cents - j.credit_cents),0) AS b FROM journal_lines j JOIN accounts a ON a.id = j.account_id WHERE a.company_id = ? AND a.code = ?').get(co, a) as { b: number }).b;
const mv = (...x: Array<[string, MoveKind, number, number?]>): Move[] => x.map(([date, kind, qty, cost], i) => ({ id: i + 1, date, kind, qty, cost: cost ?? null }));

test('stok: ağırlıklı ortalama', () => {
  const s = replay(mv(['2026-01-01', 'opening', 10_000, 1000], ['2026-01-02', 'purchase', 10_000, 2000], ['2026-01-03', 'sale', 5000])); assert.deepEqual([s.qty, s.value], [15_000, 2250]);
  const all = replay(mv(['2026-01-01', 'purchase', 3000, 100], ['2026-01-02', 'sale', 1000], ['2026-01-03', 'sale', 1000], ['2026-01-04', 'sale', 1000])); assert.deepEqual([all.qty, all.value], [0, 0]); // kuruş kalmaz
  assert.deepEqual(replay(mv(['2026-01-05', 'sale', 1000], ['2026-01-05', 'purchase', 1000, 500])).value, 0); // aynı gün giriş önce
});
test('stok: eksi', () => {
  const s = replay(mv(['2026-01-01', 'sale', 4000], ['2026-01-02', 'purchase', 10_000, 1000])); assert.deepEqual([s.qty, s.value, s.negative], [6000, 600, false]); assert.ok(replay(mv(['2026-01-01', 'sale', 1])).negative); assert.ok(replay(mv(['2026-01-01', 'count', 5000])).noCost);
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co); addMove(c.db, c.userId, co, { itemId: a, date: '2026-11-05', kind: 'sale', qty: 1000 }, T); assert.match(previewValuation(c.db, co, '2026-11-30', T).blocked.join(), /stok eksi/); assert.throws(() => postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: 0, openingTo: '' }, T), code('STOCK_BLOCKED'));
  assert.throws(() => move(c, co, a, 'waste', '2026-11-06', 1000), code('NOT_ENOUGH'));
});
test('stok: sayım', () => {
  const base = mv(['2026-01-01', 'opening', 10_000, 1000], ['2026-01-10', 'count', 8000]); assert.deepEqual([replay(base).qty, replay(base).value], [8000, 800]);
  const late = replay([...base, { id: 9, date: '2026-01-05', kind: 'purchase', qty: 5000, cost: 500 }]); assert.deepEqual([late.qty, late.value], [8000, 800]); const up = replay([...base, { id: 9, date: '2026-01-11', kind: 'count', qty: 9000, cost: null }]); assert.deepEqual([up.qty, up.value], [9000, 900]);
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co); move(c, co, a, 'opening', '2026-11-01', 10_000, 1000); assert.throws(() => move(c, co, a, 'opening', '2026-11-02', 1, 1), code('OPENING_EXISTS')); assert.throws(() => move(c, co, a, 'waste', '2026-11-02', 1000, null, ''), code('REASON_REQUIRED'));
  assert.equal(move(c, co, a, 'count', '2026-11-03', 0).qty, 0); const id = (itemMoves(c.db, co, a).moves[0] as { id: number }).id; cancelMove(c.db, c.userId, co, id); assert.equal(itemState(c.db, a).qty, 10_000); assert.throws(() => cancelMove(c.db, c.userId, co, id), code('ALREADY_CANCELLED'));
  assert.throws(() => move(c, co, a, 'count', '2026-12-21', 1), code('BAD_DATE')); setPeriodLock(c.db, c.userId, co, '2026-11', true); assert.throws(() => move(c, co, a, 'count', '2026-11-20', 1), code('PERIOD_LOCKED'));
});
test('stok: ürün kartı kuralları', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co, 'Kafe', { code: 'K-1' }); assert.throws(() => item(c, co, 'kafe'), code('DUPLICATE_ITEM')); assert.throws(() => item(c, co, 'Çaj', { code: 'k1' }), code('DUPLICATE_ITEM')); move(c, co, a, 'opening', '2026-11-01', 1000, 100);
  assert.throws(() => saveItem(c.db, c.userId, co, a, { code: '', name: 'Kafe', unit: 'copë', vatPercent: 18, priceE4: 0, track: true }, T), code('ITEM_USED')); assert.throws(() => archiveItem(c.db, c.userId, co, a, true), code('ITEM_IN_STOCK')); move(c, co, a, 'count', '2026-11-02', 0); archiveItem(c.db, c.userId, co, a, true); const b = item(c, co); assert.throws(() => archiveItem(c.db, c.userId, co, a, false), code('DUPLICATE_ITEM')); assert.ok(b > a);
  assert.throws(() => saveItem(c.db, c.userId, mkCompany(c, 'B'), a, { code: '', name: 'x', unit: 'kg', vatPercent: 18, priceE4: 0, track: true }, T), code('NOT_FOUND')); assert.match(stockCsv(c.db, co, T), /^\uFEFFKod;Ürün;Birim/);
});
test('stok: alıştan giriş sınırı', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co), r = buy(c, co, 10_000); assert.equal((stockPurchases(c.db, co, '2026-11')[0] as { expense: number }).expense, 10_000); assert.throws(() => stockFromInvoice(c.db, c.userId, co, r.invoiceId, [{ itemId: a, qty: 1000, cost: 10_001 }], T), code('OVER_COST'));
  assert.equal(stockFromInvoice(c.db, c.userId, co, r.invoiceId, [{ itemId: a, qty: 1000, cost: 6000 }], T).left, 4000); assert.throws(() => stockFromInvoice(c.db, c.userId, co, r.invoiceId, [{ itemId: a, qty: 1000, cost: 6000 }], T), code('OVER_COST')); assert.equal(count(c), 1); // deftere ikinci fiş yok
  assert.throws(() => stockFromInvoice(c.db, c.userId, mkCompany(c, 'B'), r.invoiceId, [{ itemId: a, qty: 1, cost: 1 }], T), code('NOT_FOUND')); const n = buy(c, co, 5000, '2026-11-11', 'none'); assert.equal((stockPurchases(c.db, co, '2026-11') as Array<{ id: number; expense: number }>).find((x) => x.id === n.invoiceId)?.expense, 5900);
});
const count = (c: Ctx): number => (c.db.prepare('SELECT COUNT(*) AS n FROM journal_entries').get() as { n: number }).n;
test('stok: alış iptali', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co), r = buy(c, co, 10_000); stockFromInvoice(c.db, c.userId, co, r.invoiceId, [{ itemId: a, qty: 1000, cost: 10_000 }], T);
  const n = changeVatRule(c.db, c.userId, co, r.invoiceId, 'none'); assert.deepEqual([itemState(c.db, a).qty, itemState(c.db, a).value], [1000, 11_800]); assert.notEqual(n.invoiceId, r.invoiceId);
  const e = (c.db.prepare('SELECT entry_id AS e FROM invoices WHERE id = ?').get(n.invoiceId) as { e: number }).e; voidEntry(c.db, c.userId, co, e, 'yanlış girildi'); assert.deepEqual([itemState(c.db, a).qty, itemState(c.db, a).value], [0, 0]);
});
test('stok: değer fişi', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co), r = buy(c, co, 10_000); stockFromInvoice(c.db, c.userId, co, r.invoiceId, [{ itemId: a, qty: 10_000, cost: 10_000 }], T); move(c, co, a, 'count', '2026-11-30', 4000);
  assert.equal(bal(c, co, '1400'), 0); const p = previewValuation(c.db, co, '2026-11-30', T); assert.deepEqual([p.value, p.diff, p.blocked, p.needsChoice], [4000, 4000, [], false]); assert.throws(() => postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: 1, openingTo: '' }, T), code('CHANGED'));
  const v = postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: 4000, openingTo: '' }, T); assert.deepEqual([bal(c, co, '1400'), bal(c, co, '5010')], [4000, 6000]); assert.throws(() => postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: 0, openingTo: '' }, T), code('NOTHING_DUE'));
  voidEntry(c.db, c.userId, co, v.entryId, 'yanlış'); assert.equal(bal(c, co, '1400'), 0); assert.match(previewValuation(c.db, co, '2026-12-31', T).blocked.join(), /Ay henüz bitmedi/); assert.match(previewValuation(c.db, co, '2026-11-29', T).blocked.join(), /son gününü/); assert.equal(stockList(c.db, co, '2026-11-15').total, 10_000);
});
test('stok: açılış stoğu ve sonraki ay', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co); move(c, co, a, 'opening', '2026-10-01', 10_000, 5000); move(c, co, a, 'waste', '2026-10-05', 2000); const p = previewValuation(c.db, co, '2026-10-31', T); assert.ok(p.needsChoice); assert.throws(() => postValuation(c.db, c.userId, co, { asOf: '2026-10-31', expectedDiff: 4000, openingTo: '' }, T), code('OPENING_CHOICE'));
  const o = postValuation(c.db, c.userId, co, { asOf: '2026-10-31', expectedDiff: 4000, openingTo: 'equity' }, T); assert.deepEqual([bal(c, co, '1400'), bal(c, co, '3010'), bal(c, co, '5010')], [4000, -5000, 1000]); move(c, co, a, 'count', '2026-11-30', 4000); postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: -2000, openingTo: '' }, T); assert.equal(bal(c, co, '1400'), 2000);
  assert.throws(() => voidEntry(c.db, c.userId, co, o.entryId, 'yanlış'), code('LATER_STOCK')); assert.match(previewValuation(c.db, co, '2026-10-31', T).blocked.join(), /sonraki bir ayın/);
});
test('stok: hesap değişmez', () => {
  const c = setup(), co = mkCompany(c, 'A'), a = item(c, co); assert.throws(() => setStockAccount(c.db, c.userId, co, '1010'), code('BAD_ACCOUNT')); move(c, co, a, 'opening', '2026-11-01', 1000, 100); postValuation(c.db, c.userId, co, { asOf: '2026-11-30', expectedDiff: 100, openingTo: 'goods' }, T); assert.throws(() => setStockAccount(c.db, c.userId, co, '1200'), code('ACCOUNT_FIXED'));
});
