// Döviz: kur "1 € = X" biçimindedir (BQK böyle yayımlar), milyonda bir tamsayı. Kanun: 05/L-037 m. 25/2 (docs/KALAN_KONULAR_V4.md §2D).
import { MAX_CENTS } from './money.ts';
export const CURRENCIES = ['USD', 'CHF', 'GBP', 'SEK', 'TRY', 'ALL', 'MKD', 'RSD', 'PLN', 'HUF', 'CZK', 'RON', 'DKK', 'NOK', 'CNY', 'JPY', 'AUD', 'CAD'] as const;
export const isCurrency = (c: string): boolean => (CURRENCIES as readonly string[]).includes(c);

/** "1,0662" veya "1.0662" → 1066200. Binlik ayraç yok; en çok 6 ondalık. Geçersiz → null. */
export function parseRate(s: string): number | null {
  const m = /^(\d{1,6})(?:[.,](\d{1,6}))?$/.exec(s.trim());
  if (!m) return null;
  const r = Number(m[1]) * 1_000_000 + Number(((m[2] ?? '') + '000000').slice(0, 6));
  return r > 0 ? r : null;
}
export const formatRate = (micro: number): string => { const f = String(micro % 1_000_000).padStart(6, '0').replace(/0{1,4}$/, ''); return `${Math.floor(micro / 1_000_000)},${f}`; };

/** Döviz cent → avro cent; yarı yukarı (mutlak değerde), tamsayı aritmetik. */
export function toEur(cents: number, rateMicro: number): number {
  if (!Number.isSafeInteger(cents) || !Number.isSafeInteger(rateMicro) || rateMicro <= 0) throw new Error('döviz/kur geçersiz');
  const neg = cents < 0; const a = BigInt(Math.abs(cents)) * 1_000_000n; const r = BigInt(rateMicro);
  const q = Number((a * 2n + r) / (r * 2n));
  if (q > MAX_CENTS) throw new Error('tutar çok büyük');
  return neg ? -q : q;
}
