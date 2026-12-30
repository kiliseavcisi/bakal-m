// Çalışanlar ve aylık bordro (docs/BORDRO_MUKELLEF_ATK_V3.md §2A-2B).
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { addMonths, isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { ACCOUNT_CODES as A } from '../core/ledger.ts';
import type { LineInput } from '../core/ledger.ts';
import { formatCents } from '../core/money.ts';
import { PAYROLL_RULES_VERSION, RULES_CHECKED_YEAR, ageOn, computePay, daysIn, lastDayOf, minWage, rulesKnown } from '../core/payroll.ts';
import type { PayInput, PayResult } from '../core/payroll.ts';
import { appendAudit } from './audit.ts';
import { moneyAccount, postEntry, systemAccount } from './ledger.ts';

const bad = (code: string, m: string): never => { throw new AppError(422, code, m); };
const PERIOD = /^\d{4}-(0[1-9]|1[0-2])$/;
export interface EmployeeInput { firstName: string; lastName: string; personalNo: string; birthDate: string; startDate: string; endDate: string | null; grossCents: number; weeklyHours: number; primary: boolean; pension: boolean; taxable: boolean }
export interface Employee extends EmployeeInput { id: number }
const SEL = `SELECT id, first_name AS firstName, last_name AS lastName, personal_no AS personalNo, birth_date AS birthDate, start_date AS startDate, end_date AS endDate, gross_cents AS grossCents, weekly_hours AS weeklyHours, primary_job AS "primary", pension, taxable FROM employees`;
const UPD = 'UPDATE employees SET first_name=?, last_name=?, personal_no=?, birth_date=?, start_date=?, end_date=?, gross_cents=?, weekly_hours=?, primary_job=?, pension=?, taxable=?';
const fix = (r: Record<string, unknown>): Employee => ({ ...r, primary: r.primary === 1, pension: r.pension === 1, taxable: r.taxable === 1 }) as unknown as Employee;

export function listEmployees(db: DB, companyId: number): Employee[] {
  return (db.prepare(`${SEL} WHERE company_id = ? AND cancelled_at IS NULL ORDER BY end_date IS NOT NULL, first_name, last_name LIMIT 2000`).all(companyId) as Array<Record<string, unknown>>).map(fix);
}
export function saveEmployee(db: DB, userId: number, companyId: number, id: number | null, i: EmployeeInput, today = todayLocalDate()): { id: number } {
  const e = { ...i, firstName: i.firstName.trim(), lastName: i.lastName.trim(), personalNo: i.personalNo.replace(/\s/g, '') };
  if (!e.firstName || !e.lastName || e.firstName.length > 80 || e.lastName.length > 80) bad('BAD_NAME', 'Ad ve soyad gerekli');
  if (!/^\d{10}$/.test(e.personalNo)) bad('BAD_PERSONAL_NO', 'Kişisel numara 10 rakam olmalı');
  if (!isValidDate(e.birthDate) && !/^19[2-8]\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/.test(e.birthDate)) bad('BAD_DATE', 'Doğum tarihi geçersiz');
  if (!isValidDate(e.startDate)) bad('BAD_DATE', 'İşe giriş tarihi geçersiz');
  if (e.endDate !== null && (!isValidDate(e.endDate) || e.endDate < e.startDate)) bad('BAD_DATE', 'Çıkış tarihi giriş tarihinden önce olamaz');
  if (ageOn(e.birthDate, e.startDate) < 15 || ageOn(e.birthDate, today) > 100) bad('BAD_AGE', 'Doğum tarihini kontrol edin');
  if (!Number.isSafeInteger(e.grossCents) || e.grossCents <= 0 || e.grossCents > 100_000_00) bad('BAD_AMOUNT', 'Brüt ücret geçersiz');
  if (!Number.isInteger(e.weeklyHours) || e.weeklyHours < 1 || e.weeklyHours > 48) bad('BAD_HOURS', 'Haftalık saat 1–48 olmalı');
  const vals = [e.firstName, e.lastName, e.personalNo, e.birthDate, e.startDate, e.endDate, e.grossCents, e.weeklyHours, Number(e.primary), Number(e.pension), Number(e.taxable)];
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const dup = db.prepare('SELECT id, cancelled_at AS c FROM employees WHERE company_id = ? AND personal_no = ?').get(companyId, e.personalNo) as { id: number; c: string | null } | undefined;
    if (dup && dup.id !== id && !(id === null && dup.c)) throw new AppError(409, 'EMPLOYEE_EXISTS', 'Bu kişisel numarayla kayıtlı çalışan var');
    // Geri alınmış listeden kalan kayıt: aynı numara yeniden eklenince o satır canlanır
    if (id === null && dup) {
      db.prepare(`${UPD}, cancelled_at = NULL WHERE id = ?`).run(...vals, dup.id);
      appendAudit(db, companyId, 'EMPLOYEE_ADDED', { by: userId, employeeId: dup.id });
      return { id: dup.id };
    }
    if (id === null) {
      const n = Number(db.prepare('INSERT INTO employees (first_name, last_name, personal_no, birth_date, start_date, end_date, gross_cents, weekly_hours, primary_job, pension, taxable, company_id, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)').run(...vals, companyId, userId, nowIso()).lastInsertRowid);
      appendAudit(db, companyId, 'EMPLOYEE_ADDED', { by: userId, employeeId: n });
      return { id: n };
    }
    const row = db.prepare(`${SEL} WHERE id = ? AND company_id = ? AND cancelled_at IS NULL`).get(id, companyId) as Record<string, unknown> | undefined;
    if (!row) throw new AppError(404, 'NOT_FOUND', 'Çalışan bulunamadı');
    const old = fix(row);
    const fields = (Object.keys(e) as Array<keyof EmployeeInput>).filter((k) => old[k] !== e[k]);
    db.prepare(`${UPD} WHERE id = ?`).run(...vals, id);
    if (fields.length) appendAudit(db, companyId, 'EMPLOYEE_CHANGED', { by: userId, employeeId: id, fields }); // değerler kişisel: yazılmaz
    return { id };
  });
}

export interface PayRow extends Partial<PayInput> { employeeId: number }
export interface PreviewLine extends PayResult { employeeId: number; name: string; personalNo: string; suggestedBase: number; days: number; of: number; belowMin: boolean; warnings: string[] }
export interface Preview { period: string; lines: PreviewLine[]; totals: Record<'gross' | 'employeePension' | 'employerPension' | 'tax' | 'deduction' | 'net', number>; warnings: string[]; due: string }

/** rows boşsa dönemde çalışan herkes önerilen temel ücretle gelir. */
export function previewPayroll(db: DB, companyId: number, period: string, rows: PayRow[], today = todayLocalDate()): Preview {
  if (!PERIOD.test(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem YYYY-AA olmalı');
  if (period > today.slice(0, 7)) bad('FUTURE_PERIOD', 'Gelecek ayın bordrosu yapılamaz');
  if (!rulesKnown(period)) bad('NO_RULES', 'Bu dönemin vergi oranları programda tanımlı değil (Eylül 2024 öncesi)');
  const all = listEmployees(db, companyId).filter((e) => daysIn(period, e.startDate, e.endDate).days > 0);
  const use = rows.length ? rows : all.map((e) => ({ employeeId: e.id }) as PayRow);
  if (new Set(use.map((r) => r.employeeId)).size !== use.length) bad('DUPLICATE_ROW', 'Aynı çalışan iki kez listede');
  const min = minWage(period);
  const warnings: string[] = [];
  if (Number(period.slice(0, 4)) > RULES_CHECKED_YEAR) warnings.push(`Vergi oranları ve asgari ücret en son Aralık ${RULES_CHECKED_YEAR}'da kontrol edildi. ${period.slice(0, 4)} için değişip değişmediğini doğrulayın.`);
  if (min === null) warnings.push('Bu dönemin asgari ücreti programda yok; karşılaştırma yapılmadı.');
  const missing = all.filter((e) => !use.some((r) => r.employeeId === e.id));
  if (missing.length) warnings.push(`Bordroya alınmayan çalışan: ${missing.map((e) => `${e.firstName} ${e.lastName}`).join(', ')}`);
  const lines = use.map((r) => {
    const e = all.find((x) => x.id === r.employeeId);
    if (!e) return bad('BAD_EMPLOYEE', 'Çalışan bulunamadı veya bu dönemde çalışmıyor');
    const { days, of } = daysIn(period, e.startDate, e.endDate);
    const suggestedBase = Math.round((e.grossCents * days) / of);
    const name = `${e.firstName} ${e.lastName}`;
    const inp: PayInput = { base: r.base ?? suggestedBase, overtimeH: r.overtimeH ?? 0, holidayH: r.holidayH ?? 0, nightH: r.nightH ?? 0, bonus: r.bonus ?? 0, deduction: r.deduction ?? 0 };
    for (const [k, v] of Object.entries(inp)) if (!Number.isSafeInteger(v) || v < 0 || v > 100_000_00) bad('BAD_AMOUNT', `${name}: ${k} geçersiz`);
    if (inp.overtimeH + inp.holidayH > 300_00 || inp.nightH > 744_00) bad('BAD_HOURS', `${name}: saat sayısı bir ay için çok yüksek`);
    const full = e.weeklyHours >= 40 && days === of;
    const terms = { gross: e.grossCents, weeklyHours: e.weeklyHours, primary: e.primary, pension: e.pension, taxable: e.taxable, employerFloor: full && min !== null ? min : 0 };
    const p = computePay(inp, terms);
    if (p.gross === 0) bad('ZERO_PAY', `${name}: brüt sıfır; bu ay ücreti yoksa listeden çıkarın`);
    if (p.net < 0) bad('NEGATIVE_NET', `${name}: kesintiler net ücreti aşıyor`);
    const w: string[] = [];
    const belowMin = full && min !== null && p.gross < min;
    if (belowMin) w.push(`Brüt, asgari ücretin (${formatCents(min as number)} €) altında`);
    if (e.pension && ageOn(e.birthDate, lastDayOf(period)) >= 65) w.push('65 yaşını doldurmuş; emeklilik katkısını kontrol edin');
    if (days < of && r.base === undefined) w.push(`${of} günün ${days} günü çalıştı; ücret güne göre hesaplandı`);
    return { ...p, employeeId: e.id, name, personalNo: e.personalNo, suggestedBase, days, of, belowMin, warnings: w };
  });
  const s = (k: 'gross' | 'employeePension' | 'employerPension' | 'tax' | 'deduction' | 'net'): number => lines.reduce((a, l) => a + l[k], 0);
  return { period, lines, warnings, totals: { gross: s('gross'), employeePension: s('employeePension'), employerPension: s('employerPension'), tax: s('tax'), deduction: s('deduction'), net: s('net') }, due: `${addMonths(period, 1)}-15` };
}

export function postPayroll(db: DB, userId: number, companyId: number, period: string, rows: PayRow[], expectedNet: number, acknowledge: boolean, today = todayLocalDate()): { payrollId: number; entryId: number; entryNo: number } {
  if (rows.length < 1) bad('EMPTY', 'Bordroda çalışan yok');
  return tx(db, () => {
    const p = previewPayroll(db, companyId, period, rows, today);
    if (p.totals.net !== expectedNet) throw new AppError(409, 'CHANGED', 'Hesap, ekrandaki tutardan farklı çıktı. Bilgiler değişmiş olabilir; yeniden hesaplayın.');
    if (p.lines.some((l) => l.belowMin) && !acknowledge) throw new AppError(409, 'BELOW_MIN', 'Asgari ücretin altında ücret var. Doğruysa onay kutusunu işaretleyin.');
    if (db.prepare(`SELECT 1 FROM payrolls i WHERE company_id = ? AND period = ? AND ${live('i')}`).get(companyId, period)) throw new AppError(409, 'PAYROLL_EXISTS', 'Bu ayın bordrosu zaten kayıtlı; önce iptal edin');
    const t = p.totals; const last = lastDayOf(period);
    const acc = (code: string): number => systemAccount(db, companyId, code);
    const raw: Array<[string, number, number]> = [[A.wages, t.gross, 0], [A.employerPension, t.employerPension, 0], [A.wagesPayable, 0, t.net], [A.wageTax, 0, t.tax], [A.pension, 0, t.employeePension + t.employerPension], [A.staffAdvance, 0, t.deduction]];
    const lines: LineInput[] = raw.filter(([, d, c]) => d + c > 0).map(([c, debitCents, creditCents]) => ({ accountId: acc(c), debitCents, creditCents, memo: `Bordro ${period}` }));
    const e = postEntry(db, { companyId, userId, date: last < today ? last : today, sourceType: 'payroll', description: `Bordro ${period} (${p.lines.length} çalışan)`, lines });
    const payrollId = Number(db.prepare('INSERT INTO payrolls (company_id, entry_id, period, gross_cents, employee_pension_cents, employer_pension_cents, tax_cents, deduction_cents, net_cents, rules_version, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, e.entryId, period, t.gross, t.employeePension, t.employerPension, t.tax, t.deduction, t.net, PAYROLL_RULES_VERSION, userId, nowIso()).lastInsertRowid);
    const ins = db.prepare(`INSERT INTO payroll_lines (payroll_id, employee_id, first_name, last_name, personal_no, primary_job, pension, taxable, base_cents, overtime_cents, holiday_cents, night_cents, bonus_cents, gross_cents, employee_pension_cents, employer_pension_cents, tax_base_cents, tax_cents, deduction_cents, net_cents)
      SELECT ?, id, first_name, last_name, personal_no, primary_job, pension, taxable, ?,?,?,?,?,?,?,?,?,?,?,? FROM employees WHERE id = ?`);
    for (const l of p.lines) ins.run(payrollId, l.base, l.overtime, l.holiday, l.night, l.bonus, l.gross, l.employeePension, l.employerPension, l.taxBase, l.tax, l.deduction, l.net, l.employeeId);
    appendAudit(db, companyId, 'PAYROLL_POSTED', { by: userId, payrollId, entryId: e.entryId, period, count: p.lines.length, gross: t.gross, rules: PAYROLL_RULES_VERSION });
    return { payrollId, entryId: e.entryId, entryNo: e.entryNo };
  });
}

export function payPayroll(db: DB, userId: number, companyId: number, payrollId: number, kind: string, date: string, accountCode: string, today = todayLocalDate()): { entryId: number; entryNo: number } {
  if (kind !== 'net' && kind !== 'state') throw new AppError(400, 'BAD_INPUT', 'Ödeme türü geçersiz');
  if (!isValidDate(date) || date > today) bad('BAD_DATE', 'Tarih geçersiz veya gelecekte');
  return tx(db, () => {
    const p = db.prepare(`SELECT period, net_cents AS net, tax_cents AS tax, employee_pension_cents + employer_pension_cents AS pen FROM payrolls i WHERE id = ? AND company_id = ? AND ${live('i')}`).get(payrollId, companyId) as { period: string; net: number; tax: number; pen: number } | undefined;
    if (!p) throw new AppError(404, 'NOT_FOUND', 'Bordro bulunamadı');
    if (periodOf(date) < p.period) bad('BAD_DATE', 'Ödeme tarihi bordro ayından önce olamaz');
    if (db.prepare(`SELECT 1 FROM payroll_payments i WHERE payroll_id = ? AND kind = ? AND ${live('i')}`).get(payrollId, kind)) throw new AppError(409, 'ALREADY_PAID', 'Bu ödeme zaten kayıtlı');
    const dr: Array<[string, number]> = kind === 'net' ? [[A.wagesPayable, p.net]] : [[A.wageTax, p.tax], [A.pension, p.pen]];
    const total = dr.reduce((s, [, c]) => s + c, 0);
    if (total === 0) bad('NOTHING_DUE', 'Ödenecek tutar yok');
    const e = postEntry(db, { companyId, userId, date, sourceType: 'payroll_payment', description: `${kind === 'net' ? 'Maaş ödemesi' : 'Ücret vergisi ve emeklilik ödemesi'} ${p.period}`,
      lines: [...dr.filter(([, c]) => c > 0).map(([c, v]) => ({ accountId: systemAccount(db, companyId, c), debitCents: v, creditCents: 0 })), { accountId: moneyAccount(db, companyId, accountCode), debitCents: 0, creditCents: total }] });
    db.prepare('INSERT INTO payroll_payments (payroll_id, kind, entry_id, pay_date, created_at) VALUES (?,?,?,?,?)').run(payrollId, kind, e.entryId, date, nowIso());
    appendAudit(db, companyId, 'PAYROLL_PAID', { by: userId, payrollId, kind, entryId: e.entryId, total });
    return { entryId: e.entryId, entryNo: e.entryNo };
  });
}

export interface PayrollView { id: number; entryId: number; period: string; gross: number; employeePension: number; employerPension: number; tax: number; deduction: number; net: number; payments: Array<{ kind: string; date: string; entryId: number }>; lines: Array<PayResult & { id: number; employeeId: number; firstName: string; lastName: string; personalNo: string; primary: number; pension: number; taxable: number }> }
export function getPayroll(db: DB, companyId: number, period: string): PayrollView | null {
  const p = db.prepare(`SELECT id, entry_id AS entryId, period, gross_cents AS gross, employee_pension_cents AS employeePension, employer_pension_cents AS employerPension, tax_cents AS tax, deduction_cents AS deduction, net_cents AS net FROM payrolls i WHERE company_id = ? AND period = ? AND ${live('i')}`).get(companyId, period) as PayrollView | undefined;
  if (!p) return null;
  p.payments = db.prepare(`SELECT kind, pay_date AS date, entry_id AS entryId FROM payroll_payments i WHERE payroll_id = ? AND ${live('i')}`).all(p.id) as PayrollView['payments'];
  p.lines = db.prepare(`SELECT id, employee_id AS employeeId, first_name AS firstName, last_name AS lastName, personal_no AS personalNo, primary_job AS "primary", pension, taxable, base_cents AS base, overtime_cents AS overtime, holiday_cents AS holiday, night_cents AS night, bonus_cents AS bonus,
    gross_cents AS gross, employee_pension_cents AS employeePension, employer_pension_cents AS employerPension, tax_base_cents AS taxBase, tax_cents AS tax, deduction_cents AS deduction, net_cents AS net FROM payroll_lines WHERE payroll_id = ? ORDER BY first_name, last_name`).all(p.id) as unknown as PayrollView['lines'];
  return p;
}
export const payrollPeriods = (db: DB, companyId: number): Array<{ period: string; net: number; count: number }> =>
  db.prepare(`SELECT period, net_cents AS net, (SELECT COUNT(*) FROM payroll_lines l WHERE l.payroll_id = i.id) AS count FROM payrolls i WHERE company_id = ? AND ${live('i')} ORDER BY period DESC LIMIT 36`).all(companyId) as Array<{ period: string; net: number; count: number }>;
