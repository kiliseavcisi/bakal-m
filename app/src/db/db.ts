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
