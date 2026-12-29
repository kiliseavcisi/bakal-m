import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dates, kind, layout, moneyCandidates, parseInvoiceFields } from '../src/ocr/alanlar.ts';
import type { Part } from '../src/ocr/alanlar.ts';
const NOW = new Date('2026-12-29T00:00:00Z');
/** [metin, x, y] satırları; genişlik karakter sayısından. ang verilirse sayfa o açıyla eğilir. */
const P = (rows: Array<[string, number, number]>, ang = 0): Part[] => rows.map(([text, x, y]) => ({ text, conf: 0.98, x, y: y + (x + text.length * 5) * Math.tan(ang), w: text.length * 10, h: 20, ang }));
const V = (p: Part[], own = {}): Record<string, string | undefined> => Object.fromEntries(Object.entries(parseInvoiceFields(p, own, NOW)).map(([k, v]) => [k, v.value]));
const TWO: Array<[string, number, number]> = [['Blerësi / Buyer', 0, 0], ['Shitësi / Seller', 500, 0], ['Kafe Liria Sh.p.k.', 0, 30], ['Drini Sh.p.k.', 500, 30], ['NUI 811111111', 0, 60], ['NUI 822222222', 500, 60], ['Nr. Faturës: 12/2026', 0, 120], ['Data: 05.08.2026', 400, 120],
  ['Emri i mallit', 0, 180], ['Sasia', 300, 180], ['Pa TVSH', 420, 180], ['TVSH', 560, 180], ['Me TVSH', 680, 180], ['Domate', 0, 210], ['4', 300, 210], ['100,00', 420, 210], ['18,00', 560, 210], ['118,00', 680, 210], ['Miell', 0, 240], ['2', 300, 240], ['50,00', 420, 240], ['9,00', 560, 240], ['59,00', 680, 240], ['TOTALI', 0, 270], ['150,00', 420, 270], ['27,00', 560, 270], ['177,00', 680, 270]];

test('alanlar: alıcı/satıcı yan yana; tablo toplam satırı sütun başlığıyla okunur', () => {
  const f = V(P(TWO)); assert.deepEqual([f.supplierName, f.supplierTaxId, f.invoiceNo, f.date, f.net, f.vat, f.total], ['Drini Sh.p.k.', '822222222', '12/2026', '2026-08-05', '150,00', '27,00', '177,00']);
});
test('alanlar: eğik satır (yaklaşık 5 derece) aynı sonucu verir', () => { assert.deepEqual(V(P(TWO, 0.09)), V(P(TWO))); });
test('alanlar: firmanın kendi numarası ve adı satıcı olarak önerilmez', () => {
  const p = P([['Kafe Liria Sh.p.k.', 0, 0], ['NUI: 811111111', 0, 30], ['Drini Sh.p.k.', 0, 90], ['NUI: 822222222', 0, 120], ['Totali: 10,00', 0, 200]]);
  const f = V(p, { taxId: '811 111 111', name: 'KAFE LIRIA SH.P.K.' }); assert.equal(f.supplierTaxId, '822222222'); assert.equal(f.supplierName, 'Drini Sh.p.k.');
  assert.equal(V(P([['NUI: 811111111', 0, 0], ['Totali: 10,00', 0, 60]]), { taxId: '811111111' }).supplierTaxId, undefined);
});
test('alanlar: vade tarihi fatura tarihi sayılmaz, yalnız vade varsa boş kalır', () => {
  assert.equal(V(P([['Afati i pagesës: 20.05.2026', 0, 0], ['Data: 05.05.2026', 0, 30]])).date, '2026-05-05'); assert.equal(V(P([['Valuta: 20.05.2026', 0, 0]])).date, undefined);
});
test('alanlar: tarih sınırı ve biçimleri', () => {
  const d = (s: string): string | undefined => dates(s, NOW)[0]?.iso;
  assert.equal(d('31.02.2026'), undefined); assert.equal(d('01.01.2009'), undefined); assert.equal(d('01.01.2029'), undefined); assert.equal(d('01/01/202609:55'), '2026-01-01'); assert.equal(d('04,02.2026.'), '2026-02-04'); assert.equal(d('7 Dhjetor 2026'), '2026-12-07'); assert.equal(d('26-300-001-848'), undefined);
});
test('alanlar: ayraç karışması düzelir, belirsiz tutar ve yüzde alınmaz', () => {
  const m = (s: string): number[] => moneyCandidates(s).map((x) => x.cents);
  assert.deepEqual(m('1.092.87'), [109287]); assert.deepEqual(m('2.794,81'), [279481]); assert.deepEqual(m('1,571.01'), [157101]); assert.deepEqual(m('1,234'), []); assert.deepEqual(m('18,00%'), []); assert.deepEqual(m('05.08.2026'), []);
});
test('alanlar: fişte nakit ve para üstü toplam sanılmaz; yazmayan matrah hesaplandı diye işaretlenir', () => {
  const f = parseInvoiceFields(P([['TVSH E=18%', 0, 0], ['39.82', 300, 0], ['TOTALI EURO', 0, 30], ['261.02', 300, 30], ['KESH', 0, 60], ['270.00', 300, 60], ['KUSURI', 0, 90], ['8.98', 300, 90]]), {}, NOW);
  assert.equal(f.total?.value, '261,02'); assert.equal(f.vat?.value, '39,82'); assert.equal(f.net?.value, '221,20'); assert.equal(f.net?.derived, true); assert.ok(!f.total?.suspicious);
});
test('alanlar: tutmayan tutarlar işaretlenir, etiketsiz belge için tutar uydurulmaz', () => {
  const f = parseInvoiceFields(P([['Vlera pa TVSH: 100,00', 0, 0], ['TVSH 18%: 81,00', 0, 30], ['Totali: 118,00', 0, 60]]), {}, NOW); assert.ok(f.total?.suspicious && (f.total.confidence ?? 1) < 0.6);
  assert.deepEqual(V(P([['Domate 12,00', 0, 0], ['Miell 7,30', 0, 30]])).total, undefined); assert.deepEqual(parseInvoiceFields([]), {});
});
test('alanlar: iki oran yalnız belgede yazan matrahlarla bölünür', () => {
  const base: Array<[string, number, number]> = [['Baza 18%', 0, 0], ['100,00', 300, 0], ['Baza 8%', 0, 30], ['50,00', 300, 30], ['Shuma pa TVSH', 0, 60], ['150,00', 300, 60], ['Shuma e TVSH-së', 0, 90], ['22,00', 300, 90], ['Shuma për pagesë', 0, 120], ['172,00', 300, 120]];
  const f = V(P(base)); assert.deepEqual([f.net18, f.net8, f.vat, f.total], ['100,00', '50,00', '22,00', '172,00']); assert.equal(V(P(base.slice(4))).net18, undefined);
});
test('alanlar: etiket türleri', () => {
  for (const [s, k] of [['totali pa tvsh', 'net'], ['totali me tvsh', 'total'], ['tvsh 18%', 'vat'], ['per pagese', 'total'], ['kusuri', 'paid'], ['pdv 8%', 'vat'], ['genel toplam', 'total'], ['ara toplam', 'net'], ['domate', '']]) assert.equal(kind(s as string)[0], k, s);
});
test('alanlar: bölünmüş kelimeler birleşir, kesimde iki kez okunan hane bir kez alınır', () => {
  const c = layout([{ text: 'KUPON FISKAL Nr. 2', conf: 1, x: 97, y: 348, w: 351, h: 44 }, { text: '26-300-001-848', conf: 1, x: 426, y: 350, w: 286, h: 45 }]); assert.deepEqual(c.map((x) => x.text), ['KUPON FISKAL Nr. 26-300-001-848']);
});
