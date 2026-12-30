// Kasa klasörü (docs/KASA_KLASORU_V8.md). Finansal kayıt değildir: satış yine sales/sale_batches'e, muhasebeci onayıyla yazılır.
import type { DatabaseSync } from 'node:sqlite';

const SCHEMA = `
-- path_key boşsa izleme durdurulmuştur; satır silinmez
CREATE TABLE IF NOT EXISTS sale_folders (
  company_id INTEGER PRIMARY KEY REFERENCES companies(id), path TEXT NOT NULL, path_key TEXT UNIQUE, since_day TEXT NOT NULL,
  created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
-- data: dosyanın sıkıştırılmış kopyası; onaylanan, önizlenen dosyanın kendisidir. Kapanan eski sürümde ve süresi dolanda boştur.
CREATE TABLE IF NOT EXISTS sale_inbox (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), filename TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, data BLOB,
  state TEXT NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting','done','dismissed','replaced','empty')),
  found_at TEXT NOT NULL, handled_at TEXT, handled_by INTEGER, UNIQUE (company_id, sha256), CHECK (state <> 'waiting' OR data IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_sale_inbox ON sale_inbox(company_id, state);
-- Muhasebecinin onayladığı dosya düzeni: aynı başlıkla gelen sonraki dosyalar bununla okunur
CREATE TABLE IF NOT EXISTS sale_profiles (
  company_id INTEGER NOT NULL REFERENCES companies(id), header_sig TEXT NOT NULL, mode TEXT NOT NULL CHECK (mode IN ('daily','invoice')), mapping TEXT NOT NULL,
  money_format TEXT NOT NULL CHECK (money_format IN ('auto','eu','us')), zero_box TEXT NOT NULL, pay_code TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY (company_id, header_sig)
);
`;
export function installKasa(db: DatabaseSync): void {
  db.exec(SCHEMA);
  if (!(db.prepare("SELECT name FROM pragma_table_info('sale_batches')").all() as Array<{ name: string }>).some((c) => c.name === 'inbox_id')) db.exec('ALTER TABLE sale_batches ADD COLUMN inbox_id INTEGER');
}
