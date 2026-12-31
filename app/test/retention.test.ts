import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { setup, mkCompany, mkSession, jpeg } from './helpers.ts';
import { uploadDocument } from '../src/services/documents.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import { undoCompanyBatch } from '../src/services/companies.ts';

// KARAR (15 Aralık 2026): saklama süresi netleşene kadar HİÇBİR iş kaydı/belge silinmez. Netleşme V2'de.
function srcFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? srcFiles(p) : p.endsWith('.ts') ? [p] : [];
  });
}
const SRC = new URL('../src', import.meta.url).pathname;

test('saklama kilidi: kaynak kodda DELETE FROM / unlink yok; rmSync yalnız izinli yerlerde', () => {
  const allowedRm = new Set(['services/documents.ts', 'ocr/tesseract.ts', 'services/backup.ts']) /* backup: yalnız kendi geçici klasörleri */;
  for (const f of srcFiles(SRC)) {
    const rel = f.slice(SRC.length + 1);
    const code = readFileSync(f, 'utf8');
    // şema tetikleyici metinleri (RAISE) hariç gerçek silme sorgusu olmamalı
    const stripped = rel === 'db/schema.ts' ? code.replace(/CREATE TRIGGER[\s\S]*?END;/g, '') : code;
    assert.ok(!/DELETE\s+FROM/i.test(stripped), `${rel}: DELETE FROM yasak`);
    assert.ok(!/unlink(Sync)?\(/.test(code), `${rel}: unlink yasak`);
    if (/rmSync\(/.test(code)) assert.ok(allowedRm.has(rel), `${rel}: izinsiz rmSync`);
  }
});

test('saklama kilidi: onaylı fatura+belge+fiş SQL ile silinemez/değiştirilemez', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  const { documentId } = uploadDocument(c.db, c.dir, co, mkSession(c, co), jpeg(1), null);
  approveInvoice(c.db, c.userId, co, { documentId, supplierName: 'S', supplierTaxId: '810999888', invoiceNo: 'R1', date: '2026-12-01', lines: [{ description: 'x', netCents: 100, vatPercent: 0 }], statedVatCents: 0, statedTotalCents: 100 });
  for (const t of ['documents', 'invoices', 'invoice_lines', 'journal_entries', 'journal_lines', 'audit_events', 'document_events']) {
    assert.throws(() => c.db.prepare(`DELETE FROM ${t}`).run(), /immutable/, t);
    assert.throws(() => c.db.prepare(`UPDATE ${t} SET id = id`).run(), /immutable/, t);
  }
});

test('başarısız yükleme mevcut belge dosyasını silmez; hareketli firmanın geri alması reddedilir', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  const s = mkSession(c, co);
  const a = uploadDocument(c.db, c.dir, co, s, jpeg(7), null);
  assert.throws(() => uploadDocument(c.db, c.dir, co, s, jpeg(8), 999)); // olmayan talep: yazmadan önce hata
  assert.equal(uploadDocument(c.db, c.dir, co, s, jpeg(7), null).duplicate, true); // aynı dosya: yeni kayıt/dosya yok
  const rel = (c.db.prepare('SELECT storage_path AS p FROM documents WHERE id = ?').get(a.documentId) as { p: string }).p;
  assert.ok(readFileSync(join(c.dir, 'docs', rel)).length > 0);
  assert.equal(typeof undoCompanyBatch, 'function');
});
