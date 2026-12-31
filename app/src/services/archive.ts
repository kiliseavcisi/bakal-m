// Belge arşivi ve ibraz: onaylı faturaları ara, orijinal belgeyi (hash doğrulamalı) aç, ibraz paketi (ZIP) üret.
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, live } from '../db/db.ts';
import { isValidDate } from '../core/dates.ts';
import { csvCell } from '../core/keys.ts';
import { formatCents } from '../core/money.ts';
import { makeZip } from '../core/zip.ts';
import type { ZipFile } from '../core/zip.ts';
import { appendAudit } from './audit.ts';
import { readDocumentFile } from './documents.ts';

export const MAX_PACKAGE_INVOICES = 500;
export const MAX_PACKAGE_BYTES = 200 * 1024 * 1024;
export const MAX_PAGE = 200;

export interface ArchiveQuery {
  from?: string;
  to?: string;
  q?: string;
  minCents?: number;
  maxCents?: number;
  limit?: number;
  offset?: number;
}
export interface ArchiveRow {
  void: number; kind: string;
  invoiceId: number; date: string; supplier: string; supplierTaxId: string; invoiceNo: string;
  netCents: number; vatCents: number; totalCents: number; vatTreatment: string; entryNo: number;
  documentId: number | null; mime: string | null; sha256: string | null; size: number | null;
}

function checkRange(from?: string, to?: string): void {
  if (from !== undefined && from !== '' && !isValidDate(from)) throw new AppError(400, 'BAD_DATE', 'Başlangıç tarihi geçersiz (YYYY-AA-GG)');
  if (to !== undefined && to !== '' && !isValidDate(to)) throw new AppError(400, 'BAD_DATE', 'Bitiş tarihi geçersiz (YYYY-AA-GG)');
  if (from && to && from > to) throw new AppError(400, 'BAD_RANGE', 'Başlangıç tarihi bitişten sonra olamaz');
}

const BASE = `SELECT i.id AS invoiceId, NOT ${live('i')} AS void, i.kind, i.invoice_date AS date, i.supplier_name AS supplier, i.supplier_tax_id AS supplierTaxId, i.invoice_no AS invoiceNo,
    i.net_cents AS netCents, i.vat_cents AS vatCents, i.total_cents AS totalCents, i.vat_treatment AS vatTreatment, e.entry_no AS entryNo,
    d.id AS documentId, d.mime AS mime, d.sha256 AS sha256, d.size AS size
  FROM invoices i JOIN journal_entries e ON e.id = i.entry_id LEFT JOIN documents d ON d.id = i.document_id AND d.company_id = i.company_id`;

function where(companyId: number, q: ArchiveQuery): { sql: string; args: Array<string | number> } {
  checkRange(q.from, q.to);
  const w = ['i.company_id = ?'];
  const a: Array<string | number> = [companyId];
  if (q.from) { w.push('i.invoice_date >= ?'); a.push(q.from); }
  if (q.to) { w.push('i.invoice_date <= ?'); a.push(q.to); }
  if (q.minCents !== undefined) { w.push('i.total_cents >= ?'); a.push(q.minCents); }
  if (q.maxCents !== undefined) { w.push('i.total_cents <= ?'); a.push(q.maxCents); }
  const t = (q.q ?? '').trim().slice(0, 80);
  if (t !== '') {
    const like = `%${t.replace(/[\\%_]/g, (m) => '\\' + m)}%`;
    w.push("(i.supplier_name LIKE ? ESCAPE '\\' OR i.invoice_no LIKE ? ESCAPE '\\' OR i.supplier_tax_id LIKE ? ESCAPE '\\')");
    a.push(like, like, like);
  }
  return { sql: w.join(' AND '), args: a };
}

export function searchInvoices(db: DB, companyId: number, q: ArchiveQuery): { rows: ArchiveRow[]; total: number } {
  const { sql, args } = where(companyId, q);
  const num = (v: number | undefined, d: number): number => (v !== undefined && Number.isFinite(v) ? Math.trunc(v) : d);
  const limit = Math.min(Math.max(num(q.limit, 50), 1), MAX_PAGE);
  const offset = Math.max(num(q.offset, 0), 0);
  const total = (db.prepare(`SELECT COUNT(*) AS n FROM invoices i WHERE ${sql}`).get(...args) as { n: number }).n;
  const rows = db.prepare(`${BASE} WHERE ${sql} ORDER BY i.invoice_date DESC, i.id DESC LIMIT ? OFFSET ?`).all(...args, limit, offset) as unknown as ArchiveRow[];
  return { rows, total };
}

/** Faturanın orijinal belgesi: hash doğrulanır (readDocumentFile), görüntüleme denetim kaydına yazılır. */
export function openInvoiceDocument(db: DB, dataDir: string, userId: number, companyId: number, invoiceId: number): { data: Buffer; mime: string; documentId: number } {
  const inv = db.prepare('SELECT document_id AS documentId FROM invoices WHERE id = ? AND company_id = ?').get(invoiceId, companyId) as { documentId: number | null } | undefined;
  if (!inv) throw new AppError(404, 'NOT_FOUND', 'Fatura bulunamadı');
  if (inv.documentId === null) throw new AppError(404, 'NO_DOCUMENT', 'Bu faturaya belge eklenmemiş (elle girilmiş)');
  const f = readDocumentFile(db, dataDir, companyId, inv.documentId); // 404 / 500 INTEGRITY burada
  appendAudit(db, companyId, 'DOCUMENT_VIEWED', { by: userId, invoiceId, documentId: inv.documentId });
  return { data: f.data, mime: f.mime, documentId: inv.documentId };
}

const EXT: Record<string, string> = { 'image/jpeg': 'jpg', 'image/png': 'png', 'application/pdf': 'pdf' };
const ascii = (s: string): string => s.normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^A-Za-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 30) || 'x';

export interface PackageResult { zip: Buffer; complete: boolean; invoices: number; included: number; problems: string[] }

export function buildPresentationPackage(db: DB, dataDir: string, userId: number, companyId: number, range: { from?: string; to?: string }): PackageResult {
  checkRange(range.from, range.to);
  const { sql, args } = where(companyId, range);
  const count = (db.prepare(`SELECT COUNT(*) AS n FROM invoices i WHERE ${sql}`).get(...args) as { n: number }).n;
  if (count === 0) throw new AppError(404, 'EMPTY', 'Bu aralıkta fatura yok');
  if (count > MAX_PACKAGE_INVOICES) throw new AppError(413, 'TOO_MANY', `En fazla ${MAX_PACKAGE_INVOICES} fatura; aralığı daraltın`);
  const rows = db.prepare(`${BASE} WHERE ${sql} ORDER BY i.invoice_date, i.id`).all(...args) as unknown as ArchiveRow[];

  const files: ZipFile[] = [];
  const manifest: string[] = [];
  const problems: string[] = [];
  const csv = [['Fatura# / ID', 'Fiş no / Nr. i regjistrimit', 'Tarih / Data', 'Satıcı / Furnitori', 'Satıcı no / Nr. fiskal', 'Fatura no / Numri i faturës', 'Net / Neto', 'KDV / TVSH', 'Toplam / Totali', 'KDV durumu / Trajtimi i TVSH-së', 'Belge# / Dokumenti', 'SHA-256', 'Dosya / Skedari', 'Durum / Gjendja'].map(csvCell).join(';')];
  let bytes = 0;
  let included = 0;
  for (const r of rows) {
    let status = r.void ? 'TAMAM (fatura iptal edildi, ters kaydı var) / E PLOTË (faturë e stornuar)' : 'TAMAM / E PLOTË';
    let fileName = '';
    if (r.documentId === null) status = 'BELGE YOK (elle girilmiş) / PA DOKUMENT (e shkruar me dorë)';
    else {
      try {
        const f = readDocumentFile(db, dataDir, companyId, r.documentId); // hash doğrulamalı
        const ext = EXT[f.mime] ?? 'bin';
        fileName = `belgeler/${r.date}_${ascii(r.supplier)}_${ascii(r.invoiceNo || 'nosuz')}_${r.documentId}.${ext}`;
        bytes += f.data.length;
        if (bytes > MAX_PACKAGE_BYTES) throw new AppError(413, 'TOO_BIG', 'Paket 200 MB sınırını aşıyor; aralığı daraltın');
        files.push({ name: fileName, data: f.data });
        manifest.push(`${createHash('sha256').update(f.data).digest('hex')}  ${fileName}`);
        included++;
      } catch (e) {
        if (e instanceof AppError && e.code === 'TOO_BIG') throw e;
        status = e instanceof AppError && e.code === 'INTEGRITY' ? 'BOZUK (hash uyuşmuyor) / I DËMTUAR' : 'EKSİK (dosya bulunamadı) / MUNGON (skedari nuk u gjet)';
        fileName = '';
      }
    }
    if (!status.startsWith('TAMAM')) problems.push(`Fatura #${r.invoiceId} (${r.supplier} ${r.invoiceNo || '-'}): ${status}`);
    csv.push([r.invoiceId, r.entryNo, r.date, r.supplier, r.supplierTaxId, r.invoiceNo, formatCents(r.netCents), formatCents(r.vatCents), formatCents(r.totalCents), r.vatTreatment === 'deductible' ? 'indirilebilir / e zbritshme' : 'şüpheli / e dyshimtë', r.documentId ?? '', r.sha256 ?? '', fileName, status].map(csvCell).join(';'));
  }
  files.push({ name: 'index.csv', data: Buffer.from('﻿' + csv.join('\r\n') + '\r\n', 'utf8') });
  files.push({ name: 'MANIFEST.sha256', data: Buffer.from(manifest.join('\n') + (manifest.length ? '\n' : ''), 'utf8') });
  if (problems.length) files.push({ name: 'EKSIK.txt', data: Buffer.from('Bu paket EKSİKTİR. Aşağıdaki faturaların belgesi pakete konmadı:\r\nKjo paketë është E MANGËT. Dokumentet e këtyre faturave nuk janë në paketë:\r\n' + problems.join('\r\n') + '\r\n', 'utf8') });
  const zip = makeZip(files);
  appendAudit(db, companyId, 'PACKAGE_EXPORTED', { by: userId, from: range.from ?? '', to: range.to ?? '', invoices: rows.length, included, problems: problems.length });
  return { zip, complete: problems.length === 0, invoices: rows.length, included, problems };
}
