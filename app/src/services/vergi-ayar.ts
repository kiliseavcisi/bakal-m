// Vergi ayarı, dönem girdileri ve beyanların ortak denetimleri (docs/DIGER_BEYANLAR.md §2A).
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { formatCents } from '../core/money.ts';
import { RULES_CHECKED_YEAR, lastDayOf } from '../core/payroll.ts';
import { addMonths } from '../core/dates.ts';
import { INCOME_CLASSES, TAX_FIRST_YEAR, isQuarter, isYear } from '../core/vergi.ts';
import type { IncomeClass, LegalForm, LossRow, Method, Regime } from '../core/vergi.ts';
import { appendAudit, canonicalJson } from './audit.ts';
import { isPeriodLocked } from './ledger.ts';

export type TaxKind = 'quarter' | 'rent' | 'annual' | 'wht';
export const TAX_KINDS: readonly TaxKind[] = ['quarter', 'rent', 'annual', 'wht'];
export interface TaxLine { key: string; label: string; sq: string; cents: number; field: boolean } // field: ATK sayfasında yazılacak kutu
export interface WhtRow { name: string; taxId: string; interest: number; royalty: number; rent: number; nonresident: number; special: number; areaCenti: number; monthly: number; tax: number }
export interface TaxPrepared {
  kind: TaxKind; period: string; form: string; due: string; needed: boolean; lines: TaxLine[]; rows: WhtRow[]; payable: number; pension: number; regime: Regime | null;
  errors: string[]; warnings: string[]; hash: string;
}
export interface TaxSettings { year: number; form: LegalForm; regime: Regime; method: Method; startYear: number; classes: Record<string, IncomeClass>; inherited: boolean }

export function requireCompany(db: DB, companyId: number): { name: string; taxId: string } {
  const c = db.prepare('SELECT name, tax_id AS taxId FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId) as { name: string; taxId: string } | undefined;
  if (!c) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  return c;
}
/** O yılın son ayarı; yoksa önceki yılların en yenisi (inherited). */
export function taxSettings(db: DB, companyId: number, year: number): TaxSettings | null {
  const r = db.prepare('SELECT year, form, regime, method, start_year AS startYear, classes FROM tax_settings WHERE company_id = ? AND year <= ? ORDER BY year DESC, id DESC LIMIT 1').get(companyId, year) as (Omit<TaxSettings, 'classes' | 'inherited'> & { classes: string }) | undefined;
  return r ? { ...r, classes: JSON.parse(r.classes) as Record<string, IncomeClass>, inherited: r.year !== year } : null;
}
export function saveTaxSettings(db: DB, userId: number, companyId: number, i: { year: number; form: string; regime: string; method: string; startYear: number; classes: Record<string, unknown> }): void {
  const bad = (m: string): never => { throw new AppError(422, 'BAD_SETTINGS', m); };
  if (!Number.isInteger(i.year) || i.year < TAX_FIRST_YEAR || i.year > 2100) bad(`Yıl ${TAX_FIRST_YEAR} ya da sonrası olmalı`);
  if (i.form !== 'company' && i.form !== 'person') bad('Firmanın türünü seçin');
  if (i.regime !== 'small' && i.regime !== 'real') bad('Vergi usulünü seçin');
  if (i.method !== 'estimate' && i.method !== 'prior110') bad('Avans yolunu seçin');
  if (!Number.isInteger(i.startYear) || i.startYear < 1950 || i.startYear > i.year) bad('İşe başlama yılı geçersiz');
  if (Object.keys(i.classes).length > 500) bad('Çok fazla hesap');
  tx(db, () => {
    requireCompany(db, companyId);
    for (const [code, c] of Object.entries(i.classes)) {
      if (!(INCOME_CLASSES as readonly unknown[]).includes(c)) bad(`${code} hesabının sınıfı geçersiz`);
      if (!db.prepare("SELECT 1 FROM accounts WHERE company_id = ? AND code = ? AND type = 'income'").get(companyId, code)) bad(`${code} bu firmada gelir hesabı değil`);
    }
    db.prepare('INSERT INTO tax_settings (company_id, year, form, regime, method, start_year, classes, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)').run(companyId, i.year, i.form, i.regime, i.method, i.startYear, JSON.stringify(i.classes), userId, nowIso());
    appendAudit(db, companyId, 'TAX_SETTINGS_SAVED', { by: userId, year: i.year, form: i.form, regime: i.regime, method: i.method });
  });
}

// ---- Dönem girdileri: programın bilemeyeceği rakamlar ----
export const QUARTER_FIELDS = ['withheld', 'rentWithheld', 'expectedProfit', 'priorTax', 'ownerPension'] as const;
export const ANNUAL_FIELDS = ['foreignProfit', 'otherIncome', 'exempt', 'nonDeductible', 'representation', 'donations', 'allowance', 'ownerPension', 'foreignTax', 'withheld', 'advancesOutside', 'priorExcess'] as const;
export type QuarterInput = Record<(typeof QUARTER_FIELDS)[number], number | null> & { priorLoss: boolean };
export type AnnualAdj = Record<(typeof ANNUAL_FIELDS)[number], number | null> & { losses: LossRow[] };
export function taxInput<T>(db: DB, companyId: number, kind: 'quarter' | 'annual', period: string): T | null {
  const r = db.prepare('SELECT data FROM tax_inputs WHERE company_id = ? AND kind = ? AND period = ? ORDER BY id DESC LIMIT 1').get(companyId, kind, period) as { data: string } | undefined;
  return r ? (JSON.parse(r.data) as T) : null;
}
export function saveTaxInput(db: DB, userId: number, companyId: number, kind: string, period: string, values: Record<string, number | null>, extra: { priorLoss?: boolean; losses?: LossRow[] }): void {
  if (!(kind === 'quarter' && isQuarter(period)) && !(kind === 'annual' && isYear(period))) throw new AppError(400, 'BAD_PERIOD', 'Dönem geçersiz');
  const data: Record<string, unknown> = {};
  for (const f of kind === 'quarter' ? QUARTER_FIELDS : ANNUAL_FIELDS) {
    const v = values[f] ?? null;
    if (v !== null && (!Number.isSafeInteger(v) || v < 0)) throw new AppError(422, 'BAD_AMOUNT', 'Tutar eksi olamaz');
    data[f] = v;
  }
  if (kind === 'quarter') data.priorLoss = extra.priorLoss === true;
  else {
    const losses = extra.losses ?? []; const y = Number(period);
    if (losses.length > 10 || new Set(losses.map((l) => l.year)).size !== losses.length) throw new AppError(422, 'BAD_LOSS', 'Her zarar yılı bir kez yazılır');
    for (const l of losses) if (!Number.isInteger(l.year) || l.year >= y || l.year < y - 20 || !Number.isSafeInteger(l.amount) || l.amount <= 0) throw new AppError(422, 'BAD_LOSS', 'Zarar yılı beyan yılından önce, tutarı sıfırdan büyük olmalı');
    data.losses = losses.map((l) => ({ year: l.year, amount: l.amount })).sort((a, b) => a.year - b.year);
  }
  tx(db, () => {
    requireCompany(db, companyId);
    db.prepare('INSERT INTO tax_inputs (company_id, kind, period, data, created_by, created_at) VALUES (?,?,?,?,?,?)').run(companyId, kind, period, JSON.stringify(data), userId, nowIso());
    appendAudit(db, companyId, 'TAX_INPUT_SAVED', { by: userId, kind, period });
  });
}

// ---- Ortak denetimler ----
export interface Checks { errors: string[]; warnings: string[] }
export function yearChecks(year: number, c: Checks): void {
  if (year < TAX_FIRST_YEAR) c.errors.push(`${TAX_FIRST_YEAR} öncesinin vergi kuralları programda yok`);
  if (year > RULES_CHECKED_YEAR) c.warnings.push(`Vergi kuralları en son Aralık ${RULES_CHECKED_YEAR}'da kontrol edildi. ${year} için değişip değişmediğini doğrulayın.`);
}
/** Defter o aralık için tam mı? Emin olunamayan her şey hata ya da uyarı olur. */
export function bookChecks(db: DB, companyId: number, from: string, to: string, today: string, c: Checks, docs: 'block' | 'warn' = 'block'): void {
  if (to >= today) c.errors.push('Dönem henüz bitmedi');
  const waiting = (db.prepare(`SELECT COUNT(*) AS n FROM documents d WHERE d.company_id = ? AND (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE'`).get(companyId) as { n: number }).n;
  // Üç aylık vergi yalnız gelirden ya da tahminden doğar; bekleyen alış belgesi onu durdurmaz, eksik satış ayrıca engellenir.
  if (waiting) c[docs === 'warn' ? 'warnings' : 'errors'].push(`${waiting} belge onay bekliyor`);
  const first = (db.prepare("SELECT MIN(period) AS p FROM journal_entries WHERE company_id = ? AND source_type <> 'opening'").get(companyId) as { p: string | null }).p;
  if (first && first > from.slice(0, 7) && first <= to.slice(0, 7)) c.warnings.push(`Defter ${first} ayında başlıyor; önceki ayların geliri bu hesapta yok`);
  const income = db.prepare("SELECT 1 FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id WHERE e.company_id = ? AND e.period = ? AND a.type = 'income' LIMIT 1");
  const none = db.prepare('SELECT no_sales AS n FROM periods WHERE company_id = ? AND period = ?');
  const empty: string[] = [], open: string[] = [];
  for (let m = from.slice(0, 7); m <= to.slice(0, 7); m = addMonths(m, 1)) {
    if (lastDayOf(m) >= today) break;
    if (!(first && m < first) && !income.get(companyId, m) && (none.get(companyId, m) as { n: number } | undefined)?.n !== 1) empty.push(m);
    if (!isPeriodLocked(db, companyId, m)) open.push(m);
  }
  if (empty.length) c.errors.push(`Satışı girilmemiş ay var: ${empty.join(', ')}. Satış yoksa ay kapanışında "bu ay satış yok" işaretleyin`);
  if (open.length) c.warnings.push(`Kilitlenmemiş ay var: ${open.join(', ')}. Sonradan girilen kayıt rakamı değiştirir`);
}
/** Gelir hesaplarının dönem toplamı, vergi sınıfına göre. */
export function incomeByClass(db: DB, companyId: number, from: string, to: string, classes: Record<string, IncomeClass>): { sums: Record<IncomeClass, number>; missing: string[] } {
  const rows = db.prepare(`SELECT a.code, a.name, SUM(l.credit_cents - l.debit_cents) AS c FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id
    WHERE e.company_id = ? AND a.type = 'income' AND e.entry_date BETWEEN ? AND ? GROUP BY a.id HAVING c <> 0 ORDER BY a.code`).all(companyId, from, to) as Array<{ code: string; name: string; c: number }>;
  const sums: Record<IncomeClass, number> = { trade: 0, service: 0, rent: 0, exempt: 0 }; const missing: string[] = [];
  for (const r of rows) { const k = classes[r.code]; if (k) sums[k] += r.c; else missing.push(`${r.code} ${r.name}`); }
  return { sums, missing };
}
export function incomeAccounts(db: DB, companyId: number, year: number): Array<{ code: string; name: string; amount: number }> {
  return db.prepare(`SELECT a.code, a.name, COALESCE((SELECT SUM(l.credit_cents - l.debit_cents) FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id WHERE l.account_id = a.id AND e.entry_date BETWEEN ? AND ?), 0) AS amount
    FROM accounts a WHERE a.company_id = ? AND a.type = 'income' ORDER BY a.code`).all(`${year}-01-01`, `${year}-12-31`, companyId) as Array<{ code: string; name: string; amount: number }>;
}
export const paidTax = (db: DB, companyId: number, kind: TaxKind, period: string): { amount: number; tax: number; advanceUsed: number; count: number } =>
  db.prepare(`SELECT COALESCE(SUM(amount_cents),0) AS amount, COALESCE(SUM(tax_cents),0) AS tax, COALESCE(SUM(advance_used_cents),0) AS advanceUsed, COUNT(*) AS count FROM tax_payments i WHERE company_id = ? AND kind = ? AND period = ? AND ${live('i')}`).get(companyId, kind, period) as { amount: number; tax: number; advanceUsed: number; count: number };

export function seal(companyId: number, taxId: string, p: Omit<TaxPrepared, 'hash'>): TaxPrepared {
  if (!taxId) p.errors.push('Firmanın vergi/NUI numarası yazılı değil');
  const hash = createHash('sha256').update(canonicalJson({ companyId, taxId, kind: p.kind, period: p.period, form: p.form, regime: p.regime ?? '', lines: p.lines.map((l) => ({ k: l.key, c: l.cents })), rows: p.rows as unknown as Array<Record<string, unknown>>, payable: p.payable, pension: p.pension })).digest('hex');
  return { ...p, errors: [...new Set(p.errors)], warnings: [...new Set(p.warnings)], hash };
}
export const euroText = (c: number): string => `${formatCents(c)} €`;
