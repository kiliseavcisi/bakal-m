// Kira ve diğer ödemelerde kaynakta kesilen vergi, aylık WR listesi ve yıllık belge (docs/DIGER_BEYANLAR.md §2D).
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { addMonths, isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { supplierKey } from '../core/keys.ts';
import { ACCOUNT_CODES as A } from '../core/ledger.ts';
import { lastDayOf } from '../core/payroll.ts';
import { TAX_RULES_VERSION, WHT_KINDS, isMonth, whtRate, whtTax } from '../core/vergi.ts';
import type { WhtKind } from '../core/vergi.ts';
import { appendAudit } from './audit.ts';
import { accountByCode, moneyAccount, postEntry, systemAccount } from './ledger.ts';
import { partyBalances } from './payments.ts';
import { euroText, paidTax, requireCompany, seal, taxSettings, yearChecks } from './vergi-ayar.ts';
import type { Checks, TaxPrepared, WhtRow } from './vergi-ayar.ts';

const bad = (code: string, m: string): never => { throw new AppError(422, code, m); };
const KIND_NAME: Record<WhtKind, string> = { rent: 'Kira', interest: 'Faiz', royalty: 'Hak bedeli', nonresident: 'Yerleşik olmayana ödeme', special: 'Özel kategori ödemesi' };
/** Kosova'da işletme numarası ya da kişisel numara; yerleşik olmayanda kendi ülkesinin numarası. */
const idOk = (kind: WhtKind, s: string): boolean => (kind === 'nonresident' ? /^[A-Z0-9-]{4,20}$/i.test(s) : /^(81\d{7}|6\d{8}|[12]\d{9})$/.test(s));

export interface LeaseInput { name: string; taxId: string; areaCenti: number; monthlyCents: number; from: string }
export interface Lease extends LeaseInput { id: number; to: string | null }
export function listLeases(db: DB, companyId: number): Lease[] {
  return db.prepare('SELECT id, name, tax_id AS taxId, area_centi AS areaCenti, monthly_cents AS monthlyCents, from_date AS "from", to_date AS "to" FROM leases WHERE company_id = ? ORDER BY to_date IS NOT NULL, name, id LIMIT 500').all(companyId) as unknown as Lease[];
}
export function addLease(db: DB, userId: number, companyId: number, i: LeaseInput): { id: number } {
  const taxId = i.taxId.replace(/\s/g, ''), name = i.name.trim();
  if (name.length < 2 || name.length > 160) bad('BAD_NAME', 'Kiraya verenin adını yazın');
  if (!idOk('rent', taxId)) bad('BAD_TAX_ID', 'Kiraya verenin vergi ya da kişisel numarası geçersiz');
  if (!Number.isSafeInteger(i.areaCenti) || i.areaCenti <= 0 || i.areaCenti > 100_000_000) bad('BAD_AREA', 'Kiralanan alan (m²) geçersiz');
  if (!Number.isSafeInteger(i.monthlyCents) || i.monthlyCents <= 0 || i.monthlyCents > 1_000_000_000) bad('BAD_AMOUNT', 'Aylık brüt kira geçersiz');
  if (!isValidDate(i.from)) bad('BAD_DATE', 'Başlangıç tarihi geçersiz');
  return tx(db, () => {
    requireCompany(db, companyId);
    const id = Number(db.prepare('INSERT INTO leases (company_id, name, tax_id, area_centi, monthly_cents, from_date, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)').run(companyId, name, taxId, i.areaCenti, i.monthlyCents, i.from, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'LEASE_ADDED', { by: userId, leaseId: id });
    return { id };
  });
}
export function endLease(db: DB, userId: number, companyId: number, id: number, to: string): void {
  if (!isValidDate(to)) bad('BAD_DATE', 'Bitiş tarihi geçersiz');
  tx(db, () => {
    const l = db.prepare('SELECT from_date AS f, to_date AS t FROM leases WHERE id = ? AND company_id = ?').get(id, companyId) as { f: string; t: string | null } | undefined;
    if (!l) throw new AppError(404, 'NOT_FOUND', 'Kira sözleşmesi bulunamadı');
    if (l.t !== null) throw new AppError(409, 'ENDED', 'Bu sözleşme zaten bitirilmiş');
    if (to < l.f) bad('BAD_DATE', 'Bitiş başlangıçtan önce olamaz');
    db.prepare('UPDATE leases SET to_date = ? WHERE id = ?').run(to, id);
    appendAudit(db, companyId, 'LEASE_ENDED', { by: userId, leaseId: id });
  });
}

/** invoiced: faturası zaten deftere girmiş ödeme; total faturanın KDV dahil ödenen tutarıdır. */
export interface WhtInput { kind: WhtKind; leaseId: number | null; payeeName: string; payeeTaxId: string; date: string; grossCents: number; rateBp: number | null; treaty: string; invoiced: boolean; totalCents: number | null; expenseCode: string; moneyCode: string; acknowledgeDuplicate: boolean }
export function recordWht(db: DB, userId: number, companyId: number, i: WhtInput, today = todayLocalDate()): { id: number; entryId: number; entryNo: number; tax: number; net: number } {
  if (!WHT_KINDS.includes(i.kind)) throw new AppError(400, 'BAD_INPUT', 'Stopaj türü geçersiz');
  if (!isValidDate(i.date) || i.date > today) bad('BAD_DATE', 'Tarih geçersiz veya gelecekte');
  if (!Number.isSafeInteger(i.grossCents) || i.grossCents <= 0) bad('BAD_AMOUNT', 'Tutar sıfırdan büyük olmalı');
  return tx(db, () => {
    requireCompany(db, companyId);
    const s = taxSettings(db, companyId, Number(i.date.slice(0, 4)));
    if (!s) return bad('NO_SETTINGS', 'Önce vergi ayarını yapın; oran firmanın türüne bağlı');
    const lease = i.leaseId === null ? null : listLeases(db, companyId).find((l) => l.id === i.leaseId);
    if (lease === undefined) throw new AppError(404, 'NOT_FOUND', 'Kira sözleşmesi bulunamadı');
    if (lease && i.kind !== 'rent') bad('BAD_INPUT', 'Sözleşme yalnız kira ödemesinde seçilir');
    if (!lease && i.kind === 'rent') bad('LEASE_REQUIRED', 'Önce kira sözleşmesini ekleyin; ATK listesi alan ve aylık kira ister');
    const name = (lease?.name ?? i.payeeName).trim(), taxId = (lease?.taxId ?? i.payeeTaxId).replace(/\s/g, '');
    if (name.length < 2 || name.length > 160) bad('BAD_NAME', 'Alıcının adını yazın');
    if (!idOk(i.kind, taxId)) bad('BAD_TAX_ID', 'Alıcının vergi ya da kişisel numarası geçersiz; ATK listesi bunsuz kabul etmez');
    const base = whtRate(i.kind, s.form); const rate = i.rateBp ?? base; const treaty = i.treaty.trim().slice(0, 200);
    if (!Number.isInteger(rate) || rate < 0 || rate > base) bad('BAD_RATE', 'Oran, yasal oranı aşamaz');
    if (rate !== base && (!['interest', 'royalty', 'nonresident'].includes(i.kind) || treaty.length < 5)) bad('TREATY', 'Düşük oran yalnız anlaşmalı ülkede olur; anlaşmayı ve belgeyi yazın');
    const tax = whtTax(i.grossCents, rate); const period = periodOf(i.date); const key = supplierKey(taxId, name);
    if (!i.acknowledgeDuplicate && db.prepare(`SELECT 1 FROM wht_payments i WHERE company_id = ? AND period = ? AND kind = ? AND payee_key = ? AND gross_cents = ? AND ${live('i')}`).get(companyId, period, i.kind, key, i.grossCents)) throw new AppError(409, 'POSSIBLE_DUPLICATE', 'Bu ay aynı alıcıya aynı tutar zaten girildi. İkinci ödemeyse onay kutusunu işaretleyin.');
    const memo = name.slice(0, 60); const side = (accountId: number, d: number, c: number) => ({ accountId, debitCents: d, creditCents: c, memo });
    const total = i.invoiced ? (i.totalCents ?? i.grossCents) : i.grossCents;
    if (!Number.isSafeInteger(total) || total < i.grossCents) bad('BAD_AMOUNT', 'KDV dahil tutar, KDV\'siz tutardan küçük olamaz');
    let debit: number;
    if (i.invoiced) {
      const p = partyBalances(db, companyId, 'out', today, key)[0];
      if (!p || p.balance < total) throw new AppError(409, 'NO_OPEN_INVOICE', `Bu alıcıya açık borç ${euroText(Math.max(0, p?.balance ?? 0))}. Faturasını girin ya da "faturası yok" seçin`);
      debit = systemAccount(db, companyId, A.payables);
    } else {
      const a = accountByCode(db, companyId, i.expenseCode); if (!a || a.type !== 'expense' || a.code === A.incomeTax) return bad('BAD_ACCOUNT', 'Gider hesabı geçersiz');
      debit = a.id;
    }
    const lines = [side(debit, total, 0), side(moneyAccount(db, companyId, i.moneyCode), 0, total - tax), ...(tax ? [side(systemAccount(db, companyId, A.whtPayable), 0, tax)] : [])];
    const e = postEntry(db, { companyId, date: i.date, userId, sourceType: 'wht', description: `${KIND_NAME[i.kind]} - ${name.slice(0, 80)}`, lines });
    if (i.invoiced) db.prepare('INSERT INTO payments (company_id, entry_id, direction, party_key, party_name, pay_date, amount_cents, note, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)').run(companyId, e.entryId, 'out', key, name, i.date, total, 'Stopaj', userId, nowIso());
    const id = Number(db.prepare('INSERT INTO wht_payments (company_id, entry_id, lease_id, kind, payee_name, payee_tax_id, payee_key, pay_date, period, gross_cents, rate_bp, tax_cents, treaty, invoiced, rules_version, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, e.entryId, i.leaseId, i.kind, name, taxId, key, i.date, period, i.grossCents, rate, tax, treaty, i.invoiced ? 1 : 0, TAX_RULES_VERSION, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'WHT_RECORDED', { by: userId, whtId: id, entryId: e.entryId, kind: i.kind, gross: i.grossCents, tax });
    return { id, entryId: e.entryId, entryNo: e.entryNo, tax, net: total - tax };
  });
}

export interface WhtRecord { id: number; entryId: number; kind: WhtKind; name: string; taxId: string; date: string; gross: number; rateBp: number; tax: number; leaseId: number | null; invoiced: number }
const SEL = 'SELECT i.id, i.entry_id AS entryId, i.kind, i.payee_name AS name, i.payee_tax_id AS taxId, i.pay_date AS date, i.gross_cents AS gross, i.rate_bp AS rateBp, i.tax_cents AS tax, i.lease_id AS leaseId, i.invoiced FROM wht_payments i';
export const listWht = (db: DB, companyId: number, period: string): WhtRecord[] => db.prepare(`${SEL} WHERE i.company_id = ? AND i.period = ? AND ${live('i')} ORDER BY i.pay_date, i.id`).all(companyId, period) as unknown as WhtRecord[];

export function prepareWht(db: DB, companyId: number, period: string, today = todayLocalDate()): TaxPrepared {
  if (!isMonth(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem geçersiz');
  const co = requireCompany(db, companyId); const c: Checks = { errors: [], warnings: [] }; const recs = listWht(db, companyId, period); const leases = listLeases(db, companyId);
  yearChecks(Number(period.slice(0, 4)), c); if (lastDayOf(period) >= today) c.errors.push('Dönem henüz bitmedi');
  const by = new Map<string, WhtRow>(); const seen = new Map<string, Set<number>>();
  for (const r of recs) {
    const w = by.get(r.taxId) ?? { name: r.name, taxId: r.taxId, interest: 0, royalty: 0, rent: 0, nonresident: 0, special: 0, areaCenti: 0, monthly: 0, tax: 0 }; by.set(r.taxId, w);
    w[r.kind] += r.gross; w.tax += r.tax;
    const l = leases.find((x) => x.id === r.leaseId); const k = seen.get(r.taxId) ?? new Set<number>(); seen.set(r.taxId, k);
    if (l && !k.has(l.id)) { k.add(l.id); w.areaCenti += l.areaCenti; w.monthly += l.monthlyCents; } // aynı sözleşme iki ödemede bir kez sayılır
  }
  const unpaid = leases.filter((l) => l.from <= lastDayOf(period) && (l.to === null || l.to >= `${period}-01`) && !recs.some((r) => r.leaseId === l.id));
  const rows = [...by.values()].sort((a, b) => a.taxId.localeCompare(b.taxId)); const total = rows.reduce((s, r) => s + r.tax, 0); const needed = rows.length > 0;
  if (unpaid.length) c.warnings.push(`Kirası bu ay girilmemiş sözleşme: ${unpaid.map((l) => l.name).join(', ')}`);
  return seal(companyId, co.taxId, { kind: 'wht', period, form: 'WR', due: `${addMonths(period, 1)}-15`, needed, lines: [], rows, payable: total, pension: 0, regime: null, errors: needed ? c.errors : [], warnings: c.warnings });
}

/** Ödenmiş ayın stopajı eksilecekse önce vergi ödemesi iptal edilir. */
export function assertWhtVoidable(db: DB, companyId: number, entryId: number): void {
  const w = db.prepare('SELECT period, tax_cents AS tax FROM wht_payments WHERE entry_id = ?').get(entryId) as { period: string; tax: number } | undefined;
  if (!w) return;
  const total = listWht(db, companyId, w.period).reduce((s, r) => s + r.tax, 0);
  if (paidTax(db, companyId, 'wht', w.period).amount > total - w.tax) throw new AppError(409, 'WHT_PAID', 'Bu ayın stopajı ATK\'ya ödenmiş; önce stopaj ödemesini iptal edin');
}
export interface Certificate { name: string; taxId: string; rows: Array<{ kind: WhtKind; gross: number; tax: number }>; gross: number; tax: number }
export function certificates(db: DB, companyId: number, year: number): Certificate[] {
  const rows = db.prepare(`SELECT MAX(i.payee_name) AS name, i.payee_tax_id AS taxId, i.kind, SUM(i.gross_cents) AS gross, SUM(i.tax_cents) AS tax FROM wht_payments i WHERE i.company_id = ? AND i.period BETWEEN ? AND ? AND ${live('i')} GROUP BY i.payee_tax_id, i.kind ORDER BY 1, 2, 3`).all(companyId, `${year}-01`, `${year}-12`) as Array<{ name: string; taxId: string; kind: WhtKind; gross: number; tax: number }>;
  const m = new Map<string, Certificate>();
  for (const r of rows) { const c = m.get(r.taxId) ?? { name: r.name, taxId: r.taxId, rows: [], gross: 0, tax: 0 }; m.set(r.taxId, c); c.rows.push({ kind: r.kind, gross: r.gross, tax: r.tax }); c.gross += r.gross; c.tax += r.tax; }
  return [...m.values()];
}
