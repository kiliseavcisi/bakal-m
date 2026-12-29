import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { normalizeId, normalizeName } from '../core/keys.ts';
import type { Table } from '../import/table.ts';
import { COMPANY_FIELDS, validateMapping } from '../import/mapping.ts';
import type { Mapping } from '../import/mapping.ts';
import { appendAudit } from './audit.ts';
import { seedPlan } from './ledger.ts';

export interface CompanyInput {
  name: string;
  taxId: string;
  vat: boolean;
  address: string;
  email: string;
  phone: string;
}
export type PreviewStatus = 'new' | 'duplicate_db' | 'duplicate_file' | 'error';
export interface PreviewRow {
  rowNo: number; // dosyadaki satır (başlık = 1)
  status: PreviewStatus;
  errors: string[];
  warnings: string[];
  data: CompanyInput;
}
export interface CompanyPreview {
  rows: PreviewRow[];
  summary: { total: number; new: number; duplicateDb: number; duplicateFile: number; errors: number };
  warnings: string[];
}

const TAXID_RE = /^[A-Z0-9]{6,15}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function parseBool(s: string): boolean | null {
  const v = s.trim().toLowerCase();
  if (v === '') return null;
  if (['1', 'e', 'evet', 'yes', 'y', 'true', 'po', 'var', 'x'].includes(v)) return true;
  if (['0', 'h', 'hayir', 'hayır', 'no', 'n', 'false', 'jo', 'yok'].includes(v)) return false;
  return null;
}

export function validateCompanyInput(d: CompanyInput): string[] {
  const errs: string[] = [];
  if (d.name.trim() === '') errs.push('Ünvan boş');
  if (d.name.length > 200) errs.push('Ünvan çok uzun');
  const idn = normalizeId(d.taxId);
  if (d.taxId.trim() !== '' && !TAXID_RE.test(idn)) errs.push('Vergi/NUI no biçimi geçersiz (6–15 harf/rakam) [format teyidi bekliyor]');
  if (d.email.trim() !== '' && !EMAIL_RE.test(d.email.trim())) errs.push('E-posta geçersiz');
  return errs;
}

export function previewCompanyImport(db: DB, table: Table, mapping: Mapping<keyof typeof COMPANY_FIELDS>): CompanyPreview {
  const get = (row: Table['rows'][number], f: keyof typeof COMPANY_FIELDS) => {
    const i = mapping[f];
    return i === undefined ? undefined : row[i];
  };
  const seenId = new Set<string>();
  const seenName = new Set<string>();
  const rows: PreviewRow[] = [];
  table.rows.forEach((row, idx) => {
    const errors: string[] = [];
    const warnings: string[] = [];
    const idCell = get(row, 'taxId');
    let taxId = idCell?.s ?? '';
    if (idCell?.n !== undefined && taxId !== '') {
      warnings.push('Vergi no Excel\'de sayı hücresi: baştaki sıfırlar kaybolmuş olabilir; sütunu metin biçimine çevirin');
    }
    const vatCell = get(row, 'vat');
    let vat = true;
    if (vatCell && vatCell.s !== '') {
      const b = parseBool(vatCell.s);
      if (b === null) errors.push(`KDV alanı anlaşılamadı: "${vatCell.s}" (evet/hayır)`);
      else vat = b;
    }
    const data: CompanyInput = {
      name: (get(row, 'name')?.s ?? '').replace(/\s+/g, ' ').trim(),
      taxId: taxId.trim(),
      vat,
      address: get(row, 'address')?.s ?? '',
      email: get(row, 'email')?.s ?? '',
      phone: get(row, 'phone')?.s ?? '',
    };
    errors.push(...validateCompanyInput(data));
    const idn = normalizeId(data.taxId);
    const nn = normalizeName(data.name);
    let status: PreviewStatus = errors.length ? 'error' : 'new';
    if (status === 'new') {
      if ((idn !== '' && seenId.has(idn)) || (idn === '' && seenName.has(nn))) status = 'duplicate_file';
      else if (idn !== '' && db.prepare('SELECT 1 FROM companies WHERE tax_id_norm = ? AND deleted_at IS NULL').get(idn)) status = 'duplicate_db';
      else if (idn === '' && db.prepare("SELECT 1 FROM companies WHERE name_norm = ? AND tax_id_norm = '' AND deleted_at IS NULL").get(nn)) status = 'duplicate_db';
      else if (idn !== '' && db.prepare('SELECT 1 FROM companies WHERE name_norm = ? AND deleted_at IS NULL').get(nn)) {
        warnings.push('Aynı ünvanlı başka kayıt var (farklı kimlik no); kontrol edin');
      }
    }
    if (status === 'new') {
      if (idn !== '') seenId.add(idn);
      else seenName.add(nn);
    }
    rows.push({ rowNo: idx + 2, status, errors, warnings, data });
  });
  const c = (s: PreviewStatus) => rows.filter((r) => r.status === s).length;
  return {
    rows,
    summary: { total: rows.length, new: c('new'), duplicateDb: c('duplicate_db'), duplicateFile: c('duplicate_file'), errors: c('error') },
    warnings: table.warnings,
  };
}

export function createCompany(db: DB, userId: number, d: CompanyInput, batchId: number | null = null): number {
  const errs = validateCompanyInput(d);
  if (errs.length) throw new AppError(422, 'BAD_COMPANY', errs.join('; '));
  const idn = normalizeId(d.taxId);
  const r = db.prepare(
    `INSERT INTO companies (name, name_norm, tax_id, tax_id_norm, vat_registered, address, email, phone, import_batch_id, created_by, created_at)
     VALUES (?,?,?,?,?,?,?,?,?,?,?)`,
  ).run(d.name, normalizeName(d.name), d.taxId.trim(), idn, d.vat ? 1 : 0, d.address.slice(0, 300), d.email.slice(0, 120), d.phone.slice(0, 40), batchId, userId, nowIso());
  const id = Number(r.lastInsertRowid);
  seedPlan(db, id);
  appendAudit(db, id, 'COMPANY_CREATED', { by: userId, batchId });
  return id;
}

/** Sunucu önizlemeyi YENİDEN hesaplar (istemciye güvenilmez). Hatalı satır varsa tamamı reddedilir. */
export function applyCompanyImport(
  db: DB, userId: number, table: Table, mappingRaw: unknown, filename: string, fileBuf: Buffer, confirmNewCount: number,
): { batchId: number; created: number; skipped: number } {
  let mapping: Mapping<keyof typeof COMPANY_FIELDS>;
  try {
    mapping = validateMapping(mappingRaw, COMPANY_FIELDS, table.headers.length);
  } catch (e) {
    throw new AppError(400, 'BAD_MAPPING', (e as Error).message);
  }
  return tx(db, () => {
    const prev = previewCompanyImport(db, table, mapping);
    if (prev.summary.errors > 0) throw new AppError(422, 'HAS_ERRORS', `${prev.summary.errors} hatalı satır var; dosyayı düzeltin (hiçbir kayıt yazılmadı)`, prev.summary);
    if (prev.summary.new !== confirmNewCount) throw new AppError(409, 'PREVIEW_CHANGED', 'Önizleme değişti; yeniden önizleyin', prev.summary);
    const hash = createHash('sha256').update(fileBuf).digest('hex');
    const b = db.prepare('INSERT INTO import_batches (kind, filename, file_sha256, row_count, created_by, created_at) VALUES (?,?,?,?,?,?)').run(
      'companies', filename.slice(0, 200), hash, prev.summary.total, userId, nowIso(),
    );
    const batchId = Number(b.lastInsertRowid);
    let created = 0;
    for (const r of prev.rows) {
      if (r.status !== 'new') continue;
      createCompany(db, userId, r.data, batchId);
      created++;
    }
    return { batchId, created, skipped: prev.rows.length - created };
  });
}

/** Geri alma: parti içindeki hiçbir firmada hareket (fiş/belge/davet cihazı) yoksa. */
export function undoCompanyBatch(db: DB, userId: number, batchId: number): { removed: number } {
  return tx(db, () => {
    const batch = db.prepare("SELECT id, undone_at FROM import_batches WHERE id = ? AND kind = 'companies'").get(batchId) as { id: number; undone_at: string | null } | undefined;
    if (!batch) throw new AppError(404, 'NOT_FOUND', 'Parti bulunamadı');
    if (batch.undone_at) throw new AppError(409, 'ALREADY_UNDONE', 'Parti zaten geri alınmış');
    const cos = db.prepare('SELECT id FROM companies WHERE import_batch_id = ? AND deleted_at IS NULL').all(batchId) as Array<{ id: number }>;
    for (const c of cos) {
      const used =
        (db.prepare('SELECT COUNT(*) n FROM journal_entries WHERE company_id = ?').get(c.id) as { n: number }).n +
        (db.prepare('SELECT COUNT(*) n FROM documents WHERE company_id = ?').get(c.id) as { n: number }).n +
        (db.prepare('SELECT COUNT(*) n FROM sessions WHERE company_id = ?').get(c.id) as { n: number }).n;
      if (used > 0) throw new AppError(409, 'HAS_ACTIVITY', `Firma ${c.id} üzerinde hareket var; parti geri alınamaz`);
    }
    const t = nowIso();
    for (const c of cos) {
      db.prepare('UPDATE companies SET deleted_at = ? WHERE id = ?').run(t, c.id);
      db.prepare('UPDATE invites SET revoked_at = ? WHERE company_id = ? AND revoked_at IS NULL').run(t, c.id);
      appendAudit(db, c.id, 'COMPANY_REMOVED_BY_UNDO', { by: userId, batchId });
    }
    db.prepare('UPDATE import_batches SET undone_at = ? WHERE id = ?').run(t, batchId);
    return { removed: cos.length };
  });
}

export function listCompanies(db: DB): Array<Record<string, unknown>> {
  return db.prepare('SELECT id, name, tax_id AS taxId, vat_registered AS vat, address, email, phone, created_at AS createdAt FROM companies WHERE deleted_at IS NULL ORDER BY name_norm').all() as Array<Record<string, unknown>>;
}

/** Firma bilgisi düzenleme; yalnız değişen alanlar denetim kaydına eski+yeni yazılır. */
export function updateCompany(db: DB, userId: number, id: number, d: CompanyInput): void {
  const errs = validateCompanyInput(d);
  if (errs.length) throw new AppError(422, 'BAD_COMPANY', errs.join('; '));
  tx(db, () => {
    const o = db.prepare('SELECT name, tax_id, vat_registered, address, email, phone FROM companies WHERE id = ? AND deleted_at IS NULL').get(id) as Record<string, string | number> | undefined;
    if (!o) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const idn = normalizeId(d.taxId);
    if (idn !== '' && db.prepare('SELECT 1 FROM companies WHERE tax_id_norm = ? AND id <> ? AND deleted_at IS NULL').get(idn, id)) throw new AppError(409, 'TAXID_EXISTS', 'Bu vergi/NUI no başka bir firmada kayıtlı');
    const nv: Record<string, string | number> = { name: d.name.trim(), tax_id: d.taxId.trim(), vat_registered: d.vat ? 1 : 0, address: d.address.slice(0, 300), email: d.email.slice(0, 120), phone: d.phone.slice(0, 40) };
    const changes = Object.fromEntries(Object.keys(nv).filter((k) => nv[k] !== o[k]).map((k) => [k, { from: o[k], to: nv[k] }]));
    if (Object.keys(changes).length === 0) return;
    db.prepare('UPDATE companies SET name = ?, name_norm = ?, tax_id = ?, tax_id_norm = ?, vat_registered = ?, address = ?, email = ?, phone = ? WHERE id = ?').run(nv.name as string, normalizeName(d.name), nv.tax_id as string, idn, nv.vat_registered as number, nv.address as string, nv.email as string, nv.phone as string, id);
    appendAudit(db, id, 'COMPANY_UPDATED', { by: userId, changes });
  });
}
