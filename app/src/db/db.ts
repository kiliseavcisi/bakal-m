import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { SCHEMA } from './schema.ts';
import { SCHEMA_VERGI } from './schema-vergi.ts';
import { SCHEMA_FATURA } from './schema-fatura.ts';
import { installKasa } from './schema-kasa.ts';

export type DB = DatabaseSync;
const active = new WeakSet<DB>();

export function openDb(path: string): DB {
  if (path !== ':memory:') mkdirSync(dirname(path), { recursive: true });
  const db = new DatabaseSync(path);
  db.exec('PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;');
  if (path !== ':memory:') db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;');
  db.exec(SCHEMA);
  db.exec(SCHEMA_VERGI);
  db.exec(SCHEMA_FATURA);
  installKasa(db);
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
  // V2: iade ve peşin ödeme sütunları; iptalleri sayan eski kesin indeksler kalkar (yerini tetikleyici aldı)
  if (!cols.some((c) => c.name === 'kind')) db.exec("ALTER TABLE invoices ADD COLUMN kind TEXT NOT NULL DEFAULT 'invoice' CHECK (kind IN ('invoice','credit_note'))");
  if (!cols.some((c) => c.name === 'settlement_account_id')) db.exec('ALTER TABLE invoices ADD COLUMN settlement_account_id INTEGER');
  db.exec('DROP INDEX IF EXISTS ux_invoice_key; DROP INDEX IF EXISTS ux_invoice_doc;');
  const pcols = db.prepare("SELECT name FROM pragma_table_info('periods')").all() as Array<{ name: string }>;
  if (!pcols.some((c) => c.name === 'no_sales')) db.exec('ALTER TABLE periods ADD COLUMN no_sales INTEGER NOT NULL DEFAULT 0');
  const ucols = db.prepare("SELECT name FROM pragma_table_info('users')").all() as Array<{ name: string }>;
  if (!ucols.some((c) => c.name === 'mfa_secret')) db.exec('ALTER TABLE users ADD COLUMN mfa_secret TEXT');
  if (!ucols.some((c) => c.name === 'mfa_enabled')) db.exec('ALTER TABLE users ADD COLUMN mfa_enabled INTEGER NOT NULL DEFAULT 0');
  if (!ucols.some((c) => c.name === 'mfa_last_step')) db.exec('ALTER TABLE users ADD COLUMN mfa_last_step INTEGER NOT NULL DEFAULT 0');
  // V8: roller. Var olan kullanıcı bugüne kadar her şeyi yapabiliyordu: yönetici olur. Sonradan eklenen satırın varsayılanı en dar yetkidir.
  // Sütun ve değer aynı işlemde: yarıda kalırsa ikisi de geri alınır, büro yetkisiz kalmaz.
  if (!ucols.some((c) => c.name === 'role')) tx(db, () => db.exec(`ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'viewer'; ALTER TABLE users ADD COLUMN all_companies INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE users ADD COLUMN disabled_at TEXT; ALTER TABLE users ADD COLUMN must_change_pw INTEGER NOT NULL DEFAULT 0; UPDATE users SET role = 'owner', all_companies = 1;`));
  // V3: hesap başına gelir-gider/bordro yetkisi; eski hesaplarda kapalı
  const lcols = db.prepare("SELECT name FROM pragma_table_info('customer_logins')").all() as Array<{ name: string }>;
  if (!lcols.some((c) => c.name === 'can_finance')) db.exec('ALTER TABLE customer_logins ADD COLUMN can_finance INTEGER NOT NULL DEFAULT 0');
  // V4: dövizli belge (özgün tutarlar fx_json'da) ve kur farkı
  const scol = db.prepare("SELECT name FROM pragma_table_info('sales')").all() as Array<{ name: string }>;
  for (const [t, c] of [['invoices', cols], ['sales', scol]] as const) if (!c.some((x) => x.name === 'currency')) db.exec(`ALTER TABLE ${t} ADD COLUMN currency TEXT NOT NULL DEFAULT 'EUR'; ALTER TABLE ${t} ADD COLUMN fx_rate_micro INTEGER; ALTER TABLE ${t} ADD COLUMN fx_total_cents INTEGER; ALTER TABLE ${t} ADD COLUMN fx_json TEXT;`);
  // V5: telefondan "Z raporu" diye gönderilen belge işareti
  // V7: geçişte alınan çalışan listesi geri alınabilir; satır silinmez
  if (!(db.prepare("SELECT name FROM pragma_table_info('employees')").all() as Array<{ name: string }>).some((c) => c.name === 'cancelled_at')) db.exec('ALTER TABLE employees ADD COLUMN cancelled_at TEXT');
  if (!(db.prepare("SELECT name FROM pragma_table_info('documents')").all() as Array<{ name: string }>).some((c) => c.name === 'hint')) db.exec("ALTER TABLE documents ADD COLUMN hint TEXT NOT NULL DEFAULT '' CHECK (hint IN ('','z'))");
  // V7: ücretsiz deneme başlangıcı; boşsa ilk girişte başlar
  if (!(db.prepare("SELECT name FROM pragma_table_info('subscription_state')").all() as Array<{ name: string }>).some((c) => c.name === 'trial_start')) db.exec("ALTER TABLE subscription_state ADD COLUMN trial_start TEXT NOT NULL DEFAULT ''");
  return db;
}

/** Tek transaction; hata → tamamı geri. İç içe çağrı dıştakine katılır: içteki hata yakalanıp YUTULMAMALIDIR (dıştaki geri alsın). */
export function tx<T>(db: DB, fn: () => T): T {
  if (active.has(db)) return fn();
  db.exec('BEGIN IMMEDIATE');
  active.add(db);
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
  } finally {
    active.delete(db);
  }
}

/** Aynı istek anahtarı (çift tıklama, ağ yinelemesi) bir kez işlenir; sonuç kayıtla aynı transaction'da saklanır. */
export function once<T>(db: DB, userId: number, key: string | undefined, fn: () => T): T {
  if (key === undefined) return fn();
  if (!/^[A-Za-z0-9-]{8,64}$/.test(key)) throw new AppError(400, 'BAD_KEY', 'İstek anahtarı geçersiz');
  return tx(db, () => {
    const hit = db.prepare('SELECT result FROM request_keys WHERE user_id = ? AND key = ?').get(userId, key) as { result: string } | undefined;
    if (hit) return JSON.parse(hit.result) as T;
    const r = fn();
    db.prepare('INSERT INTO request_keys (user_id, key, result, created_at) VALUES (?,?,?,?)').run(userId, key, JSON.stringify(r), nowIso());
    return r;
  });
}

/** Fişi ters çevrilmemiş (iptal edilmemiş) kayıt koşulu. Tek ölçüt budur; ayrı "iptal" alanı yoktur. */
export const live = (alias: string): string => `NOT EXISTS (SELECT 1 FROM journal_entries rv WHERE rv.reverses_entry_id = ${alias}.entry_id)`;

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
