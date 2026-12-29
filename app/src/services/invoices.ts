import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { normalizeId, normalizeInvoiceNo, supplierKey } from '../core/keys.ts';
import { assertCents } from '../core/money.ts';
import { RULES_VERSION, deductibleVat, deductionExpired, normalizeVatRule, validateInvoiceTotals, vatFromNet } from '../core/vat.ts';
import type { InvoiceLineInput, Issue } from '../core/vat.ts';
import { ACCOUNT_CODES, ASSET_ACCOUNTS, reverseLines } from '../core/ledger.ts';
import { createAssetFromInvoice } from './assets.ts';
import { appendAudit } from './audit.ts';
import type { FxInfo } from './fx.ts';
import { addEvent, currentStatus } from './documents.ts';
import { accountByCode, moneyAccount, postEntry, systemAccount } from './ledger.ts';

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
  kind?: 'invoice' | 'credit_note'; // credit_note: alıştan iade; tutarlar artı girilir, eksi saklanır
  paidAccountCode?: string; // peşin ödendiyse para hesabı; yoksa satıcıya borç yazılır
  fx?: FxInfo | null; // dövizli belge: diğer tutarlar avroya çevrilmiş hâlidir (services/fx.ts)
  asset?: { name?: string; inUse?: string; rateBp?: number }; // demirbaş hesabı seçildiyse kart bilgisi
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
  if (!Number.isSafeInteger(i.statedTotalCents) || i.statedTotalCents <= 0) issues.push({ level: 'error', code: 'NONPOSITIVE', message: 'Toplam pozitif olmalı (iade için belge türünü "İade" seçin)' });
  for (const [k, l] of i.lines.entries()) if (!Number.isSafeInteger(l.netCents) || l.netCents <= 0) issues.push({ level: 'error', code: 'LINE_NONPOSITIVE', message: `Kalem ${k + 1}: net pozitif olmalı` });
  if (issues.some((x) => x.level === 'error')) return { issues, duplicate: null };
  const t = validateInvoiceTotals({ date: i.date, lines: i.lines, statedVatCents: i.statedVatCents, statedTotalCents: i.statedTotalCents });
  // Dövizli belgede KDV denetimi özgün para biriminde yapılmıştır; avro karşılığında kuruş farkı olağandır
  issues.push(...(i.fx ? [...i.fx.issues, ...t.issues.filter((x) => x.code !== 'VAT_MISMATCH' && x.code !== 'VAT_ROUNDING')] : t.issues));
  if (i.expenseAccountCode && i.expenseAccountCode in ASSET_ACCOUNTS) {
    if (i.kind === 'credit_note') issues.push({ level: 'error', code: 'ASSET_RETURN', message: 'Demirbaş iadesi buradan girilmez; Demirbaşlar bölümünden elden çıkarın' });
    else if (t.netCents <= 100_000) issues.push({ level: 'warning', code: 'ASSET_SMALL', message: '1.000 €\'ya kadar olan alış doğrudan gider yazılabilir (06/L-105 m. 16)' });
  }
  const rule = normalizeVatRule(i.vatTreatment);
  if ((rule === 'deductible' || rule === 'car50') && i.statedVatCents > 0 && deductionExpired(i.date, today)) {
    issues.push({ level: 'error', code: 'DEDUCTION_EXPIRED', message: `KDV indirim süresi geçmiş (${i.date.slice(0, 4)} faturası en geç ${Number(i.date.slice(0, 4)) + 1} sonunda indirilebilirdi); "İndirilemez" seçin` });
  }
  if ((rule === 'deductible' || rule === 'car50') && i.statedVatCents > 0 && (db.prepare('SELECT vat_registered v FROM companies WHERE id = ?').get(companyId) as { v: number } | undefined)?.v === 0) {
    issues.push({ level: 'error', code: 'NOT_VAT_REGISTERED', message: 'Firma KDV mükellefi değil; KDV indirilemez. "İndirilemez" seçin' });
  }
  const key = supplierKey(i.supplierTaxId, i.supplierName);
  const no = normalizeInvoiceNo(i.invoiceNo);
  const signedTotal = i.kind === 'credit_note' ? -i.statedTotalCents : i.statedTotalCents;
  let duplicate: InvoiceCheck['duplicate'] = null;
  if (no !== '') {
    const hit = db.prepare(`SELECT id FROM invoices i WHERE company_id = ? AND supplier_key = ? AND invoice_no_norm = ? AND ${live('i')}`).get(companyId, key, no) as { id: number } | undefined;
    if (hit) {
      duplicate = { invoiceId: hit.id, hard: true };
      issues.push({ level: 'error', code: 'DUPLICATE_INVOICE', message: `Mükerrer fatura: aynı satıcı ve fatura no (kayıt #${hit.id})` });
    } else {
      // İçerik mükerrer: OCR numarayı yanlış okursa sert anahtar atlanır → aynı satıcı+tarih+toplam
      const sim = db.prepare(`SELECT id FROM invoices i WHERE company_id = ? AND supplier_key = ? AND total_cents = ? AND invoice_date = ? AND ${live('i')}`).get(companyId, key, signedTotal, i.date) as { id: number } | undefined;
      if (sim) {
        duplicate = { invoiceId: sim.id, hard: false };
        issues.push({ level: i.acknowledgePossibleDuplicate ? 'warning' : 'error', code: 'SIMILAR_INVOICE', message: `Benzer fatura: aynı satıcı/tarih/tutarda başka numaralı kayıt var (#${sim.id}); farklı bir fatura olduğundan eminseniz bilinçli onay verin` });
      }
    }
  } else {
    const hit = db.prepare(`SELECT id FROM invoices i WHERE company_id = ? AND supplier_key = ? AND total_cents = ? AND invoice_date = ? AND ${live('i')}`).get(companyId, key, signedTotal, i.date) as { id: number } | undefined;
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
    if (expCode in ASSET_ACCOUNTS) systemAccount(db, companyId, expCode);
    const exp = accountByCode(db, companyId, expCode);
    const isAsset = expCode in ASSET_ACCOUNTS;
    if (!exp || (exp.type !== 'expense' && !isAsset)) throw new AppError(422, 'BAD_ACCOUNT', 'Gider hesabı geçersiz');
    const rule = normalizeVatRule(i.vatTreatment);
    const dedVat = deductibleVat(i.statedVatCents, rule);
    const suspectVat = rule === 'suspect' ? i.statedVatCents : 0;
    const costVat = i.statedVatCents - dedVat - suspectVat; // indirilemeyen KDV gidere eklenir
    const vatAcc = rule === 'suspect' ? systemAccount(db, companyId, ACCOUNT_CODES.vatSuspect) : systemAccount(db, companyId, ACCOUNT_CODES.vatInput);
    const payAcc = i.paidAccountCode ? moneyAccount(db, companyId, i.paidAccountCode) : systemAccount(db, companyId, ACCOUNT_CODES.payables);
    const credit = i.kind === 'credit_note';
    const sign = credit ? -1 : 1;

    const net = i.lines.reduce((s, l) => s + l.netCents, 0);
    assertCents(net, 'net');
    const date = i.date;
    const key = supplierKey(i.supplierTaxId, i.supplierName);
    const no = normalizeInvoiceNo(i.invoiceNo);

    // Önce fiş (numara burada atanır), sonra fatura; hepsi tek transaction.
    const lines = [{ accountId: exp.id, debitCents: net + costVat, creditCents: 0, memo: `${i.supplierName.slice(0, 60)} ${i.invoiceNo.slice(0, 20)}` }];
    if (dedVat + suspectVat > 0) lines.push({ accountId: vatAcc, debitCents: dedVat + suspectVat, creditCents: 0, memo: rule === 'suspect' ? 'KDV şüpheli (indirilmedi)' : rule === 'car50' ? 'KDV indirilebilir (%50 araç)' : 'KDV indirilebilir' });
    lines.push({ accountId: payAcc, debitCents: 0, creditCents: i.statedTotalCents, memo: i.supplierName.slice(0, 60) });
    const entry = postEntry(db, { companyId, date, userId, sourceType: 'purchase_invoice', description: `${credit ? 'Alış iadesi' : 'Alış faturası'} ${i.invoiceNo || '(no yok)'} - ${i.supplierName.slice(0, 80)}`, lines: credit ? reverseLines(lines) : lines });

    const r = db.prepare(
      `INSERT INTO invoices (company_id, document_id, entry_id, supplier_name, supplier_tax_id, supplier_key, invoice_no, invoice_no_norm, invoice_date, period,
        net_cents, vat_cents, total_cents, expense_account_id, override_reason, rules_version, created_by, created_at, vat_treatment, vat_rule, deductible_vat_cents, kind, settlement_account_id, currency, fx_rate_micro, fx_total_cents, fx_json)
       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
    ).run(companyId, docId, entry.entryId, i.supplierName.trim(), i.supplierTaxId.trim(), key, i.invoiceNo.trim(), no, date, periodOf(date), sign * net, sign * i.statedVatCents, sign * i.statedTotalCents, exp.id, i.acknowledgePossibleDuplicate ? 'possible-duplicate-acknowledged' : '', RULES_VERSION, userId, nowIso(), dedVat > 0 || rule === 'deductible' ? 'deductible' : 'suspect', rule, sign * dedVat, credit ? 'credit_note' : 'invoice', i.paidAccountCode ? payAcc : null, i.fx?.currency ?? 'EUR', i.fx?.rateMicro ?? null, i.fx ? sign * i.fx.totalCents : null, i.fx ? JSON.stringify({ vat: i.fx.vatCents, lines: i.fx.lineCents }) : null);
    const invoiceId = Number(r.lastInsertRowid);
    const insL = db.prepare('INSERT INTO invoice_lines (invoice_id, line_no, description, net_cents, vat_percent, vat_cents) VALUES (?,?,?,?,?,?)');
    i.lines.forEach((l, k) => insL.run(invoiceId, k + 1, l.description.slice(0, 200), sign * l.netCents, l.vatPercent, sign * vatFromNet(l.netCents, l.vatPercent)));
    if (isAsset) createAssetFromInvoice(db, userId, companyId, { invoiceId, entryId: entry.entryId, accountId: exp.id, code: expCode, cost: net + costVat, date, name: i.asset?.name?.trim() || i.lines.find((l) => l.description.trim())?.description.trim() || i.supplierName, inUse: i.asset?.inUse || date, rateBp: i.asset?.rateBp });
    if (docId !== null) addEvent(db, docId, 'ONAYLANDI', `user:${userId}`, `Fatura #${invoiceId}`);
    appendAudit(db, companyId, 'INVOICE_APPROVED', { by: userId, vatRule: rule, deductibleVat: dedVat, invoiceId, entryId: entry.entryId, documentId: docId, total: sign * i.statedTotalCents, key, no });
    return { invoiceId, entryId: entry.entryId, entryNo: entry.entryNo };
  });
}

/** Saklanan faturayı form/yeniden onay girdisine çevirir (iade tutarları yine artı). */
export function invoiceAsInput(db: DB, companyId: number, invoiceId: number): InvoiceInput & { entryId: number } {
  const r = db.prepare(`SELECT i.*, a.code AS exp_code, s.code AS paid_code FROM invoices i JOIN accounts a ON a.id = i.expense_account_id LEFT JOIN accounts s ON s.id = i.settlement_account_id WHERE i.id = ? AND i.company_id = ?`).get(invoiceId, companyId) as Record<string, string | number | null> | undefined;
  if (!r) throw new AppError(404, 'NOT_FOUND', 'Fatura bulunamadı');
  const sign = r.kind === 'credit_note' ? -1 : 1;
  const lines = db.prepare('SELECT description, net_cents AS n, vat_percent AS p FROM invoice_lines WHERE invoice_id = ? ORDER BY line_no').all(invoiceId) as Array<{ description: string; n: number; p: number }>;
  return {
    entryId: Number(r.entry_id), documentId: r.document_id as number | null, supplierName: String(r.supplier_name), supplierTaxId: String(r.supplier_tax_id), invoiceNo: String(r.invoice_no), date: String(r.invoice_date),
    lines: lines.map((l) => ({ description: l.description, netCents: sign * l.n, vatPercent: l.p })), statedVatCents: sign * Number(r.vat_cents), statedTotalCents: sign * Number(r.total_cents),
    expenseAccountCode: String(r.exp_code), paidAccountCode: r.paid_code === null ? undefined : String(r.paid_code), kind: r.kind as 'invoice' | 'credit_note',
    acknowledgePossibleDuplicate: r.override_reason !== '', vatTreatment: String(r.vat_rule ?? r.vat_treatment),
    fx: r.currency === 'EUR' ? null : (() => { const o = JSON.parse(String(r.fx_json)) as { vat: number; lines: number[] }; return { currency: String(r.currency), rateMicro: Number(r.fx_rate_micro), totalCents: sign * Number(r.fx_total_cents), vatCents: o.vat, lineCents: o.lines, issues: [] }; })(),
    asset: (() => { const a = db.prepare('SELECT name, in_use_date AS inUse, rate_bp AS rateBp FROM assets WHERE invoice_id = ?').get(invoiceId) as { name: string; inUse: string; rateBp: number } | undefined; return a ? { ...a } : undefined; })(),
  };
}

/** Aynı satıcının son kaydı: gider hesabı ve KDV kuralı ÖNERİSİ (karar yine kullanıcıda). */
export function supplierSuggestion(db: DB, companyId: number, name: string, taxId: string): { expenseAccountCode: string; vatRule: string; name: string; byTaxId: boolean } | null {
  if (name.trim() === '' && taxId.trim() === '') return null;
  const r = db.prepare(`SELECT a.code, i.supplier_name AS name, COALESCE(i.vat_rule, i.vat_treatment) AS rule FROM invoices i JOIN accounts a ON a.id = i.expense_account_id WHERE i.company_id = ? AND i.supplier_key = ? AND ${live('i')} ORDER BY i.id DESC LIMIT 1`).get(companyId, supplierKey(taxId, name)) as { code: string; name: string; rule: string } | undefined;
  return r ? { expenseAccountCode: r.code, vatRule: r.rule, name: r.name, byTaxId: normalizeId(taxId) !== '' } : null;
}

export function listInvoices(db: DB, companyId: number, period: string): unknown[] {
  return db.prepare(`SELECT i.id, i.entry_id AS entryId, i.kind, i.supplier_name AS party, i.supplier_tax_id AS taxId, i.invoice_no AS no, i.invoice_date AS date, i.net_cents AS net, i.vat_cents AS vat, i.total_cents AS total,
    COALESCE(i.vat_rule, i.vat_treatment) AS rule, i.document_id AS documentId, (SELECT mime FROM documents d WHERE d.id = i.document_id) AS mime, a.code || ' ' || a.name AS account, i.currency, i.fx_total_cents AS fxTotal, i.settlement_account_id IS NOT NULL AS paid, NOT ${live('i')} AS void
    FROM invoices i JOIN accounts a ON a.id = i.expense_account_id WHERE i.company_id = ? AND i.period = ? ORDER BY i.invoice_date DESC, i.id DESC LIMIT 1000`).all(companyId, period);
}
