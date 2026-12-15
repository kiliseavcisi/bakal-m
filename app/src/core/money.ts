// Para: tamsayı cent. Float yok. Belirsiz biçim = hata (fail-closed).

export type MoneyFormat = 'eu' | 'us' | 'auto';
export type MoneyResult = { ok: true; cents: number } | { ok: false; error: string };

export const MAX_CENTS = 1_000_000_000_000; // 10 milyar birim; güvenli tamsayı sınırının çok altında

function fail(error: string): MoneyResult {
  return { ok: false, error };
}

function finish(negative: boolean, whole: string, frac: string): MoneyResult {
  if (!/^\d+$/.test(whole) || (frac !== '' && !/^\d{1,2}$/.test(frac))) return fail('geçersiz sayı');
  if (whole.length > 13) return fail('sayı çok büyük');
  const cents = Number(whole) * 100 + Number((frac + '00').slice(0, 2));
  if (!Number.isSafeInteger(cents) || cents > MAX_CENTS) return fail('sayı çok büyük');
  return { ok: true, cents: negative ? -cents : cents };
}

/** thousands: binlik ayraç, decimal: ondalık ayraç */
function parseWith(body: string, thousands: string, decimal: string): { whole: string; frac: string } | null {
  const parts = body.split(decimal);
  if (parts.length > 2) return null;
  const intPart = parts[0] ?? '';
  const frac = parts[1] ?? '';
  if (parts.length === 2 && !/^\d{1,2}$/.test(frac)) return null; // 2'den fazla ondalık: reddet
  let whole: string;
  if (intPart.includes(thousands)) {
    const groups = intPart.split(thousands);
    const first = groups[0] ?? '';
    if (!/^\d{1,3}$/.test(first)) return null;
    for (const g of groups.slice(1)) if (!/^\d{3}$/.test(g)) return null;
    whole = groups.join('');
  } else {
    whole = intPart;
  }
  if (!/^\d+$/.test(whole)) return null;
  return { whole, frac };
}

export function parseMoney(input: string, format: MoneyFormat = 'auto'): MoneyResult {
  let s = input.replace(/[  \s]/g, '').replace(/€|EUR|eur/g, '');
  if (s === '') return fail('boş değer');
  let negative = false;
  if (/^\(.*\)$/.test(s)) {
    negative = true;
    s = s.slice(1, -1);
  }
  if (s.startsWith('-')) {
    if (negative) return fail('geçersiz sayı');
    negative = true;
    s = s.slice(1);
  } else if (s.startsWith('+')) {
    s = s.slice(1);
  }
  if (!/^\d[\d.,]*$/.test(s)) return fail('geçersiz karakter');

  const hasDot = s.includes('.');
  const hasComma = s.includes(',');
  let fmt: 'eu' | 'us';
  if (format === 'auto') {
    if (hasDot && hasComma) {
      fmt = s.lastIndexOf(',') > s.lastIndexOf('.') ? 'eu' : 'us';
    } else if (hasDot || hasComma) {
      const sep = hasDot ? '.' : ',';
      const count = s.split(sep).length - 1;
      const after = s.slice(s.lastIndexOf(sep) + 1);
      if (count === 1 && after.length === 3) return fail('belirsiz biçim (binlik mi ondalık mı): biçimi seçin');
      if (count > 1 && after.length !== 3) return fail('geçersiz sayı');
      fmt = sep === ',' ? 'eu' : 'us';
      if (count > 1) fmt = sep === '.' ? 'eu' : 'us'; // tekrarlı ayraç = binlik
    } else {
      fmt = 'eu';
    }
  } else {
    fmt = format;
  }
  const r = fmt === 'eu' ? parseWith(s, '.', ',') : parseWith(s, ',', '.');
  if (!r) return fail('geçersiz sayı');
  return finish(negative, r.whole, r.frac);
}

/** Excel'den gelen sayısal hücre: en fazla 2 ondalık olmalı. */
export function centsFromNumber(n: number): MoneyResult {
  if (!Number.isFinite(n)) return fail('geçersiz sayı');
  const c = Math.round(n * 100);
  if (Math.abs(c / 100 - n) > 1e-9) return fail('2 basamaktan fazla ondalık');
  if (!Number.isSafeInteger(c) || Math.abs(c) > MAX_CENTS) return fail('sayı çok büyük');
  return { ok: true, cents: c };
}

export function formatCents(cents: number): string {
  if (!Number.isSafeInteger(cents)) throw new Error('cent tamsayı olmalı');
  const neg = cents < 0;
  const abs = Math.abs(cents);
  const whole = Math.floor(abs / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const frac = String(abs % 100).padStart(2, '0');
  return `${neg ? '-' : ''}${whole},${frac}`;
}

export function assertCents(n: unknown, label = 'tutar'): number {
  if (typeof n !== 'number' || !Number.isSafeInteger(n)) throw new Error(`${label}: tamsayı cent olmalı`);
  if (Math.abs(n) > MAX_CENTS) throw new Error(`${label}: çok büyük`);
  return n;
}
