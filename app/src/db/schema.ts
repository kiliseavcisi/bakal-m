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
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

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

-- V3: bordro, müşteri istekleri, ATK dosyaları (docs/BORDRO_MUKELLEF_ATK_V3.md)
CREATE TABLE IF NOT EXISTS employees (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
  first_name TEXT NOT NULL, last_name TEXT NOT NULL, personal_no TEXT NOT NULL, birth_date TEXT NOT NULL,
  start_date TEXT NOT NULL, end_date TEXT, gross_cents INTEGER NOT NULL CHECK (gross_cents > 0), weekly_hours INTEGER NOT NULL CHECK (weekly_hours BETWEEN 1 AND 48),
  primary_job INTEGER NOT NULL CHECK (primary_job IN (0,1)), pension INTEGER NOT NULL CHECK (pension IN (0,1)), taxable INTEGER NOT NULL CHECK (taxable IN (0,1)),
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL, cancelled_at TEXT, UNIQUE (company_id, personal_no)
);
CREATE TABLE IF NOT EXISTS payrolls (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id), period TEXT NOT NULL,
  gross_cents INTEGER NOT NULL, employee_pension_cents INTEGER NOT NULL, employer_pension_cents INTEGER NOT NULL, tax_cents INTEGER NOT NULL, deduction_cents INTEGER NOT NULL, net_cents INTEGER NOT NULL,
  rules_version TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_payroll ON payrolls(company_id, period);
CREATE TABLE IF NOT EXISTS payroll_lines (
  id INTEGER PRIMARY KEY, payroll_id INTEGER NOT NULL REFERENCES payrolls(id), employee_id INTEGER NOT NULL REFERENCES employees(id),
  first_name TEXT NOT NULL, last_name TEXT NOT NULL, personal_no TEXT NOT NULL, primary_job INTEGER NOT NULL, pension INTEGER NOT NULL, taxable INTEGER NOT NULL,
  base_cents INTEGER NOT NULL, overtime_cents INTEGER NOT NULL, holiday_cents INTEGER NOT NULL, night_cents INTEGER NOT NULL, bonus_cents INTEGER NOT NULL,
  gross_cents INTEGER NOT NULL, employee_pension_cents INTEGER NOT NULL, employer_pension_cents INTEGER NOT NULL, tax_base_cents INTEGER NOT NULL, tax_cents INTEGER NOT NULL, deduction_cents INTEGER NOT NULL, net_cents INTEGER NOT NULL,
  UNIQUE (payroll_id, employee_id)
);
CREATE TABLE IF NOT EXISTS payroll_payments (
  id INTEGER PRIMARY KEY, payroll_id INTEGER NOT NULL REFERENCES payrolls(id), kind TEXT NOT NULL CHECK (kind IN ('net','state')),
  entry_id INTEGER NOT NULL REFERENCES journal_entries(id), pay_date TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS client_asks (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), login_id INTEGER NOT NULL REFERENCES customer_logins(id),
  kind TEXT NOT NULL CHECK (kind IN ('payslip','certificate','vat','statement','tax','other')), note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','rejected')), reply TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, answered_at TEXT, answered_by INTEGER
);
CREATE INDEX IF NOT EXISTS ix_asks ON client_asks(company_id, status);
CREATE TABLE IF NOT EXISTS client_files (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), ask_id INTEGER NOT NULL REFERENCES client_asks(id),
  name TEXT NOT NULL, mime TEXT NOT NULL, sha256 TEXT NOT NULL, data BLOB NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS atk_templates (kind TEXT PRIMARY KEY CHECK (kind IN ('payroll','purchases','sales')), data BLOB NOT NULL, sha256 TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS filings (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), kind TEXT NOT NULL CHECK (kind IN ('payroll','purchases','sales','vat')), period TEXT NOT NULL,
  correction INTEGER NOT NULL CHECK (correction IN (0,1)), data_hash TEXT NOT NULL, summary TEXT NOT NULL, file BLOB NOT NULL, file_sha256 TEXT NOT NULL, from_template INTEGER NOT NULL,
  approved_by INTEGER NOT NULL REFERENCES users(id), approved_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_filing ON filings(company_id, period, kind);
CREATE TABLE IF NOT EXISTS filing_receipts (
  id INTEGER PRIMARY KEY, filing_id INTEGER NOT NULL UNIQUE REFERENCES filings(id), receipt_no TEXT NOT NULL, filed_on TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS payroll_unique BEFORE INSERT ON payrolls
BEGIN
  SELECT RAISE(ABORT, 'duplicate payroll') WHERE EXISTS (SELECT 1 FROM payrolls i WHERE i.company_id = NEW.company_id AND i.period = NEW.period
    AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;
CREATE TRIGGER IF NOT EXISTS payroll_pay_unique BEFORE INSERT ON payroll_payments
BEGIN
  SELECT RAISE(ABORT, 'duplicate payroll payment') WHERE EXISTS (SELECT 1 FROM payroll_payments i WHERE i.payroll_id = NEW.payroll_id AND i.kind = NEW.kind
    AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;

-- V4: banka ekstresi, KDV devri, demirbaş, kur (docs/KALAN_KONULAR_V4.md)
CREATE TABLE IF NOT EXISTS bank_batches (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), account_id INTEGER NOT NULL REFERENCES accounts(id), filename TEXT NOT NULL, sha256 TEXT NOT NULL,
  from_date TEXT NOT NULL, to_date TEXT NOT NULL, line_count INTEGER NOT NULL, closing_cents INTEGER, created_by INTEGER NOT NULL, created_at TEXT NOT NULL, undone_at TEXT
);
CREATE TABLE IF NOT EXISTS bank_lines (
  id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL REFERENCES bank_batches(id), company_id INTEGER NOT NULL REFERENCES companies(id), account_id INTEGER NOT NULL REFERENCES accounts(id), line_no INTEGER NOT NULL,
  line_date TEXT NOT NULL, description TEXT NOT NULL, reference TEXT NOT NULL DEFAULT '', amount_cents INTEGER NOT NULL CHECK (amount_cents <> 0), balance_cents INTEGER, fingerprint TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_bank_lines ON bank_lines(company_id, account_id, line_date);
CREATE INDEX IF NOT EXISTS ix_bank_fp ON bank_lines(account_id, fingerprint);
CREATE TABLE IF NOT EXISTS bank_matches (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), line_id INTEGER NOT NULL REFERENCES bank_lines(id), account_id INTEGER NOT NULL, entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
  created_entry INTEGER NOT NULL CHECK (created_entry IN (0,1)), choice TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL, closed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_bank_match_line ON bank_matches(line_id);
CREATE INDEX IF NOT EXISTS ix_bank_match_entry ON bank_matches(entry_id);
CREATE TRIGGER IF NOT EXISTS bank_match_unique BEFORE INSERT ON bank_matches
BEGIN
  SELECT RAISE(ABORT, 'entry already matched') WHERE EXISTS (SELECT 1 FROM bank_matches m WHERE m.entry_id = NEW.entry_id AND m.account_id = NEW.account_id AND m.closed_at IS NULL);
END;
CREATE TABLE IF NOT EXISTS vat_carry (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), period TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('opening','refund')), amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_vat_carry ON vat_carry(company_id, kind, period);
CREATE TABLE IF NOT EXISTS assets (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), entry_id INTEGER REFERENCES journal_entries(id), invoice_id INTEGER REFERENCES invoices(id), account_id INTEGER NOT NULL REFERENCES accounts(id),
  name TEXT NOT NULL, in_use_date TEXT NOT NULL, cost_cents INTEGER NOT NULL CHECK (cost_cents > 0), rate_bp INTEGER NOT NULL CHECK (rate_bp BETWEEN 0 AND 10000),
  opening_accum_cents INTEGER NOT NULL DEFAULT 0 CHECK (opening_accum_cents >= 0 AND opening_accum_cents <= cost_cents), first_year INTEGER NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL, cancelled_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_assets ON assets(company_id);
CREATE TABLE IF NOT EXISTS dep_runs (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), year INTEGER NOT NULL, entry_id INTEGER NOT NULL REFERENCES journal_entries(id), total_cents INTEGER NOT NULL, rules_version TEXT NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dep_lines (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES dep_runs(id), asset_id INTEGER NOT NULL REFERENCES assets(id), amount_cents INTEGER NOT NULL CHECK (amount_cents > 0), UNIQUE (run_id, asset_id));
CREATE TABLE IF NOT EXISTS disposals (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), asset_id INTEGER NOT NULL REFERENCES assets(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id), sale_id INTEGER REFERENCES sales(id),
  date TEXT NOT NULL, book_cents INTEGER NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS dep_unique BEFORE INSERT ON dep_runs
BEGIN
  SELECT RAISE(ABORT, 'duplicate depreciation') WHERE EXISTS (SELECT 1 FROM dep_runs i WHERE i.company_id = NEW.company_id AND i.year = NEW.year AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;
CREATE TRIGGER IF NOT EXISTS disposal_unique BEFORE INSERT ON disposals
BEGIN
  SELECT RAISE(ABORT, 'duplicate disposal') WHERE EXISTS (SELECT 1 FROM disposals i WHERE i.asset_id = NEW.asset_id AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id));
END;
CREATE TABLE IF NOT EXISTS fx_rates (id INTEGER PRIMARY KEY, date TEXT NOT NULL, currency TEXT NOT NULL, rate_micro INTEGER NOT NULL CHECK (rate_micro > 0), created_by INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_fx ON fx_rates(currency, date);

-- Satış verisinin kaynağı (docs/SATIS_VE_ATK_V5.md): Z raporu belgesi, kasa dosyası ya da elle; kasa ve Z numarası mükerrer gün denetimi içindir
CREATE TABLE IF NOT EXISTS sale_batches (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), mode TEXT NOT NULL CHECK (mode IN ('daily','invoice')), filename TEXT NOT NULL, sha256 TEXT NOT NULL,
  from_date TEXT NOT NULL, to_date TEXT NOT NULL, sale_count INTEGER NOT NULL, total_cents INTEGER NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL, undone_at TEXT
);
CREATE TABLE IF NOT EXISTS sale_sources (
  sale_id INTEGER PRIMARY KEY REFERENCES sales(id), document_id INTEGER REFERENCES documents(id), batch_id INTEGER REFERENCES sale_batches(id),
  register TEXT NOT NULL DEFAULT '', z_no TEXT NOT NULL DEFAULT '', cash_cents INTEGER, card_cents INTEGER
);
CREATE INDEX IF NOT EXISTS ix_sale_src_doc ON sale_sources(document_id);
CREATE INDEX IF NOT EXISTS ix_sale_src_batch ON sale_sources(batch_id);
CREATE TRIGGER IF NOT EXISTS sale_src_doc_once BEFORE INSERT ON sale_sources
BEGIN
  SELECT RAISE(ABORT, 'document already used') WHERE NEW.document_id IS NOT NULL AND (
    EXISTS (SELECT 1 FROM sale_sources x JOIN sales s ON s.id = x.sale_id WHERE x.document_id = NEW.document_id AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = s.entry_id))
    OR EXISTS (SELECT 1 FROM invoices i WHERE i.document_id = NEW.document_id AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = i.entry_id)));
END;

-- V8: büro kullanıcısının görebildiği firmalar (docs/KULLANICILAR_V8.md); users sütunları db.ts'te eklenir
CREATE TABLE IF NOT EXISTS user_companies (
  user_id INTEGER NOT NULL REFERENCES users(id), company_id INTEGER NOT NULL REFERENCES companies(id),
  active INTEGER NOT NULL DEFAULT 1, updated_by INTEGER NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL, PRIMARY KEY (user_id, company_id)
);

-- Yıllık abonelik (docs/ABONELIK_V7.md): kodlar yalnız eklenir; durum her okumada imzadan hesaplanır
CREATE TABLE IF NOT EXISTS subscriptions (
  id INTEGER PRIMARY KEY, licence_id TEXT NOT NULL UNIQUE, code TEXT NOT NULL, from_day TEXT NOT NULL, until_day TEXT NOT NULL,
  created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS subscription_state (
  id INTEGER PRIMARY KEY CHECK (id = 1), office_no TEXT NOT NULL, seen_day TEXT NOT NULL, ended_days INTEGER NOT NULL, ended_day TEXT NOT NULL, trial_start TEXT NOT NULL DEFAULT ''
);

-- V7: eski programdan geçiş (docs/VERI_AKTARIMI_V7.md)
CREATE TABLE IF NOT EXISTS transfer_setup (
  company_id INTEGER PRIMARY KEY REFERENCES companies(id), cutoff TEXT NOT NULL, source_name TEXT NOT NULL DEFAULT '', completed_at TEXT, locked_periods TEXT NOT NULL DEFAULT '[]', updated_by INTEGER NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transfer_batches (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), kind TEXT NOT NULL CHECK (kind IN ('opening','journal','customers','suppliers','assets','employees','check')),
  filename TEXT NOT NULL, sha256 TEXT NOT NULL, file BLOB NOT NULL, from_date TEXT NOT NULL, to_date TEXT NOT NULL, item_count INTEGER NOT NULL, total_cents INTEGER NOT NULL,
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL, undone_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_transfer_batch ON transfer_batches(company_id, kind);
-- ref_id: fiş, demirbaş ya da çalışan (türü batch.kind söyler)
CREATE TABLE IF NOT EXISTS transfer_items (batch_id INTEGER NOT NULL REFERENCES transfer_batches(id), ref_id INTEGER NOT NULL, PRIMARY KEY (batch_id, ref_id));
CREATE TABLE IF NOT EXISTS opening_parties (
  id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL REFERENCES transfer_batches(id), company_id INTEGER NOT NULL REFERENCES companies(id), direction TEXT NOT NULL CHECK (direction IN ('in','out')),
  party_key TEXT NOT NULL, party_name TEXT NOT NULL, tax_id TEXT NOT NULL DEFAULT '', doc_no TEXT NOT NULL DEFAULT '', doc_date TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK (amount_cents <> 0)
);
CREATE INDEX IF NOT EXISTS ix_opening_party ON opening_parties(company_id, direction, party_key);
CREATE TABLE IF NOT EXISTS transfer_accounts (company_id INTEGER NOT NULL REFERENCES companies(id), old_code TEXT NOT NULL, account_id INTEGER NOT NULL REFERENCES accounts(id), active INTEGER NOT NULL DEFAULT 1, PRIMARY KEY (company_id, old_code));
-- Aynı eski programdan geçen sonraki firmaya öneri: ana kod → karar
CREATE TABLE IF NOT EXISTS transfer_memory (source_key TEXT NOT NULL, old_group TEXT NOT NULL, target TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (source_key, old_group));

-- Değişmezlik tetikleyicileri
${['journal_entries', 'journal_lines', 'audit_events', 'documents', 'document_events', 'extractions', 'invoices', 'invoice_lines', 'sales', 'sale_lines', 'sale_sources', 'payments', 'payrolls', 'payroll_lines', 'payroll_payments', 'client_files', 'filings', 'filing_receipts', 'bank_lines', 'vat_carry', 'dep_runs', 'dep_lines', 'disposals', 'fx_rates', 'subscriptions', 'transfer_items', 'opening_parties']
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
