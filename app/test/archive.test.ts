import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, rmSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { setup, mkCompany, mkSession } from './helpers.ts';
import { uploadDocument } from '../src/services/documents.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import type { InvoiceInput } from '../src/services/invoices.ts';
import { searchInvoices, openInvoiceDocument, buildPresentationPackage } from '../src/services/archive.ts';
import { makeZip, safeZipName } from '../src/core/zip.ts';
import { verifyAuditChain } from '../src/services/audit.ts';

const body = (n: number) => Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from(`arsiv-belge-${n}-` + 'x'.repeat(50))]);
function inv(over: Partial<InvoiceInput> = {}): InvoiceInput {
  return { supplierName: 'Unë Gıda Ltd', supplierTaxId: '810999888', invoiceNo: 'F-1', date: '2026-12-01', lines: [{ description: 'un', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, ...over };
}
function withDoc(c: ReturnType<typeof setup>, co: number, n: number, over: Partial<InvoiceInput> = {}) {
  const { documentId } = uploadDocument(c.db, c.dir, co, mkSession(c, co), body(n), null);
  const r = approveInvoice(c.db, c.userId, co, inv({ documentId, ...over }));
  return { documentId, ...r };
}

test('zip yazıcı: unzip -t ile geçerli; güvensiz ad ve yinelenen ad reddedilir', () => {
  const dir = mkdtempSync(join(tmpdir(), 'zip-'));
  const z = makeZip([{ name: 'a/ş.txt', data: Buffer.from('merhaba') }, { name: 'b.bin', data: Buffer.alloc(0) }]);
  writeFileSync(join(dir, 't.zip'), z);
  const out = execFileSync('unzip', ['-t', join(dir, 't.zip')]).toString();
  assert.match(out, /No errors detected/);
  rmSync(dir, { recursive: true, force: true });
  for (const bad of ['../x', '/etc/passwd', 'a\\b', 'a//b', '']) assert.equal(safeZipName(bad), false);
  assert.throws(() => makeZip([{ name: '../x', data: Buffer.alloc(1) }]), /geçersiz/);
  assert.throws(() => makeZip([{ name: 'a', data: Buffer.alloc(1) }, { name: 'a', data: Buffer.alloc(1) }]), /yinelenen/);
});

test('arşiv araması: tarih/metin/tutar süzgeci, tenant ayrımı, geçersiz girdi', () => {
  const c = setup();
  const a = mkCompany(c, 'A'), b = mkCompany(c, 'B');
  withDoc(c, a, 1, { invoiceNo: 'F-1', date: '2026-11-05' });
  withDoc(c, a, 2, { invoiceNo: 'F-2', date: '2026-12-05', supplierName: 'Kafe Sh.p.k.', supplierTaxId: '810000111', lines: [{ description: 'x', netCents: 50000, vatPercent: 18 }], statedVatCents: 9000, statedTotalCents: 59000 });
  withDoc(c, b, 3, { invoiceNo: 'F-1' });
  assert.equal(searchInvoices(c.db, a, {}).total, 2);
  assert.equal(searchInvoices(c.db, b, {}).total, 1); // tenant
  assert.equal(searchInvoices(c.db, a, { from: '2026-12-01' }).rows[0]?.invoiceNo, 'F-2');
  assert.equal(searchInvoices(c.db, a, { q: 'kafe' }).total, 1);
  assert.equal(searchInvoices(c.db, a, { q: '810000111' }).total, 1);
  assert.equal(searchInvoices(c.db, a, { minCents: 20000 }).total, 1);
  assert.equal(searchInvoices(c.db, a, { q: "%" }).total, 0); // LIKE joker kaçışı
  assert.equal(searchInvoices(c.db, a, { limit: NaN, offset: NaN }).rows.length, 2);
  assert.throws(() => searchInvoices(c.db, a, { from: '2026-13-01' }), /geçersiz/);
  assert.throws(() => searchInvoices(c.db, a, { from: '2026-12-31', to: '2026-12-01' }), /sonra/);
});

test('belge açma: hash doğrulanır, görüntüleme denetime yazılır, başka firma göremez, belgesiz fatura 404', () => {
  const c = setup();
  const a = mkCompany(c, 'A'), b = mkCompany(c, 'B');
  const x = withDoc(c, a, 1);
  const f = openInvoiceDocument(c.db, c.dir, c.userId, a, x.invoiceId);
  assert.equal(f.mime, 'image/jpeg');
  assert.deepEqual(f.data, body(1));
  assert.throws(() => openInvoiceDocument(c.db, c.dir, c.userId, b, x.invoiceId), (e: { code?: string }) => e.code === 'NOT_FOUND');
  const manual = approveInvoice(c.db, c.userId, a, inv({ invoiceNo: 'M-1', date: '2026-12-09' }));
  assert.throws(() => openInvoiceDocument(c.db, c.dir, c.userId, a, manual.invoiceId), (e: { code?: string }) => e.code === 'NO_DOCUMENT');
  const n = (c.db.prepare("SELECT COUNT(*) AS n FROM audit_events WHERE company_id = ? AND type = 'DOCUMENT_VIEWED'").get(a) as { n: number }).n;
  assert.equal(n, 1);
  assert.equal(verifyAuditChain(c.db, a).ok, true);
});

test('bozulmuş dosya ibraz edilmez (INTEGRITY); silinmiş dosya 404', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const x = withDoc(c, a, 1);
  const rel = (c.db.prepare('SELECT storage_path AS p FROM documents WHERE id = ?').get(x.documentId) as { p: string }).p;
  const path = join(c.dir, 'docs', rel);
  const orig = readFileSync(path);
  writeFileSync(path, Buffer.concat([orig, Buffer.from('X')]));
  assert.throws(() => openInvoiceDocument(c.db, c.dir, c.userId, a, x.invoiceId), (e: { code?: string }) => e.code === 'INTEGRITY');
  rmSync(path);
  assert.throws(() => openInvoiceDocument(c.db, c.dir, c.userId, a, x.invoiceId), (e: { code?: string }) => e.code === 'NOT_FOUND');
});

test('ibraz paketi: tam paket geçerli ZIP, manifest hash\'leri doğru, zararlı ünvan güvenli ad, CSV enjeksiyonu etkisiz', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  withDoc(c, a, 1, { invoiceNo: 'F-1', date: '2026-12-01' });
  withDoc(c, a, 2, { invoiceNo: '../../etc/x', date: '2026-12-02', supplierName: '=HYPERLINK("http://x")/../evil', supplierTaxId: '810555444' });
  approveInvoice(c.db, c.userId, a, inv({ invoiceNo: 'M-1', date: '2026-12-03', supplierName: 'Elle', supplierTaxId: '810777666' }));
  const r = buildPresentationPackage(c.db, c.dir, c.userId, a, { from: '2026-12-01', to: '2026-12-31' });
  assert.equal(r.invoices, 3);
  assert.equal(r.included, 2);
  assert.equal(r.complete, false); // belgesiz fatura → açıkça eksik bayrağı
  assert.equal(r.problems.length, 1);
  const dir = mkdtempSync(join(tmpdir(), 'pk-'));
  writeFileSync(join(dir, 'p.zip'), r.zip);
  assert.match(execFileSync('unzip', ['-t', join(dir, 'p.zip')]).toString(), /No errors detected/);
  execFileSync('unzip', ['-q', join(dir, 'p.zip'), '-d', join(dir, 'x')]);
  const files = readdirSync(join(dir, 'x', 'belgeler'));
  assert.equal(files.length, 2);
  assert.ok(files.every((f) => /^[A-Za-z0-9_.\-]+$/.test(f)), files.join(','));
  const manifest = readFileSync(join(dir, 'x', 'MANIFEST.sha256'), 'utf8').trim().split('\n');
  assert.equal(manifest.length, 2);
  for (const line of manifest) {
    const [h, name] = line.split('  ') as [string, string];
    assert.equal(createHash('sha256').update(readFileSync(join(dir, 'x', name))).digest('hex'), h);
  }
  const csv = readFileSync(join(dir, 'x', 'index.csv'), 'utf8');
  assert.ok(csv.includes("'=HYPERLINK") || !/;=HYPERLINK/.test(csv), 'formül enjeksiyonu etkisiz olmalı');
  assert.ok(readFileSync(join(dir, 'x', 'EKSIK.txt'), 'utf8').includes('EKSİKTİR'));
  rmSync(dir, { recursive: true, force: true });
  const ev = c.db.prepare("SELECT payload FROM audit_events WHERE company_id = ? AND type = 'PACKAGE_EXPORTED'").get(a) as { payload: string };
  assert.equal(JSON.parse(ev.payload).included, 2);
});

test('ibraz paketi: bozuk belge pakete konmaz ve raporlanır; boş aralık 404; tam pakette EKSIK.txt yok', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const x = withDoc(c, a, 1, { invoiceNo: 'F-1', date: '2026-12-01' });
  withDoc(c, a, 2, { invoiceNo: 'F-2', date: '2026-12-02' , supplierName: 'Başka', supplierTaxId: '810222333' });
  const ok = buildPresentationPackage(c.db, c.dir, c.userId, a, {});
  assert.equal(ok.complete, true);
  const rel = (c.db.prepare('SELECT storage_path AS p FROM documents WHERE id = ?').get(x.documentId) as { p: string }).p;
  writeFileSync(join(c.dir, 'docs', rel), Buffer.from('bozuk'));
  const bad = buildPresentationPackage(c.db, c.dir, c.userId, a, {});
  assert.equal(bad.complete, false);
  assert.equal(bad.included, 1);
  assert.match(bad.problems[0] ?? '', /BOZUK/);
  assert.throws(() => buildPresentationPackage(c.db, c.dir, c.userId, a, { from: '2030-01-01' }), (e: { code?: string }) => e.code === 'EMPTY');
});
