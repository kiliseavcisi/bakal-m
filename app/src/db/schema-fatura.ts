// Fatura, teklif ve stok tabloları (docs/FATURA_TEKLIF_STOK_V8.md)
const FROZEN = ['issued_docs', 'issued_lines', 'stock_moves', 'stock_valuations'];
export const SCHEMA_FATURA = `
CREATE TABLE IF NOT EXISTS invoice_settings (
  company_id INTEGER PRIMARY KEY REFERENCES companies(id), vat_no TEXT NOT NULL DEFAULT '', bank_name TEXT NOT NULL DEFAULT '', iban TEXT NOT NULL DEFAULT '', prefix TEXT NOT NULL DEFAULT '',
  first_year INTEGER NOT NULL DEFAULT 0, first_no INTEGER NOT NULL DEFAULT 1 CHECK (first_no BETWEEN 1 AND 999999), due_days INTEGER NOT NULL DEFAULT 15 CHECK (due_days BETWEEN 0 AND 365), note TEXT NOT NULL DEFAULT '', updated_by INTEGER NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), code TEXT NOT NULL DEFAULT '', code_norm TEXT NOT NULL DEFAULT '', name TEXT NOT NULL, name_norm TEXT NOT NULL, unit TEXT NOT NULL,
  vat_percent INTEGER NOT NULL, price_e4 INTEGER NOT NULL CHECK (price_e4 >= 0), track INTEGER NOT NULL CHECK (track IN (0,1)), archived_at TEXT, created_by INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_item_code ON items(company_id, code_norm) WHERE code_norm <> '' AND archived_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_item_name ON items(company_id, name_norm, unit) WHERE archived_at IS NULL;
CREATE TABLE IF NOT EXISTS quotes (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), fiscal_year INTEGER NOT NULL, seq INTEGER NOT NULL, number TEXT NOT NULL, quote_date TEXT NOT NULL, valid_until TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','rejected','invoiced')), rev INTEGER NOT NULL DEFAULT 1, customer_name TEXT NOT NULL, total_cents INTEGER NOT NULL, data_json TEXT NOT NULL, seller_json TEXT NOT NULL,
  created_by INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE (company_id, fiscal_year, seq)
);
CREATE TABLE IF NOT EXISTS issued_docs (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), kind TEXT NOT NULL CHECK (kind IN ('invoice','credit_note')), fiscal_year INTEGER NOT NULL, seq INTEGER NOT NULL, number TEXT NOT NULL,
  issue_date TEXT NOT NULL, supply_date TEXT NOT NULL, due_date TEXT NOT NULL DEFAULT '', customer_kind TEXT NOT NULL CHECK (customer_kind IN ('business','person')), customer_name TEXT NOT NULL, customer_tax_id TEXT NOT NULL DEFAULT '', customer_vat_no TEXT NOT NULL DEFAULT '', customer_address TEXT NOT NULL, customer_key TEXT NOT NULL,
  price_mode TEXT NOT NULL CHECK (price_mode IN ('net','gross')), net_cents INTEGER NOT NULL, vat_cents INTEGER NOT NULL, total_cents INTEGER NOT NULL CHECK (total_cents > 0 AND total_cents = net_cents + vat_cents),
  paid_code TEXT NOT NULL DEFAULT '', coupon_no TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', seller_json TEXT NOT NULL, quote_id INTEGER REFERENCES quotes(id), original_id INTEGER REFERENCES issued_docs(id), reason TEXT NOT NULL DEFAULT '',
  credit_mode TEXT CHECK (credit_mode IN ('return','price')), sale_id INTEGER UNIQUE REFERENCES sales(id), acks TEXT NOT NULL DEFAULT '', created_by INTEGER NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (company_id, kind, fiscal_year, seq), UNIQUE (company_id, kind, number),
  CHECK ((kind = 'credit_note') = (original_id IS NOT NULL AND credit_mode IS NOT NULL)), CHECK ((sale_id IS NULL) = (coupon_no <> ''))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_issued_quote ON issued_docs(quote_id) WHERE quote_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_issued_original ON issued_docs(original_id);
CREATE TABLE IF NOT EXISTS issued_lines (
  id INTEGER PRIMARY KEY, doc_id INTEGER NOT NULL REFERENCES issued_docs(id), line_no INTEGER NOT NULL, item_id INTEGER REFERENCES items(id), description TEXT NOT NULL, unit TEXT NOT NULL, qty_milli INTEGER NOT NULL CHECK (qty_milli >= 0), price_e4 INTEGER NOT NULL, unit_net_e4 INTEGER NOT NULL,
  discount_bp INTEGER NOT NULL CHECK (discount_bp BETWEEN 0 AND 9999), net_cents INTEGER NOT NULL CHECK (net_cents > 0), vat_percent INTEGER NOT NULL, vat_cents INTEGER NOT NULL, zero_box TEXT NOT NULL DEFAULT '', zero_note TEXT NOT NULL DEFAULT '', original_line_id INTEGER REFERENCES issued_lines(id), UNIQUE (doc_id, line_no)
);
CREATE INDEX IF NOT EXISTS ix_issued_line_orig ON issued_lines(original_line_id);
CREATE TABLE IF NOT EXISTS stock_moves (
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), item_id INTEGER NOT NULL REFERENCES items(id), move_date TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('opening','purchase','purchase_return','sale','sale_return','waste','count','cancel')),
  qty_milli INTEGER NOT NULL CHECK (qty_milli >= 0), cost_cents INTEGER CHECK (cost_cents >= 0), doc_id INTEGER REFERENCES issued_docs(id), invoice_id INTEGER REFERENCES invoices(id), note TEXT NOT NULL DEFAULT '', reverses_id INTEGER UNIQUE REFERENCES stock_moves(id), created_by INTEGER NOT NULL, created_at TEXT NOT NULL,
  CHECK ((kind = 'cancel') = (reverses_id IS NOT NULL)), CHECK ((kind IN ('opening','purchase','purchase_return')) = (cost_cents IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_stock_item ON stock_moves(item_id, move_date);
CREATE INDEX IF NOT EXISTS ix_stock_invoice ON stock_moves(invoice_id);
CREATE TABLE IF NOT EXISTS stock_setup (company_id INTEGER PRIMARY KEY REFERENCES companies(id), account_code TEXT NOT NULL, updated_by INTEGER NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stock_valuations (id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id), as_of TEXT NOT NULL, entry_id INTEGER NOT NULL REFERENCES journal_entries(id), value_cents INTEGER NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL);
-- Hareket, ürün ve belge aynı firmanın olmalı
CREATE TRIGGER IF NOT EXISTS stock_same_company BEFORE INSERT ON stock_moves
BEGIN
  SELECT RAISE(ABORT, 'item belongs to another company') WHERE (SELECT company_id FROM items WHERE id = NEW.item_id) <> NEW.company_id
    OR (NEW.doc_id IS NOT NULL AND (SELECT company_id FROM issued_docs WHERE id = NEW.doc_id) <> NEW.company_id) OR (NEW.invoice_id IS NOT NULL AND (SELECT company_id FROM invoices WHERE id = NEW.invoice_id) <> NEW.company_id);
END;
${FROZEN.map((t) => `CREATE TRIGGER IF NOT EXISTS ${t}_no_update BEFORE UPDATE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;
CREATE TRIGGER IF NOT EXISTS ${t}_no_delete BEFORE DELETE ON ${t} BEGIN SELECT RAISE(ABORT, 'immutable: ${t}'); END;`).join('\n')}
`;
