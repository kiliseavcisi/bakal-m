import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { setup, mkCompany } from './helpers.ts';
import { openDb } from '../src/db/db.ts';
import { SCHEMA } from '../src/db/schema.ts';
import { deductibleVat, deductionExpired, isAllowedRate, normalizeVatRule } from '../src/core/vat.ts';
import { approveInvoice, checkInvoice } from '../src/services/invoices.ts';
import type { InvoiceInput } from '../src/services/invoices.ts';
import { atkSummary, vatBookCsv, vatPurchaseBook } from '../src/services/reports.ts';
import { reconcileLedger, trialBalance } from '../src/services/ledger.ts';
import { addAccount, classifyAccount, listAccounts } from '../src/services/accounts.ts';

let k = 0;
const inv = (over: Partial<InvoiceInput> = {}): InvoiceInput => ({ supplierName: 'S', supplierTaxId: '810999888', invoiceNo: `K-${++k}`, date: '2026-12-01', lines: [{ description: 'x', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, acknowledgePossibleDuplicate: true, ...over });

test('oranlar: 1.9.2015 sınırı; yalnız 0/8/18', () => {
  assert.equal(isAllowedRate(18, '2015-09-01'), true);
  assert.equal(isAllowedRate(18, '2015-08-31'), false);
  assert.equal(isAllowedRate(16, '2026-12-01'), false);
});

test('indirim kuralı: bilinmeyen değer şüpheli sayılır; car50 tek cent aşağı yuvarlanır', () => {
  assert.equal(normalizeVatRule('x'), 'suspect');
  assert.equal(normalizeVatRule(undefined), 'suspect');
  assert.equal(deductibleVat(1801, 'car50'), 900);
  assert.equal(deductibleVat(1801, 'none'), 0);
  assert.equal(deductibleVat(1801, 'suspect'), 0);
  assert.equal(deductibleVat(1801, 'deductible'), 1801);
});

test('süre sınırı: izleyen yılın sonuna kadar; sonra yalnız indirilemez/şüpheli kaydedilir', () => {
  assert.equal(deductionExpired('2024-01-01', '2025-12-31'), false);
  assert.equal(deductionExpired('2024-12-31', '2026-01-01'), true);
  const c = setup(); const co = mkCompany(c, 'A');
  const has = (t: string) => checkInvoice(c.db, co, inv({ date: '2024-05-01', vatTreatment: t }), '2026-12-29').issues.some((i) => i.code === 'DEDUCTION_EXPIRED');
  assert.deepEqual(['deductible', 'car50', 'none', 'suspect'].map(has), [true, true, false, false]);
});

test('fiş: indirilemeyen KDV gidere yazılır, defter dengeli kalır; ATK özeti şüpheliyi dışarıda bırakır', () => {
  const c = setup(); const co = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, co, inv({ vatTreatment: 'deductible' }));
  approveInvoice(c.db, c.userId, co, inv({ vatTreatment: 'car50', lines: [{ description: 'yakıt', netCents: 10005, vatPercent: 18 }], statedVatCents: 1801, statedTotalCents: 11806 }));
  approveInvoice(c.db, c.userId, co, inv({ vatTreatment: 'none' }));
  approveInvoice(c.db, c.userId, co, inv({ vatTreatment: 'deductible', lines: [{ description: 'un', netCents: 5000, vatPercent: 8 }, { description: 'muaf', netCents: 700, vatPercent: 0 }], statedVatCents: 400, statedTotalCents: 6100 }));
  const tb = trialBalance(c.db, co); const bal = (code: string) => tb.rows.find((r) => r.code === code)?.balance ?? 0;
  assert.equal(bal('1810'), 1800 + 900 + 400);
  assert.equal(bal('5020'), 10000 + 10005 + 901 + 11800 + 5700);
  assert.equal(bal('1820'), 0);
  assert.ok(tb.balanced && reconcileLedger(c.db, co).ok);
  const a = atkSummary(c.db, co, '2026-12');
  assert.deepEqual(a.boxes, { '31': 700, '32': 0, '34': 0, '47': 0, '49': 0, '33': 5003 + 10000, '43': 10000 + 5002, '45': 5000, '53': 0, '55': 0, K1: 2700, K2: 400, '67': 3100 });
  assert.equal(a.ready, true);
  approveInvoice(c.db, c.userId, co, inv());
  const b = atkSummary(c.db, co, '2026-12');
  assert.deepEqual(b.boxes, a.boxes);
  assert.deepEqual([b.ready, b.undecided], [false, 1]);
  const t = vatPurchaseBook(c.db, co, '2026-12').totals;
  assert.equal(t.deductibleVat, 3100); assert.equal(t.suspectVat, 1800);
  assert.equal((t.deductibleVat as number) + (t.suspectVat as number) + (t.costVat as number), t.statedVat);
  assert.match(vatBookCsv(c.db, co, '2026-12'), /%50 \(araç\)/);
});

test('geçiş: eski veritabanındaki faturalar aynı yorumlanır', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'gecis-')), 'm.db');
  const old = new DatabaseSync(p);
  old.exec(SCHEMA);
  old.exec("INSERT INTO users (id,email,name,pw_salt,pw_hash,created_at) VALUES (1,'a@b.c','A','x','y','t')");
  old.exec("INSERT INTO companies (id,name,name_norm,created_by,created_at) VALUES (1,'A','a',1,'t')");
  old.exec("INSERT INTO accounts (id,company_id,code,name,type,source) VALUES (1,1,'5020','G','expense','plan')");
  old.exec("INSERT INTO journal_entries (id,company_id,fiscal_year,entry_no,entry_date,period,description,source_type,line_count,total_debit,total_credit,created_by,created_at) VALUES (1,1,2026,1,'2026-12-01','2026-12','d','x',2,118,118,1,'t')");
  for (const [n, t] of [[1, 'deductible'], [2, 'suspect']] as const) old.exec(`INSERT INTO invoices (id,company_id,entry_id,supplier_name,supplier_key,invoice_no,invoice_no_norm,invoice_date,period,net_cents,vat_cents,total_cents,expense_account_id,vat_treatment,rules_version,created_by,created_at) VALUES (${n},1,1,'S','s','${n}','${n}','2026-12-01','2026-12',100,18,118,1,'${t}','eski',1,'t')`);
  old.close();
  const db = openDb(p);
  const r = vatPurchaseBook(db, 1, '2026-12').rows.map((x) => [x.treatment, x.deductible]);
  assert.deepEqual(r, [['deductible', 18], ['suspect', 0]]);
  db.close(); openDb(p).close(); // ikinci açılış da sorunsuz
});

test('hesap planı: ekleme, tekrar, geçersiz tür; sınıflandırma bir kez ve yalnız kendi firması', () => {
  const c = setup(); const co = mkCompany(c, 'A'); const other = mkCompany(c, 'B');
  addAccount(c.db, c.userId, co, '5045', 'Yakıt', 'expense');
  approveInvoice(c.db, c.userId, co, inv({ expenseAccountCode: '5045' }));
  assert.throws(() => addAccount(c.db, c.userId, co, '5045', 'Yine', 'expense'), /zaten var/);
  assert.throws(() => addAccount(c.db, c.userId, co, '50a', 'X', 'expense'), /rakam/);
  assert.throws(() => addAccount(c.db, c.userId, co, '5050', 'X', 'unclassified'), /türü/);
  const id = Number(c.db.prepare("INSERT INTO accounts (company_id, code, name, type, source) VALUES (?,'7000','E','unclassified','import')").run(co).lastInsertRowid);
  assert.throws(() => classifyAccount(c.db, c.userId, other, id, 'expense'), /bulunamadı/);
  classifyAccount(c.db, c.userId, co, id, 'income');
  assert.throws(() => classifyAccount(c.db, c.userId, co, id, 'expense'), /zaten/);
  assert.ok((listAccounts(c.db, co) as Array<{ code: string; type: string }>).some((a) => a.code === '7000' && a.type === 'income'));
});
