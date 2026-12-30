// Büro geneli arama (docs/GIRIS_VE_PROVA_V7.md §2E). Yalnız okur.
import type { DB } from '../db/db.ts';
import { live } from '../db/db.ts';
import { normalizeName } from '../core/keys.ts';
import { companyFilter } from './users.ts';
import type { Access } from './users.ts';

export interface Hit { type: 'company' | 'document' | 'purchase' | 'sale' | 'employee'; id: number; companyId: number; company: string; title: string; no: string; date: string; period: string; cents: number | null; documentId: number | null; void: boolean }
const LIMIT = 8;
const ready = new WeakSet<object>();

/** "1.234,50", "1234.5" ve "1234,5" aynı tutardır; tutar değilse null. */
export function searchCents(q: string): number | null {
  const s = q.replace(/[€\s]/g, ''); const m = /^(\d{1,3}(?:\.\d{3})+|\d{1,9})(?:,(\d{1,2}))?$/.exec(s) ?? /^(\d{1,9})\.(\d{1,2})$/.exec(s);
  return m ? Number((m[1] as string).replace(/\./g, '')) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : null;
}

export function search(db: DB, query: string, access?: Access): { hits: Hit[] } {
  const text = query.trim().slice(0, 60); const q = normalizeName(text); if (q.length < 2) return { hits: [] };
  if (!ready.has(db)) { db.function('norm', { deterministic: true }, (v) => normalizeName(String(v ?? ''))); ready.add(db); }
  const cents = searchCents(text) ?? -1; const no = q.replace(/ /g, '');
  const hits: Hit[] = []; const seen = companyFilter(access, 'c.id'); // sınırdan (LIMIT) önce süzülür
  const add = (type: Hit['type'], rows: unknown[]): void => { for (const r of rows as Array<Omit<Hit, 'type' | 'void'> & { void: number }>) hits.push({ ...r, type, void: r.void === 1 }); };
  add('company', db.prepare(`SELECT id, id AS companyId, name AS company, name AS title, tax_id AS no, '' AS date, '' AS period, NULL AS cents, NULL AS documentId, 0 AS void FROM companies
    WHERE deleted_at IS NULL AND ${companyFilter(access, 'id')} AND (instr(name_norm, ?) > 0 OR instr(tax_id_norm, ?) > 0) ORDER BY name_norm LIMIT ${LIMIT}`).all(q, /^[\p{L}\d ]+$/u.test(text) ? no : text)); // "1234,5" vergi numarası parçası sayılmaz
  // Onay bekleyen belge: okunan (henüz onaylanmamış) satıcı, numara ve tutarla bulunur
  add('document', db.prepare(`SELECT * FROM (SELECT d.id, d.company_id AS companyId, c.name AS company, coalesce(json_extract(x.fields_json, '$.supplierName.value'), '') AS title, coalesce(json_extract(x.fields_json, '$.invoiceNo.value'), '') AS no, substr(d.created_at, 1, 10) AS date, '' AS period, NULL AS cents, d.id AS documentId, 0 AS void
    FROM documents d JOIN companies c ON c.id = d.company_id AND c.deleted_at IS NULL AND ${seen} JOIN extractions x ON x.id = (SELECT max(id) FROM extractions WHERE document_id = d.id)
    WHERE (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE') WHERE instr(norm(title), ?) > 0 OR instr(replace(norm(no), ' ', ''), ?) > 0 ORDER BY id DESC LIMIT ${LIMIT}`).all(q, no));
  add('purchase', db.prepare(`SELECT i.id, i.company_id AS companyId, c.name AS company, i.supplier_name AS title, i.invoice_no AS no, i.invoice_date AS date, i.period, i.total_cents AS cents, i.document_id AS documentId, NOT (${live('i')}) AS void
    FROM invoices i JOIN companies c ON c.id = i.company_id AND c.deleted_at IS NULL AND ${seen} WHERE instr(norm(i.supplier_name), ?) > 0 OR instr(replace(norm(i.invoice_no), ' ', ''), ?) > 0 OR i.supplier_tax_id = ? OR i.total_cents = ? ORDER BY i.id DESC LIMIT ${LIMIT}`).all(q, no, text, cents));
  add('sale', db.prepare(`SELECT i.id, i.company_id AS companyId, c.name AS company, i.customer_name AS title, i.doc_no AS no, i.sale_date AS date, i.period, i.total_cents AS cents, NULL AS documentId, NOT (${live('i')}) AS void
    FROM sales i JOIN companies c ON c.id = i.company_id AND c.deleted_at IS NULL AND ${seen} WHERE instr(norm(i.customer_name), ?) > 0 OR instr(replace(norm(i.doc_no), ' ', ''), ?) > 0 OR i.customer_tax_id = ? OR i.total_cents = ? ORDER BY i.id DESC LIMIT ${LIMIT}`).all(q, no, text, cents));
  if (!access || access.perms.has('payroll')) add('employee', db.prepare(`SELECT e.id, e.company_id AS companyId, c.name AS company, e.first_name || ' ' || e.last_name AS title, '' AS no, '' AS date, '' AS period, NULL AS cents, NULL AS documentId, 0 AS void
    FROM employees e JOIN companies c ON c.id = e.company_id AND c.deleted_at IS NULL AND ${seen} WHERE e.cancelled_at IS NULL AND instr(norm(e.first_name || ' ' || e.last_name), ?) > 0 ORDER BY e.id DESC LIMIT ${LIMIT}`).all(q));
  return { hits };
}
