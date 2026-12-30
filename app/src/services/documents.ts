import { createHash } from 'node:crypto';
import { mkdirSync, renameSync, rmSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { join, resolve, sep } from 'node:path';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { appendAudit } from './audit.ts';
import { formatCents } from '../core/money.ts';
import type { Extraction, Extractor } from '../ocr/index.ts';

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export type DocStatus = 'YUKLENDI' | 'INCELEMEDE' | 'ONAYLANDI' | 'REDDEDILDI' | 'YENIDEN_ISTENDI';

export function sniffMime(b: Buffer): { mime: string; ext: string } | null {
  if (b.length >= 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return { mime: 'image/jpeg', ext: 'jpg' };
  if (b.length >= 8 && b.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) return { mime: 'image/png', ext: 'png' };
  if (b.length >= 5 && b.subarray(0, 5).toString('latin1') === '%PDF-') return { mime: 'application/pdf', ext: 'pdf' };
  return null;
}

export function currentStatus(db: DB, documentId: number): DocStatus | undefined {
  const r = db.prepare('SELECT status FROM document_events WHERE document_id = ? ORDER BY id DESC LIMIT 1').get(documentId) as { status: DocStatus } | undefined;
  return r?.status;
}

export function addEvent(db: DB, documentId: number, status: DocStatus, actor: string, detail = ''): void {
  db.prepare('INSERT INTO document_events (document_id, status, actor, detail, created_at) VALUES (?,?,?,?,?)').run(documentId, status, actor, detail.slice(0, 300), nowIso());
}

export interface UploadResult {
  documentId: number;
  duplicate: boolean;
}

export function uploadDocument(db: DB, dataDir: string, companyId: number, sessionId: number, body: Buffer, requestId: number | null, actor = `device:${sessionId}`, hint: '' | 'z' = ''): UploadResult {
  if (body.length === 0) throw new AppError(400, 'EMPTY', 'Dosya boş');
  if (body.length > MAX_UPLOAD_BYTES) throw new AppError(413, 'TOO_BIG', 'Dosya 10 MB sınırını aşıyor');
  const kind = sniffMime(body);
  if (!kind) throw new AppError(415, 'BAD_TYPE', 'Yalnız JPEG, PNG veya PDF kabul edilir');
  const sha = createHash('sha256').update(body).digest('hex');

  const dup = db.prepare('SELECT id FROM documents WHERE company_id = ? AND sha256 = ?').get(companyId, sha) as { id: number } | undefined;
  if (dup) return { documentId: dup.id, duplicate: true }; // L1 mükerrer: yeni kayıt yok

  if (requestId !== null) {
    const rq = db.prepare('SELECT status FROM doc_requests WHERE id = ? AND company_id = ?').get(requestId, companyId) as { status: string } | undefined;
    if (!rq) throw new AppError(404, 'NOT_FOUND', 'Talep bulunamadı');
    if (rq.status === 'closed') throw new AppError(409, 'REQUEST_CLOSED', 'Talep kapalı');
  }

  const rel = join(String(companyId), `${sha}.${kind.ext}`);
  const root = resolve(dataDir, 'docs');
  const abs = resolve(root, rel);
  if (!abs.startsWith(root + sep)) throw new AppError(400, 'BAD_PATH', 'Geçersiz yol');
  mkdirSync(resolve(root, String(companyId)), { recursive: true });
  const tmp = `${abs}.tmp-${process.pid}`;
  writeFileSync(tmp, body, { mode: 0o600 });
  renameSync(tmp, abs);
  try {
    return tx(db, () => {
      const r = db.prepare('INSERT INTO documents (company_id, session_id, request_id, sha256, mime, size, storage_path, created_at, hint) VALUES (?,?,?,?,?,?,?,?,?)').run(
        companyId, sessionId, requestId, sha, kind.mime, body.length, rel, nowIso(), hint,
      );
      const id = Number(r.lastInsertRowid);
      addEvent(db, id, 'YUKLENDI', actor);
      addEvent(db, id, 'INCELEMEDE', 'system', '');
      if (requestId !== null) db.prepare("UPDATE doc_requests SET status = 'answered' WHERE id = ? AND status = 'open'").run(requestId);
      appendAudit(db, companyId, 'DOCUMENT_UPLOADED', { documentId: id, sha256: sha, size: body.length, requestId, ...(hint ? { hint } : {}) });
      return { documentId: id, duplicate: false };
    });
  } catch (e) {
    // Yetim dosya temizliği: YALNIZ bu hash için hiç kayıt yoksa. Kayıt varsa (eşzamanlı aynı yükleme) dosya delil olduğundan ASLA silinmez.
    const owned = db.prepare('SELECT 1 FROM documents WHERE company_id = ? AND sha256 = ?').get(companyId, sha);
    if (!owned) rmSync(abs, { force: true });
    if (e instanceof Error && /UNIQUE/.test(e.message)) {
      const again = db.prepare('SELECT id FROM documents WHERE company_id = ? AND sha256 = ?').get(companyId, sha) as { id: number } | undefined;
      if (again) return { documentId: again.id, duplicate: true }; // eşzamanlı yükleme
    }
    throw e;
  }
}

export function listDocuments(db: DB, companyId: number, status?: string): Array<Record<string, unknown>> {
  const rows = db.prepare(
    `SELECT d.id, d.hint, (SELECT x.sale_id FROM sale_sources x JOIN sales i ON i.id = x.sale_id WHERE x.document_id = d.id AND ${live('i')}) AS saleId, d.mime, d.size, d.created_at AS createdAt, d.request_id AS requestId,
       (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) AS status,
       (SELECT detail FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) AS detail,
       (SELECT id FROM invoices i WHERE i.document_id = d.id AND ${live('i')}) AS invoiceId,
       (SELECT fields_json FROM extractions x WHERE x.document_id = d.id ORDER BY x.id DESC LIMIT 1) AS fj,
       (SELECT supplier_name FROM invoices i WHERE i.document_id = d.id AND ${live('i')}) AS sn, (SELECT total_cents FROM invoices i WHERE i.document_id = d.id AND ${live('i')}) AS st
     FROM documents d WHERE d.company_id = ? ORDER BY d.id DESC LIMIT 500`,
  ).all(companyId) as Array<Record<string, unknown>>;
  for (const r of rows) {
    const f = r.fj ? (JSON.parse(String(r.fj)) as Record<string, { value?: string } | undefined>) : null;
    const sale = r.saleId === null ? undefined : (db.prepare('SELECT total_cents AS t FROM sales WHERE id = ?').get(Number(r.saleId)) as { t: number });
    r.z = r.invoiceId === null && (sale !== undefined || r.hint === 'z' || f?.docType !== undefined); if (sale) r.st = sale.t; delete r.hint;
    r.supplier = r.sn ?? f?.supplierName?.value ?? null; // onaysızsa okunan değer (öneri)
    r.totalText = r.st !== null ? formatCents(Number(r.st)) : (f?.total?.value ?? null);
    r.read = f !== null;
    delete r.fj; delete r.sn; delete r.st;
  }
  return status ? rows.filter((r) => r.status === status) : rows;
}

export function readDocumentFile(db: DB, dataDir: string, companyId: number, documentId: number): { data: Buffer; mime: string } {
  const d = db.prepare('SELECT storage_path, mime FROM documents WHERE id = ? AND company_id = ?').get(documentId, companyId) as { storage_path: string; mime: string } | undefined;
  if (!d) throw new AppError(404, 'NOT_FOUND', 'Belge bulunamadı');
  const root = resolve(dataDir, 'docs');
  const abs = resolve(root, d.storage_path);
  if (!abs.startsWith(root + sep) || !existsSync(abs)) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı');
  const data = readFileSync(abs);
  // Bütünlük: depolanan dosyanın hash'i kayıtla eşleşmeli (I8)
  const sha = createHash('sha256').update(data).digest('hex');
  const rec = db.prepare('SELECT sha256 FROM documents WHERE id = ?').get(documentId) as { sha256: string };
  if (sha !== rec.sha256) throw new AppError(500, 'INTEGRITY', 'Belge bütünlük hatası (hash uyuşmuyor)');
  return { data, mime: d.mime };
}

export function rejectDocument(db: DB, userId: number, companyId: number, documentId: number, reason: string, reupload: boolean): void {
  tx(db, () => {
    const d = db.prepare('SELECT id FROM documents WHERE id = ? AND company_id = ?').get(documentId, companyId);
    if (!d) throw new AppError(404, 'NOT_FOUND', 'Belge bulunamadı');
    const st = currentStatus(db, documentId);
    if (st !== 'INCELEMEDE') throw new AppError(409, 'BAD_STATE', `Belge bu durumda reddedilemez (${st})`);
    if (reason.trim().length < 3) throw new AppError(400, 'REASON_REQUIRED', 'Gerekçe gerekli');
    addEvent(db, documentId, reupload ? 'YENIDEN_ISTENDI' : 'REDDEDILDI', `user:${userId}`, reason);
    appendAudit(db, companyId, reupload ? 'DOCUMENT_REUPLOAD_REQUESTED' : 'DOCUMENT_REJECTED', { by: userId, documentId, reason: reason.slice(0, 300) });
  });
}

/** I. OCR çıkarımı: yalnız ÖNERİ üretir; belge/kayıt durumunu değiştirmez. Sonuç değişmez saklanır (motor+sürüm başına bir kez). */
export async function extractDocument(db: DB, dataDir: string, companyId: number, documentId: number, ex: Extractor): Promise<{ cached: boolean; engine: string; version: string; fields: Extraction['fields'] }> {
  const d = db.prepare('SELECT d.id, d.hint, c.name, c.tax_id AS taxId FROM documents d JOIN companies c ON c.id = d.company_id WHERE d.id = ? AND d.company_id = ?').get(documentId, companyId) as { id: number; hint: string; name: string; taxId: string | null } | undefined;
  if (!d) throw new AppError(404, 'NOT_FOUND', 'Belge bulunamadı');
  { // aynı motorun sonucu varsa yeniden okunmaz
    const prev = db.prepare('SELECT engine, engine_version AS version, fields_json AS fj FROM extractions WHERE document_id = ? AND engine IN (SELECT value FROM json_each(?)) ORDER BY id DESC LIMIT 1').get(documentId, JSON.stringify(ex.engines ?? [ex.name])) as { engine: string; version: string; fj: string } | undefined;
    if (prev) return { cached: true, engine: prev.engine, version: prev.version, fields: JSON.parse(prev.fj) as Extraction['fields'] };
  }
  const { data, mime } = readDocumentFile(db, dataDir, companyId, documentId);
  const res = await ex.extract(data, mime, { name: d.name, taxId: d.taxId, hint: d.hint });
  if (!res) throw new AppError(503, 'OCR_UNAVAILABLE', 'Çıkarım motoru yok; elle giriş yapın');
  tx(db, () => {
    db.prepare('INSERT OR IGNORE INTO extractions (document_id, engine, engine_version, fields_json, created_at) VALUES (?,?,?,?,?)').run(documentId, res.engine, res.version, JSON.stringify(res.fields), nowIso());
    appendAudit(db, companyId, 'DOCUMENT_EXTRACTED', { documentId, engine: res.engine, version: res.version });
  });
  return { cached: false, engine: res.engine, version: res.version, fields: res.fields };
}
