import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { SCHEMA } from './schema.ts';

export type DB = DatabaseSync;

export function openDb(path: string): DB {
  if (path !== ':memory:') mkdirSync(dirname(path), { recursive: true });
  const db = new DatabaseSync(path);
  db.exec('PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;');
  if (path !== ':memory:') db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;');
  db.exec(SCHEMA);
  // Eski demo veritabanları için küçük geçiş: vat_treatment yoksa ekle (eski kayıtlar 'deductible' sayılırdı; güvenli taraf 'suspect' ama
  // eski fişler 1810'a yazılmıştı, tutarlılık için eskiler 'deductible' işaretlenir).
  const cols = db.prepare("SELECT name FROM pragma_table_info('invoices')").all() as Array<{ name: string }>;
  if (!cols.some((c) => c.name === 'vat_treatment')) {
    db.exec("ALTER TABLE invoices ADD COLUMN vat_treatment TEXT NOT NULL DEFAULT 'deductible' CHECK (vat_treatment IN ('suspect','deductible'))");
  }
  const scols = db.prepare("SELECT name FROM pragma_table_info('sessions')").all() as Array<{ name: string }>;
  if (!scols.some((c) => c.name === 'login_id')) db.exec('ALTER TABLE sessions ADD COLUMN login_id INTEGER');
  // V1.5: KDV indirim kuralı ve indirilen tutar (eski satırlarda NULL → vat_treatment'tan türetilir), büro kullanıcısı iki adımlı giriş
  if (!cols.some((c) => c.name === 'vat_rule')) db.exec("ALTER TABLE invoices ADD COLUMN vat_rule TEXT CHECK (vat_rule IN ('suspect','deductible','car50','none'))");
  if (!cols.some((c) => c.name === 'deductible_vat_cents')) db.exec('ALTER TABLE invoices ADD COLUMN deductible_vat_cents INTEGER');
  const ucols = db.prepare("SELECT name FROM pragma_table_info('users')").all() as Array<{ name: string }>;
  if (!ucols.some((c) => c.name === 'mfa_secret')) db.exec('ALTER TABLE users ADD COLUMN mfa_secret TEXT');
  if (!ucols.some((c) => c.name === 'mfa_enabled')) db.exec('ALTER TABLE users ADD COLUMN mfa_enabled INTEGER NOT NULL DEFAULT 0');
  if (!ucols.some((c) => c.name === 'mfa_last_step')) db.exec('ALTER TABLE users ADD COLUMN mfa_last_step INTEGER NOT NULL DEFAULT 0');
  return db;
}

/** Tek transaction; hata → tamamı geri. İç içe çağrıya izin verilmez. */
export function tx<T>(db: DB, fn: () => T): T {
  db.exec('BEGIN IMMEDIATE');
  try {
    const r = fn();
    db.exec('COMMIT');
    return r;
  } catch (e) {
    try {
      db.exec('ROLLBACK');
    } catch {
      /* zaten kapanmış olabilir */
    }
    throw e;
  }
}

export function nowIso(): string {
  return new Date().toISOString();
}

export class AppError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}
