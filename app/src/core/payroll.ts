// Kosova bordro kuralları (docs/BORDRO_MUKELLEF_ATK_V3.md §1). Saf hesap: tamsayı cent, tarihli kurallar.
import { assertCents } from './money.ts';

export const PAYROLL_RULES_VERSION = 'KS-BORDRO-2026.12';
/** Kuralların resmî kaynaktan son kontrol yılı; sonraki yılın döneminde uyarı çıkar. */
export const RULES_CHECKED_YEAR = 2026;
const FIRST_PERIOD = '2024-09'; // Kanun 08/L-142 (23.08.2024) dilimlerinin tam uygulandığı ilk ay
const B1 = 250_00, B2 = 450_00;
const MIN_WAGE: ReadonlyArray<[string, number]> = [['2026-07', 500_00], ['2026-01', 425_00]];

export const rulesKnown = (period: string): boolean => period >= FIRST_PERIOD;
/** null: o dönem için asgari ücret programda tanımlı değil */
export const minWage = (period: string): number | null => MIN_WAGE.find(([from]) => period >= from)?.[1] ?? null;
const pct = (c: number, p: number): number => Math.round((c * p) / 100);

export function wageTax(base: number, primary: boolean): number {
  if (!primary) return pct(base, 10);
  // Dilimler tek seferde yuvarlanır (cent×yüzde tamsayı)
  return Math.round((Math.max(0, Math.min(base, B2) - B1) * 8 + Math.max(0, base - B2) * 10) / 100);
}

export interface PayInput { base: number; overtimeH: number; holidayH: number; nightH: number; bonus: number; deduction: number }
export interface PayTerms { gross: number; weeklyHours: number; primary: boolean; pension: boolean; taxable: boolean; employerFloor: number }
export interface PayResult { base: number; overtime: number; holiday: number; night: number; bonus: number; gross: number; employeePension: number; employerPension: number; taxBase: number; tax: number; deduction: number; net: number }

/** Saat, yarım/çeyrek girilebilsin diye yüzde bir saat cinsinden tamsayıdır (1,5 saat = 150). */
export function computePay(i: PayInput, t: PayTerms): PayResult {
  for (const [k, v] of Object.entries(i)) { assertCents(v, k); if (v < 0) throw new Error(`${k} eksi olamaz`); }
  const hours = (h: number, factor: number): number => Math.round((t.gross * 12 * h * factor) / (52 * t.weeklyHours * 100 * 100));
  const overtime = hours(i.overtimeH, 130), holiday = hours(i.holidayH, 150), night = hours(i.nightH, 30);
  const gross = i.base + overtime + holiday + night + i.bonus;
  const employeePension = t.pension ? pct(gross, 5) : 0;
  const employerPension = t.pension ? pct(Math.max(gross, t.employerFloor), 5) : 0;
  const taxBase = gross - employeePension;
  const tax = t.taxable ? wageTax(taxBase, t.primary) : 0;
  return { base: i.base, overtime, holiday, night, bonus: i.bonus, gross, employeePension, employerPension, taxBase, tax, deduction: i.deduction, net: gross - employeePension - tax - i.deduction };
}

const dim = (p: string): number => new Date(Date.UTC(Number(p.slice(0, 4)), Number(p.slice(5, 7)), 0)).getUTCDate();
export const lastDayOf = (p: string): string => `${p}-${String(dim(p)).padStart(2, '0')}`;
/** Dönemde çalışılan takvim günü (giriş/çıkış dahil) ve ayın gün sayısı. */
export function daysIn(period: string, start: string, end: string | null): { days: number; of: number } {
  const of = dim(period), first = `${period}-01`, last = lastDayOf(period);
  const a = start > first ? start : first, b = end !== null && end < last ? end : last;
  return { days: a > b ? 0 : Number(b.slice(8)) - Number(a.slice(8)) + 1, of };
}
export function ageOn(birth: string, date: string): number {
  return Number(date.slice(0, 4)) - Number(birth.slice(0, 4)) - (date.slice(5) < birth.slice(5) ? 1 : 0);
}
