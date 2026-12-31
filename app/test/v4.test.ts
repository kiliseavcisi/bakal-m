import { test } from 'node:test';
import assert from 'node:assert/strict';
import ExcelJS from 'exceljs';
import { setup, mkCompany, mkSession } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { findBankHeader, nameInText, numberInText, parseBank, parseBankDate, wordHint } from '../src/core/bank.ts';
import { depreciationFor } from '../src/core/assets.ts';
import { formatRate, parseRate, toEur } from '../src/core/fx.ts';
import { BANK_FIELDS, autoMap } from '../src/import/mapping.ts';
import { readTable } from '../src/import/table.ts';
import { bankView, importBank, matchLine, previewBank, undoBankImport, unmatchLine } from '../src/services/bank.ts';
import type { BankRow } from '../src/services/bank.ts';
import { addOpeningAsset, cancelOpeningAsset, disposeAsset, listAssets, postDepreciation, previewDepreciation } from '../src/services/assets.ts';
import { invoiceToEur, lastRate, useRate } from '../src/services/fx.ts';
import { approveInvoice, checkInvoice, invoiceAsInput } from '../src/services/invoices.ts';
import type { InvoiceInput } from '../src/services/invoices.ts';
import { createSale } from '../src/services/sales.ts';
import { partyBalances, recordPayment } from '../src/services/payments.ts';
import { changeVatRule, voidEntry } from '../src/services/corrections.ts';
import { companyStatus, setVatCarry, vatReturn } from '../src/services/closing.ts';
import { reconcileLedger, setPeriodLock, trialBalance } from '../src/services/ledger.ts';
import { profitLoss } from '../src/services/statements.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { prepareFiling } from '../src/services/atk.ts';
import { clientNews, answerAsk, createAsk, setFinance } from '../src/services/client.ts';
import { createRequest } from '../src/services/requests.ts';
import { createCustomerLogin } from '../src/services/auth.ts';
import { postPayroll, previewPayroll, saveEmployee } from '../src/services/payroll.ts';

const T = '2026-12-29';
const code = (k: string) => (e: unknown): boolean => { assert.equal((e as { code?: string }).code, k, String(e)); return true; };
const bal = (c: Ctx, co: number, k: string): number => trialBalance(c.db, co).rows.find((r) => r.code === k)?.balance ?? 0;
const healthy = (c: Ctx, co: number): void => { assert.deepEqual(reconcileLedger(c.db, co).problems, []); assert.ok(verifyAuditChain(c.db, co).ok); assert.ok(trialBalance(c.db, co).balanced); };
const inv = (o: Partial<InvoiceInput> = {}): InvoiceInput => ({ supplierName: 'Drini Food Sh.p.k.', supplierTaxId: '811111111', invoiceNo: 'F-1001', date: '2026-12-05', lines: [{ description: 'mal', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, vatTreatment: 'deductible', ...o });
const sale = (c: Ctx, co: number, date: string, net: number, no: string, o: object = {}) => createSale(c.db, c.userId, co, { kind: 'invoice', customerName: 'Vesa Market', customerTaxId: '812222222', docNo: no, date, priceMode: 'net', lines: [{ description: 'x', amountCents: net, vatPercent: 18 }], ...o }, T);

const CSV = (rows: string, head = 'Data;Përshkrimi;Referenca;Debi;Kredi;Bilanci') => Buffer.from(`Banka Demo\nLlogaria: 1234567890;Valuta EUR\n\n${head}\n${rows}\nTotali;;;5,00;9,00;\n`, 'utf-8');
async function load(buf: Buffer, name = 'e.csv') { const f = findBankHeader(await readTable(buf, name, true)); return { ...f, buf, map: autoMap(f.table.headers, BANK_FIELDS).mapping }; }
const R1 = ['03.12.2026;Komision mirëmbajtje;K1;3,50;;996,50', '05.12.2026;Pagesë Drini Food F-1001;P1;118,00;;878,50', '06.12.2026;Vesa Market fatura 77;P2;;236,00;1.114,50', '07.12.2026;ATM terheqje;A1;100,00;;1.014,50'];
async function imp(c: Ctx, co: number, rows: string[], o: { ack?: boolean; n?: number } = {}) { const f = await load(CSV(rows.join('\n'))); const p = previewBank(c.db, co, '1020', f.table, f.offset, f.map, 'auto', T); return importBank(c.db, c.userId, co, '1020', f.table, f.offset, f.map, 'auto', 'e.csv', f.buf, { expectedNew: o.n ?? p.fresh, acknowledgeGap: o.ack === true }, T); }
const rowsOf = (c: Ctx, co: number, filter: 'open' | 'all' = 'open'): BankRow[] => bankView(c.db, co, '1020', filter, T).rows as BankRow[];
const find = (c: Ctx, co: number, part: string): BankRow => rowsOf(c, co, 'all').find((r) => r.description.includes(part)) as BankRow;

test('ekstre: üstteki banka bilgisi ve alttaki toplam atlanır, bakiye zinciri iki sırada da denetlenir', async () => {
  for (const rows of [R1, [...R1].reverse()]) {
    const f = await load(CSV(rows.join('\n'))); assert.ok(f.found); assert.deepEqual(f.map, { date: 0, description: 1, reference: 2, debit: 3, credit: 4, balance: 5 });
    const p = parseBank(f.table, f.offset, f.map, 'auto', T); assert.deepEqual(p.errors, []); assert.equal(p.chain, 'ok'); assert.equal(p.closing, 101450); assert.equal(p.from, '2026-12-03'); assert.equal(p.to, '2026-12-07');
    assert.deepEqual(p.moves.map((m) => m.amount).sort((a, b) => a - b), [-11800, -10000, -350, 23600]);
  }
  const wb = new ExcelJS.Workbook(); const ws = wb.addWorksheet('x'); ws.addRow(['Raiffeisen']); ws.addRow(['Date', 'Description', 'Amount', 'Balance']); ws.addRow([new Date('2026-12-01'), 'A', -10.1, 89.9]); ws.addRow([new Date('2026-12-02'), 'B', 0.2 + 0.1, 90.2]);
  const x = await load(Buffer.from(await wb.xlsx.writeBuffer()), 'e.xlsx'); const p = parseBank(x.table, x.offset, x.map, 'auto', T); assert.deepEqual(p.moves.map((m) => [m.date, m.amount]), [['2026-12-01', -1010], ['2026-12-02', 30]]); assert.equal(p.chain, 'ok');
});

test('ekstre: ters işaret, kopuk zincir, belirsiz sayı, kötü tarih, gelecek ve döviz hesabı reddedilir ya da sorulur', async () => {
  const run = async (rows: string, head?: string, fmt: 'auto' | 'eu' | 'us' = 'auto') => { const f = await load(CSV(rows, head)); return parseBank(f.table, f.offset, f.map, fmt, T); };
  assert.match((await run('01.12.2026;a;;;10,00;90,00\n02.12.2026;b;;;5,00;85,00')).errors[0] as string, /ters görünüyor/);
  assert.equal((await run('01.12.2026;a;;10,00;;90,00\n02.12.2026;b;;5,00;;70,00')).chain, 'broken');
  const amb = await run('01.12.2026;a;1.234', 'Data;Përshkrimi;Shuma'); assert.ok(amb.needFormat); assert.equal(amb.moves.length, 0);
  assert.equal((await run('01.12.2026;a;1.234', 'Data;Përshkrimi;Shuma', 'eu')).moves[0]?.amount, 123400);
  assert.equal((await run('01.12.2026;a;1.234\n02.12.2026;b;5,25', 'Data;Përshkrimi;Shuma')).moves[0]?.amount, 123400); // öteki satır biçimi belirler
  assert.match((await run('12/25/2026;a;1,00', 'Data;Përshkrimi;Shuma')).errors[0] as string, /tarih okunamadı/);
  assert.match((await run('30.12.2026;a;1,00', 'Data;Përshkrimi;Shuma')).errors[0] as string, /gelecekte/);
  assert.match((await run('01.12.2026;a;1,00;USD', 'Data;Përshkrimi;Shuma;Valuta')).errors[0] as string, /yalnız avro/);
  assert.match((await run('01.12.2026;a;x9', 'Data;Përshkrimi;Shuma')).errors[0] as string, /tutar okunamadı/);
  assert.match((await run('01.12.2026;a;;1,00;2,00;')).errors[0] as string, /hem çıkan hem giren/);
  assert.equal(parseBankDate('1.2.26'), '2026-02-01'); assert.equal(parseBankDate('2026-02-30'), null); assert.equal(parseBankDate('05/12/2026 10:22'), '2026-12-05');
});

test('ekstre: aynı ya da örtüşen dosya ikinci kez alınmaz; birebir aynı iki hareket korunur; geri alma', async () => {
  const c = setup(); const co = mkCompany(c, 'A'); await assert.rejects(imp(c, co, R1, { n: 3 }), code('CHANGED'));
  const b = await imp(c, co, R1); assert.equal(b.added, 4); await assert.rejects(imp(c, co, R1), code('BANK_KNOWN'));
  assert.equal((await imp(c, co, [...R1, '08.12.2026;Rryma;E1;14,50;;1.000,00'])).added, 1);
  const f = await load(CSV('09.12.2026;POS;10,00\n09.12.2026;POS;10,00', 'Data;Përshkrimi;Shuma')); assert.equal(previewBank(c.db, co, '1020', f.table, f.offset, f.map, 'auto', T).fresh, 2);
  await assert.rejects(imp(c, co, ['10.12.2026;a;;1,00;;5,00', '11.12.2026;b;;1,00;;9,00']), code('BANK_GAP')); await imp(c, co, ['10.12.2026;a;;1,00;;5,00', '11.12.2026;b;;1,00;;9,00'], { ack: true });
  undoBankImport(c.db, c.userId, co, b.batchId); assert.throws(() => undoBankImport(c.db, c.userId, co, b.batchId), code('ALREADY_UNDONE')); assert.equal((await imp(c, co, R1)).added, 4); healthy(c, co);
  assert.throws(() => bankView(c.db, co, '1200', 'open', T), code('BAD_ACCOUNT'));
});

test('eşleme: öneriler doğru sırada, onayla fiş yazılır, mutabakat tutar', async () => {
  const c = setup(); const co = mkCompany(c, 'A'); approveInvoice(c.db, c.userId, co, inv()); sale(c, co, '2026-12-02', 20000, '77'); await imp(c, co, R1);
  const d = find(c, co, 'Drini'); assert.equal(d.choices[0]?.kind, 'party'); assert.ok(d.choices[0]?.strong); assert.equal(find(c, co, 'Vesa').choices[0]?.strong, true);
  assert.equal(find(c, co, 'Komision').choices[0]?.code, '5040'); assert.equal(find(c, co, 'ATM').choices[0]?.code, '1010');
  matchLine(c.db, c.userId, co, d.id, { kind: 'party', partyKey: d.choices[0]?.partyKey }, T); assert.equal(partyBalances(c.db, co, 'out', T)[0]?.balance, 0);
  assert.throws(() => matchLine(c.db, c.userId, co, d.id, { kind: 'account', code: '5020' }, T), code('ALREADY_MATCHED'));
  matchLine(c.db, c.userId, co, find(c, co, 'Vesa').id, { kind: 'party', partyKey: find(c, co, 'Vesa').choices[0]?.partyKey }, T); matchLine(c.db, c.userId, co, find(c, co, 'Komision').id, { kind: 'account', code: '5040' }, T);
  for (const k of ['1200', '2010', '1810', '1520', '1020', '9999']) assert.throws(() => matchLine(c.db, c.userId, co, find(c, co, 'ATM').id, { kind: 'account', code: k }, T), code('BAD_ACCOUNT'));
  matchLine(c.db, c.userId, co, find(c, co, 'ATM').id, { kind: 'account', code: '1010' }, T);
  assert.equal(bal(c, co, '1020'), 23600 - 11800 - 350 - 10000); assert.equal(bal(c, co, '1010'), 10000); assert.equal(bal(c, co, '5040'), 350);
  const v = bankView(c.db, co, '1020', 'open', T); assert.equal(v.openCount, 0); const r = v.reconciliation as { bank: number; ledger: number; rest: number; missing: unknown[] }; assert.equal(r.bank, 101450); assert.equal(r.rest, 100000); assert.equal(r.missing.length, 0); // açılış bakiyesi girilmemiş
  await imp(c, co, ['20.12.2026;Komision mirëmbajtje;K2;4,00;;1.010,50']); assert.match(find(c, co, 'K').choices[0]?.label ?? '', /geçen seferki/); healthy(c, co);
});

test('eşleme: çift kayıt uyarısı, geri alma, defterden iptal, birden çok fiş, bordro', async () => {
  const c = setup(); const co = mkCompany(c, 'A'); approveInvoice(c.db, c.userId, co, inv()); const p = recordPayment(c.db, c.userId, co, { direction: 'out', partyKey: 'ID:811111111', date: '2026-12-04', amountCents: 11800, accountCode: '1020', note: '' }, T);
  await imp(c, co, R1); let d = find(c, co, 'Drini'); assert.equal(d.choices[0]?.kind, 'existing'); assert.ok(d.choices[0]?.strong);
  assert.throws(() => matchLine(c.db, c.userId, co, d.id, { kind: 'account', code: '5020' }, T), code('MAYBE_RECORDED'));
  matchLine(c.db, c.userId, co, d.id, { kind: 'existing', entryIds: [p.entryId] }, T); assert.equal(bal(c, co, '1020'), -11800); assert.ok(find(c, co, 'Drini').matched);
  voidEntry(c.db, c.userId, co, p.entryId, 'yanlış'); d = find(c, co, 'Drini'); assert.equal(d.matched, false); assert.equal(d.choices[0]?.kind, 'party');
  matchLine(c.db, c.userId, co, d.id, { kind: 'party', partyKey: 'ID:811111111' }, T); assert.throws(() => undoBankImport(c.db, c.userId, co, 1), code('HAS_MATCHES')); unmatchLine(c.db, c.userId, co, d.id); assert.equal(bal(c, co, '1020'), 0); assert.equal(find(c, co, 'Drini').matched, false); assert.throws(() => unmatchLine(c.db, c.userId, co, d.id), code('NOT_MATCHED'));
  // POS: iki günlük satış tek yatırım
  const z = (no: string, a: number, dt: string) => createSale(c.db, c.userId, co, { kind: 'daily', customerName: '', customerTaxId: '', docNo: no, date: dt, priceMode: 'gross', paidAccountCode: '1020', lines: [{ description: 'z', amountCents: a, vatPercent: 18 }] }, T).entryId;
  const a = z('Z1', 11800, '2026-12-05'), b = z('Z2', 11800, '2026-12-06'), v = find(c, co, 'Vesa'); assert.throws(() => matchLine(c.db, c.userId, co, v.id, { kind: 'existing', entryIds: [a] }, T), code('SUM_MISMATCH'));
  matchLine(c.db, c.userId, co, v.id, { kind: 'existing', entryIds: [a, b] }, T); assert.ok(find(c, co, 'Vesa').matched); voidEntry(c.db, c.userId, co, a, 'hata'); assert.equal(find(c, co, 'Vesa').matched, false);
  const a2 = z('Z1', 11800, '2026-12-05'); matchLine(c.db, c.userId, co, v.id, { kind: 'existing', entryIds: [a2, b] }, T); assert.ok(find(c, co, 'Vesa').matched);
  saveEmployee(c.db, c.userId, co, null, { firstName: 'Arta', lastName: 'G', personalNo: '1234567890', birthDate: '1990-05-05', startDate: '2025-01-01', endDate: null, grossCents: 100000, weeklyHours: 40, primary: true, pension: true, taxable: true });
  const pr = previewPayroll(c.db, co, '2026-11', []); postPayroll(c.db, c.userId, co, '2026-11', pr.lines.map((l) => ({ employeeId: l.employeeId })), pr.totals.net, false, T);
  const eu = (x: number) => (x / 100).toFixed(2).replace('.', ','); await imp(c, co, [`10.12.2026;Pagat nëntor;W;${eu(pr.totals.net)};;`]); const w = find(c, co, 'Pagat'); assert.equal(w.choices[0]?.kind, 'payroll');
  matchLine(c.db, c.userId, co, w.id, { kind: 'payroll', payrollId: w.choices[0]?.payrollId, payKind: 'net' }, T); assert.equal(bal(c, co, '2310'), 0);
  setPeriodLock(c.db, c.userId, co, '2026-12', true); assert.throws(() => matchLine(c.db, c.userId, co, find(c, co, 'ATM').id, { kind: 'account', code: '1010' }, T), code('PERIOD_LOCKED')); assert.equal(find(c, co, 'ATM').matched, false); healthy(c, co);
  const other = mkCompany(c, 'B'); assert.throws(() => matchLine(c.db, c.userId, other, w.id, { kind: 'account', code: '5020' }, T), code('NOT_FOUND'));
});

test('öneri sözcükleri: ad ve numara yalnız bütün sözcük olarak tanınır', () => {
  assert.ok(nameInText('Drini Food Sh.p.k.', 'pagese DRINI FOOD dhjetor')); assert.ok(!nameInText('Drini Food', 'Drinia Foods')); assert.ok(!nameInText('Sh.p.k.', 'sh.p.k.'));
  assert.ok(numberInText('F-1001', 'fatura f-1001, dhjetor')); assert.ok(!numberInText('77', 'fatura 77')); assert.ok(!numberInText('100', 'ref 11001')); assert.equal(wordHint('Coffee shop', -100), null); assert.equal(wordHint('Depozitim nga aksionari', 100), null); assert.equal(wordHint('Komisioni bankar', 100), null); assert.equal(wordHint('Pagesa TVSH nentor', -100)?.code, '2210');
});

test('KDV devri: zincir, tüketme, iade, başlangıç, kesinlik ve beyan kutuları', () => {
  const c = setup(); const co = mkCompany(c, 'A', '810000001'); const buy = (m: string, vat: number, no: string) => approveInvoice(c.db, c.userId, co, inv({ date: `${m}-05`, invoiceNo: no, lines: [{ description: 'x', netCents: (vat * 100) / 18, vatPercent: 18 }], statedVatCents: vat, statedTotalCents: (vat * 118) / 18 }));
  buy('2026-08', 180000, 'A8'); buy('2026-10', 180000, 'A10'); sale(c, co, '2026-11-05', 500000, 'S11'); sale(c, co, '2026-12-05', 2000000, 'S12');
  const k = (p: string) => vatReturn(c.db, co, p).carry; const pick = (p: string) => { const x = k(p); return [x?.in, x?.left, x?.out, x?.pay]; };
  assert.deepEqual(pick('2026-08'), [0, 180000, 180000, 0]); assert.deepEqual(pick('2026-09'), [180000, 180000, 180000, 0]); assert.deepEqual(pick('2026-10'), [180000, 360000, 360000, 0]); assert.equal(k('2026-10')?.refundable, true); assert.equal(k('2026-09')?.refundable, false);
  assert.deepEqual(pick('2026-11'), [360000, 270000, 270000, 0]); assert.deepEqual(pick('2026-12'), [270000, 0, 0, 90000]); assert.equal(companyStatus(c.db, co, '2026-12', T).payable, 90000); assert.equal(vatReturn(c.db, co, '2026-12').payable, 360000);
  assert.equal(k('2026-12')?.firm, false); assert.throws(() => setVatCarry(c.db, c.userId, co, 'refund', '2026-10', 360001), code('REFUND_TOO_BIG')); setVatCarry(c.db, c.userId, co, 'refund', '2026-10', 300000);
  assert.deepEqual(pick('2026-11'), [60000, 0, 0, 30000]); assert.equal(k('2026-10')?.out, 60000); assert.deepEqual(pick('2026-12'), [0, 0, 0, 360000]);
  assert.throws(() => setVatCarry(c.db, c.userId, co, 'opening', '2026-09', 100), code('NOT_FIRST')); assert.throws(() => setVatCarry(c.db, c.userId, co, 'opening', '2026-07', -1), code('BAD_AMOUNT')); setVatCarry(c.db, c.userId, co, 'opening', '2026-07', 1000); assert.equal(k('2026-08')?.in, 1000); assert.equal(k('2026-07')?.in, 1000); assert.equal(k('2026-06')?.in, 0);
  for (const m of ['07', '08', '09', '10', '11']) setPeriodLock(c.db, c.userId, co, `2026-${m}`, true); assert.equal(k('2026-12')?.firm, true); assert.throws(() => setVatCarry(c.db, c.userId, co, 'refund', '2026-10', 0), code('PERIOD_LOCKED'));
  const f = prepareFiling(c.db, co, 'vat', '2026-12', T); assert.equal(f.rows.find((r) => r.text[1] === '[72]')?.amounts.a, 360000 ); assert.equal(f.totals.payable, 360000); healthy(c, co);
});

test('amortisman: oran, yarım yıl, tam ömür maliyeti aşmaz', () => {
  const a = { cost: 500000, rateBp: 2000, inUse: '2026-04-10' }; assert.equal(depreciationFor(a, 2026, 0), 100000); assert.equal(depreciationFor({ ...a, inUse: '2026-09-10' }, 2026, 0), 50000); assert.equal(depreciationFor(a, 2025, 0), 0); assert.equal(depreciationFor({ ...a, rateBp: 0 }, 2026, 0), 0);
  for (const [cost, rateBp, inUse] of [[100001, 2000, '2026-08-01'], [33333, 1000, '2026-01-01'], [100, 3334, '2026-07-01']] as const) { let acc = 0; for (let y = 2026; y < 2060; y++) acc += depreciationFor({ cost, rateBp, inUse }, y, acc); assert.equal(acc, cost); }
});

test('demirbaş: faturadan kart, yatırım kutusu, yıllık fiş, sıra ve iptal engelleri', () => {
  const c = setup(); const co = mkCompany(c, 'A', '810000001'); const T5 = '2027-12-31';
  const r = approveInvoice(c.db, c.userId, co, inv({ date: '2025-08-01', expenseAccountCode: '1520', lines: [{ description: 'Fırın', netCents: 200000, vatPercent: 18 }], statedVatCents: 36000, statedTotalCents: 236000 }));
  const [a] = listAssets(c.db, co); assert.equal(a?.name, 'Fırın'); assert.equal(a?.cost, 200000); assert.equal(profitLoss(c.db, co, '2025-01-01', '2025-12-31').totalExpense, 0);
  const v = vatReturn(c.db, co, '2025-08'); assert.equal(v.purchases['47'], 200000); assert.equal(v.purchases['43'], 0); assert.equal(v.inputVat, 36000); const f = prepareFiling(c.db, co, 'purchases', '2025-08', T); assert.equal(f.totals['47'], 200000); assert.equal(f.totals['67'], 36000);
  const p = previewDepreciation(c.db, co, T); assert.equal(p?.year, 2025); assert.equal(p?.total, 20000); assert.ok(p?.lines[0]?.half); assert.throws(() => postDepreciation(c.db, c.userId, co, 2026, 20000, T), code('CHANGED'));
  const d = postDepreciation(c.db, c.userId, co, 2025, 20000, T); assert.equal(bal(c, co, '1590'), -20000); assert.equal(bal(c, co, '5210'), 20000);
  assert.throws(() => postDepreciation(c.db, c.userId, co, 2026, 40000, T), code('YEAR_OPEN')); const d6 = postDepreciation(c.db, c.userId, co, 2026, 40000, T5);
  assert.throws(() => voidEntry(c.db, c.userId, co, r.entryId, 'yanlış'), code('ASSET_USED')); assert.throws(() => voidEntry(c.db, c.userId, co, d.entryId, 'yanlış'), code('LATER_RUN')); assert.throws(() => changeVatRule(c.db, c.userId, co, r.invoiceId, 'none'), code('ASSET_USED'));
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'G', expenseAccountCode: '1530' })), code('YEAR_DONE'));
  voidEntry(c.db, c.userId, co, d6.entryId, 'yanlış'); voidEntry(c.db, c.userId, co, d.entryId, 'yanlış'); const n = changeVatRule(c.db, c.userId, co, r.invoiceId, 'none'); assert.equal(listAssets(c.db, co).length, 1); assert.equal(listAssets(c.db, co)[0]?.cost, 236000); assert.equal(vatReturn(c.db, co, '2025-08').purchases['34'], 200000);
  assert.equal(invoiceAsInput(c.db, co, n.invoiceId).asset?.name, 'Fırın'); assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ kind: 'credit_note', expenseAccountCode: '1520' })), /iadesi/); assert.ok(checkInvoice(c.db, co, inv({ expenseAccountCode: '1520' }), T).issues.some((x) => x.code === 'ASSET_SMALL')); healthy(c, co);
});

test('demirbaş: programdan önceki kart, arsa, satış ve hurda çıkışı, iptal birlikte döner', () => {
  const c = setup(); const co = mkCompany(c, 'A'); const O = { code: '1520', name: 'Araba', inUse: '2024-03-01', costCents: 1000000, accumCents: 400000, firstYear: 2026 };
  assert.throws(() => addOpeningAsset(c.db, c.userId, co, { ...O, accumCents: 1000001 }, T), code('BAD_AMOUNT')); assert.throws(() => addOpeningAsset(c.db, c.userId, co, { ...O, firstYear: 2024 }, T), code('BAD_YEAR')); assert.throws(() => addOpeningAsset(c.db, c.userId, co, { ...O, code: '1020' }, T), code('BAD_ACCOUNT'));
  const a = addOpeningAsset(c.db, c.userId, co, O, T).id; addOpeningAsset(c.db, c.userId, co, { ...O, code: '1500', name: 'Arsa', accumCents: 0 }, T); const x = addOpeningAsset(c.db, c.userId, co, { ...O, name: 'Yanlış' }, T).id; cancelOpeningAsset(c.db, c.userId, co, x);
  assert.equal(previewDepreciation(c.db, co, T)?.lines.length, 1); assert.throws(() => disposeAsset(c.db, c.userId, co, a, { date: '2027-02-01', sale: null }, '2027-03-01'), code('YEAR_MISSING'));
  const s = disposeAsset(c.db, c.userId, co, a, { date: '2026-12-10', sale: { customerName: 'Alıcı', customerTaxId: '', docNo: 'D-1', netCents: 700000, vatPercent: 18 } }, T); const pl = profitLoss(c.db, co, '2026-01-01', '2026-12-31'); assert.equal(pl.result, 100000); assert.equal(bal(c, co, '2210'), -126000);
  assert.throws(() => disposeAsset(c.db, c.userId, co, a, { date: '2026-12-10', sale: null }, T), code('DISPOSED')); assert.equal(previewDepreciation(c.db, co, T), null);
  const sl = c.db.prepare('SELECT entry_id AS e FROM sales').get() as { e: number }; assert.throws(() => voidEntry(c.db, c.userId, co, sl.e, 'yanlış'), code('ASSET_SALE')); voidEntry(c.db, c.userId, co, s.entryId, 'yanlış'); assert.equal(profitLoss(c.db, co, '2026-01-01', '2026-12-31').result, 0); assert.equal(bal(c, co, '1520'), 0);
  disposeAsset(c.db, c.userId, co, a, { date: '2026-12-11', sale: null }, T); assert.equal(bal(c, co, '5220'), 600000); healthy(c, co);
});

test('döviz: kur okuma, çevrim, özgün tutar saklanır, sapma ve kur farkı', () => {
  assert.equal(parseRate('1,0662'), 1066200); assert.equal(parseRate('1.066212'), 1066212); for (const b of ['', '0', '-1', '1.234,5', '1,0000001', 'x']) assert.equal(parseRate(b), null); assert.equal(formatRate(1066200), '1,0662'); assert.equal(formatRate(2000000), '2,00'); assert.equal(toEur(10662, 1066200), 10000); assert.equal(toEur(-1, 2000000), -1); assert.equal(toEur(100, 3000000), 33);
  const c = setup(); const co = mkCompany(c, 'A'); const r = useRate(c.db, c.userId, 'USD', '2026-12-05', '1,0662', false); assert.throws(() => useRate(c.db, c.userId, 'USD', '2026-12-06', '0,9379', false), code('RATE_JUMP')); assert.throws(() => useRate(c.db, c.userId, 'XXX', '2026-12-06', '1', false), code('BAD_CURRENCY')); assert.equal(lastRate(c.db, 'USD', '2026-12-20')?.date, '2026-12-05'); assert.equal(lastRate(c.db, 'USD', '2026-12-04'), null);
  const u = inv({ lines: [{ description: 'a', netCents: 33333, vatPercent: 18 }, { description: 'b', netCents: 77777, vatPercent: 8 }], statedVatCents: 12222, statedTotalCents: 123332, vatTreatment: 'none' }); const e = invoiceToEur(u, 'USD', r); assert.equal(e.lines.reduce((s, l) => s + l.netCents, 0) + e.statedVatCents, e.statedTotalCents);
  const ok = approveInvoice(c.db, c.userId, co, e); const back = invoiceAsInput(c.db, co, ok.invoiceId); assert.equal(back.fx?.totalCents, 123332); assert.deepEqual(back.fx?.lineCents, [33333, 77777]); assert.throws(() => approveInvoice(c.db, c.userId, co, invoiceToEur({ ...u, invoiceNo: 'Z', statedTotalCents: 1 }, 'USD', r)), /Net \+ KDV/);
  changeVatRule(c.db, c.userId, co, ok.invoiceId, 'suspect'); const b = partyBalances(c.db, co, 'out', T)[0]?.balance as number; assert.equal(b, e.statedTotalCents);
  const pay = { direction: 'out' as const, partyKey: 'ID:811111111', date: '2026-12-20', accountCode: '1020', note: '', closeFx: true }; assert.throws(() => recordPayment(c.db, c.userId, co, { ...pay, amountCents: Math.round(b * 0.7) }, T), code('FX_TOO_BIG')); recordPayment(c.db, c.userId, co, { ...pay, amountCents: b + 500 }, T); assert.equal(partyBalances(c.db, co, 'out', T)[0]?.balance, 0); assert.equal(bal(c, co, '5230'), 500); assert.equal(bal(c, co, '2010'), 0);
  const s = sale(c, co, '2026-12-07', 106620, 'FX1', { fx: { currency: 'USD', rateMicro: r } }); assert.equal(s.total, 118000); assert.equal((c.db.prepare('SELECT fx_total_cents AS t FROM sales').get() as { t: number }).t, 125812);
  recordPayment(c.db, c.userId, co, { ...pay, direction: 'in', partyKey: 'ID:812222222', amountCents: 119000 }, T); assert.equal(bal(c, co, '4080'), -1000); assert.equal(bal(c, co, '1200'), 0);
  approveInvoice(c.db, c.userId, co, inv({ supplierTaxId: '813333333' })); assert.throws(() => recordPayment(c.db, c.userId, co, { ...pay, partyKey: 'ID:813333333', amountCents: 11800 }, T), code('NO_FX')); healthy(c, co);
});

test('haber: yetkisiz telefon yalnız belge haberi görür; tutar ve ad taşımaz', () => {
  const c = setup(); const co = mkCompany(c, 'A'), other = mkCompany(c, 'B'); createRequest(c.db, c.userId, co, 'Gizli başlık', '', null); createRequest(c.db, c.userId, other, 'Belge', '', null);
  const l = createCustomerLogin(c.db, c.userId, co, 'musteri1'); const id = (c.db.prepare('SELECT id FROM customer_logins').get() as { id: number }).id; void l; const s = mkSession(c, co); c.db.prepare('UPDATE sessions SET login_id = ? WHERE id = ?').run(id, s);
  const a = createAsk(c.db, co, id, 'payslip', ''); answerAsk(c.db, c.userId, co, a.id, { reject: false, reply: 'Hazır', file: null }); sale(c, co, '2026-11-05', 100000, 'S');
  assert.deepEqual(clientNews(c.db, co, s, '2026-12-19').map((x) => x.kind), ['request']); setFinance(c.db, c.userId, id, true); const n = clientNews(c.db, co, s, '2026-12-19'); assert.deepEqual(n.map((x) => x.kind), ['request', 'answer', 'due']); assert.ok(!JSON.stringify(n).includes('Gizli')); assert.deepEqual(clientNews(c.db, co, s, '2026-12-10').map((x) => x.kind), ['request', 'answer']);
});
