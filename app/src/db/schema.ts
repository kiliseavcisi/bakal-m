// Şema. Finansal çekirdek append-only (tetikleyiciler). Üretimde PostgreSQL + RLS (V2).
export const SCHEMA = `
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  pw_salt TEXT NOT NULL, pw_hash TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS import_batches (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, filename TEXT NOT NULL, file_sha256 TEXT NOT NULL,
  row_count INTEGER NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, undone_at TEXT
);
CREATE TABLE IF NOT EXISTS companies (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_norm TEXT NOT NULL,
  tax_id TEXT NOT NULL DEFAULT '', tax_id_norm TEXT NOT NULL DEFAULT '',
  vat_registered INTEGER NOT NULL DEFAULT 1 CHECK (vat_registered IN (0,1)),
  address TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
  import_batch_id INTEGER REFERENCES import_batches(id), created_by INTEGER NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL, deleted_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_company_taxid ON companies(tax_id_norm) WHERE tax_id_norm <> '' AND deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_company_name ON companies(name_norm);

CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  code TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL, source TEXT NOT NULL,
  UNIQUE(company_id, code)
);
CREATE TABLE IF NOT EXISTS periods (
  company_id INTEGER NOT NULL REFERENCES companies(id), period TEXT NOT NULL,
  locked INTEGER NOT NULL DEFAULT 0 CHECK (locked IN (0,1)), PRIMARY KEY (company_id, period)
);
CREATE TABLE IF NOT EXISTS counters (
  company_id INTEGER NOT NULL, fiscal_year INTEGER NOT NULL, name TEXT NOT NULL, value INTEGER NOT NULL,
  PRIMARY KEY (company_id, fiscal_year, name)
);

CREATE TABLE IF NOT EXISTS journal_entries (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  fiscal_year INTEGER NOT NULL, entry_no INTEGER NOT NULL, entry_date TEXT NOT NULL, period TEXT NOT NULL,
  description TEXT NOT NULL, source_type TEXT NOT NULL, source_id INTEGER,
  reverses_entry_id INTEGER REFERENCES journal_entries(id),
  line_count INTEGER NOT NULL CHECK (line_count >= 2),
  total_debit INTEGER NOT NULL, total_credit INTEGER NOT NULL,
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL,
  CHECK (total_debit = total_credit AND total_debit > 0),
  UNIQUE (company_id, fiscal_year, entry_no)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_reversal ON journal_entries(reverses_entry_id) WHERE reverses_entry_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS journal_lines (
  id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
  line_no INTEGER NOT NULL, account_id INTEGER NOT NULL REFERENCES accounts(id),
  debit_cents INTEGER NOT NULL, credit_cents INTEGER NOT NULL, memo TEXT NOT NULL DEFAULT '',
  CHECK (debit_cents >= 0 AND credit_cents >= 0 AND (debit_cents = 0 OR credit_cents = 0) AND debit_cents + credit_cents > 0),
  UNIQUE (entry_id, line_no)
);

CREATE TABLE IF NOT EXISTS invites (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  code_hash TEXT NOT NULL UNIQUE, label TEXT NOT NULL DEFAULT '', created_by INTEGER NOT NULL,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, used_at TEXT, revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, kind TEXT NOT NULL CHECK (kind IN ('user','device')),
  user_id INTEGER REFERENCES users(id), company_id INTEGER REFERENCES companies(id), label TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT,
  CHECK ((kind='user' AND user_id IS NOT NULL) OR (kind='device' AND company_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS customer_logins (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  username TEXT NOT NULL UNIQUE, pw_salt TEXT NOT NULL, pw_hash TEXT NOT NULL,
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL, disabled_at TEXT
);
CREATE TABLE IF NOT EXISTS mfa_recovery (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), code_hash TEXT NOT NULL, created_at TEXT NOT NULL, used_at TEXT
);
CREATE TABLE IF NOT EXISTS login_attempts (id INTEGER PRIMARY KEY, bucket TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_attempts ON login_attempts(bucket, at);

CREATE TABLE IF NOT EXISTS doc_requests (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', due_date TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered','closed')),
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  session_id INTEGER REFERENCES sessions(id), request_id INTEGER REFERENCES doc_requests(id),
  sha256 TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL, storage_path TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (company_id, sha256)
);
CREATE TABLE IF NOT EXISTS document_events (
  id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
  status TEXT NOT NULL CHECK (status IN ('YUKLENDI','INCELEMEDE','ONAYLANDI','REDDEDILDI','YENIDEN_ISTENDI')),
  actor TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS extractions (
  id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
  engine TEXT NOT NULL, engine_version TEXT NOT NULL, fields_json TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (document_id, engine, engine_version)
);
CREATE TABLE IF NOT EXISTS invoices (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  document_id INTEGER REFERENCES documents(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
  supplier_name TEXT NOT NULL, supplier_tax_id TEXT NOT NULL DEFAULT '', supplier_key TEXT NOT NULL,
  invoice_no TEXT NOT NULL, invoice_no_norm TEXT NOT NULL, invoice_date TEXT NOT NULL, period TEXT NOT NULL,
  net_cents INTEGER NOT NULL, vat_cents INTEGER NOT NULL, total_cents INTEGER NOT NULL,
  expense_account_id INTEGER NOT NULL REFERENCES accounts(id), override_reason TEXT NOT NULL DEFAULT '',
  vat_treatment TEXT NOT NULL DEFAULT 'suspect' CHECK (vat_treatment IN ('suspect','deductible')),
  rules_version TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
-- I7: sert engel (firma, satıcı anahtarı, normalize fatura no); numarasız fatura bu indekse girmez (uyarı yolu).
-- V2: benzersizlik iptalleri (ters kaydı olanları) saymaz; kısmi indeks bunu ifade edemediği için tetikleyici (aşağıda).
CREATE INDEX IF NOT EXISTS ix_invoice_key ON invoices(company_id, supplier_key, invoice_no_norm);
CREATE INDEX IF NOT EXISTS ix_invoice_doc ON invoices(document_id);
CREATE INDEX IF NOT EXISTS ix_invoice_period ON invoices(company_id, period);
CREATE INDEX IF NOT EXISTS ix_invoice_entry ON invoices(entry_id);
CREATE TABLE IF NOT EXISTS invoice_lines (
  id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices(id), line_no INTEGER NOT NULL,
  description TEXT NOT NULL, net_cents INTEGER NOT NULL, vat_percent INTEGER NOT NULL, vat_cents INTEGER NOT NULL,
  UNIQUE (invoice_id, line_no)
);
CREATE TABLE IF NOT EXISTS sales (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  entry_id INTEGER NOT NULL REFERENCES journal_entries(id), kind TEXT NOT NULL CHECK (kind IN ('invoice','daily','credit_note')),
  customer_name TEXT NOT NULL DEFAULT '', customer_tax_id TEXT NOT NULL DEFAULT '', customer_key TEXT NOT NULL,
  doc_no TEXT NOT NULL, doc_no_norm TEXT NOT NULL, sale_date TEXT NOT NULL, period TEXT NOT NULL,
  net_cents INTEGER NOT NULL, vat_cents INTEGER NOT NULL, total_cents INTEGER NOT NULL,
  settlement_account_id INTEGER REFERENCES accounts(id), rules_version TEXT NOT NULL,
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sales_period ON sales(company_id, period);
CREATE INDEX IF NOT EXISTS ix_sales_no ON sales(company_id, kind, doc_no_norm);
CREATE INDEX IF NOT EXISTS ix_sales_entry ON sales(entry_id);
CREATE TABLE IF NOT EXISTS sale_lines (
  id INTEGER PRIMARY KEY, sale_id INTEGER NOT NULL REFERENCES sales(id), line_no INTEGER NOT NULL, description TEXT NOT NULL,
  net_cents INTEGER NOT NULL, vat_percent INTEGER NOT NULL, vat_cents INTEGER NOT NULL,
  zero_box TEXT CHECK (zero_box IN ('9','10a','10b','10c','11')), UNIQUE (sale_id, line_no),
  CHECK ((vat_percent = 0) = (zero_box IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS payments (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
  direction TEXT NOT NULL CHECK (direction IN ('in','out')), party_key TEXT NOT NULL, party_name TEXT NOT NULL,
  pay_date TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK (amount_cents > 0), note TEXT NOT NULL DEFAULT '',
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pay_party ON payments(company_id, direction, party_key);
-- Çift tıklama koruması: aynı istek anahtarı bir kez işlenir (sonuç saklanır)
CREATE TABLE IF NOT EXISTS request_keys (
  user_id INTEGER NOT NULL, key TEXT NOT NULL, result TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (user_id, key)
);
CREATE INDEX IF NOT EXISTS ix_lines_account ON journal_lines(account_id);
CREATE INDEX IF NOT EXISTS ix_entries_date ON journal_entries(company_id, entry_date);
CREATE INDEX IF NOT EXISTS ix_doc_events ON document_events(document_id);
CREATE TABLE IF NOT EXISTS audit_events (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, seq INTEGER NOT NULL, type TEXT NOT NULL,
  payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (company_id, seq)
);

-- Değişmezlik tetikleyicileri
${['journal_entries', 'journal_lines', 'audit_events', 'documents', 'document_events', 'extractions', 'invoices', 'invoice_lines', 'sales', 'sale_lines', 'payments']
  .map(
    (t) => `
CREATE TRIGGER IF NOT EXISTS ${t}_no_update BEFORE UPDATE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;
CREATE TRIGGER IF NOT EXISTS ${t}_no_delete BEFORE DELETE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;`,
  )
  .join('\n')}

-- I7 (V2): iptal edilmemiş mükerrer alış/satış ve iki kez kullanılan belge engeli
CREATE TRIGGER IF NOT EXISTS inv_unique BEFORE INSERT ON invoices
BEGIN
  SELECT RAISE(ABORT, 'duplicate invoice') WHERE NEW.invoice_no_norm <> '' AND EXISTS (SELECT 1 FROM invoices i
    WHERE i.company_id = NEW.company_id AND i.supplier_key = NEW.supplier_key AND i.invoice_no_norm = NEW.invoice_no_norm
      AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
  SELECT RAISE(ABORT, 'document already used') WHERE NEW.document_id IS NOT NULL AND EXISTS (SELECT 1 FROM invoices i
    WHERE i.document_id = NEW.document_id AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;
CREATE TRIGGER IF NOT EXISTS sale_unique BEFORE INSERT ON sales
BEGIN
  SELECT RAISE(ABORT, 'duplicate sale') WHERE NEW.doc_no_norm <> '' AND EXISTS (SELECT 1 FROM sales i
    WHERE i.company_id = NEW.company_id AND i.kind = NEW.kind AND i.doc_no_norm = NEW.doc_no_norm
      AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;

-- Fiş dengesi DB düzeyinde (ikinci savunma hattı)
CREATE TRIGGER IF NOT EXISTS jl_before BEFORE INSERT ON journal_lines
BEGIN
  SELECT RAISE(ABORT, 'entry already has all its lines')
  WHERE (SELECT COUNT(*) FROM journal_lines WHERE entry_id = NEW.entry_id) >= (SELECT line_count FROM journal_entries WHERE id = NEW.entry_id);
END;
CREATE TRIGGER IF NOT EXISTS jl_after AFTER INSERT ON journal_lines
BEGIN
  SELECT RAISE(ABORT, 'unbalanced entry')
  WHERE (SELECT COUNT(*) FROM journal_lines WHERE entry_id = NEW.entry_id) = (SELECT line_count FROM journal_entries WHERE id = NEW.entry_id)
    AND ((SELECT SUM(debit_cents) FROM journal_lines WHERE entry_id = NEW.entry_id) <> (SELECT total_debit FROM journal_entries WHERE id = NEW.entry_id)
      OR (SELECT SUM(credit_cents) FROM journal_lines WHERE entry_id = NEW.entry_id) <> (SELECT total_credit FROM journal_entries WHERE id = NEW.entry_id));
END;
-- Kilitli döneme fiş yazılamaz (ikinci savunma hattı)
CREATE TRIGGER IF NOT EXISTS je_period_lock BEFORE INSERT ON journal_entries
BEGIN
  SELECT RAISE(ABORT, 'period locked')
  WHERE EXISTS (SELECT 1 FROM periods WHERE company_id = NEW.company_id AND period = NEW.period AND locked = 1);
END;
-- Hesap, fiş şirketine ait olmalı (çapraz firma engeli)
CREATE TRIGGER IF NOT EXISTS jl_same_company BEFORE INSERT ON journal_lines
BEGIN
  SELECT RAISE(ABORT, 'account belongs to another company')
  WHERE (SELECT company_id FROM accounts WHERE id = NEW.account_id) <> (SELECT company_id FROM journal_entries WHERE id = NEW.entry_id);
END;
`;
