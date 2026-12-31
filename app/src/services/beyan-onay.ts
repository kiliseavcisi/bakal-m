// Diğer beyanlarda onay, ATK alındısı, ödeme ve yaklaşan günler (docs/DIGER_BEYANLAR.md §2F). ATK'ya bağlanmaz.
import { createHash } from 'node:crypto';
import ExcelJS from 'exceljs';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { addMonths, filingDue, isValidDate, todayLocalDate } from '../core/dates.ts';
import { ACCOUNT_CODES as A } from '../core/ledger.ts';
import { quarterMonths, quarterOf } from '../core/vergi.ts';
import { appendAudit } from './audit.ts';
import { checkUserPassword } from './auth.ts';
import { moneyAccount, postEntry, systemAccount } from './ledger.ts';
import { listWht, prepareWht } from './stopaj.ts';
import { prepareAnnual, prepareQuarter } from './vergi.ts';
import { TAX_KINDS, euroText, paidTax, taxSettings } from './vergi-ayar.ts';
import type { TaxKind, TaxPrepared } from './vergi-ayar.ts';

export function prepareTax(db: DB, companyId: number, kind: string, period: string, today = todayLocalDate()): TaxPrepared {
  if (kind === 'quarter' || kind === 'rent') return prepareQuarter(db, companyId, period, kind, today);
  if (kind === 'annual') return prepareAnnual(db, companyId, period, today);
  if (kind === 'wht') return prepareWht(db, companyId, period, today);
  throw new AppError(400, 'BAD_INPUT', 'Beyan türü geçersiz');
}
const WR_HEAD = ['Numri fiskal/personal', 'Emri', 'Interesi bruto', 'Të drejtat pronësore bruto', 'Fitimet nga lojërat bruto', 'Qiraja bruto', 'Pagesa bruto për jorezident', 'Pagesa bruto për persona jobiznesor', 'Sipërfaqja (m²)', 'Qiraja mujore bruto', 'Tatimi i mbajtur'];
async function taxXlsx(p: TaxPrepared): Promise<Buffer> {
  const wb = new ExcelJS.Workbook(); const ws = wb.addWorksheet(p.form);
  const text = (r: number, c: number, v: string): void => { const x = ws.getCell(r, c); x.numFmt = '@'; x.value = v; }; // metin hücresi: "=..." formül olmaz
  const money = (r: number, c: number, v: number): void => { const x = ws.getCell(r, c); x.numFmt = '0.00'; x.value = v / 100; };
  if (p.kind === 'wht') {
    ws.addRow(WR_HEAD);
    p.rows.forEach((r, i) => { text(i + 2, 1, r.taxId); text(i + 2, 2, r.name); [r.interest, r.royalty, 0, r.rent, r.nonresident, r.special, r.areaCenti, r.monthly, r.tax].forEach((v, k) => money(i + 2, k + 3, v)); });
  } else { ws.addRow(['Përshkrimi', 'Shuma (€)']); p.lines.forEach((l, i) => { text(i + 2, 1, l.sq); money(i + 2, 2, l.cents); }); }
  ws.getRow(1).font = { bold: true }; ws.columns.forEach((c, i) => { c.width = p.kind !== 'wht' && i === 0 ? 48 : 20; });
  return Buffer.from(await wb.xlsx.writeBuffer());
}

/** Son onay. Parola yanlışsa, eksik varsa ya da ekrandaki veri değiştiyse kayıt yazılmaz. */
export async function approveTax(db: DB, userId: number, companyId: number, kind: TaxKind, period: string, expectedHash: string, password: string, today = todayLocalDate()): Promise<{ id: number; correction: boolean }> {
  checkUserPassword(db, userId, password);
  const changed = (): never => { throw new AppError(409, 'CHANGED', 'Kayıtlar siz bakarken değişti. Sayfayı yenileyip yeniden kontrol edin.'); };
  const p = prepareTax(db, companyId, kind, period, today);
  if (!p.needed) throw new AppError(422, 'NOT_NEEDED', 'Bu dönem için bu beyan gerekmiyor');
  if (p.errors.length) throw new AppError(422, 'NOT_READY', `Önce şunları düzeltin: ${p.errors.slice(0, 5).join('; ')}`);
  if (p.hash !== expectedHash) changed();
  const file = await taxXlsx(p);
  return tx(db, () => {
    const now = prepareTax(db, companyId, kind, period, today); if (now.hash !== p.hash || now.errors.length) changed();
    const last = db.prepare('SELECT data_hash AS h FROM tax_filings WHERE company_id = ? AND kind = ? AND period = ? ORDER BY id DESC LIMIT 1').get(companyId, kind, period) as { h: string } | undefined;
    if (last?.h === p.hash) throw new AppError(409, 'ALREADY_APPROVED', 'Bu veri zaten onaylandı; dosyasını indirebilirsiniz');
    const correction = db.prepare('SELECT 1 FROM tax_filings f JOIN tax_filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.kind = ? AND f.period = ?').get(companyId, kind, period) !== undefined;
    const sha = createHash('sha256').update(file).digest('hex');
    const id = Number(db.prepare('INSERT INTO tax_filings (company_id, kind, period, correction, data_hash, summary, payable_cents, file, file_sha256, approved_by, approved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, kind, period, correction ? 1 : 0, p.hash, JSON.stringify({ form: p.form, regime: p.regime, pension: p.pension, lines: p.lines.map((l) => ({ key: l.key, cents: l.cents })), rows: p.rows.length, warnings: p.warnings }), p.payable, file, sha, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'TAX_APPROVED', { by: userId, filingId: id, kind, period, form: p.form, correction, hash: p.hash, file: sha });
    return { id, correction };
  });
}
export interface TaxFiling { id: number; kind: TaxKind; period: string; correction: number; hash: string; payable: number; approvedAt: string; approvedBy: string; receiptNo: string | null; filedOn: string | null }
export const listTaxFilings = (db: DB, companyId: number, kind: string, period: string): TaxFiling[] =>
  db.prepare(`SELECT f.id, f.kind, f.period, f.correction, f.data_hash AS hash, f.payable_cents AS payable, f.approved_at AS approvedAt, u.name AS approvedBy, r.receipt_no AS receiptNo, r.filed_on AS filedOn
    FROM tax_filings f JOIN users u ON u.id = f.approved_by LEFT JOIN tax_filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.kind = ? AND f.period = ? ORDER BY f.id DESC`).all(companyId, kind, period) as unknown as TaxFiling[];
export const listTaxPayments = (db: DB, companyId: number, kind: string, period: string): unknown[] =>
  db.prepare(`SELECT i.id, i.entry_id AS entryId, i.pay_date AS date, i.amount_cents AS amount, i.advance_used_cents AS advanceUsed FROM tax_payments i WHERE i.company_id = ? AND i.kind = ? AND i.period = ? AND ${live('i')} ORDER BY i.id`).all(companyId, kind, period);
export function taxFile(db: DB, companyId: number, id: number): { data: Buffer; name: string } {
  const f = db.prepare('SELECT kind, period, file, file_sha256 AS sha FROM tax_filings WHERE id = ? AND company_id = ? AND file IS NOT NULL').get(id, companyId) as { kind: TaxKind; period: string; file: Uint8Array; sha: string } | undefined;
  if (!f) throw new AppError(404, 'NOT_FOUND', 'Onaylı dosya bulunamadı');
  const data = Buffer.from(f.file); if (createHash('sha256').update(data).digest('hex') !== f.sha) throw new AppError(500, 'INTEGRITY', 'Dosya bütünlük hatası');
  return { data, name: `${{ quarter: 'tremujori', rent: 'qiraja', annual: 'vjetore', wht: 'burim' }[f.kind]}-${f.period}.xlsx` };
}
/** Çalışan kaydında EDI numara vermeyebilir; öbür beyanlarda numara zorunlu. */
export function recordTaxReceipt(db: DB, userId: number, companyId: number, id: number, receiptNo: string, filedOn: string, today = todayLocalDate()): void {
  const no = receiptNo.trim(); if (!isValidDate(filedOn) || filedOn > today) throw new AppError(422, 'BAD_DATE', 'Yükleme tarihi geçersiz veya gelecekte');
  tx(db, () => {
    const f = db.prepare('SELECT kind FROM tax_filings WHERE id = ? AND company_id = ?').get(id, companyId) as { kind: string } | undefined; if (!f) throw new AppError(404, 'NOT_FOUND', 'Onaylı dosya bulunamadı');
    if (no.length > 60 || (f.kind !== 'staff' && no.length < 3)) throw new AppError(422, 'RECEIPT', 'ATK onay numarasını yazın');
    if (db.prepare('SELECT 1 FROM tax_filing_receipts WHERE filing_id = ?').get(id)) throw new AppError(409, 'ALREADY_FILED', 'Bu dosyanın yüklemesi zaten kayıtlı');
    db.prepare('INSERT INTO tax_filing_receipts (filing_id, receipt_no, filed_on, created_by, created_at) VALUES (?,?,?,?,?)').run(id, no, filedOn, userId, nowIso());
    appendAudit(db, companyId, 'TAX_RECEIPT', { by: userId, filingId: id, receiptNo: no, filedOn });
  });
}

/** Onaylı beyanın kalan borcu. Onay yoksa null: ödeme yazılamaz. */
export function taxOpen(db: DB, companyId: number, kind: TaxKind, period: string): { approved: number; paid: number; left: number; pension: number; regime: string | null; filed: boolean } | null {
  const f = db.prepare('SELECT f.payable_cents AS p, f.summary, r.id AS r FROM tax_filings f LEFT JOIN tax_filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.kind = ? AND f.period = ? ORDER BY f.id DESC LIMIT 1').get(companyId, kind, period) as { p: number; summary: string; r: number | null } | undefined;
  if (!f) return null;
  const s = JSON.parse(f.summary) as { pension: number; regime: string | null }; const paid = paidTax(db, companyId, kind, period).amount;
  return { approved: f.p, paid, left: Math.max(0, f.p - paid), pension: s.pension, regime: s.regime, filed: f.r !== null };
}
export function payTax(db: DB, userId: number, companyId: number, i: { kind: TaxKind; period: string; date: string; amountCents: number; moneyCode: string }, today = todayLocalDate()): { entryId: number; entryNo: number; left: number } {
  if (!TAX_KINDS.includes(i.kind)) throw new AppError(400, 'BAD_INPUT', 'Beyan türü geçersiz');
  if (!isValidDate(i.date) || i.date > today) throw new AppError(422, 'BAD_DATE', 'Tarih geçersiz veya gelecekte');
  if (!Number.isSafeInteger(i.amountCents) || i.amountCents < 0) throw new AppError(422, 'BAD_AMOUNT', 'Tutar eksi olamaz');
  return tx(db, () => {
    const o = taxOpen(db, companyId, i.kind, i.period); if (!o) throw new AppError(409, 'NOT_APPROVED', 'Önce beyanı onaylayın; ödeme onaylı tutara yazılır');
    if (i.amountCents > o.left) throw new AppError(409, 'TOO_MUCH', `Ödeme, onaylı beyandan kalan borcu (${euroText(o.left)}) aşıyor`);
    const done = paidTax(db, companyId, i.kind, i.period); let used = 0;
    // Yıllık kapanış: o yılın peşin ödenen vergisi, verginin karşıladığı kadar gidere geçer
    if (i.kind === 'annual' && done.count === 0) used = advanceToUse(db, companyId, i.period);
    if (i.amountCents + used === 0) throw new AppError(422, 'BAD_AMOUNT', 'Yazılacak ödeme yok');
    const pension = i.kind === 'quarter' ? Math.min(i.amountCents, Math.max(0, o.pension - (done.amount - done.tax))) : 0; const tax = i.amountCents - pension; // önce emeklilik katkısı
    const acc = (code: string): number => systemAccount(db, companyId, code); const side = (accountId: number, d: number, c: number) => ({ accountId, debitCents: d, creditCents: c });
    const lines = i.kind === 'wht' ? [side(acc(A.whtPayable), i.amountCents, 0)]
      : i.kind === 'quarter' && o.regime === 'real' ? [...(tax ? [side(acc(A.taxAdvance), tax, 0)] : []), ...(pension ? [side(acc(A.incomeTax), pension, 0)] : [])]
      : [side(acc(A.incomeTax), i.amountCents + used, 0), ...(used ? [side(acc(A.taxAdvance), 0, used)] : [])];
    if (i.amountCents) lines.push(side(moneyAccount(db, companyId, i.moneyCode), 0, i.amountCents));
    const e = postEntry(db, { companyId, date: i.date, userId, sourceType: 'tax_payment', description: `${{ quarter: 'Üç aylık vergi', rent: 'Kira geliri vergisi', annual: 'Yıllık vergi', wht: 'Stopaj ödemesi' }[i.kind]} ${i.period}`, lines });
    db.prepare('INSERT INTO tax_payments (company_id, entry_id, kind, period, pay_date, amount_cents, tax_cents, advance_used_cents, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)').run(companyId, e.entryId, i.kind, i.period, i.date, i.amountCents, tax, used, userId, nowIso());
    appendAudit(db, companyId, 'TAX_PAID', { by: userId, kind: i.kind, period: i.period, entryId: e.entryId, amount: i.amountCents, advanceUsed: used });
    return { entryId: e.entryId, entryNo: e.entryNo, left: o.left - i.amountCents };
  });
}
/** Onaylı yıllık beyandaki vergiden, önce program dışı mahsuplar düşülür; kalan kadar avans kullanılır. */
function advanceToUse(db: DB, companyId: number, year: string): number {
  const f = db.prepare("SELECT summary FROM tax_filings WHERE company_id = ? AND kind = 'annual' AND period = ? ORDER BY id DESC LIMIT 1").get(companyId, year) as { summary: string };
  const v = new Map((JSON.parse(f.summary) as { lines: Array<{ key: string; cents: number }> }).lines.map((l) => [l.key, l.cents])); const g = (k: string): number => v.get(k) ?? 0;
  const inBooks = (db.prepare(`SELECT COALESCE(SUM(tax_cents),0) AS n FROM tax_payments i WHERE company_id = ? AND kind = 'quarter' AND period LIKE ? AND ${live('i')}`).get(companyId, `${year}-Q%`) as { n: number }).n;
  const outside = Math.max(0, g('advances') - inBooks); return Math.min(inBooks, Math.max(0, g('tax') - g('foreignCredit') - g('withheld') - g('priorExcess') - outside));
}
export function assertTaxPaymentVoidable(db: DB, companyId: number, entryId: number): void {
  const p = db.prepare('SELECT kind, period FROM tax_payments WHERE entry_id = ?').get(entryId) as { kind: TaxKind; period: string } | undefined;
  if (p?.kind === 'quarter' && paidTax(db, companyId, 'annual', p.period.slice(0, 4)).advanceUsed > 0) throw new AppError(409, 'YEAR_CLOSED', 'Bu avans yıllık vergiye mahsup edilmiş; önce yıllık vergi kaydını iptal edin');
}

/** Özet ve telefon: vergi ayarı olan firmada bekleyen beyan günleri. Verilen ve ödenen çıkmaz. */
export function taxDue(db: DB, companyId: number, month: string, today = todayLocalDate()): Array<{ kind: 'quarter' | 'annual' | 'wht'; date: string; amount: number | null }> {
  const out: ReturnType<typeof taxDue> = []; const year = Number(month.slice(0, 4));
  const push = (kind: 'quarter' | 'annual' | 'wht', period: string, date: string): void => { const o = taxOpen(db, companyId, kind, period); if (!o?.filed || o.left > 0) out.push({ kind, date, amount: o && o.left > 0 ? o.left : null }); };
  if (taxSettings(db, companyId, year)) { const q = quarterOf(month); push('quarter', q, filingDue(quarterMonths(q)[2], false)); }
  if (listWht(db, companyId, month).length) push('wht', month, `${addMonths(month, 1)}-15`);
  for (const y of [year - 1, year]) if (taxSettings(db, companyId, y)?.regime === 'real' && today > `${y}-12-31` && today <= `${y + 1}-03-31`) push('annual', String(y), `${y + 1}-03-31`);
  return out;
}
