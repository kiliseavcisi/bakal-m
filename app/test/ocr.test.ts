import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { parseInvoiceFields, moneyCandidates } from '../src/ocr/alanlar.ts';
import { TesseractExtractor, tsvToLines } from '../src/ocr/tesseract.ts';
import { extractDocument, uploadDocument } from '../src/services/documents.ts';
import type { Extractor } from '../src/ocr/index.ts';
import { setup, mkCompany, mkSession } from './helpers.ts';

const L = (...t: string[]) => t.map((text) => ({ text, conf: 0.9 }));

test('ayrıştırıcı: tam fatura satırları', () => {
  const f = parseInvoiceFields(L('Pellumbi Food Sh.p.k.', 'NUI: 811234567', 'Fatura Nr: PF-2026-0457', 'Data: 12.12.2026', 'Vlera pa TVSH: 440,00', 'TVSH 18%: 79,20', 'Totali: 519,20'));
  assert.equal(f.invoiceNo?.value, 'PF-2026-0457');
  assert.equal(f.date?.value, '2026-12-12');
  assert.equal(f.supplierTaxId?.value, '811234567');
  assert.equal(f.net?.value, '440,00');
  assert.equal(f.vat?.value, '79,20');
  assert.equal(f.total?.value, '519,20');
  assert.ok(!f.total?.suspicious);
});

test('ayrıştırıcı: toplam tutmuyorsa şüpheli, bulunmayan alan uydurulmaz', () => {
  const f = parseInvoiceFields(L('Firma A', 'Vlera pa TVSH: 100,00', 'TVSH 18%: 18,00', 'Totali: 150,00'));
  assert.ok(f.total?.suspicious && f.vat?.suspicious && f.net?.suspicious);
  assert.ok((f.total?.confidence ?? 1) <= 0.4);
  assert.equal(f.invoiceNo, undefined);
  assert.equal(f.date, undefined);
  assert.equal(f.supplierTaxId, undefined);
});

test('ayrıştırıcı: geçersiz tarih ve belirsiz para öneri olmaz', () => {
  const f = parseInvoiceFields(L('Firma', 'Data: 31.02.2026', 'Totali: 1,234'));
  assert.equal(f.date, undefined);
  assert.equal(f.total, undefined);
  assert.deepEqual(moneyCandidates('adet 12 fiyat 5'), []);
});

test('ayrıştırıcı: yalnız KDV+toplam varsa net hesaplanır ve işaretlenir', () => {
  const f = parseInvoiceFields(L('Firma', 'TVSH 18%: 18,00', 'Totali: 118,00'));
  assert.equal(f.net?.value, '100,00');
  assert.equal(f.net?.derived, true);
});

test('tsvToLines: kelimeleri satırlara toplar', () => {
  const h = 'level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n';
  const r = (b: number, ln: number, c: number, t: string) => `5\t1\t${b}\t1\t${ln}\t1\t0\t0\t1\t1\t${c}\t${t}\n`;
  const lines = tsvToLines(h + r(1, 1, 90, 'Totali:') + r(1, 1, 80, '10,00') + r(1, 2, -1, 'x') + r(2, 1, 70, 'B'));
  assert.deepEqual(lines.map((x) => x.text), ['Totali: 10,00', 'B']);
  assert.ok(Math.abs((lines[0]?.conf ?? 0) - 0.85) < 1e-9);
});

test('motor yok (ENOENT) → OCR_UNAVAILABLE, elle giriş yolu açık', async () => {
  const e = new TesseractExtractor({ bin: '/yok/tesseract' });
  await assert.rejects(() => e.extract(Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2]), 'image/jpeg'), (x: { code?: string }) => x.code === 'OCR_UNAVAILABLE');
});

test('geçici dosya sızıntısı yok (hata yolunda da)', async () => {
  const before = readdirSync(tmpdir()).filter((n) => n.startsWith('ocr-')).length;
  const e = new TesseractExtractor({ bin: '/yok/tesseract' });
  await e.extract(Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1]), 'image/jpeg').catch(() => undefined);
  assert.equal(readdirSync(tmpdir()).filter((n) => n.startsWith('ocr-')).length, before);
});

test('GERÇEK OCR: örnek fatura okunur ve öneri doğru', async () => {
  const e = new TesseractExtractor();
  const r = await e.extract(readFileSync(new URL('../samples/fatura-ornek.png', import.meta.url)), 'image/png').catch((x: { code?: string }) => x);
  if ((r as { code?: string }).code === 'OCR_UNAVAILABLE') return; // araç yoksa atla (CI)
  const f = (r as Awaited<ReturnType<Extractor['extract']>>)!.fields;
  assert.equal(f.invoiceNo?.value, 'PF-2026-0457');
  assert.equal(f.date?.value, '2026-12-12');
  assert.equal(f.total?.value, '519,20');
  assert.equal(f.vat?.value, '79,20');
  assert.equal(f.net?.value, '440,00');
});

test('extractDocument: kayıtlı sonuç, tenant ayrımı, değişmez kayıt', async () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const b = mkCompany(c, 'B');
  const body = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from('ocr-doc-1')]);
  const { documentId } = uploadDocument(c.db, c.dir, a, mkSession(c, a), body, null);
  let calls = 0;
  const fake: Extractor = { name: 'fake', async extract() { calls++; return { engine: 'fake', version: '1', fields: { total: { value: '1,00', confidence: 0.9 } } }; } };
  const r1 = await extractDocument(c.db, c.dir, a, documentId, fake);
  const r2 = await extractDocument(c.db, c.dir, a, documentId, fake);
  assert.equal(r1.cached, false);
  assert.equal(r2.cached, true);
  assert.equal(calls, 1);
  await assert.rejects(() => extractDocument(c.db, c.dir, b, documentId, fake), (x: { code?: string }) => x.code === 'NOT_FOUND');
  assert.throws(() => c.db.prepare('UPDATE extractions SET fields_json = ?').run('{}'), /immutable/);
});

test('motor null dönerse (Noop) hata ile elle girişe yönlendirir', async () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const body = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from('ocr-doc-2')]);
  const { documentId } = uploadDocument(c.db, c.dir, a, mkSession(c, a), body, null);
  const noop: Extractor = { name: 'none', async extract() { return null; } };
  await assert.rejects(() => extractDocument(c.db, c.dir, a, documentId, noop), (x: { code?: string }) => x.code === 'OCR_UNAVAILABLE');
});

import { pickBin, pickLangs } from '../src/ocr/tesseract.ts';
test('tesseract yolu ve dil seçimi: PATH gerekmez, eksik dil tolere edilir', () => {
  assert.equal(pickBin({ TESSERACT_BIN: 'D:\\t\\tesseract.exe' }, 'win32', () => true), 'D:\\t\\tesseract.exe');
  assert.equal(pickBin({}, 'win32', (p) => p.startsWith('C:\\Program Files\\Tesseract')), 'C:\\Program Files\\Tesseract-OCR\\tesseract.exe');
  assert.equal(pickBin({}, 'win32', () => false), 'tesseract');
  assert.equal(pickBin({}, 'linux', () => true), 'tesseract');
  assert.deepEqual(pickLangs('List of available languages (3):\r\neng\r\nosd\r\ntur\r\n'), { langs: 'eng+tur', missing: ['sqi'] });
  assert.deepEqual(pickLangs('List of available languages (4):\neng\nsqi\ntur\nosd\n'), { langs: 'eng+sqi+tur', missing: [] });
  assert.equal(pickLangs('List of available languages (1):\nosd\n'), null);
  assert.deepEqual(pickLangs('x', 'eng'), { langs: 'eng', missing: [] });
});

test('ocr: saklanan sonuç motor adı farklı olsa da bulunur; motora firmanın kendi bilgisi verilir', async () => {
  const c = setup(); const a = mkCompany(c, 'Kafe'); const { documentId } = uploadDocument(c.db, c.dir, a, mkSession(c, a), Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from('ocr-doc-9')]), null);
  let n = 0, own: { name?: string | null } | undefined; const x: Extractor = { name: 'otomatik', engines: ['yerel-motor'], async extract(_d, _m, o) { n++; own = o; return { engine: 'yerel-motor', version: '1', fields: {} }; } };
  await extractDocument(c.db, c.dir, a, documentId, x); assert.equal((await extractDocument(c.db, c.dir, a, documentId, x)).cached, true); assert.equal(n, 1); assert.equal(own?.name, 'Kafe');
});
