import { assertCents } from './money.ts';

// Kosova KDV oranları: Ligji Nr. 05/L-037 m. 26 (standart %18, indirimli %8), 1.9.2015'ten beri. Kaynaklar: docs/GUVENLIK_YEDEK_KDV_V1.md §1.
// %0 = muaf / KDV'siz kalem. Oran değişirse: eski satıra "to" yazılır, yeni satır eklenir, RULES_VERSION artar.
export const VAT_RATE_TABLE: ReadonlyArray<{ percent: number; from: string; to: string | null }> = [
  { percent: 0, from: '2015-09-01', to: null },
  { percent: 8, from: '2015-09-01', to: null },
  { percent: 18, from: '2015-09-01', to: null },
];
export const RULES_VERSION = 'xk-2026-12-29';

/** İndirim kuralı. suspect: karar verilmedi (1820); deductible: tamamı; car50: karma kullanılan binek araç (m. 36/5.2); none: temsil-ağırlama vb. (m. 36/5.3). */
export type VatRule = 'suspect' | 'deductible' | 'car50' | 'none';
export function normalizeVatRule(v: unknown): VatRule {
  return v === 'deductible' || v === 'car50' || v === 'none' ? v : 'suspect'; // bilinmeyen → güvenli taraf
}
/** İndirilecek KDV (cent). car50'de tek cent aşağı yuvarlanır; artan gidere gider. */
export function deductibleVat(vatCents: number, rule: VatRule): number {
  assertCents(vatCents, 'KDV');
  if (rule === 'deductible') return vatCents;
  return rule === 'car50' ? Math.floor(vatCents / 2) : 0;
}
/** İndirim hakkı, doğduğu yılı izleyen takvim yılının son dönemine kadar kullanılabilir (m. 38/2). */
export function deductionExpired(invoiceDate: string, today: string): boolean {
  return Number(today.slice(0, 4)) > Number(invoiceDate.slice(0, 4)) + 1;
}

/** KDV dahil tutarı böler: KDV yarı-yukarı yuvarlanır, net = brüt − KDV (toplam her zaman korunur). */
export function splitGross(grossCents: number, percent: number): { net: number; vat: number } {
  assertCents(grossCents, 'brüt');
  if (!Number.isInteger(percent) || percent < 0 || percent > 100 || grossCents < 0) throw new Error('brüt/oran geçersiz');
  const vat = Math.floor((2 * grossCents * percent + 100 + percent) / (2 * (100 + percent)));
  return { net: grossCents - vat, vat };
}

export function isAllowedRate(percent: number, date: string): boolean {
  return VAT_RATE_TABLE.some((r) => r.percent === percent && date >= r.from && (r.to === null || date <= r.to));
}

/** Net tutardan KDV: yarı-yukarı (mutlak değerde) yuvarlama, tamsayı aritmetik. */
export function vatFromNet(netCents: number, percent: number): number {
  assertCents(netCents, 'net');
  if (!Number.isInteger(percent) || percent < 0 || percent > 100) throw new Error('oran geçersiz');
  const sign = netCents < 0 ? -1 : 1;
  const abs = Math.abs(netCents);
  return sign * Math.floor((abs * percent + 50) / 100);
}

export interface InvoiceLineInput {
  description: string;
  netCents: number;
  vatPercent: number;
}
export interface InvoiceTotalsInput {
  date: string;
  lines: InvoiceLineInput[];
  statedVatCents: number;
  statedTotalCents: number;
}
export interface Issue {
  level: 'error' | 'warning';
  code: string;
  message: string;
}

/**
 * Doğrulama: satıcının faturadaki KDV'si esastır (biz hesaplamıyoruz, doğruluyoruz).
 * Tolerans = kalem sayısı cent (satır düzeyi yuvarlama farkları).
 */
export function validateInvoiceTotals(i: InvoiceTotalsInput): { issues: Issue[]; netCents: number; computedVatCents: number } {
  const issues: Issue[] = [];
  if (i.lines.length === 0) issues.push({ level: 'error', code: 'NO_LINES', message: 'En az bir kalem gerekli' });
  let net = 0;
  let computed = 0;
  for (const [idx, l] of i.lines.entries()) {
    assertCents(l.netCents, `kalem ${idx + 1} net`);
    if (!isAllowedRate(l.vatPercent, i.date)) {
      issues.push({ level: 'error', code: 'BAD_RATE', message: `Kalem ${idx + 1}: KDV oranı %${l.vatPercent} bu tarihte tanımlı değil` });
      continue;
    }
    net += l.netCents;
    computed += vatFromNet(l.netCents, l.vatPercent);
  }
  assertCents(i.statedVatCents, 'KDV');
  assertCents(i.statedTotalCents, 'toplam');
  if (net + i.statedVatCents !== i.statedTotalCents) {
    issues.push({ level: 'error', code: 'TOTAL_MISMATCH', message: 'Net + KDV ≠ toplam' });
  }
  const tol = Math.max(1, i.lines.length);
  if (Math.abs(computed - i.statedVatCents) > tol) {
    issues.push({ level: 'error', code: 'VAT_MISMATCH', message: `Hesaplanan KDV ile faturadaki KDV farkı tolerans (${tol} cent) üstünde` });
  } else if (computed !== i.statedVatCents) {
    issues.push({ level: 'warning', code: 'VAT_ROUNDING', message: 'KDV yuvarlama farkı (tolerans içinde); faturadaki tutar esas alındı' });
  }
  return { issues, netCents: net, computedVatCents: computed };
}
