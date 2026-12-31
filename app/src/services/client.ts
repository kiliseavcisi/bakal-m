// Mükellefin telefonu: yetki, canlı özet, istekler ve dosyalar (docs/BORDRO_MUKELLEF_ATK_V3.md §2C).
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { addMonths, filingDue, todayLocalDate } from '../core/dates.ts';
import { lastDayOf } from '../core/payroll.ts';
import { appendAudit } from './audit.ts';
import { requireDevice } from './auth.ts';
import { taxDue } from './beyan-onay.ts';
import type { Actor } from './auth.ts';
import { vatReturn } from './closing.ts';
import { MAX_UPLOAD_BYTES, sniffMime } from './documents.ts';
import { isPeriodLocked } from './ledger.ts';
import { partyBalances } from './payments.ts';
import { getPayroll } from './payroll.ts';
import { profitLoss } from './statements.ts';
import { taxSettings } from './vergi-ayar.ts';

/** Yetki her istekte okunur: büro kapatınca anında biter. Davet koduyla bağlanan telefonda hesap yoktur → yetki yok. */
export function financeLogin(db: DB, sessionId: number): number | null {
  const r = db.prepare('SELECT l.id FROM sessions s JOIN customer_logins l ON l.id = s.login_id AND l.company_id = s.company_id WHERE s.id = ? AND l.can_finance = 1 AND l.disabled_at IS NULL').get(sessionId) as { id: number } | undefined;
  return r?.id ?? null;
}
export function requireFinance(db: DB, a: Actor): { companyId: number; loginId: number } {
  const { companyId, sessionId } = requireDevice(a);
  const loginId = financeLogin(db, sessionId);
  if (loginId === null) throw new AppError(403, 'NO_FINANCE', 'Bu bölümü görmek için muhasebecinizden yetki isteyin');
  return { companyId, loginId };
}
export function setFinance(db: DB, userId: number, loginId: number, on: boolean): void {
  tx(db, () => {
    const l = db.prepare('SELECT company_id AS c FROM customer_logins WHERE id = ?').get(loginId) as { c: number } | undefined;
    if (!l) throw new AppError(404, 'NOT_FOUND', 'Hesap bulunamadı');
    db.prepare('UPDATE customer_logins SET can_finance = ? WHERE id = ?').run(on ? 1 : 0, loginId);
    appendAudit(db, l.c, on ? 'FINANCE_ACCESS_ON' : 'FINANCE_ACCESS_OFF', { by: userId, loginId });
  });
}

export function clientSummary(db: DB, companyId: number, period: string, today = todayLocalDate()): Record<string, unknown> {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem YYYY-AA olmalı');
  const month = (p: string) => { const r = profitLoss(db, companyId, `${p}-01`, lastDayOf(p)); return { period: p, income: r.totalIncome, expense: r.totalExpense, r }; };
  const months = [-5, -4, -3, -2, -1, 0].map((k) => month(addMonths(period, k)));
  const cur = (months[5] as ReturnType<typeof month>).r;
  const c = db.prepare('SELECT vat_registered AS vat FROM companies WHERE id = ?').get(companyId) as { vat: number };
  const v = c.vat ? vatReturn(db, companyId, period) : null;
  const pr = getPayroll(db, companyId, period);
  const pos = (d: 'in' | 'out'): number => partyBalances(db, companyId, d, today).reduce((s, x) => s + Math.max(0, x.balance), 0);
  const due: Array<{ kind: string; date: string; amount: number | null }> = [{ kind: v ? 'vat' : 'quarter', date: filingDue(period, c.vat === 1), amount: v && v.carry && v.carry.pay > 0 ? v.carry.pay : null }];
  if (pr && !pr.payments.some((x) => x.kind === 'state')) due.push({ kind: 'payroll', date: `${addMonths(period, 1)}-15`, amount: pr.tax + pr.employeePension + pr.employerPension });
  const other = taxDue(db, companyId, period, today); if (taxSettings(db, companyId, Number(period.slice(0, 4))) && !v) due.shift(); due.push(...other); // ayar varsa çeyreğin durumu oradan gelir
  const waiting = (db.prepare(`SELECT COUNT(*) AS n FROM documents d WHERE d.company_id = ? AND (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE'`).get(companyId) as { n: number }).n;
  return {
    period, asOf: nowIso(), final: isPeriodLocked(db, companyId, period), income: cur.totalIncome, expense: cur.totalExpense, result: cur.result,
    months: months.map(({ period: p, income, expense }) => ({ period: p, income, expense })),
    expenses: [...cur.expense].sort((a, b) => b.amount - a.amount).slice(0, 6).map((x) => ({ code: x.code, name: x.name, amount: x.amount })),
    vat: v ? { output: v.outputVat, input: v.inputVat, payable: v.carry ? (v.carry.pay || 0 - v.carry.left) : v.payable, carriedIn: v.carry?.in ?? 0, undecided: v.undecided } : null,
    receivable: pos('in'), payable: pos('out'), wages: pr ? pr.gross + pr.employerPension : null, due: due.filter((x) => x.date >= today).sort((a, b) => a.date.localeCompare(b.date)), waiting,
  };
}

// ---- İstekler ----
export const ASK_KINDS = ['payslip', 'certificate', 'vat', 'statement', 'tax', 'other'] as const;
const MAX_OPEN = 20;
export function createAsk(db: DB, companyId: number, loginId: number, kind: string, note: string): { id: number } {
  if (!(ASK_KINDS as readonly string[]).includes(kind)) throw new AppError(400, 'BAD_INPUT', 'İstek türü geçersiz');
  if (kind === 'other' && note.trim().length < 3) throw new AppError(422, 'NOTE', 'Ne istediğinizi yazın');
  if (note.length > 500) throw new AppError(422, 'NOTE', 'Not en fazla 500 karakter olabilir');
  return tx(db, () => {
    const n = (db.prepare("SELECT COUNT(*) AS n FROM client_asks WHERE company_id = ? AND status = 'open'").get(companyId) as { n: number }).n;
    if (n >= MAX_OPEN) throw new AppError(429, 'TOO_MANY_ASKS', 'Bekleyen çok fazla isteğiniz var');
    // Kopan bağlantıda yeniden gönderilen aynı açık istek ikinci kayıt açmaz
    const same = db.prepare("SELECT id FROM client_asks WHERE company_id = ? AND login_id = ? AND kind = ? AND note = ? AND status = 'open'").get(companyId, loginId, kind, note.trim()) as { id: number } | undefined;
    if (same) return { id: same.id };
    const id = Number(db.prepare('INSERT INTO client_asks (company_id, login_id, kind, note, created_at) VALUES (?,?,?,?,?)').run(companyId, loginId, kind, note.trim(), nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'CLIENT_ASKED', { loginId, askId: id, kind });
    return { id };
  });
}
export function listAsks(db: DB, companyId: number): Array<Record<string, unknown>> {
  const rows = db.prepare(`SELECT a.id, a.kind, a.note, a.status, a.reply, a.created_at AS createdAt, a.answered_at AS answeredAt, l.username AS who FROM client_asks a JOIN customer_logins l ON l.id = a.login_id
    WHERE a.company_id = ? ORDER BY a.status = 'open' DESC, a.id DESC LIMIT 200`).all(companyId) as Array<Record<string, unknown>>;
  const f = db.prepare('SELECT id, name, mime FROM client_files WHERE ask_id = ?');
  return rows.map((r) => ({ ...r, files: f.all(r.id as number) }));
}

export function answerAsk(db: DB, userId: number, companyId: number, askId: number, i: { reject: boolean; reply: string; file: { name: string; data: Buffer } | null }): void {
  const reply = i.reply.trim();
  if (reply.length > 1000) throw new AppError(422, 'REPLY', 'Yanıt çok uzun');
  if (i.reject && (reply.length < 3 || i.file)) throw new AppError(422, 'REPLY', 'Reddederken nedenini yazın, dosya eklemeyin');
  if (!i.reject && reply === '' && !i.file) throw new AppError(422, 'REPLY', 'Yanıt yazın veya dosya ekleyin');
  const kind = i.file ? sniffMime(i.file.data) : null;
  if (i.file && i.file.data.length > MAX_UPLOAD_BYTES) throw new AppError(413, 'TOO_BIG', 'Dosya 10 MB sınırını aşıyor');
  if (i.file && !kind) throw new AppError(415, 'BAD_TYPE', 'Yalnız JPEG, PNG veya PDF kabul edilir');
  tx(db, () => {
    const a = db.prepare('SELECT status FROM client_asks WHERE id = ? AND company_id = ?').get(askId, companyId) as { status: string } | undefined;
    if (!a) throw new AppError(404, 'NOT_FOUND', 'İstek bulunamadı');
    if (a.status !== 'open') throw new AppError(409, 'ANSWERED', 'Bu istek zaten yanıtlandı');
    if (i.file && kind) {
      const base = i.file.name.replace(/\.[^.]*$/, '').replace(/[^\p{L}\p{N} ._-]/gu, '').trim().slice(0, 80) || 'belge';
      db.prepare('INSERT INTO client_files (company_id, ask_id, name, mime, sha256, data, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)').run(companyId, askId, `${base}.${kind.ext}`, kind.mime, createHash('sha256').update(i.file.data).digest('hex'), i.file.data, userId, nowIso());
    }
    db.prepare('UPDATE client_asks SET status = ?, reply = ?, answered_at = ?, answered_by = ? WHERE id = ?').run(i.reject ? 'rejected' : 'done', reply, nowIso(), userId, askId);
    appendAudit(db, companyId, 'CLIENT_ANSWERED', { by: userId, askId, rejected: i.reject, file: i.file !== null });
  });
}
export function clientFile(db: DB, companyId: number, fileId: number): { data: Buffer; mime: string; name: string } {
  const f = db.prepare('SELECT name, mime, sha256, data FROM client_files WHERE id = ? AND company_id = ?').get(fileId, companyId) as { name: string; mime: string; sha256: string; data: Uint8Array } | undefined;
  if (!f) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı');
  const data = Buffer.from(f.data);
  if (createHash('sha256').update(data).digest('hex') !== f.sha256) throw new AppError(500, 'INTEGRITY', 'Dosya bütünlük hatası');
  return { data, mime: f.mime, name: f.name };
}

/** Telefonun arka planda sorduğu haber listesi (docs/KALAN_KONULAR_V4.md §2E). Tutar ve ad taşımaz; bordro, yanıt ve vade yalnız finans yetkisiyle. */
export function clientNews(db: DB, companyId: number, sessionId: number, today = todayLocalDate()): Array<{ key: string; kind: 'request' | 'resend' | 'answer' | 'payroll' | 'due' }> {
  const out: ReturnType<typeof clientNews> = [];
  for (const r of db.prepare("SELECT id FROM doc_requests WHERE company_id = ? AND status = 'open' ORDER BY id DESC LIMIT 50").all(companyId) as Array<{ id: number }>) out.push({ key: `request:${r.id}`, kind: 'request' });
  for (const r of db.prepare(`SELECT e.id FROM document_events e JOIN documents d ON d.id = e.document_id WHERE d.company_id = ? AND e.status IN ('YENIDEN_ISTENDI','REDDEDILDI') AND e.id = (SELECT MAX(id) FROM document_events x WHERE x.document_id = d.id) ORDER BY e.id DESC LIMIT 50`).all(companyId) as Array<{ id: number }>) out.push({ key: `resend:${r.id}`, kind: 'resend' });
  if (financeLogin(db, sessionId) === null) return out;
  for (const r of db.prepare("SELECT id FROM client_asks WHERE company_id = ? AND status <> 'open' ORDER BY id DESC LIMIT 50").all(companyId) as Array<{ id: number }>) out.push({ key: `answer:${r.id}`, kind: 'answer' });
  for (const r of db.prepare(`SELECT id FROM payrolls i WHERE company_id = ? AND ${live('i')} ORDER BY id DESC LIMIT 12`).all(companyId) as Array<{ id: number }>) out.push({ key: `payroll:${r.id}`, kind: 'payroll' });
  for (const d of clientSummary(db, companyId, addMonths(today.slice(0, 7), -1), today).due as Array<{ kind: string; date: string; amount: number | null }>) if (d.amount && Date.parse(d.date) - Date.parse(today) <= 3 * 86_400_000) out.push({ key: `due:${d.kind}:${d.date}`, kind: 'due' });
  return out;
}
