// Hesap planı yönetimi (docs/GUVENLIK_YEDEK_KDV_V1.md §2C): ekle ve bir kez sınıflandır. Silme/yeniden adlandırma yok.
import type { DB } from '../db/db.ts';
import { AppError, tx } from '../db/db.ts';
import { appendAudit } from './audit.ts';

export const ACCOUNT_TYPES = ['asset', 'liability', 'equity', 'income', 'expense'] as const;
function assertType(t: string): void {
  if (!(ACCOUNT_TYPES as readonly string[]).includes(t)) throw new AppError(400, 'BAD_TYPE', 'Hesap türü geçersiz');
}

export function listAccounts(db: DB, companyId: number): unknown[] {
  return db.prepare('SELECT id, code, name, type, source FROM accounts WHERE company_id = ? ORDER BY code').all(companyId);
}

export function addAccount(db: DB, userId: number, companyId: number, code: string, name: string, type: string): { id: number } {
  if (!/^\d{2,10}$/.test(code)) throw new AppError(400, 'BAD_CODE', 'Hesap kodu 2–10 rakam olmalı');
  if (name.trim() === '' || name.length > 120) throw new AppError(400, 'BAD_NAME', 'Hesap adı gerekli (≤120)');
  assertType(type);
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    if (db.prepare('SELECT 1 FROM accounts WHERE company_id = ? AND code = ?').get(companyId, code)) throw new AppError(409, 'ACCOUNT_EXISTS', 'Bu hesap kodu zaten var');
    const id = Number(db.prepare('INSERT INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,?)').run(companyId, code, name.trim(), type, 'user').lastInsertRowid);
    appendAudit(db, companyId, 'ACCOUNT_ADDED', { by: userId, accountId: id, code, type });
    return { id };
  });
}

export function classifyAccount(db: DB, userId: number, companyId: number, accountId: number, type: string): void {
  assertType(type);
  tx(db, () => {
    const r = db.prepare("UPDATE accounts SET type = ? WHERE id = ? AND company_id = ? AND type = 'unclassified'").run(type, accountId, companyId);
    if (Number(r.changes) !== 1) throw new AppError(409, 'NOT_UNCLASSIFIED', 'Hesap bulunamadı veya türü zaten belirlenmiş');
    appendAudit(db, companyId, 'ACCOUNT_CLASSIFIED', { by: userId, accountId, type });
  });
}
