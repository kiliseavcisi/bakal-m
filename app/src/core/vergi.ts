// Üç aylık ve yıllık vergi, stopaj kuralları (docs/DIGER_BEYANLAR.md §1). Saf hesap: tamsayı cent, veritabanı yok.
import { addMonths } from './dates.ts';
import { assertCents } from './money.ts';
import { lastDayOf } from './payroll.ts';

export const TAX_RULES_VERSION = 'KS-VERGI-2026.12';
export const TAX_FIRST_YEAR = 2025;
export type LegalForm = 'company' | 'person';
export type Regime = 'small' | 'real';
export type Method = 'estimate' | 'prior110';
export type IncomeClass = 'trade' | 'service' | 'rent' | 'exempt';
export const INCOME_CLASSES: readonly IncomeClass[] = ['trade', 'service', 'rent', 'exempt'];
export const SMALL_LIMIT: Readonly<Record<LegalForm, number>> = { company: 30_000_00, person: 50_000_00 };
export const MIN_QUARTER = 37_50;
export const LOSS_YEARS: Readonly<Record<LegalForm, number>> = { company: 4, person: 6 };

const pct = (c: number, p: number): number => Math.round((assertCents(c) * p) / 100);
/** a × b / c, ara çarpım güvenli tamsayıyı aşmasın diye BigInt; sonuç aşağı yuvarlanır. */
const share = (a: number, b: number, c: number): number => (c <= 0 ? 0 : Number((BigInt(a) * BigInt(b)) / BigInt(c)));

// ---- Dönem ----
export const isQuarter = (p: string): boolean => /^20\d\d-Q[1-4]$/.test(p);
export const isYear = (p: string): boolean => /^20\d\d$/.test(p);
export const isMonth = (p: string): boolean => /^20\d\d-(0[1-9]|1[0-2])$/.test(p);
export const quarterOf = (month: string): string => `${month.slice(0, 4)}-Q${Math.ceil(Number(month.slice(5, 7)) / 3)}`;
export function quarterMonths(q: string): [string, string, string] {
  const first = `${q.slice(0, 4)}-${String((Number(q[6]) - 1) * 3 + 1).padStart(2, '0')}`;
  return [first, addMonths(first, 1), addMonths(first, 2)];
}
export function quarterRange(q: string): { from: string; to: string; due: string } {
  const m = quarterMonths(q);
  return { from: `${m[0]}-01`, to: lastDayOf(m[2]), due: `${addMonths(m[2], 1)}-15` };
}

// ---- Üç aylık ----
export interface SmallQuarter { trade3: number; service9: number; business: number; minimum: boolean; rent9: number }
/** Küçük mükellef: %3 + %9, gelir varsa en az 37,50 €. Kira ayrı: brütün %90'ının %10'u. */
export function smallQuarter(income: { trade: number; service: number; rent: number }): SmallQuarter {
  for (const v of Object.values(income)) if (assertCents(v) < 0) throw new RangeError('gelir eksi olamaz');
  const trade3 = pct(income.trade, 3), service9 = pct(income.service, 9), sum = trade3 + service9;
  const any = income.trade + income.service > 0;
  return { trade3, service9, business: any ? Math.max(sum, MIN_QUARTER) : 0, minimum: any && sum < MIN_QUARTER, rent9: pct(income.rent, 9) };
}
export function yearTax(form: LegalForm, base: number): number {
  const b = Math.max(0, assertCents(base));
  if (form === 'company') return pct(b, 10);
  return Math.round((Math.max(0, Math.min(b, 5400_00) - 3000_00) * 8 + Math.max(0, b - 5400_00) * 10) / 100); // 08/L-142
}
export function realQuarter(form: LegalForm, method: Method, expectedProfit: number, priorTax: number): { yearTax: number; quarter: number } {
  const y = method === 'estimate' ? yearTax(form, expectedProfit) : pct(priorTax, 110);
  return { yearTax: y, quarter: Math.round(y / 4) };
}

// ---- Yıllık ----
export interface LossRow { year: number; amount: number }
export interface AnnualInput {
  form: LegalForm; year: number;
  profit: number;       // defterdeki kâr (gider düşülmüş), eksi olabilir
  bookedTax: number;    // giderde duran gelir/kurumlar vergisi (5310)
  grossIncome: number;
  foreignProfit: number; otherIncome: number; exempt: number; nonDeductible: number; representation: number; donations: number; allowance: number; ownerPension: number;
  losses: LossRow[]; foreignTax: number; withheld: number; advances: number; priorExcess: number;
}
export interface AnnualResult { repExcess: number; donationLimit: number; donationExcess: number; adjusted: number; lossUsed: number; lossesUsed: LossRow[]; taxable: number; newLoss: number; tax: number; foreignCredit: number; netTax: number; payable: number; excess: number }
export function annualTax(i: AnnualInput): AnnualResult {
  for (const [k, v] of Object.entries(i)) if (typeof v === 'number' && k !== 'year') { assertCents(v, k); if (v < 0 && k !== 'profit' && k !== 'bookedTax') throw new RangeError(`${k} eksi olamaz`); }
  const repExcess = Math.max(0, i.representation - Math.max(0, pct(i.grossIncome, 1)));
  const before = i.profit + i.bookedTax + i.otherIncome + i.nonDeductible + repExcess - i.exempt - i.allowance - i.ownerPension;
  const donationLimit = Math.max(0, pct(before + i.donations, 10)); // sınır, bağış düşülmeden önceki matrahtan
  const donationExcess = Math.max(0, i.donations - donationLimit);
  const adjusted = before + donationExcess;
  let left = Math.max(0, adjusted); const lossesUsed: LossRow[] = [];
  for (const l of [...i.losses].sort((a, b) => a.year - b.year)) { const u = Math.min(left, l.amount); if (u > 0) { lossesUsed.push({ year: l.year, amount: u }); left -= u; } }
  const tax = yearTax(i.form, left);
  const foreignCredit = Math.min(i.foreignTax, share(tax, Math.min(i.foreignProfit, left), left));
  const netTax = tax - foreignCredit; const balance = netTax - i.withheld - i.advances - i.priorExcess;
  return { repExcess, donationLimit, donationExcess, adjusted, lossUsed: Math.max(0, adjusted) - left, lossesUsed, taxable: left, newLoss: Math.max(0, -adjusted), tax, foreignCredit, netTax, payable: Math.max(0, balance), excess: Math.max(0, -balance) };
}
export const lossExpired = (form: LegalForm, lossYear: number, year: number): boolean => lossYear + LOSS_YEARS[form] < year;

// ---- Stopaj ----
export type WhtKind = 'rent' | 'interest' | 'royalty' | 'nonresident' | 'special';
export const WHT_KINDS: readonly WhtKind[] = ['rent', 'interest', 'royalty', 'nonresident', 'special'];
/** Oran, yüzde birin yüzde biri (%9 = 900). */
export function whtRate(kind: WhtKind, payer: LegalForm): number {
  return { rent: 900, interest: 1000, royalty: 1000, nonresident: 500, special: payer === 'company' ? 100 : 300 }[kind];
}
export const whtTax = (gross: number, rateBp: number): number => Math.round((assertCents(gross) * rateBp) / 10_000);

// ---- EDI çalışan kaydı ----
export const STAFF_REGISTER_BY = '2026-10-31';
export const STAFF_NOTICE_DAY = '2026-08-20';
export const dayBefore = (d: string): string => new Date(Date.parse(`${d}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10);
export const staffDue = (start: string): string => (start <= STAFF_REGISTER_BY ? STAFF_REGISTER_BY : dayBefore(start));
