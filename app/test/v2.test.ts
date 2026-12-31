import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setup, mkCompany, mkSession, jpeg } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { openDb, once, tx } from '../src/db/db.ts';
import { splitGross } from '../src/core/vat.ts';
import { addMonths, filingDue, workingPeriod } from '../src/core/dates.ts';
import { approveInvoice, invoiceAsInput, supplierSuggestion } from '../src/services/invoices.ts';
import type { InvoiceInput } from '../src/services/invoices.ts';
import { createSale, salesBookCsv } from '../src/services/sales.ts';
import type { SaleInput } from '../src/services/sales.ts';
import { partyBalances, recordPayment } from '../src/services/payments.ts';
import { changeVatRule, postManual, voidEntry } from '../src/services/corrections.ts';
import { companyStatus, overview, setNoSales, vatReturn } from '../src/services/closing.ts';
import { accountStatement, balanceSheet, plCsv, profitLoss } from '../src/services/statements.ts';
import { reconcileLedger, setPeriodLock, trialBalance } from '../src/services/ledger.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { currentStatus, listDocuments, uploadDocument } from '../src/services/documents.ts';
import { vatPurchaseBook } from '../src/services/reports.ts';
import { searchInvoices } from '../src/services/archive.ts';
import { createCompany, updateCompany } from '../src/services/companies.ts';
import { createRequests, listRequests } from '../src/services/requests.ts';
import { ReadQueue } from '../src/services/reader.ts';

const T = '2026-12-29';
const inv = (o: Partial<InvoiceInput> = {}): InvoiceInput => ({ supplierName: 'Satici A', supplierTaxId: '811111111', invoiceNo: 'A-1', date: '2026-12-05', lines: [{ description: 'x', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, vatTreatment: 'deductible', ...o });
const sale = (o: Partial<SaleInput> = {}): SaleInput => ({ kind: 'invoice', customerName: 'Musteri B', customerTaxId: '812222222', docNo: 'S-1', date: '2026-12-06', priceMode: 'net', lines: [{ description: 'y', amountCents: 50000, vatPercent: 18 }], ...o });
const bal = (c: Ctx, co: number, code: string): number => trialBalance(c.db, co).rows.find((r) => r.code === code)?.balance ?? 0;
const code = (k: string) => (e: unknown): boolean => (e as { code?: string }).code === k;
const healthy = (c: Ctx, co: number): void => { assert.deepEqual(reconcileLedger(c.db, co).problems, []); assert.ok(verifyAuditChain(c.db, co).ok); assert.ok(trialBalance(c.db, co).balanced); };

test('brüt: KDV dahil tutar bölünür, toplam korunur, geri hesap 1 cent içinde (rastgele)', () => {
  assert.deepEqual(splitGross(11800, 18), { net: 10000, vat: 1800 });
  assert.deepEqual(splitGross(10800, 8), { net: 10000, vat: 800 });
  assert.deepEqual(splitGross(500, 0), { net: 500, vat: 0 });
  for (let k = 0; k < 3000; k++) {
    const g = 1 + Math.floor(Math.random() * 9_999_999); const p = [8, 18][k % 2] as number;
    const r = splitGross(g, p);
    assert.equal(r.net + r.vat, g);
    assert.ok(Math.abs(r.vat * (100 + p) - g * p) * 2 <= 100 + p, `${g} %${p}`);
  }
});

test('satış: fiş, KDV kutuları, ödenecek KDV; Z raporu KDV dahil ve kasaya', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  approveInvoice(c.db, c.userId, co, inv());
  createSale(c.db, c.userId, co, sale(), T);
  createSale(c.db, c.userId, co, sale({ kind: 'daily', customerName: '', customerTaxId: '', docNo: 'Z1', priceMode: 'gross', paidAccountCode: '1010', lines: [{ description: '', amountCents: 11800, vatPercent: 18 }, { description: '', amountCents: 10800, vatPercent: 8 }] }), T);
  assert.equal(bal(c, co, '1200'), 59000); assert.equal(bal(c, co, '1010'), 22600); assert.equal(bal(c, co, '2210'), -(9000 + 1800 + 800)); assert.equal(bal(c, co, '4010'), -70000);
  const v = vatReturn(c.db, co, '2026-12');
  assert.equal(v.sales['12'], 60000); assert.equal(v.sales['14'], 10000); assert.equal(v.outputVat, 11600); assert.equal(v.inputVat, 1800); assert.equal(v.payable, 9800); assert.equal(v.rounding, 0);
  assert.match(salesBookCsv(c.db, co, '2026-12'), /06\.12\.2026;Z1;;1;/);
  healthy(c, co);
});

test('satış reddi: neden yok, mükellef değil, gelecek tarih, mükerrer; kayıt yazılmaz', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const no = createCompany(c.db, c.userId, { name: 'K', taxId: '', vat: false, address: '', email: '', phone: '' });
  assert.throws(() => createSale(c.db, c.userId, co, sale({ lines: [{ description: '', amountCents: 100, vatPercent: 0 }] }), T), code('ZERO_REASON'));
  assert.throws(() => createSale(c.db, c.userId, no, sale(), T), code('NOT_VAT_REGISTERED'));
  assert.throws(() => approveInvoice(c.db, c.userId, no, inv()), /mükellefi değil/);
  approveInvoice(c.db, c.userId, no, inv({ vatTreatment: 'none' }));
  assert.throws(() => createSale(c.db, c.userId, co, sale({ date: '2026-12-30' }), T), code('FUTURE_DATE'));
  assert.throws(() => createSale(c.db, c.userId, co, sale({ lines: [{ description: '', amountCents: 100, vatPercent: 16 }] }), T), code('BAD_RATE'));
  assert.equal(trialBalance(c.db, co).rows.length, 0);
  createSale(c.db, c.userId, co, sale(), T);
  assert.throws(() => createSale(c.db, c.userId, co, sale({ docNo: 's 1' }), T), code('DUPLICATE_SALE'));
  assert.throws(() => createSale(c.db, c.userId, co, sale({ docNo: 'S-2' }), T), code('POSSIBLE_DUPLICATE'));
  createSale(c.db, c.userId, co, sale({ docNo: 'S-2', acknowledgePossibleDuplicate: true }), T);
});

test('iade kutuları: alış iadesi satış 16, satış iadesi alış 53; fişler ters yönde', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  approveInvoice(c.db, c.userId, co, inv());
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'I-1', kind: 'credit_note', lines: [{ description: 'iade', netCents: 2000, vatPercent: 18 }], statedVatCents: 360, statedTotalCents: 2360 }));
  createSale(c.db, c.userId, co, sale(), T);
  createSale(c.db, c.userId, co, sale({ kind: 'credit_note', docNo: 'SI-1', lines: [{ description: '', amountCents: 5000, vatPercent: 18 }] }), T);
  const v = vatReturn(c.db, co, '2026-12');
  assert.equal(v.purchases['43'], 10000); assert.equal(v.sales['16'], 2000); assert.equal(v.purchases['53'], 5000); assert.equal(v.sales['12'], 50000);
  assert.equal(v.outputVat, 9360); assert.equal(v.inputVat, 2700); assert.equal(v.payable, 6660); assert.equal(v.rounding, 0);
  assert.equal(bal(c, co, '1810'), 1440); assert.equal(bal(c, co, '2010'), -9440); assert.equal(bal(c, co, '1200'), 53100);
  healthy(c, co);
});

test('iptal: ters kayıt, KDV defteri/cari/arşiv, belge geri döner, aynı no yeniden girilir ama iki kez girilemez', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const { documentId } = uploadDocument(c.db, c.dir, co, mkSession(c, co), jpeg(1), null);
  const a = approveInvoice(c.db, c.userId, co, inv({ documentId }));
  assert.throws(() => voidEntry(c.db, c.userId, co, a.entryId, ''), code('REASON_REQUIRED'));
  assert.throws(() => voidEntry(c.db, c.userId, mkCompany(c, 'Baska'), a.entryId, 'yanlış'), code('NOT_FOUND'));
  const r = voidEntry(c.db, c.userId, co, a.entryId, 'tutar yanlış');
  assert.equal(r.documentId, documentId); assert.equal(currentStatus(c.db, documentId), 'INCELEMEDE');
  assert.equal(vatPurchaseBook(c.db, co, '2026-12').rows.length, 0); assert.equal(partyBalances(c.db, co, 'out', T).length, 0); assert.equal(bal(c, co, '2010'), 0);
  assert.equal(searchInvoices(c.db, co, {}).rows[0]?.void, 1);
  assert.equal(listDocuments(c.db, co)[0]?.invoiceId, null);
  assert.throws(() => voidEntry(c.db, c.userId, co, a.entryId, 'tekrar'), code('ALREADY_REVERSED'));
  const rev = c.db.prepare('SELECT id FROM journal_entries WHERE reverses_entry_id = ?').get(a.entryId) as { id: number };
  assert.throws(() => voidEntry(c.db, c.userId, co, rev.id, 'ters'), code('NOT_REVERSIBLE'));
  approveInvoice(c.db, c.userId, co, inv({ documentId }));
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv()), /Mükerrer/);
  // Servis atlansa bile veritabanı engeller
  assert.throws(() => c.db.exec(`INSERT INTO invoices (company_id, entry_id, supplier_name, supplier_key, invoice_no, invoice_no_norm, invoice_date, period, net_cents, vat_cents, total_cents, expense_account_id, rules_version, created_by, created_at) SELECT company_id, entry_id, supplier_name, supplier_key, invoice_no, invoice_no_norm, invoice_date, period, net_cents, vat_cents, total_cents, expense_account_id, rules_version, created_by, created_at FROM invoices ORDER BY id DESC LIMIT 1`), /duplicate invoice/);
  healthy(c, co);
});

test('kilit: kilitli dönemde iptal ve KDV kararı değişmez, hiçbir şey yazılmaz', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const a = approveInvoice(c.db, c.userId, co, inv({ vatTreatment: 'suspect' }));
  setPeriodLock(c.db, c.userId, co, '2026-12', true);
  assert.throws(() => voidEntry(c.db, c.userId, co, a.entryId, 'deneme'), code('PERIOD_LOCKED'));
  assert.throws(() => changeVatRule(c.db, c.userId, co, a.invoiceId, 'deductible'), code('PERIOD_LOCKED'));
  setPeriodLock(c.db, c.userId, co, '2026-12', false);
  const n = changeVatRule(c.db, c.userId, co, a.invoiceId, 'deductible');
  assert.equal(invoiceAsInput(c.db, co, n.invoiceId).vatTreatment, 'deductible');
  assert.equal(bal(c, co, '1820'), 0); assert.equal(bal(c, co, '1810'), 1800); assert.equal(vatPurchaseBook(c.db, co, '2026-12').rows.length, 1);
  assert.throws(() => changeVatRule(c.db, c.userId, co, n.invoiceId, 'deductible'), code('SAME_RULE'));
  healthy(c, co);
});

test('KDV kararı değiştirmede hata olursa iptal de geri alınır', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const a = approveInvoice(c.db, c.userId, co, inv({ date: '2024-05-05', vatTreatment: 'suspect' }));
  assert.throws(() => changeVatRule(c.db, c.userId, co, a.invoiceId, 'deductible'), code('INVOICE_INVALID')); // indirim süresi geçmiş
  assert.equal(vatPurchaseBook(c.db, co, '2024-05').rows.length, 1); healthy(c, co);
});

test('ödeme: bakiye, yaşlandırma, avans onayı, peşin fatura cariye girmez', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  approveInvoice(c.db, c.userId, co, inv({ date: '2026-09-01' }));
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A-2' }));
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A-3', supplierTaxId: '813333333', paidAccountCode: '1010' }));
  const b = partyBalances(c.db, co, 'out', T);
  assert.equal(b.length, 1); assert.equal(b[0]?.balance, 23600); assert.deepEqual(b[0]?.aging, [11800, 0, 0, 11800]);
  const pay = { direction: 'out' as const, partyKey: b[0]?.key ?? '', date: '2026-12-10', amountCents: 15000, accountCode: '1020', note: '' };
  const r = recordPayment(c.db, c.userId, co, pay, T);
  assert.equal(r.remaining, 8600); assert.deepEqual(partyBalances(c.db, co, 'out', T)[0]?.aging, [8600, 0, 0, 0]);
  assert.throws(() => recordPayment(c.db, c.userId, co, pay, T), code('ADVANCE'));
  assert.throws(() => recordPayment(c.db, c.userId, co, { ...pay, amountCents: 100, accountCode: '1810' }, T), code('BAD_ACCOUNT'));
  assert.throws(() => recordPayment(c.db, c.userId, co, { ...pay, partyKey: 'yok' }, T), code('NO_PARTY'));
  recordPayment(c.db, c.userId, co, { ...pay, acknowledgeAdvance: true }, T);
  assert.equal(partyBalances(c.db, co, 'out', T)[0]?.balance, -6400); assert.equal(bal(c, co, '2010'), 6400);
  voidEntry(c.db, c.userId, co, r.entryId, 'yanlış ödeme');
  assert.equal(partyBalances(c.db, co, 'out', T)[0]?.balance, 8600); healthy(c, co);
});

test('elle fiş: dengesiz/yabancı hesap red; KDV hesabına dokunursa beyana girmez, uyarı sayılır', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  assert.throws(() => postManual(c.db, c.userId, co, T, 'deneme', [{ code: '1010', debitCents: 5, creditCents: 0 }, { code: '3010', debitCents: 0, creditCents: 4 }], T), code('BAD_ENTRY'));
  assert.throws(() => postManual(c.db, c.userId, co, T, 'deneme', [{ code: '9999', debitCents: 5, creditCents: 0 }, { code: '3010', debitCents: 0, creditCents: 5 }], T), code('BAD_ACCOUNT'));
  const e = postManual(c.db, c.userId, co, T, 'KDV ödemesi', [{ code: '2210', debitCents: 500, creditCents: 0 }, { code: '1010', debitCents: 0, creditCents: 500 }], T);
  const v = vatReturn(c.db, co, '2026-12'); assert.equal(v.payable, 0); assert.equal(v.manualVatEntries, 1);
  voidEntry(c.db, c.userId, co, e.entryId, 'geri'); assert.equal(vatReturn(c.db, co, '2026-12').manualVatEntries, 0); healthy(c, co);
});

test('raporlar: kâr/zarar, bilanço eşitliği, hesap ekstresi, eksi tutar CSV\'de sayı kalır', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  approveInvoice(c.db, c.userId, co, inv()); createSale(c.db, c.userId, co, sale(), T);
  createSale(c.db, c.userId, co, sale({ kind: 'credit_note', docNo: 'X', lines: [{ description: '', amountCents: 45000, vatPercent: 18 }] }), T);
  const p = profitLoss(c.db, co, '2026-12-01', '2026-12-31'); assert.equal(p.totalIncome, 5000); assert.equal(p.result, -5000);
  assert.match(plCsv(c.db, co, '2026-12-01', '2026-12-31'), /Sonuç;;;"-50,00"/);
  const b = balanceSheet(c.db, co, '2026-12-31'); assert.ok(b.balanced); assert.equal(b.result, -5000); assert.equal(b.totalAssets, b.totalLiabEquity);
  assert.ok(balanceSheet(c.db, co, '2026-12-05').balanced);
  const id = (c.db.prepare("SELECT id FROM accounts WHERE company_id = ? AND code = '1200'").get(co) as { id: number }).id;
  const s = accountStatement(c.db, co, id, '2026-12-01', '2026-12-31'); assert.equal(s.rows.length, 2); assert.equal(s.closing, 5900);
  assert.throws(() => accountStatement(c.db, mkCompany(c, 'G'), id, '2026-12-01', '2026-12-31'), code('NOT_FOUND'));
  assert.throws(() => profitLoss(c.db, co, '2026-12-31', '2026-12-01'), code('BAD_RANGE'));
});

test('dönem ve son gün: ayın 20si sınırı, yıl dönümü, mükellef olmayan çeyrek', () => {
  assert.equal(workingPeriod('2027-01-20'), '2026-12'); assert.equal(workingPeriod('2027-01-21'), '2027-01'); assert.equal(addMonths('2026-01', -1), '2025-12');
  assert.equal(filingDue('2026-12', true), '2027-01-20');
  assert.deepEqual(['2026-10', '2026-11', '2026-12', '2026-01'].map((p) => filingDue(p, false)), ['2027-01-15', '2027-01-15', '2027-01-15', '2026-04-15']);
});

test('kapanış: adımlar, satış yok işareti, açılış ekranı sırası, önceki dönem alacağı düşülmez', () => {
  const c = setup(); const co = mkCompany(c, 'A'); const co2 = mkCompany(c, 'B');
  uploadDocument(c.db, c.dir, co2, mkSession(c, co2), jpeg(1), null); uploadDocument(c.db, c.dir, co, mkSession(c, co), jpeg(2), null);
  approveInvoice(c.db, c.userId, co, inv({ date: '2026-11-05', documentId: null }));
  const a = approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'S1', vatTreatment: 'suspect' }));
  const s = companyStatus(c.db, co, '2026-12', T);
  assert.deepEqual(s.steps.map((x) => [x.key, x.done]), [['docs', false], ['requests', true], ['vat', false], ['sales', false], ['lock', false]]);
  assert.equal(s.daysLeft, 22);
  assert.equal(vatReturn(c.db, co, '2026-12').prevCredit, 1800); assert.equal(vatReturn(c.db, co, '2026-12').payable, 0);
  changeVatRule(c.db, c.userId, co, a.invoiceId, 'none'); setNoSales(c.db, c.userId, co, '2026-12', true);
  assert.equal(companyStatus(c.db, co, '2026-12', T).percent, 60);
  createSale(c.db, c.userId, co2, sale(), T); assert.throws(() => setNoSales(c.db, c.userId, co2, '2026-12', true), code('HAS_SALES'));
  const o = overview(c.db, undefined, T); assert.equal(o.period, '2026-12'); assert.deepEqual(o.queue.map((q) => q.company), ['B', 'A']);
});

test('istek anahtarı: aynı anahtar bir kez yazar; hata anahtarı tüketmez; iç içe işlem birlikte geri alınır', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const go = () => once(c.db, c.userId, 'anahtar-0001', () => createSale(c.db, c.userId, co, sale(), T));
  assert.deepEqual(go(), go()); assert.equal((c.db.prepare('SELECT COUNT(*) n FROM sales').get() as { n: number }).n, 1);
  assert.throws(() => once(c.db, c.userId, 'anahtar-0002', () => createSale(c.db, c.userId, co, sale({ date: 'x' }), T)));
  once(c.db, c.userId, 'anahtar-0002', () => createSale(c.db, c.userId, co, sale({ docNo: 'N2', date: '2026-12-07' }), T));
  assert.throws(() => once(c.db, c.userId, 'kısa', () => 1), code('BAD_KEY'));
  assert.throws(() => tx(c.db, () => { createSale(c.db, c.userId, co, sale({ docNo: 'N3', date: '2026-12-08' }), T); throw new Error('dış'); }), /dış/);
  assert.equal((c.db.prepare('SELECT COUNT(*) n FROM sales').get() as { n: number }).n, 2); healthy(c, co);
});

test('hesap çakışması: 2210 başka türdeyse satış yazılmaz', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  c.db.prepare("UPDATE accounts SET type = 'expense' WHERE company_id = ? AND code = '2210'").run(co);
  assert.throws(() => createSale(c.db, c.userId, co, sale(), T), code('ACCOUNT_CONFLICT'));
  assert.equal(trialBalance(c.db, co).rows.length, 0);
});

test('geçiş: eski veritabanında kesin indeks kalkar, iptal+yeniden giriş çalışır', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'muh-')), 'a.db');
  openDb(p).close();
  const old = new DatabaseSync(p);
  old.exec("DROP TRIGGER inv_unique; CREATE UNIQUE INDEX ux_invoice_key ON invoices(company_id, supplier_key, invoice_no_norm) WHERE invoice_no_norm <> ''"); old.close();
  const db = openDb(p);
  const names = (db.prepare("SELECT name FROM sqlite_master WHERE name IN ('ux_invoice_key','inv_unique')").all() as Array<{ name: string }>).map((x) => x.name);
  assert.deepEqual(names, ['inv_unique']);
});

test('firma düzenleme ve toplu talep: çakışan no red, hepsi ya da hiçbiri', () => {
  const c = setup(); const a = mkCompany(c, 'A', '810000001'); const b = mkCompany(c, 'B', '810000002');
  const d = { name: 'A Yeni', taxId: '810000001', vat: false, address: 'Prizren', email: '', phone: '' };
  updateCompany(c.db, c.userId, a, d);
  assert.throws(() => updateCompany(c.db, c.userId, a, { ...d, taxId: '810000002' }), code('TAXID_EXISTS'));
  assert.ok(verifyAuditChain(c.db, a).ok);
  assert.throws(() => createRequests(c.db, c.userId, [a, b, 999], 'Banka ekstresi', '', null), code('NOT_FOUND'));
  assert.equal(listRequests(c.db, a).length, 0);
  assert.equal(createRequests(c.db, c.userId, [a, b, a], 'Banka ekstresi', '', '2027-01-10'), 2);
  assert.throws(() => createRequests(c.db, c.userId, Array.from({ length: 501 }, (_, i) => i + 1), 'Banka', '', null), code('BAD_COUNT'));
});

test('satıcı önerisi iptal edilen kaydı kullanmaz', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  approveInvoice(c.db, c.userId, co, inv({ expenseAccountCode: '5010' }));
  const x = approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A-9', expenseAccountCode: '5030', acknowledgePossibleDuplicate: true }));
  assert.equal(supplierSuggestion(c.db, co, 'başka yazım', '811111111')?.expenseAccountCode, '5030');
  voidEntry(c.db, c.userId, co, x.entryId, 'yanlış'); assert.equal(supplierSuggestion(c.db, co, '', '811111111')?.expenseAccountCode, '5010');
  assert.equal(supplierSuggestion(c.db, co, '', ''), null);
});

test('okuma sırası: tek tek çalışır, hata sonrakini durdurmaz, tavanı aşmaz', async () => {
  const q = new ReadQueue(3); const log: number[] = []; let now = 0, max = 0;
  const job = (n: number) => async () => { now++; max = Math.max(max, now); await new Promise((r) => setTimeout(r, 5)); now--; if (n === 1) throw new Error('bozuk'); log.push(n); };
  assert.deepEqual([1, 2, 3, 4].map((n) => q.add(job(n))), [true, true, true, false]);
  await new Promise((r) => setTimeout(r, 60));
  assert.deepEqual(log, [2, 3]); assert.equal(max, 1); assert.equal(q.size, 0);
});
