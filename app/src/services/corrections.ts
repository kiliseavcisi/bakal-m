// Elle fiş ve düzeltme: silme yok, ters kayıt var (docs/GELISTIRME_V2.md §2D-2E).
import type { DB } from '../db/db.ts';
import { AppError, live, tx } from '../db/db.ts';
import { isValidDate, todayLocalDate } from '../core/dates.ts';
import type { LineInput } from '../core/ledger.ts';
import { normalizeVatRule } from '../core/vat.ts';
import { assertAssetVoidable } from './assets.ts';
import { appendAudit } from './audit.ts';
import { assertNotIssued } from './fatura.ts';
import { assertStockVoidable, cancelInvoiceStock, carryStock, purchaseExpense } from './stok.ts';
import type { MoveInput } from './stok.ts';
import { addEvent } from './documents.ts';
import { approveInvoice, invoiceAsInput } from './invoices.ts';
import { assertTaxPaymentVoidable } from './beyan-onay.ts';
import { assertWhtVoidable } from './stopaj.ts';
import { accountByCode, postEntry, reverseEntry } from './ledger.ts';

export function postManual(db: DB, userId: number, companyId: number, date: string, description: string, raw: Array<{ code: string; debitCents: number; creditCents: number }>, today = todayLocalDate()): { entryId: number; entryNo: number } {
  if (!isValidDate(date) || date > today) throw new AppError(422, 'BAD_DATE', 'Tarih geçersiz veya gelecekte');
  if (description.trim().length < 3) throw new AppError(422, 'DESCRIPTION', 'Açıklama gerekli');
  if (raw.length > 100) throw new AppError(422, 'TOO_MANY_LINES', 'En fazla 100 satır');
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const lines: LineInput[] = raw.map((l, k) => {
      const a = accountByCode(db, companyId, l.code);
      if (!a) throw new AppError(422, 'BAD_ACCOUNT', `Satır ${k + 1}: hesap bulunamadı (${l.code})`);
      return { accountId: a.id, debitCents: l.debitCents, creditCents: l.creditCents };
    });
    const e = postEntry(db, { companyId, date, userId, sourceType: 'manual', description: description.trim(), lines });
    return { entryId: e.entryId, entryNo: e.entryNo };
  });
}

/** Fişi aynı tarihli ters kayıtla iptal eder; belgesi olan alışta belge yeniden incelemeye döner. */
export function voidEntry(db: DB, userId: number, companyId: number, entryId: number, reason: string): { entryNo: number; documentId: number | null; stock: MoveInput[] } {
  if (reason.trim().length < 3) throw new AppError(400, 'REASON_REQUIRED', 'Gerekçe yazın');
  return tx(db, () => {
    const e = db.prepare('SELECT entry_date AS d, source_type AS s FROM journal_entries WHERE id = ? AND company_id = ?').get(entryId, companyId) as { d: string; s: string } | undefined;
    if (!e) throw new AppError(404, 'NOT_FOUND', 'Fiş bulunamadı');
    if (e.s === 'opening' || e.s === 'reversal') throw new AppError(409, 'NOT_REVERSIBLE', e.s === 'opening' ? 'Açılış fişi iptal edilemez; farkı elle fişle düzeltin' : 'Bu zaten bir ters kayıt');
    if (e.s === 'transfer') throw new AppError(409, 'TRANSFERRED', 'Bu fiş eski programdan aktarıldı; tek başına iptal edilemez. Elle fişle düzeltin ya da Eski programdan geçiş sayfasından dosyayı geri alın');
    if (e.s === 'payroll' && db.prepare(`SELECT 1 FROM payroll_payments i JOIN payrolls p ON p.id = i.payroll_id WHERE p.entry_id = ? AND ${live('i')}`).get(entryId)) throw new AppError(409, 'PAYROLL_PAID', 'Bu bordronun ödemesi kayıtlı; önce ödemeyi iptal edin');
    if (e.s === 'wht') assertWhtVoidable(db, companyId, entryId);
    if (e.s === 'tax_payment') assertTaxPaymentVoidable(db, companyId, entryId);
    assertNotIssued(db, entryId); assertStockVoidable(db, companyId, entryId);
    const after = assertAssetVoidable(db, companyId, entryId);
    const r = reverseEntry(db, userId, companyId, entryId, e.d, reason.trim());
    if (after !== null) voidEntry(db, userId, companyId, after, reason); // elden çıkarmayla birlikte yazılan satış
    const inv = db.prepare('SELECT id, document_id AS doc FROM invoices WHERE entry_id = ?').get(entryId) as { id: number; doc: number | null } | undefined;
    const stock = inv ? cancelInvoiceStock(db, userId, companyId, inv.id) : [];
    if (inv && inv.doc !== null) addEvent(db, inv.doc, 'INCELEMEDE', `user:${userId}`, `Fatura #${inv.id} iptal edildi: ${reason.trim()}`);
    const z = db.prepare('SELECT s.id, x.document_id AS doc FROM sales s JOIN sale_sources x ON x.sale_id = s.id WHERE s.entry_id = ? AND x.document_id IS NOT NULL').get(entryId) as { id: number; doc: number } | undefined;
    if (z) addEvent(db, z.doc, 'INCELEMEDE', `user:${userId}`, `Günlük satış #${z.id} iptal edildi: ${reason.trim()}`);
    appendAudit(db, companyId, 'ENTRY_VOIDED', { by: userId, entryId, reversalId: r.entryId, invoiceId: inv?.id ?? null, reason: reason.trim().slice(0, 300) });
    return { entryNo: r.entryNo, documentId: inv?.doc ?? z?.doc ?? null, stock };
  });
}

/** KDV kararını değiştirir: iptal + aynı değerlerle yeniden onay, tek işlem. */
export function changeVatRule(db: DB, userId: number, companyId: number, invoiceId: number, ruleRaw: string): { invoiceId: number; entryNo: number } {
  const rule = normalizeVatRule(ruleRaw);
  return tx(db, () => {
    const { entryId, ...i } = invoiceAsInput(db, companyId, invoiceId);
    if (normalizeVatRule(i.vatTreatment) === rule) throw new AppError(409, 'SAME_RULE', 'Fatura zaten bu kuralla kayıtlı');
    const expense = purchaseExpense(db, companyId, invoiceId), { stock } = voidEntry(db, userId, companyId, entryId, 'KDV kararı değişti');
    const r = approveInvoice(db, userId, companyId, { ...i, vatTreatment: rule }); carryStock(db, userId, companyId, stock, expense, r.invoiceId);
    return { invoiceId: r.invoiceId, entryNo: r.entryNo };
  });
}
