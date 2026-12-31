import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { isValidDate } from '../core/dates.ts';
import { appendAudit } from './audit.ts';

export function createRequest(db: DB, userId: number, companyId: number, title: string, detail: string, dueDate: string | null): number {
  if (title.trim().length < 3 || title.length > 120) throw new AppError(400, 'BAD_TITLE', 'Başlık 3–120 karakter olmalı');
  if (detail.length > 1000) throw new AppError(400, 'BAD_DETAIL', 'Açıklama çok uzun');
  if (dueDate !== null && !isValidDate(dueDate)) throw new AppError(400, 'BAD_DATE', 'Son tarih geçersiz');
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const r = db.prepare('INSERT INTO doc_requests (company_id, title, detail, due_date, created_by, created_at) VALUES (?,?,?,?,?,?)').run(companyId, title.trim(), detail, dueDate, userId, nowIso());
    const id = Number(r.lastInsertRowid);
    appendAudit(db, companyId, 'REQUEST_CREATED', { by: userId, requestId: id });
    return id;
  });
}

export function listRequests(db: DB, companyId: number): Array<Record<string, unknown>> {
  return db.prepare('SELECT id, title, detail, due_date AS dueDate, status, created_at AS createdAt FROM doc_requests WHERE company_id = ? ORDER BY id DESC LIMIT 200').all(companyId) as Array<Record<string, unknown>>;
}

export function closeRequest(db: DB, userId: number, companyId: number, requestId: number): void {
  tx(db, () => {
    const r = db.prepare('SELECT status FROM doc_requests WHERE id = ? AND company_id = ?').get(requestId, companyId) as { status: string } | undefined;
    if (!r) throw new AppError(404, 'NOT_FOUND', 'Talep bulunamadı');
    if (r.status === 'closed') return;
    db.prepare("UPDATE doc_requests SET status = 'closed' WHERE id = ?").run(requestId);
    appendAudit(db, companyId, 'REQUEST_CLOSED', { by: userId, requestId });
  });
}

/** Aynı talep birden çok firmaya: hepsi ya da hiçbiri. */
export function createRequests(db: DB, userId: number, companyIds: number[], title: string, detail: string, dueDate: string | null): number {
  const ids = [...new Set(companyIds)];
  if (ids.length < 1 || ids.length > 500) throw new AppError(400, 'BAD_COUNT', '1–500 firma seçin');
  return tx(db, () => { for (const id of ids) createRequest(db, userId, id, title, detail, dueDate); return ids.length; });
}
