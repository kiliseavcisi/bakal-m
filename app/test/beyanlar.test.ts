// Diğer beyanlar (docs/DIGER_BEYANLAR.md §3). Bütün veriler uydurma.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import ExcelJS from 'exceljs';
import { annualTax, realQuarter, smallQuarter, staffDue, whtTax, yearTax } from '../src/core/vergi.ts';
import type { AnnualInput } from '../src/core/vergi.ts';
import { addOpeningAsset } from '../src/services/assets.ts';
import { approveTax, payTax, prepareTax, recordTaxReceipt, taxDue, taxFile, taxOpen } from '../src/services/beyan-onay.ts';
import { clientSummary } from '../src/services/client.ts';
import { overview, setNoSales } from '../src/services/closing.ts';
import { postManual, voidEntry } from '../src/services/corrections.ts';
import { approveStaff, saveStaffInfo, staffList } from '../src/services/edi-calisan.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import { reconcileLedger, setPeriodLock, trialBalance } from '../src/services/ledger.ts';
import { partyBalances } from '../src/services/payments.ts';
import { saveEmployee } from '../src/services/payroll.ts';
import { addLease, certificates, endLease, listWht, recordWht } from '../src/services/stopaj.ts';
import type { WhtInput } from '../src/services/stopaj.ts';
import { prepareAnnual, prepareQuarter } from '../src/services/vergi.ts';
import { saveTaxInput, saveTaxSettings } from '../src/services/vergi-ayar.ts';
import { uploadDocument } from '../src/services/documents.ts';
import { jpeg, mkCompany, mkSession, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';

const PW = 'parola-123456'; const NOW = '2027-01-10';
const E = (code: string, status?: number) => (e: unknown): boolean => { const x = e as { code: string; status: number }; assert.equal(x.code, code); if (status) assert.equal(x.status, status); return true; };
const income = (c: Ctx, co: number, date: string, cents: number, code = '4010'): number => postManual(c.db, c.userId, co, date, 'Gelir denemesi', [{ code: '1020', debitCents: cents, creditCents: 0 }, { code, debitCents: 0, creditCents: cents }], NOW).entryId;
const expense = (c: Ctx, co: number, date: string, cents: number, code = '5020'): number => postManual(c.db, c.userId, co, date, 'Gider denemesi', [{ code, debitCents: cents, creditCents: 0 }, { code: '1020', debitCents: 0, creditCents: cents }], NOW).entryId;
const settings = (c: Ctx, co: number, o: Partial<Parameters<typeof saveTaxSettings>[3]> = {}): void => saveTaxSettings(c.db, c.userId, co, { year: 2026, form: 'company', regime: 'small', method: 'estimate', startYear: 2020, classes: { 4010: 'trade' }, ...o });
const nums = (o: Record<string, number>): Record<string, number> => o;
const line = (p: { lines: Array<{ key: string; cents: number }> }, k: string): number | undefined => p.lines.find((l) => l.key === k)?.cents;
const bal = (c: Ctx, co: number, code: string): number => trialBalance(c.db, co).rows.find((r) => r.code === code)?.balance ?? 0;
const A0: AnnualInput = { form: 'company', year: 2026, profit: 0, bookedTax: 0, grossIncome: 0, foreignProfit: 0, otherIncome: 0, exempt: 0, nonDeductible: 0, representation: 0, donations: 0, allowance: 0, ownerPension: 0, losses: [], foreignTax: 0, withheld: 0, advances: 0, priorExcess: 0 };
/** Dördüncü çeyreğin üç ayında da geliri olan firma */
function q4(c: Ctx, name = 'Deneme Sh.p.k.', taxId = '810123457', each = 1000_00): number { const co = mkCompany(c, name, taxId); for (const m of ['10', '11', '12']) income(c, co, `2026-${m}-05`, each); return co; }

test('oranlar: ATK örnekleri ve sınırlar birebir', () => {
  assert.deepEqual(smallQuarter({ trade: 0, service: 0, rent: 0 }), { trade3: 0, service9: 0, business: 0, minimum: false, rent9: 0 });
  assert.equal(smallQuarter({ trade: 1000_00, service: 0, rent: 0 }).business, 37_50); assert.equal(smallQuarter({ trade: 1250_00, service: 0, rent: 0 }).minimum, false);
  assert.equal(smallQuarter({ trade: 5000_00, service: 1000_00, rent: 0 }).business, 240_00); assert.equal(smallQuarter({ trade: 0, service: 0, rent: 3000_00 }).rent9, 270_00);
  assert.throws(() => smallQuarter({ trade: -1, service: 0, rent: 0 }));
  assert.equal(yearTax('person', 3000_00), 0); assert.equal(yearTax('person', 5400_00), 192_00); assert.equal(yearTax('person', 297_600_00), 29_412_00); assert.equal(yearTax('company', -5), 0);
  assert.equal(realQuarter('person', 'estimate', 297_600_00, 0).quarter, 7353_00); assert.equal(realQuarter('person', 'prior110', 0, 20_000_00).quarter, 5500_00); assert.equal(realQuarter('company', 'estimate', 200_000_00, 0).quarter, 5000_00);
  assert.equal(whtTax(400_00, 900), 36_00); assert.equal(whtTax(33_33, 900), 3_00); assert.equal(staffDue('2027-01-01'), '2026-12-31'); assert.equal(staffDue('2020-05-01'), '2026-10-31'); assert.equal(staffDue('2027-03-01'), '2027-02-28');
});
test('yıllık: temsil, bağış, zarar sırası, yurt dışı vergi ve fazla ödeme sınırları', () => {
  const r = annualTax({ ...A0, profit: 9_000_00, grossIncome: 50_000_00, representation: 700_00, donations: 2000_00 });
  assert.equal(r.repExcess, 200_00); assert.equal(r.donationLimit, 1120_00); assert.equal(r.donationExcess, 880_00); assert.equal(r.adjusted, 10_080_00); assert.equal(r.tax, 1008_00);
  const z = annualTax({ ...A0, profit: 1000_00, losses: [{ year: 2025, amount: 800_00 }, { year: 2023, amount: 700_00 }] }); assert.deepEqual(z.lossesUsed, [{ year: 2023, amount: 700_00 }, { year: 2025, amount: 300_00 }]); assert.equal(z.taxable, 0); assert.equal(z.tax, 0);
  const n = annualTax({ ...A0, profit: -500_00, advances: 100_00, losses: [{ year: 2025, amount: 1 }] }); assert.equal(n.newLoss, 500_00); assert.equal(n.lossUsed, 0); assert.equal(n.excess, 100_00); assert.equal(n.payable, 0);
  const f = annualTax({ ...A0, profit: 10_000_00, foreignProfit: 2000_00, foreignTax: 500_00 }); assert.equal(f.foreignCredit, 200_00); assert.equal(f.payable, 800_00);
  assert.equal(annualTax({ ...A0, profit: 900_00, bookedTax: 100_00 }).tax, 100_00); assert.throws(() => annualTax({ ...A0, withheld: -1 }));
  assert.equal(annualTax({ ...A0, profit: 1_000_000_000_00, grossIncome: 1_000_000_000_00, foreignProfit: 999_999_999_99, foreignTax: 99_999_999_99 }).payable, 1);
});

test('küçük mükellef: ayar yok, sınıfsız hesap, boş ay ve sınır aşımı onayı kapatır', () => {
  const c = setup(); const co = mkCompany(c, 'Deneme', '810123457'); const p = (): ReturnType<typeof prepareQuarter> => prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW); income(c, co, '2026-09-05', 100_00); income(c, co, '2026-10-05', 2000_00);
  assert.ok(p().errors.includes('Vergi ayarı yapılmadı')); settings(c, co, { classes: {} }); assert.ok(p().errors.some((e) => /Vergi sınıfı seçilmemiş.*4010/.test(e))); settings(c, co);
  assert.ok(p().errors.some((e) => /Satışı girilmemiş ay var: 2026-11, 2026-12/.test(e))); setNoSales(c.db, c.userId, co, '2026-11', true); income(c, co, '2026-12-20', 500_00);
  const ok = p(); assert.deepEqual(ok.errors, []); assert.equal(ok.form, 'QS'); assert.equal(ok.due, '2027-01-15'); assert.equal(ok.payable, 75_00); assert.ok(ok.warnings.some((w) => /Kilitlenmemiş/.test(w)));
  income(c, co, '2026-03-05', 28_000_00); assert.ok(p().errors.some((e) => /gerçek usule geçin/.test(e)));
  uploadDocument(c.db, c.dir, co, mkSession(c, co), jpeg(1), null); c.db.prepare("INSERT INTO document_events (document_id, status, actor, detail, created_at) SELECT MAX(id), 'INCELEMEDE', 't', '', '2026-12-30' FROM documents").run(); assert.ok(p().warnings.some((e) => /belge onay bekliyor/.test(e)));
  assert.throws(() => settings(c, co, { classes: { 5020: 'trade' } }), E('BAD_SETTINGS', 422)); assert.throws(() => settings(c, co, { startYear: 2030 }), E('BAD_SETTINGS'));
});
test('küçük mükellef: kira tüzel kişide aynı formda, gerçek kişide ayrı IR; kesilen vergi sorulur', () => {
  const c = setup(); const co = q4(c); income(c, co, '2026-12-06', 3000_00, '4090'); settings(c, co, { classes: { 4010: 'trade', 4090: 'rent' } });
  assert.ok(prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW).errors.some((e) => /Kiracının kestiği/.test(e))); saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ rentWithheld: 90_00 }), {});
  const p = prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW); assert.deepEqual(p.errors, []); assert.equal(p.payable, 90_00 + 180_00); assert.equal(prepareQuarter(c.db, co, '2026-Q4', 'rent', NOW).needed, false);
  settings(c, co, { form: 'person', classes: { 4010: 'service', 4090: 'rent' } }); assert.ok(prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW).errors.some((e) => /emeklilik katkısını/.test(e)));
  saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ rentWithheld: 90_00, ownerPension: 150_00 }), {}); const b = prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW), r = prepareQuarter(c.db, co, '2026-Q4', 'rent', NOW);
  assert.equal(b.form, 'IS'); assert.equal(b.payable, 270_00 + 150_00); assert.equal(b.pension, 150_00); assert.equal(r.form, 'IR'); assert.equal(r.payable, 180_00);
});
test('gerçek usul: tahmin ve %110 yolu; ilk yıl ve zarar engeli; düşük tahmin uyarısı', () => {
  const c = setup(); const co = q4(c, 'Buyuk', '810123457', 20_000_00); settings(c, co, { regime: 'real' }); const p = (): ReturnType<typeof prepareQuarter> => prepareQuarter(c.db, co, '2026-Q4', 'quarter', NOW); assert.equal(p().errors.length, 2);
  saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ expectedProfit: 60_000_00, withheld: 100_00 }), {}); assert.equal(p().payable, 1400_00); assert.deepEqual(p().errors, []); assert.ok(!p().warnings.some((w) => /beklenen kâr/.test(w)));
  saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ expectedProfit: 40_000_00, withheld: 0 }), {}); assert.ok(p().warnings.some((w) => /beklenen kâr/.test(w)));
  saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ priorTax: 20_000_00, withheld: 0 }), { priorLoss: true }); settings(c, co, { regime: 'real', method: 'prior110', startYear: 2026 }); assert.equal(p().errors.length, 2);
  settings(c, co, { regime: 'real', method: 'prior110' }); saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ priorTax: 20_000_00, withheld: 0 }), {}); assert.equal(p().payable, 5500_00); assert.deepEqual(p().errors, []);
  assert.throws(() => saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ withheld: -1 }), {}), E('BAD_AMOUNT')); assert.throws(() => saveTaxInput(c.db, c.userId, co, 'annual', '2026', {}, { losses: [{ year: 2026, amount: 5 }] }), E('BAD_LOSS'));
});
test('dönem: bitmemiş, bilinmeyen ve sonraki yılın kuralı', () => {
  const c = setup(); const co = q4(c); settings(c, co);
  assert.ok(prepareQuarter(c.db, co, '2026-Q4', 'quarter', '2026-12-31').errors.includes('Dönem henüz bitmedi')); assert.ok(!prepareQuarter(c.db, co, '2026-Q4', 'quarter', '2027-01-01').errors.includes('Dönem henüz bitmedi'));
  assert.ok(prepareQuarter(c.db, co, '2024-Q4', 'quarter', NOW).errors.some((e) => /kuralları programda yok/.test(e))); const n = prepareQuarter(c.db, co, '2027-Q1', 'quarter', '2027-04-02'); assert.ok(n.warnings.some((w) => /doğrulayın/.test(w))); assert.ok(n.warnings.some((w) => /2026 yılının ayarı/.test(w)));
  assert.equal(prepareQuarter(c.db, co, '2026-Q3', 'quarter', NOW).due, '2026-10-15'); for (const x of ['2026-Q5', '2026', '2026-12', "2026-Q1' --"]) assert.throws(() => prepareQuarter(c.db, co, x), E('BAD_PERIOD', 400)); assert.throws(() => prepareTax(c.db, co, 'staff', '2026'), E('BAD_INPUT'));
});

test('onay: parola, değişen veri ve ikinci onay; dosya bütünlüğü ve alındı', async () => {
  const c = setup(); const co = q4(c); settings(c, co); const p = prepareTax(c.db, co, 'quarter', '2026-Q4', NOW); const ok = (h = p.hash, pw = PW): Promise<{ id: number; correction: boolean }> => approveTax(c.db, c.userId, co, 'quarter', '2026-Q4', h, pw, NOW);
  await assert.rejects(ok(p.hash, 'yanlis-parola'), E('BAD_PASSWORD')); await assert.rejects(ok('0'.repeat(64)), E('CHANGED', 409)); assert.equal(taxOpen(c.db, co, 'quarter', '2026-Q4'), null);
  const two = await Promise.allSettled([ok(), ok()]); assert.equal(two.filter((x) => x.status === 'fulfilled').length, 1); const id = (two.find((x) => x.status === 'fulfilled') as PromiseFulfilledResult<{ id: number }>).value.id; await assert.rejects(ok(), E('ALREADY_APPROVED'));
  assert.throws(() => c.db.prepare('UPDATE tax_filings SET payable_cents = 1').run(), /immutable/); assert.throws(() => recordTaxReceipt(c.db, c.userId, co, id, '', '2027-01-09', NOW), E('RECEIPT')); assert.throws(() => recordTaxReceipt(c.db, c.userId, co, id, 'U123456', '2027-02-09', NOW), E('BAD_DATE'));
  recordTaxReceipt(c.db, c.userId, co, id, 'U123456', '2027-01-09', NOW); assert.throws(() => recordTaxReceipt(c.db, c.userId, co, id, 'U1234567', '2027-01-09', NOW), E('ALREADY_FILED'));
  income(c, co, '2026-12-08', 5000_00); const q = prepareTax(c.db, co, 'quarter', '2026-Q4', NOW); assert.notEqual(q.hash, p.hash); assert.equal((await ok(q.hash)).correction, true);
  const audit = JSON.stringify(c.db.prepare("SELECT * FROM audit_events WHERE type LIKE 'TAX%'").all()); assert.doesNotMatch(audit, /Deneme|810123457/);
});
test('ödeme: onaysız ve fazla ödeme yok; küçükte gider, gerçekte avans; yıl sonunda mahsup; sıra korunur', async () => {
  const c = setup(); const co = q4(c, 'Buyuk', '810123457', 20_000_00); settings(c, co, { regime: 'real' }); const pay = (kind: 'quarter' | 'annual', period: string, amountCents: number, date = '2027-01-09', now = NOW): ReturnType<typeof payTax> => payTax(c.db, c.userId, co, { kind, period, date, amountCents, moneyCode: '1020' }, now);
  assert.throws(() => pay('quarter', '2026-Q4', 1), E('NOT_APPROVED')); saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ expectedProfit: 60_000_00, withheld: 0 }), {});
  await approveTax(c.db, c.userId, co, 'quarter', '2026-Q4', prepareTax(c.db, co, 'quarter', '2026-Q4', NOW).hash, PW, NOW); assert.throws(() => pay('quarter', '2026-Q4', 1500_01), E('TOO_MUCH', 409));
  const a = pay('quarter', '2026-Q4', 1000_00); assert.equal(a.left, 500_00); pay('quarter', '2026-Q4', 500_00); assert.equal(bal(c, co, '1320'), 1500_00); assert.equal(bal(c, co, '5310'), 0); assert.throws(() => pay('quarter', '2026-Q4', 1), E('TOO_MUCH'));
  saveTaxInput(c.db, c.userId, co, 'annual', '2026', nums({ withheld: 200_00 }), {}); const y = prepareAnnual(c.db, co, '2026', NOW); assert.deepEqual(y.errors, []); assert.equal(y.form, 'CD'); assert.equal(line(y, 'tax'), 6000_00); assert.equal(y.payable, 4300_00); assert.equal(y.due, '2027-03-31');
  await approveTax(c.db, c.userId, co, 'annual', '2026', y.hash, PW, NOW); const e = pay('annual', '2026', 4300_00); assert.equal(bal(c, co, '1320'), 0); assert.equal(bal(c, co, '5310'), 5800_00); assert.equal(taxOpen(c.db, co, 'annual', '2026')?.left, 0);
  assert.throws(() => voidEntry(c.db, c.userId, co, a.entryId, 'yanlış girildi'), E('YEAR_CLOSED', 409)); voidEntry(c.db, c.userId, co, e.entryId, 'yanlış girildi'); voidEntry(c.db, c.userId, co, a.entryId, 'yanlış girildi'); assert.equal(bal(c, co, '1320'), 500_00);
  expense(c, co, '2026-12-28', 700_00, '5310'); assert.equal(line(prepareAnnual(c.db, co, '2026', NOW), 'tax'), 6000_00); assert.equal(reconcileLedger(c.db, co).ok, true); assert.equal(trialBalance(c.db, co).balanced, true);
});
test('ödeme: gerçek kişinin emeklilik katkısı avansa yazılmaz; fazla ödemede avans kapanır, artan durur', async () => {
  const c = setup(); const co = q4(c, 'Kisi', '610123457', 2000_00); settings(c, co, { form: 'person', regime: 'real' }); saveTaxInput(c.db, c.userId, co, 'quarter', '2026-Q4', nums({ expectedProfit: 8000_00, withheld: 0, ownerPension: 150_00 }), {});
  const p = prepareTax(c.db, co, 'quarter', '2026-Q4', NOW); assert.equal(p.payable, 113_00 + 150_00); await approveTax(c.db, c.userId, co, 'quarter', '2026-Q4', p.hash, PW, NOW); payTax(c.db, c.userId, co, { kind: 'quarter', period: '2026-Q4', date: '2027-01-08', amountCents: 200_00, moneyCode: '1020' }, NOW); payTax(c.db, c.userId, co, { kind: 'quarter', period: '2026-Q4', date: '2027-01-08', amountCents: 63_00, moneyCode: '1010' }, NOW);
  assert.equal(bal(c, co, '1320'), 113_00); assert.equal(bal(c, co, '5310'), 150_00); expense(c, co, '2026-12-28', 2500_00); saveTaxInput(c.db, c.userId, co, 'annual', '2026', nums({ ownerPension: 150_00 }), {});
  const y = prepareAnnual(c.db, co, '2026', NOW); assert.deepEqual(y.errors, []); assert.equal(y.form, 'PD'); assert.equal(line(y, 'taxable'), 3350_00); assert.equal(line(y, 'tax'), 28_00); assert.equal(line(y, 'excess'), 85_00); await approveTax(c.db, c.userId, co, 'annual', '2026', y.hash, PW, NOW);
  payTax(c.db, c.userId, co, { kind: 'annual', period: '2026', date: '2027-01-09', amountCents: 0, moneyCode: '1020' }, NOW); assert.equal(bal(c, co, '1320'), 85_00); assert.throws(() => payTax(c.db, c.userId, co, { kind: 'annual', period: '2026', date: '2027-01-09', amountCents: 0, moneyCode: '1020' }, NOW), E('BAD_AMOUNT'));
});
test('yıllık engeller: düzeltme kaydı, amortisman, süresi dolmuş zarar, KDV kararı; küçük usulde gerekmez', async () => {
  const c = setup(); const co = q4(c); settings(c, co); assert.equal(prepareAnnual(c.db, co, '2026', NOW).needed, false); await assert.rejects(approveTax(c.db, c.userId, co, 'annual', '2026', prepareAnnual(c.db, co, '2026', NOW).hash, PW, NOW), E('NOT_NEEDED'));
  settings(c, co, { regime: 'real' }); const p = (): string => prepareAnnual(c.db, co, '2026', NOW).errors.join('|'); assert.match(p(), /Yıl sonu bilgilerini/); assert.ok(prepareAnnual(c.db, co, '2026', NOW).warnings.some((w) => /Defter 2026-10 ayında başlıyor/.test(w)));
  saveTaxInput(c.db, c.userId, co, 'annual', '2026', {}, { losses: [{ year: 2021, amount: 100 }] }); assert.match(p(), /2021 zararının süresi doldu/); saveTaxInput(c.db, c.userId, co, 'annual', '2026', {}, { losses: [{ year: 2022, amount: 100_00 }] }); assert.equal(p(), '');
  assert.equal(line(prepareAnnual(c.db, co, '2026', NOW), 'taxable'), 2900_00);
  const i = approveInvoice(c.db, c.userId, co, { documentId: null, supplierName: 'Satici', supplierTaxId: '810999888', invoiceNo: 'S-1', date: '2026-12-01', lines: [{ description: 'x', netCents: 100_00, vatPercent: 18 }], statedVatCents: 18_00, statedTotalCents: 118_00, expenseAccountCode: '5020', vatTreatment: 'suspect' });
  assert.match(p(), /1 faturanın KDV kararı/); voidEntry(c.db, c.userId, co, i.entryId, 'deneme bitti'); assert.equal(p(), '');
  postManual(c.db, c.userId, co, '2026-10-02', 'Demirbas acilis', [{ code: '1530', debitCents: 5000_00, creditCents: 0 }, { code: '3010', debitCents: 0, creditCents: 5000_00 }], NOW); addOpeningAsset(c.db, c.userId, co, { code: '1530', name: 'Makine', inUse: '2025-02-01', costCents: 5000_00, accumCents: 500_00, firstYear: 2026 }, NOW); assert.match(p(), /amortismanı yazılmadı/);
});

const W: WhtInput = { kind: 'rent', leaseId: null, payeeName: '', payeeTaxId: '', date: '2026-12-05', grossCents: 400_00, rateBp: null, treaty: '', invoiced: false, totalCents: null, expenseCode: '5030', moneyCode: '1020', acknowledgeDuplicate: false };
test('stopaj: kira fişi, tekrar, liste, ödeme ve iptal sırası', async () => {
  const c = setup(); const co = mkCompany(c, 'Kiraci', '810123457'); const wht = (o: Partial<WhtInput>): ReturnType<typeof recordWht> => recordWht(c.db, c.userId, co, { ...W, ...o }, NOW); assert.throws(() => wht({}), E('NO_SETTINGS')); settings(c, co, { form: 'company' });
  assert.throws(() => wht({}), E('LEASE_REQUIRED')); assert.throws(() => addLease(c.db, c.userId, co, { name: 'Arta', taxId: '123', areaCenti: 80_00, monthlyCents: 400_00, from: '2026-01-01' }), E('BAD_TAX_ID'));
  const l = addLease(c.db, c.userId, co, { name: 'Arta Krasniqi', taxId: '1012345678', areaCenti: 80_50, monthlyCents: 400_00, from: '2026-01-01' }).id; const l2 = addLease(c.db, c.userId, co, { name: 'Depo', taxId: '810555444', areaCenti: 20_00, monthlyCents: 100_00, from: '2026-01-01' }).id;
  const r = wht({ leaseId: l }); assert.equal(r.tax, 36_00); assert.equal(r.net, 364_00); assert.equal(bal(c, co, '2340'), -36_00); assert.equal(bal(c, co, '5030'), 400_00); assert.equal(bal(c, co, '1020'), -364_00);
  const before = c.db.prepare('SELECT COUNT(*) AS n FROM journal_entries').get(); assert.throws(() => wht({ leaseId: l }), E('POSSIBLE_DUPLICATE', 409)); assert.throws(() => wht({ leaseId: l, expenseCode: '4010', acknowledgeDuplicate: true }), E('BAD_ACCOUNT')); assert.deepEqual(c.db.prepare('SELECT COUNT(*) AS n FROM journal_entries').get(), before); const r2 = wht({ leaseId: l, acknowledgeDuplicate: true });
  for (const [o, code] of [[{ kind: 'interest', payeeName: 'X Y', payeeTaxId: '1' }, 'BAD_TAX_ID'], [{ kind: 'interest', payeeName: 'X Y', payeeTaxId: '1012345679', rateBp: 500 }, 'TREATY'], [{ kind: 'nonresident', payeeName: 'X GmbH', payeeTaxId: 'DE123456', rateBp: 600 }, 'BAD_RATE'], [{ leaseId: l, date: '2027-02-01' }, 'BAD_DATE'], [{ leaseId: 999 }, 'NOT_FOUND']] as Array<[Partial<WhtInput>, string]>) assert.throws(() => wht(o), E(code), code);
  assert.equal(wht({ kind: 'special', payeeName: 'Ali Fermer', payeeTaxId: '1012345670' }).tax, 4_00); assert.equal(wht({ kind: 'nonresident', payeeName: 'X GmbH', payeeTaxId: 'DE123456', rateBp: 0, treaty: 'Almanya anlaşması, belge 12' }).tax, 0);
  const p = prepareTax(c.db, co, 'wht', '2026-12', NOW); assert.deepEqual(p.errors, []); assert.equal(p.rows.length, 3); const a = p.rows.find((x) => x.taxId === '1012345678')!; assert.equal(a.rent, 800_00); assert.equal(a.areaCenti, 80_50); assert.equal(p.payable, 76_00); assert.equal(p.due, '2027-01-15'); assert.ok(p.warnings.some((w) => /Depo/.test(w)));
  endLease(c.db, c.userId, co, l2, '2026-11-30'); assert.ok(!prepareTax(c.db, co, 'wht', '2026-12', NOW).warnings.some((w) => /Depo/.test(w))); assert.throws(() => endLease(c.db, c.userId, co, l2, '2026-12-30'), E('ENDED')); assert.equal(prepareTax(c.db, co, 'wht', '2026-11', NOW).needed, false); assert.ok(prepareTax(c.db, co, 'wht', '2026-12', '2026-12-20').errors.includes('Dönem henüz bitmedi'));
  await approveTax(c.db, c.userId, co, 'wht', '2026-12', p.hash, PW, NOW); const pay = payTax(c.db, c.userId, co, { kind: 'wht', period: '2026-12', date: '2027-01-09', amountCents: 76_00, moneyCode: '1020' }, NOW); assert.equal(bal(c, co, '2340'), 0);
  assert.throws(() => voidEntry(c.db, c.userId, co, r2.entryId, 'iki kez girildi'), E('WHT_PAID', 409)); voidEntry(c.db, c.userId, co, pay.entryId, 'iki kez girildi'); voidEntry(c.db, c.userId, co, r2.entryId, 'iki kez girildi'); assert.equal(listWht(c.db, co, '2026-12').length, 3); assert.equal(prepareTax(c.db, co, 'wht', '2026-12', NOW).payable, 40_00);
  const cert = certificates(c.db, co, 2026).find((x) => x.taxId === '1012345678')!; assert.equal(cert.gross, 400_00); assert.equal(cert.tax, 36_00); setPeriodLock(c.db, c.userId, co, '2026-12', true); assert.throws(() => wht({ leaseId: l, date: '2026-12-09', grossCents: 1_00 }), E('PERIOD_LOCKED'));
});
test('stopaj: faturası olan kirada satıcı borcu kapanır, KDV\'ye stopaj uygulanmaz', () => {
  const c = setup(); const co = mkCompany(c, 'Kiraci', '810123457'); settings(c, co); const l = addLease(c.db, c.userId, co, { name: 'Prona Shpk', taxId: '810555444', areaCenti: 80_00, monthlyCents: 1000_00, from: '2026-01-01' }).id; const o: WhtInput = { ...W, leaseId: l, grossCents: 1000_00, totalCents: 1180_00, invoiced: true };
  assert.throws(() => recordWht(c.db, c.userId, co, o, NOW), E('NO_OPEN_INVOICE', 409));
  approveInvoice(c.db, c.userId, co, { documentId: null, supplierName: 'Prona Shpk', supplierTaxId: '810555444', invoiceNo: 'K-12', date: '2026-12-01', lines: [{ description: 'Kira', netCents: 1000_00, vatPercent: 18 }], statedVatCents: 180_00, statedTotalCents: 1180_00, expenseAccountCode: '5030', vatTreatment: 'deductible' });
  const r = recordWht(c.db, c.userId, co, o, NOW); assert.equal(r.tax, 90_00); assert.equal(r.net, 1090_00); assert.equal(partyBalances(c.db, co, 'out', NOW)[0]?.balance, 0); assert.equal(bal(c, co, '2010'), 0); assert.equal(bal(c, co, '5030'), 1000_00);
  voidEntry(c.db, c.userId, co, r.entryId, 'yanlış hesap'); assert.equal(partyBalances(c.db, co, 'out', NOW)[0]?.balance, 1180_00);
});
test('dosya: Excel metni formül olmaz, WR sütunları ve tutarlar doğru', async () => {
  const c = setup(); const co = mkCompany(c, 'Kiraci', '810123457'); settings(c, co); const l = addLease(c.db, c.userId, co, { name: '=HYPERLINK("x")', taxId: '1012345678', areaCenti: 80_50, monthlyCents: 400_00, from: '2026-01-01' }).id; recordWht(c.db, c.userId, co, { ...W, leaseId: l }, NOW);
  const { id } = await approveTax(c.db, c.userId, co, 'wht', '2026-12', prepareTax(c.db, co, 'wht', '2026-12', NOW).hash, PW, NOW); const f = taxFile(c.db, co, id); assert.equal(f.name, 'burim-2026-12.xlsx'); const wb = new ExcelJS.Workbook(); await wb.xlsx.load(f.data as unknown as ArrayBuffer); const ws = wb.getWorksheet('WR')!;
  assert.equal(ws.getCell('A2').value, '1012345678'); assert.equal(ws.getCell('B2').value, '=HYPERLINK("x")'); assert.equal(ws.getCell('B2').type, ExcelJS.ValueType.String); assert.equal(ws.getCell('F2').value, 400); assert.equal(ws.getCell('I2').value, 80.5); assert.equal(ws.getCell('J2').value, 400); assert.equal(ws.getCell('K2').value, 36);
});

const emp = { firstName: 'Arta', lastName: 'Gashi', personalNo: '1012345678', birthDate: '1995-05-05', startDate: '2027-01-11', endDate: null as string | null, grossCents: 600_00, weeklyHours: 40, primary: true, pension: true, taxable: true };
test('EDI çalışan: eksik, bildirilecek, onaylı, kayıtlı, değişti, çıkış; denetimde kişisel bilgi yok', () => {
  const c = setup(); const co = mkCompany(c, 'Isveren', '810123457'); const id = saveEmployee(c.db, c.userId, co, null, emp, NOW).id; const s = (): ReturnType<typeof staffList>[number] => staffList(c.db, co, NOW).find((x) => x.id === id)!; const ok = (h = s().hash): unknown => approveStaff(c.db, c.userId, co, [{ id, hash: h }], PW, NOW);
  assert.equal(s().state, 'missing'); assert.equal(s().due, '2027-01-10'); assert.equal(s().late, false); assert.equal(staffList(c.db, co, '2027-01-11')[0]!.late, true); assert.throws(() => ok(), E('NOT_READY')); assert.throws(() => saveStaffInfo(c.db, c.userId, co, id, { education: 'x', profession: 'Berber', position: 'Berber' }), E('BAD_EDUCATION'));
  saveStaffInfo(c.db, c.userId, co, id, { education: 'secondary', profession: 'Gizli Meslek', position: 'Usta' }); assert.equal(s().state, 'todo'); assert.equal(overview(c.db, '2026-12', NOW).companies[0]!.edi.count, 1); assert.throws(() => ok('0'.repeat(64)), E('CHANGED')); assert.throws(() => approveStaff(c.db, c.userId, co, [{ id, hash: s().hash }], 'yanlis', NOW), E('BAD_PASSWORD'));
  ok(); assert.equal(s().state, 'approved'); recordTaxReceipt(c.db, c.userId, co, s().filingId!, '', '2027-01-09', NOW); assert.equal(s().state, 'done'); assert.equal(overview(c.db, '2026-12', NOW).companies[0]!.edi.count, 0);
  saveEmployee(c.db, c.userId, co, id, { ...emp, grossCents: 700_00 }, NOW); assert.equal(s().state, 'done', 'ücret EDI kaydında yok'); saveEmployee(c.db, c.userId, co, id, { ...emp, weeklyHours: 20 }, NOW); assert.equal(s().reason, 'change'); saveEmployee(c.db, c.userId, co, id, { ...emp, endDate: '2027-02-01' }, NOW); assert.equal(s().reason, 'end'); assert.equal(s().state, 'todo');
  const old = saveEmployee(c.db, c.userId, co, null, { ...emp, personalNo: '1012345679', startDate: '2020-01-01', endDate: '2026-06-01' }, NOW).id; const st = staffList(c.db, co, NOW).find((x) => x.id === old)!; assert.equal(st.state, 'notNeeded'); assert.doesNotMatch(JSON.stringify(c.db.prepare("SELECT * FROM audit_events WHERE type IN ('EMPLOYEE_EDI_INFO','STAFF_APPROVED')").all()), /Gizli|Arta|1012345678/);
});
test('yalıtım: başka firmanın sözleşmesi, onayı ve çalışanı görünmez', async () => {
  const c = setup(); const a = q4(c), b = mkCompany(c, 'Baska', '810999111'); settings(c, a); settings(c, b); const id = (await approveTax(c.db, c.userId, a, 'quarter', '2026-Q4', prepareTax(c.db, a, 'quarter', '2026-Q4', NOW).hash, PW, NOW)).id; const l = addLease(c.db, c.userId, a, { name: 'Arta K', taxId: '1012345678', areaCenti: 1, monthlyCents: 1, from: '2026-01-01' }).id; const e = saveEmployee(c.db, c.userId, a, null, emp, NOW).id;
  assert.throws(() => taxFile(c.db, b, id), E('NOT_FOUND', 404)); assert.throws(() => recordTaxReceipt(c.db, c.userId, b, id, 'U1234', '2027-01-09', NOW), E('NOT_FOUND')); assert.throws(() => recordWht(c.db, c.userId, b, { ...W, leaseId: l }, NOW), E('NOT_FOUND')); assert.throws(() => endLease(c.db, c.userId, b, l, '2026-12-01'), E('NOT_FOUND')); assert.throws(() => saveStaffInfo(c.db, c.userId, b, e, { education: 'primary', profession: 'aa', position: 'bb' }), E('NOT_FOUND')); assert.equal(staffList(c.db, b, NOW).length, 0); assert.throws(() => payTax(c.db, c.userId, b, { kind: 'quarter', period: '2026-Q4', date: '2027-01-09', amountCents: 1, moneyCode: '1020' }, NOW), E('NOT_APPROVED')); assert.throws(() => prepareTax(c.db, 999, 'quarter', '2026-Q4', NOW), E('NOT_FOUND'));
});
test('yaklaşan günler: ayarı olan firmada görünür; verilen ve ödenen çıkmaz; yıllık yalnız gerçek usulde', async () => {
  const c = setup(); const co = q4(c); assert.deepEqual(taxDue(c.db, co, '2026-12', NOW), []); settings(c, co); assert.deepEqual(taxDue(c.db, co, '2026-12', NOW), [{ kind: 'quarter', date: '2027-01-15', amount: null }]);
  const id = (await approveTax(c.db, c.userId, co, 'quarter', '2026-Q4', prepareTax(c.db, co, 'quarter', '2026-Q4', NOW).hash, PW, NOW)).id; assert.equal(taxDue(c.db, co, '2026-12', NOW)[0]?.amount, 90_00); const due = clientSummary(c.db, co, '2026-12', NOW).due as Array<{ kind: string }>; assert.ok(due.some((d) => d.kind === 'quarter'));
  payTax(c.db, c.userId, co, { kind: 'quarter', period: '2026-Q4', date: '2027-01-09', amountCents: 90_00, moneyCode: '1020' }, NOW); recordTaxReceipt(c.db, c.userId, co, id, 'U1234', '2027-01-09', NOW); assert.deepEqual(taxDue(c.db, co, '2026-12', NOW), []); settings(c, co, { regime: 'real' }); assert.deepEqual(taxDue(c.db, co, '2026-12', NOW).map((d) => d.kind), ['annual']);
});
