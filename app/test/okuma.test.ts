import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AppError } from '../src/db/db.ts';
import { AutoExtractor, MODEL_DIR, YerelMotor, modelsOk, readPdf } from '../src/ocr/yerlesik.ts';
import { decodeImage, exifOrientation, resize, rotate } from '../src/ocr/goruntu.ts';
import { minRect } from '../src/ocr/motor.ts';
import type { Extractor } from '../src/ocr/index.ts';
import type { Page } from '../src/ocr/motor.ts';

const skip = modelsOk(MODEL_DIR) ? false : 'okuma modelleri kurulu değil (npm run model)';
const sample = (n: string): Buffer => readFileSync(new URL(`../samples/${n}`, import.meta.url));
/** En küçük geçerli PDF; metin satırları Helvetica. */
function pdf(lines: string[]): Buffer {
  const st = 'BT /F1 12 Tf ' + lines.map((l, i) => `1 0 0 1 50 ${760 - i * 20} Tm (${l.replace(/[()\\]/g, '\\$&')}) Tj`).join(' ') + ' ET';
  const objs = ['<</Type/Catalog/Pages 2 0 R>>', '<</Type/Pages/Kids[3 0 R]/Count 1>>', '<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>', `<</Length ${st.length}>>stream\n${st}\nendstream`, '<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>'];
  let out = '%PDF-1.4\n'; const off: number[] = [];
  objs.forEach((o, i) => { off.push(out.length); out += `${i + 1} 0 obj${o}endobj\n`; });
  const x = out.length; out += `xref\n0 6\n0000000000 65535 f \n${off.map((o) => String(o).padStart(10, '0') + ' 00000 n \n').join('')}trailer<</Size 6/Root 1 0 R>>\nstartxref\n${x}\n%%EOF`;
  return Buffer.from(out, 'latin1');
}
const LINES = ['KEDS Sh.a.', 'NUI: 810999888', 'Fatura Nr: E-7781', 'Data: 14.12.2026', 'Neto: 172,63', 'TVSH 8%: 13,81', 'Totali: 186,44'];
const code = (c: string) => (e: AppError): boolean => e.code === c && /elle|fotoğraf/.test(e.message);
const fake = (f: () => Promise<Page[]>): { n: number; read: () => Promise<Page[]> } => ({ n: 0, read() { this.n++; return f(); } });
const backup = (): Extractor & { n: number } => ({ name: 'yedek', n: 0, async extract() { this.n++; return { engine: 'yedek', version: '1', fields: {} }; } });

test('motor: metinli PDF motor çalışmadan okunur', async () => {
  const m = fake(async () => []); const r = await new AutoExtractor(m, backup()).extract(pdf(LINES), 'application/pdf');
  assert.equal(r?.engine, 'pdf-metin'); assert.equal(r?.fields.total?.value, '186,44'); assert.equal(r?.fields.invoiceNo?.value, 'E-7781'); assert.equal(r?.fields.supplierTaxId?.value, '810999888'); assert.equal(m.n, 0);
});
test('motor: bozuk PDF ve boş PDF anlaşılır hata verir', async () => {
  await assert.rejects(readPdf(Buffer.from('%PDF-1.4 bozuk')), code('PDF_UNREADABLE'));
  await assert.rejects(new AutoExtractor(fake(async () => []), backup()).extract(pdf(['tek']), 'application/pdf'), code('OCR_EMPTY'));
});
test('motor: model yok → yedek; başka hatada yedeğe geçilmez, boş sonuç uydurulmaz', async () => {
  await assert.rejects(new YerelMotor('/yok').read([Buffer.from('x')]), code('OCR_UNAVAILABLE'));
  const b = backup(); await new AutoExtractor(new YerelMotor('/yok'), b).extract(Buffer.from('x'), 'image/png'); assert.equal(b.n, 1);
  await assert.rejects(new AutoExtractor(fake(async () => { throw new AppError(502, 'OCR_FAILED', 'elle'); }), b).extract(Buffer.from('x'), 'image/png'), code('OCR_FAILED')); assert.equal(b.n, 1);
  await assert.rejects(new AutoExtractor(fake(async () => [{ w: 1, h: 1, pieces: [] }]), b).extract(Buffer.from('x'), 'image/png'), code('OCR_EMPTY'));
});
test('motor: görüntü işlemleri (çevirme, küçültme, en küçük dörtgen, EXIF)', () => {
  const im = { w: 2, h: 1, d: new Uint8Array([1, 1, 1, 9, 9, 9]) };
  assert.deepEqual([...rotate(im, 1).d], [1, 1, 1, 9, 9, 9]); assert.equal(rotate(im, 1).h, 2); assert.deepEqual([...rotate(im, 3).d], [9, 9, 9, 1, 1, 1]); assert.deepEqual([...rotate(im, 2).d], [9, 9, 9, 1, 1, 1]);
  assert.deepEqual([...resize(im, 1, 1).d], [5, 5, 5]);
  const a = 0.2, q = minRect([[0, 0], [100, 0], [100, 20], [0, 20]].map(([x, y]) => [x! * Math.cos(a) - y! * Math.sin(a), x! * Math.sin(a) + y! * Math.cos(a)]));
  assert.ok(Math.abs(q.hw - 50) < 0.01 && Math.abs(q.hh - 10) < 0.01 && Math.abs(Math.atan2(q.uy, q.ux) - a) < 0.001);
  const exif = Buffer.from('ffd8ffe1001e45786966000049492a00080000000100120103000100000006000000ffda', 'hex'); assert.equal(exifOrientation(exif), 6); assert.equal(exifOrientation(Buffer.from('ffd8ffe1ffff', 'hex')), 1);
});
test('motor: çok büyük PNG açılmadan reddedilir', () => {
  const b = Buffer.alloc(40); b.write('89504e470d0a1a0a', 0, 'hex'); b.writeUInt32BE(20_000, 16); b.writeUInt32BE(20_000, 20); assert.throws(() => decodeImage(b), /büyük/);
});
test('motor: örnek fatura, yan ve ters çevrilmiş hali aynı okunur; bozuk resim takılmaz', { skip }, async () => {
  const m = new YerelMotor(), x = new AutoExtractor(m, backup()); const raw = decodeImage(sample('fatura-ornek.png'));
  try {
    const r = await x.extract(sample('fatura-ornek.png'), 'image/png'); assert.equal(r?.engine, 'yerel-motor');
    for (const k of [1, 2, 3]) { const t = rotate(raw, k), p = await m.read([{ data: t.d, w: t.w, h: t.h, ch: 3 }]); const f = (await new AutoExtractor({ read: async () => p }, backup()).extract(Buffer.from('x'), 'image/png'))?.fields; for (const n of ['total', 'vat', 'net', 'supplierTaxId', 'invoiceNo', 'date']) assert.equal(f?.[n]?.value, r?.fields[n]?.value, `${k * 90}° ${n}`); }
    assert.deepEqual([r?.fields.total?.value, r?.fields.supplierTaxId?.value, r?.fields.invoiceNo?.value, r?.fields.date?.value], ['519,20', '811234567', 'PF-2026-0457', '2026-12-12']);
    await assert.rejects(x.extract(Buffer.from([0x89, 0x50, 0x4e, 0x47, 1, 2, 3]), 'image/png'), code('OCR_FAILED'));
    assert.equal((await x.extract(sample('fatura-ornek-2.jpg'), 'image/jpeg'))?.engine, 'yerel-motor'); // hatadan sonra çalışmaya devam
  } finally { m.close(); }
});
test('motor: süre aşımında parçacık kapanır, sonraki belge yenisiyle okunur', { skip }, async () => {
  const m = new YerelMotor(MODEL_DIR, 20); await assert.rejects(m.read([sample('fatura-ornek.png')]), code('OCR_TIMEOUT'));
  (m as unknown as { timeoutMs: number }).timeoutMs = 120_000; try { assert.ok((await m.read([sample('fatura-ornek.png')]))[0]!.pieces.length > 5); } finally { m.close(); }
});
