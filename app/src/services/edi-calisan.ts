// EDI'ye çalışan kaydı: ne eksik, ne bildirilecek, ne bildirildi (docs/DIGER_BEYANLAR.md §2E). EDI'ye muhasebeci girer.
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { todayLocalDate } from '../core/dates.ts';
import { STAFF_NOTICE_DAY, staffDue } from '../core/vergi.ts';
import { appendAudit, canonicalJson } from './audit.ts';
import { checkUserPassword } from './auth.ts';
import { listEmployees } from './payroll.ts';
import { requireCompany } from './vergi-ayar.ts';

export const EDUCATION = ['primary', 'secondary', 'vocational', 'bachelor', 'master', 'doctorate'] as const;
export type StaffState = 'missing' | 'todo' | 'approved' | 'done' | 'notNeeded';
export interface StaffRow {
  id: number; name: string; personalNo: string; birthDate: string; start: string; end: string | null; full: boolean; education: string; profession: string; position: string;
  state: StaffState; reason: 'start' | 'change' | 'end' | null; due: string | null; late: boolean; hash: string; filingId: number | null; filedOn: string | null; receiptNo: string;
}
interface Filed { id: number; hash: string; summary: string; filedOn: string | null; receiptNo: string | null }

export function staffList(db: DB, companyId: number, today = todayLocalDate()): StaffRow[] {
  requireCompany(db, companyId);
  const info = db.prepare('SELECT education, profession, position FROM employee_edi WHERE employee_id = ? AND company_id = ?');
  const filings = db.prepare("SELECT f.id, f.data_hash AS hash, f.summary, r.filed_on AS filedOn, r.receipt_no AS receiptNo FROM tax_filings f LEFT JOIN tax_filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.kind = 'staff' AND f.ref_id = ? ORDER BY f.id DESC");
  return listEmployees(db, companyId).map((e) => {
    const x = (info.get(e.id, companyId) as { education: string; profession: string; position: string } | undefined) ?? { education: '', profession: '', position: '' };
    const f = { name: `${e.firstName} ${e.lastName}`, personalNo: e.personalNo, birthDate: e.birthDate, start: e.startDate, end: e.endDate, full: e.weeklyHours >= 40, ...x };
    const hash = createHash('sha256').update(canonicalJson(f)).digest('hex'); const all = filings.all(companyId, e.id) as unknown as Filed[]; const last = all[0], sent = all.find((y) => y.filedOn !== null);
    let state: StaffState, reason: StaffRow['reason'] = null;
    if (last?.hash === hash) state = last.filedOn ? 'done' : 'approved';
    else if (!sent && e.endDate !== null && e.endDate < STAFF_NOTICE_DAY) state = 'notNeeded';
    else {
      state = x.education && x.profession && x.position ? 'todo' : 'missing';
      reason = !sent ? 'start' : e.endDate !== null && (JSON.parse(sent.summary) as { end: string | null }).end !== e.endDate ? 'end' : 'change';
    }
    if (state === 'approved') reason = sent ? 'change' : 'start';
    const open = state !== 'done' && state !== 'notNeeded'; const due = open && reason === 'start' ? staffDue(e.startDate) : null; const cur = last?.hash === hash ? last : null;
    return { id: e.id, ...f, state, reason, due, late: due !== null && due < today, hash, filingId: cur?.id ?? null, filedOn: cur?.filedOn ?? null, receiptNo: cur?.receiptNo ?? '' };
  });
}
export function saveStaffInfo(db: DB, userId: number, companyId: number, employeeId: number, i: { education: string; profession: string; position: string }): void {
  const v = { education: i.education, profession: i.profession.trim(), position: i.position.trim() };
  if (!(EDUCATION as readonly string[]).includes(v.education)) throw new AppError(422, 'BAD_EDUCATION', 'Öğrenim düzeyini seçin');
  if (v.profession.length < 2 || v.position.length < 2 || v.profession.length > 80 || v.position.length > 80) throw new AppError(422, 'BAD_INPUT', 'Meslek ve görev gerekli');
  tx(db, () => {
    if (!db.prepare('SELECT 1 FROM employees WHERE id = ? AND company_id = ? AND cancelled_at IS NULL').get(employeeId, companyId)) throw new AppError(404, 'NOT_FOUND', 'Çalışan bulunamadı');
    db.prepare('INSERT INTO employee_edi (employee_id, company_id, education, profession, position, updated_by, updated_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(employee_id) DO UPDATE SET education = excluded.education, profession = excluded.profession, position = excluded.position, updated_by = excluded.updated_by, updated_at = excluded.updated_at').run(employeeId, companyId, v.education, v.profession, v.position, userId, nowIso());
    appendAudit(db, companyId, 'EMPLOYEE_EDI_INFO', { by: userId, employeeId }); // değerler kişisel: yazılmaz
  });
}
/** Hepsi ya da hiçbiri: bir satır değişmiş ya da eksikse onay yazılmaz. */
export function approveStaff(db: DB, userId: number, companyId: number, rows: Array<{ id: number; hash: string }>, password: string, today = todayLocalDate()): { approved: number } {
  checkUserPassword(db, userId, password);
  if (!rows.length || rows.length > 500 || new Set(rows.map((r) => r.id)).size !== rows.length) throw new AppError(422, 'BAD_INPUT', 'Onaylanacak çalışanı seçin');
  return tx(db, () => {
    const list = staffList(db, companyId, today);
    for (const r of rows) {
      const s = list.find((x) => x.id === r.id); if (!s) throw new AppError(404, 'NOT_FOUND', 'Çalışan bulunamadı');
      if (s.hash !== r.hash) throw new AppError(409, 'CHANGED', 'Kayıtlar siz bakarken değişti. Sayfayı yenileyip yeniden kontrol edin.');
      if (s.state !== 'todo') throw new AppError(422, 'NOT_READY', `${s.name}: onaya hazır değil`);
      const id = Number(db.prepare("INSERT INTO tax_filings (company_id, kind, period, ref_id, correction, data_hash, summary, payable_cents, approved_by, approved_at) VALUES (?,'staff',?,?,?,?,?,0,?,?)").run(companyId, today, s.id, s.reason === 'start' ? 0 : 1, s.hash, JSON.stringify({ reason: s.reason, start: s.start, end: s.end, full: s.full, education: s.education, profession: s.profession, position: s.position }), userId, nowIso()).lastInsertRowid);
      appendAudit(db, companyId, 'STAFF_APPROVED', { by: userId, filingId: id, employeeId: s.id, reason: s.reason, hash: s.hash });
    }
    return { approved: rows.length };
  });
}
/** "Bugün" sayfası: bilgisi eksik, bildirilecek ya da onaylanıp girilmemiş çalışan sayısı. */
export function staffPending(db: DB, companyId: number, today = todayLocalDate()): { count: number; late: number } {
  const open = staffList(db, companyId, today).filter((s) => s.state !== 'done' && s.state !== 'notNeeded');
  return { count: open.length, late: open.filter((s) => s.late).length };
}
