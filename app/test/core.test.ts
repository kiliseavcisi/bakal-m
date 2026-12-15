import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseMoney, formatCents, centsFromNumber } from '../src/core/money.ts';
import { vatFromNet, validateInvoiceTotals, isAllowedRate } from '../src/core/vat.ts';
import { normalizeInvoiceNo, supplierKey, csvCell, normalizeName } from '../src/core/keys.ts';
import { validateEntryLines, reverseLines } from '../src/core/ledger.ts';
import { isValidDate, periodOf } from '../src/core/dates.ts';

function ok(s: string, f: 'eu' | 'us' | 'auto' = 'auto'): number {
  const r = parseMoney(s, f);
  assert.ok(r.ok, `${s} beklenmedik hata: ${r.ok ? '' : r.error}`);
  return r.cents;
}
function bad(s: string, f: 'eu' | 'us' | 'auto' = 'auto'): void {
  assert.equal(parseMoney(s, f).ok, false, `${s} reddedilmeliydi`);
}

test('para: net biçimler', () => {
  assert.equal(ok('1.234,56'), 123456);
  assert.equal(ok('1,234.56'), 123456);
  assert.equal(ok('12,5'), 1250);
  assert.equal(ok('12.50'), 1250);
  assert.equal(ok('1234'), 123400);
  assert.equal(ok('1.234.567,89'), 123456789);
  assert.equal(ok('1,234,567'), 123456700);
  assert.equal(ok('€ 99,90'), 9990);
  assert.equal(ok('-5,00'), -500);
  assert.equal(ok('(5,00)'), -500);
  assert.equal(ok('0,05'), 5);
});

test('para: belirsiz/geçersiz reddedilir', () => {
  bad('1,234'); // binlik mi ondalık mı
  bad('1.234');
  bad('12,345');
  bad('abc');
  bad('');
  bad('1..2');
  bad('1,2,3');
  bad('12,3456');
  bad('99999999999999999');
  bad('--1');
  bad('1.2.3,4'); // geçersiz gruplama
});

test('para: zorlanmış biçim belirsizliği çözer', () => {
  assert.equal(ok('1,234', 'us'), 123400);
  assert.equal(ok('1.234', 'eu'), 123400);
  bad('1,234', 'eu'); // eu'da 3 ondalık geçersiz
  bad('1.234', 'us');
  bad('12,345', 'eu');
});

test('para: Excel sayısal hücre', () => {
  const r = centsFromNumber(12.5);
  assert.ok(r.ok && r.cents === 1250);
  const r2 = centsFromNumber(0.1 + 0.2);
  assert.ok(r2.ok && r2.cents === 30);
  assert.equal(centsFromNumber(1.005).ok, false);
  assert.equal(centsFromNumber(NaN).ok, false);
});

test('para: gidiş-dönüş (rastgele)', () => {
  for (let i = 0; i < 5000; i++) {
    const c = Math.floor(Math.random() * 1e11) * (Math.random() < 0.2 ? -1 : 1);
    const s = formatCents(c); // eu biçimi
    const r = parseMoney(s, 'eu');
    assert.ok(r.ok && r.cents === c, `${c} -> ${s}`);
  }
});

test('KDV: yuvarlama ve rastgele tutarlılık', () => {
  assert.equal(vatFromNet(10000, 18), 1800);
  assert.equal(vatFromNet(1, 18), 0);
  assert.equal(vatFromNet(3, 18), 1); // 0.54 -> 1
  assert.equal(vatFromNet(-10000, 18), -1800);
  assert.equal(vatFromNet(555, 8), 44); // 44.4 -> 44
  for (let i = 0; i < 5000; i++) {
    const n = Math.floor(Math.random() * 1e8);
    const p = [0, 8, 18][i % 3] as number;
    const v = vatFromNet(n, p);
    assert.ok(Math.abs(v - (n * p) / 100) <= 0.5 + 1e-9);
  }
  assert.ok(isAllowedRate(18, '2026-12-15'));
  assert.equal(isAllowedRate(20, '2026-12-15'), false);
});

test('fatura toplam doğrulama', () => {
  const good = validateInvoiceTotals({
    date: '2026-12-01',
    lines: [{ description: 'un', netCents: 10000, vatPercent: 18 }],
    statedVatCents: 1800,
    statedTotalCents: 11800,
  });
  assert.equal(good.issues.length, 0);
  const mismatch = validateInvoiceTotals({
    date: '2026-12-01',
    lines: [{ description: 'un', netCents: 10000, vatPercent: 18 }],
    statedVatCents: 1800,
    statedTotalCents: 11900,
  });
  assert.ok(mismatch.issues.some((x) => x.code === 'TOTAL_MISMATCH'));
  const vatBad = validateInvoiceTotals({
    date: '2026-12-01',
    lines: [{ description: 'un', netCents: 10000, vatPercent: 18 }],
    statedVatCents: 1000,
    statedTotalCents: 11000,
  });
  assert.ok(vatBad.issues.some((x) => x.code === 'VAT_MISMATCH'));
  const rounding = validateInvoiceTotals({
    date: '2026-12-01',
    lines: [{ description: 'a', netCents: 555, vatPercent: 8 }],
    statedVatCents: 45,
    statedTotalCents: 600,
  });
  assert.ok(rounding.issues.every((x) => x.level === 'warning'));
  const badRate = validateInvoiceTotals({
    date: '2026-12-01',
    lines: [{ description: 'a', netCents: 100, vatPercent: 7 }],
    statedVatCents: 7,
    statedTotalCents: 107,
  });
  assert.ok(badRate.issues.some((x) => x.code === 'BAD_RATE'));
  assert.throws(() => validateInvoiceTotals({ date: '2026-12-01', lines: [{ description: 'x', netCents: 1.5, vatPercent: 18 }], statedVatCents: 0, statedTotalCents: 0 }));
});

test('anahtarlar ve normalizasyon', () => {
  assert.equal(normalizeInvoiceNo(' 000123 '), '123');
  assert.equal(normalizeInvoiceNo('inv-0012/a'), 'INV0012A');
  assert.equal(normalizeInvoiceNo('F-0012'), 'F0012');
  assert.equal(normalizeInvoiceNo('0'), '0');
  assert.equal(supplierKey('810-123 456', 'X'), 'ID:810123456');
  assert.equal(supplierKey('', 'Pëllumbi Sh.p.k.'), supplierKey('', 'pellumbi shpk'));
  assert.equal(normalizeName('ÇAĞLAR  Gıda'), 'caglar gida');
});

test('CSV enjeksiyonu etkisizleştirilir', () => {
  assert.equal(csvCell('=HYPERLINK("x")'), '"\'=HYPERLINK(""x"")"');
  assert.equal(csvCell('+1'), "'+1");
  assert.equal(csvCell('@a'), "'@a");
  assert.equal(csvCell(-5), '-5'); // sayı etkilenmez
  assert.equal(csvCell('a;b'), '"a;b"');
});

test('fiş doğrulama ve ters kayıt', () => {
  const lines = [
    { accountId: 1, debitCents: 1000, creditCents: 0 },
    { accountId: 2, debitCents: 0, creditCents: 1000 },
  ];
  assert.equal(validateEntryLines(lines).issues.length, 0);
  assert.ok(validateEntryLines([{ accountId: 1, debitCents: 1000, creditCents: 0 }, { accountId: 2, debitCents: 0, creditCents: 999 }]).issues.some((i) => i.code === 'UNBALANCED'));
  assert.ok(validateEntryLines([{ accountId: 1, debitCents: 5, creditCents: 5 }, { accountId: 2, debitCents: 0, creditCents: 0 }]).issues.length >= 2);
  assert.ok(validateEntryLines([{ accountId: 1, debitCents: 5, creditCents: 0 }]).issues.some((i) => i.code === 'FEW_LINES'));
  const rev = reverseLines(lines);
  assert.equal(validateEntryLines([...lines, ...rev]).issues.length, 0);
  // rastgele dengeli fişler
  for (let i = 0; i < 1000; i++) {
    const n = 2 + Math.floor(Math.random() * 6);
    const amounts = Array.from({ length: n }, () => 1 + Math.floor(Math.random() * 1e6));
    const total = amounts.reduce((a, b) => a + b, 0);
    const ls = [...amounts.map((a, k) => ({ accountId: k + 1, debitCents: a, creditCents: 0 })), { accountId: 99, debitCents: 0, creditCents: total }];
    assert.equal(validateEntryLines(ls).issues.length, 0);
  }
});

test('tarih', () => {
  assert.ok(isValidDate('2024-02-29'));
  assert.equal(isValidDate('2026-02-29'), false);
  assert.equal(isValidDate('2026-13-01'), false);
  assert.equal(isValidDate('26-01-01'), false);
  assert.equal(periodOf('2026-12-31'), '2026-12');
  assert.throws(() => periodOf('2026-00-10'));
});
