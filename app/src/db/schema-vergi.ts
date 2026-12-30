// Diğer beyanlar (docs/DIGER_BEYANLAR.md): vergi ayarı, girdiler, stopaj, ödeme, onay ve EDI çalışan bilgisi.
const LOCKED = ['tax_settings', 'tax_inputs', 'wht_payments', 'tax_payments', 'tax_filings', 'tax_filing_receipts'];
export const SCHEMA_VERGI = `
CREATE TABLE IF NOT EXISTS tax_settings (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), year INTEGER NOT NULL CHECK (year BETWEEN 2020 AND 2100),
  form TEXT NOT NULL CHECK (form IN ('company','person')), regime TEXT NOT NULL CHECK (regime IN ('small','real')), method TEXT NOT NULL CHECK (method IN ('estimate','prior110')),
  start_year INTEGER NOT NULL, classes TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tax_settings ON tax_settings(company_id, year);
CREATE TABLE IF NOT EXISTS tax_inputs (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), kind TEXT NOT NULL CHECK (kind IN ('quarter','annual')), period TEXT NOT NULL,
  data TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tax_inputs ON tax_inputs(company_id, kind, period);
CREATE TABLE IF NOT EXISTS leases (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), name TEXT NOT NULL, tax_id TEXT NOT NULL, area_centi INTEGER NOT NULL CHECK (area_centi > 0),
  monthly_cents INTEGER NOT NULL CHECK (monthly_cents > 0), from_date TEXT NOT NULL, to_date TEXT, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wht_payments (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id), lease_id INTEGER REFERENCES leases(id),
  kind TEXT NOT NULL CHECK (kind IN ('rent','interest','royalty','nonresident','special')), payee_name TEXT NOT NULL, payee_tax_id TEXT NOT NULL, payee_key TEXT NOT NULL,
  pay_date TEXT NOT NULL, period TEXT NOT NULL, gross_cents INTEGER NOT NULL CHECK (gross_cents > 0), rate_bp INTEGER NOT NULL CHECK (rate_bp BETWEEN 0 AND 1000), tax_cents INTEGER NOT NULL CHECK (tax_cents >= 0),
  treaty TEXT NOT NULL DEFAULT '', invoiced INTEGER NOT NULL CHECK (invoiced IN (0,1)), rules_version TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_wht ON wht_payments(company_id, period);
CREATE INDEX IF NOT EXISTS ix_wht_entry ON wht_payments(entry_id);
CREATE TABLE IF NOT EXISTS tax_payments (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), entry_id INTEGER NOT NULL REFERENCES journal_entries(id), kind TEXT NOT NULL CHECK (kind IN ('quarter','rent','annual','wht')),
  period TEXT NOT NULL, pay_date TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0), tax_cents INTEGER NOT NULL CHECK (tax_cents >= 0), advance_used_cents INTEGER NOT NULL DEFAULT 0,
  created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tax_payments ON tax_payments(company_id, kind, period);
CREATE INDEX IF NOT EXISTS ix_tax_payments_entry ON tax_payments(entry_id);
CREATE TABLE IF NOT EXISTS tax_filings (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), kind TEXT NOT NULL CHECK (kind IN ('quarter','rent','annual','wht','staff')), period TEXT NOT NULL, ref_id INTEGER REFERENCES employees(id),
  correction INTEGER NOT NULL CHECK (correction IN (0,1)), data_hash TEXT NOT NULL, summary TEXT NOT NULL, payable_cents INTEGER NOT NULL, file BLOB, file_sha256 TEXT,
  approved_by INTEGER NOT NULL REFERENCES users(id), approved_at TEXT NOT NULL, CHECK ((kind = 'staff') = (ref_id IS NOT NULL)), CHECK (kind = 'staff' OR file IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_tax_filings ON tax_filings(company_id, kind, period);
CREATE TABLE IF NOT EXISTS tax_filing_receipts (
  id INTEGER PRIMARY KEY, filing_id INTEGER NOT NULL UNIQUE REFERENCES tax_filings(id), receipt_no TEXT NOT NULL, filed_on TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS employee_edi (
  employee_id INTEGER PRIMARY KEY REFERENCES employees(id), company_id INTEGER NOT NULL REFERENCES companies(id), education TEXT NOT NULL, profession TEXT NOT NULL, position TEXT NOT NULL, updated_by INTEGER NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL
);
${LOCKED.map((t) => `
CREATE TRIGGER IF NOT EXISTS ${t}_no_update BEFORE UPDATE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;
CREATE TRIGGER IF NOT EXISTS ${t}_no_delete BEFORE DELETE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;`).join('\n')}
`;
