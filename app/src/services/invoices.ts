import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { normalizeInvoiceNo, supplierKey } from '../core/keys.ts';
import { assertCents } from '../core/money.ts';
import { RULES_VERSION, deductibleVat, deductionExpired, normalizeVatRule, validateInvoiceTotals, vatFromNet } from '../core/vat.ts';
import type { InvoiceLineInput, Issue } from '../core/vat.ts';
import { ACCOUNT_CODES } from '../core/ledger.ts';
import { appendAudit } from './audit.ts';
import { addEvent, currentStatus } from './documents.ts';
import { accountByCode, postEntry } from './ledger.ts';

export interface InvoiceInput {
  documentId?: number | null;
  supplierName: string;
  supplierTaxId: string;
  invoiceNo: string;
  date: string;
  lines: InvoiceLineInput[];
  statedVatCents: number;
  statedTotalCents: number;
  expenseAccountCode?: string;
  acknowledgePossibleDuplicate?: boolean;
  vatTreatment?: string; // VatRule: 'suspect' (varsayılan) | 'deductible' | 'car50' | 'none'
}

export interface InvoiceCheck {
  issues: Issue[];
  duplicate: { invoiceId: number; hard: boolean } | null;
}

/** Yan etkisiz kontrol (arayüz canlı doğrulama için). */
export function checkInvoice(db: DB, companyId: number, i: InvoiceInput, today = todayLocalDate()): InvoiceCheck {
  const issues: Issue[] = [];
  if (i.supplierName.trim() === '' || i.supplierName.length > 200) issues.push({ level: 'error', code: 'SUPPLIER', message: 'Satıcı ünvanı gerekli (≤200)' });
  if (i.invoiceNo.length > 40) issues.push({ level: 'error', code: 'INVNO_LEN', message: 'Fatura no çok uzun' });
  if (!isValidDate(i.date)) issues.push({ level: 'error', code: 'BAD_DATE', message: 'Fatura tarihi geçersiz' });
  else if (i.date > today) issues.push({ level: 'error', code: 'FUTURE_DATE', message: 'Fatura tarihi gelecekte olamaz' });
  if (i.lines.length > 100) issues.push({ level: 'error', code: 'TOO_MANY_LINES', message: 'En fazla 100 kalem' });
  if (!Number.isSafeInteger(i.statedTotalCents) || i.statedTotalCents <= 0) issues.push({ level: 'error', code: 'NONPOSITIVE', message: 'Toplam pozitif olmalı (iade/kredi notu V2)' });
  for (const [k, l] of i.lines.entries()) if (!Number.isSafeInteger(l.netCents) || l.netCents <= 0) issues.push({ level: 'error', code: 'LINE_NONPOSITIVE', message: `Kalem ${k + 1}: net pozitif olmalı` });
  if (issues.some((x) => x.level === 'error')) return { issues, duplicate: null };
  const t = validateInvoiceTotals({ date: i.date, lines: i.lines, statedVatCents: i.statedVatCents, statedTotalCents: i.statedTotalCents });
  issues.push(...t.issues);
  const rule = normalizeVatRule(i.vatTreatment);
  if ((rule === 'deductible' || rule === 'car50') && i.statedVatCents > 0 && deductionExpired(i.date, today)) {
    issues.push({ level: 'error', code: 'DEDUCTION_EXPIRED', message: `KDV indirim süresi geçmiş (${i.date.slice(0, 4)} faturası en geç ${Number(i.date.slice(0, 4)) + 1} sonunda indirilebilirdi); "İndirilemez" seçin` });
  }
  const key = supplierKey(i.supplierTaxId, i.supplierName);
  const no = normalizeInvoiceNo(i.invoiceNo);
  let duplicate: InvoiceCheck['duplicate'] = null;
  if (no !== '') {
    const hit = db.prepare('SELECT id FROM invoices WHERE company_id = ? AND supplier_key = ? AND invoice_no_norm = ?').get(companyId, key, no) as { id: number } | undefined;
    if (hit) {
      duplicate = { invoiceId: hit.id, hard: true };
      issues.push({ level: 'error', code: 'DUPLICATE_INVOICE', message: `Mükerrer fatura: aynı satıcı ve fatura no (kayıt #${hit.id})` });
    } else {
      // İçerik mükerrer: OCR numarayı yanlış okursa sert anahtar atlanır → aynı satıcı+tarih+toplam
      const sim = db.prepare('SELECT id FROM invoices WHERE company_id = ? AND supplier_key = ? AND total_cents = ? AND invoice_date = ?').get(companyId, key, i.statedTotalCents, i.date) as { id: number } | undefined;
      if (sim) {
        duplicate = { invoiceId: sim.id, hard: false };
        issues.push({ level: i.acknowledgePossibleDuplicate ? 'warning' : 'error', code: 'SIMILAR_INVOICE', message: `Benzer fatura: aynı satıcı/tarih/tutarda başka numaralı kayıt var (#${sim.id}); farklı bir fatura olduğundan eminseniz bilinçli onay verin` });
      }
    }
  } else {
    const hit = db.prepare('SELECT id FROM invoices WHERE company_id = ? AND supplier_key = ? AND total_cents = ? AND invoice_date = ?').get(companyId, key, i.statedTotalCents, i.date) as { id: number } | undefined;
    if (hit) {
      duplicate = { invoiceId: hit.id, hard: false };
      issues.push({ level: i.acknowledgePossibleDuplicate ? 'warning' : 'error', code: 'POSSIBLE_DUPLICATE', message: `Numarasız fatura: aynı satıcı/tarih/tutarda kayıt var (#${hit.id}); onaylamak için bilinçli onay gerekir` });
    }
  }
  return { issues, duplicate };
}

export function approveInvoice(db: DB, userId: number, companyId: number, i: InvoiceInput): { invoiceId: number; entryId: number; entryNo: number } {
  return tx(db, () => {
    const co = db.prepare('SELECT id FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId);
    if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    let docId: number | null = null;
    if (i.documentId !== undefined && i.documentId !== null) {
      const d = db.prepare('SELECT id FROM documents WHERE id = ? AND company_id = ?').get(i.documentId, companyId);
      if (!d) throw new AppError(404, 'NOT_FOUND', 'Belge bulunamadı');
      const st = currentStatus(db, i.documentId);
      if (st !== 'INCELEMEDE') throw new AppError(409, 'BAD_STATE', `Belge onaya uygun değil (${st})`);
      docId = i.documentId;
    }
    const chk = checkInvoice(db, companyId, i);
    const errs = chk.issues.filter((x) => x.level === 'error');
    if (errs.length) throw new AppError(422, 'INVOICE_INVALID', errs.map((e) => e.message).join('; '), chk.issues);

    const expCode = i.expenseAccountCode ?? ACCOUNT_CODES.defaultExpense;
    const exp = accountByCode(db, companyId, expCode);
    if (!exp || exp.type !== 'expense') throw new AppError(422, 'BAD_ACCOUNT', 'Gider hesabı geçersiz');
    const rule = normalizeVatRule(i.vatTreatment);
    const dedVat = deductibleVat(i.statedVatCents, rule);
    const suspectVat = rule === 'suspect' ? i.statedVatCents : 0;
    const costVat = i.statedVatCents - dedVat - suspectVat; // indirilemeyen KDV gidere eklenir
    if (rule === 'suspect') {
      db.prepare('INSERT OR IGNORE INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,?)').run(companyId, ACCOUNT_CODES.vatSuspect, 'KDV şüpheli havuz (indirilmedi)', 'asset', 'plan');
    }
    const vatAcc = accountByCode(db, companyId, rule === 'suspect' ? ACCOUNT_CODES.vatSuspect : ACCOUNT_CODES.vatInput);
    const payAcc = accountByCode(db, companyId, ACCOUNT_CODES.payables);
    if (!vatAcc || !payAcc) throw new AppError(500, 'PLAN_MISSING', 'Hesap planı eksik');

    const net = i.lines.reduce((s, l) => s + l.netCents, 0);
    assertCents(net, 'net');
    const date = i.date;
    const key = supplierKey(i.supplierTaxId, i.supplierName);
    const no = normalizeInvoiceNo(i.invoiceNo);

    // Önce fiş (numara burada atanır), sonra fatura; hepsi tek transaction.
    const lines = [{ accountId: exp.id, debitCents: net + costVat, creditCents: 0, memo: `${i.supplierName.slice(0, 60)} ${i.invoiceNo.slice(0, 20)}` }];
    if (dedVat + suspectVat > 0) lines.push({ accountId: vatAcc.id, debitCents: dedVat + suspectVat, creditCents: 0, memo: rule === 'suspect' ? 'KDV şüpheli (indirilmedi)' : rule === 'car50' ? 'KDV indirilebilir (%50 araç)' : 'KDV indirilebilir' });
    lines.push({ accountId: payAcc.id, debitCents: 0, creditCents: i.statedTotalCents, memo: i.supplierName.slice(0, 60) });
    const entry = postEntry(db, { companyId, date, userId, sourceType: 'purchase_invoice', description: `Alış faturası ${i.invoiceNo || '(no yok)'} - ${i.supplierName.slice(0, 80)}`, lines });

    const r = db.prepare(
      `INSERT INTO invoices (company_id, document_id, entry_id, supplier_name, supplier_tax_id, supplier_key, invoice_no, invoice_no_norm, invoice_date, period,
        net_cents, vat_cents, total_cents, expense_account_id, override_reason, rules_version, created_by, created_at, vat_treatment, vat_rule, deductible_vat_cents)
       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
    ).run(companyId, docId, entry.entryId, i.supplierName.trim(), i.supplierTaxId.trim(), key, i.invoiceNo.trim(), no, date, periodOf(date), net, i.statedVatCents, i.statedTotalCents, exp.id, i.acknowledgePossibleDuplicate ? 'possible-duplicate-acknowledged' : '', RULES_VERSION, userId, nowIso(), dedVat > 0 || rule === 'deductible' ? 'deductible' : 'suspect', rule, dedVat);
    const invoiceId = Number(r.lastInsertRowid);
    const insL = db.prepare('INSERT INTO invoice_lines (invoice_id, line_no, description, net_cents, vat_percent, vat_cents) VALUES (?,?,?,?,?,?)');
    i.lines.forEach((l, k) => insL.run(invoiceId, k + 1, l.description.slice(0, 200), l.netCents, l.vatPercent, vatFromNet(l.netCents, l.vatPercent)));
    if (docId !== null) addEvent(db, docId, 'ONAYLANDI', `user:${userId}`, `Fatura #${invoiceId}`);
    appendAudit(db, companyId, 'INVOICE_APPROVED', { by: userId, vatRule: rule, deductibleVat: dedVat, invoiceId, entryId: entry.entryId, documentId: docId, total: i.statedTotalCents, key, no });
    return { invoiceId, entryId: entry.entryId, entryNo: entry.entryNo };
  });
}
