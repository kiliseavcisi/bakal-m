// Fatura hesabı ve sayı okuma (docs/FATURA_TEKLIF_STOK_V8.md §3A). Miktar binde bir, fiyat on binde bir avro, tutar cent; hepsi tamsayı.
import { MAX_CENTS } from './money.ts';
import { splitGross, vatFromNet } from './vat.ts';

export type Parsed = { ok: true; n: number } | { ok: false; error: string };
/** "1,5" → 1,5 × 10^dec. Virgül hep ondalıktır; tek noktadan sonra tam üç rakam belirsizdir, tahmin edilmez. */
export function parseDecimal(raw: string, dec: number, max = 1e12): Parsed {
  const s = raw.replace(/[\s€]/g, ''); const no = (error: string): Parsed => ({ ok: false, error });
  if (s === '') return no('boş değer');
  if (!/^\d[\d.,]*$/.test(s)) return no('geçersiz sayı');
  let whole = s, frac = '';
  if (s.includes(',')) {
    const p = s.split(','); if (p.length > 2) return no('geçersiz sayı');
    whole = p[0] as string; frac = p[1] as string; if (frac === '') return no('geçersiz sayı');
    if (whole.includes('.')) { if (!/^\d{1,3}(\.\d{3})+$/.test(whole)) return no('geçersiz sayı'); whole = whole.replace(/\./g, ''); }
  } else if (s.includes('.')) {
    const p = s.split('.');
    if (p.length === 2) { if ((p[1] as string).length === 3) return no('belirsiz sayı: bin için noktasız, ondalık için virgülle yazın'); whole = p[0] as string; frac = p[1] as string; if (frac === '') return no('geçersiz sayı'); }
    else { if (!/^\d{1,3}(\.\d{3})+$/.test(s)) return no('geçersiz sayı'); whole = p.join(''); }
  }
  if (frac.length > dec) return no(`en fazla ${dec} ondalık`);
  const n = Number(whole + frac.padEnd(dec, '0'));
  return Number.isSafeInteger(n) && n <= max ? { ok: true, n } : no('sayı çok büyük');
}
/** Tamsayıyı en kısa ondalık yazıma çevirir: 1500 (3) → "1,5". min: en az basamak. */
export function formatDecimal(n: number, dec: number, min = 0): string {
  const a = Math.abs(n), p = 10 ** dec; let f = String(a % p).padStart(dec, '0'); while (f.length > min && f.endsWith('0')) f = f.slice(0, -1);
  return `${n < 0 ? '-' : ''}${Math.floor(a / p)}${f ? ',' + f : ''}`;
}
/** a × b ÷ c, yarı-yukarı. Çarpım güvenli tamsayıyı aşabildiği için BigInt. */
export function mulDiv(a: number, b: number, c: number): number {
  if (![a, b, c].every((x) => Number.isSafeInteger(x) && x >= 0) || c === 0) throw new Error('mulDiv: geçersiz girdi');
  const r = Number((2n * BigInt(a) * BigInt(b) + BigInt(c)) / (2n * BigInt(c))); if (!Number.isSafeInteger(r)) throw new Error('mulDiv: çok büyük'); return r;
}
export interface LineCalc { amount: number; net: number; vat: number; total: number; unitNetE4: number }
/** Satır tutarı tek seferde yuvarlanır; ara yuvarlama yoktur. unitNetE4: kâğıda basılan KDV'siz birim fiyat (indirimden önce). */
export function calcLine(l: { qtyMilli: number; priceE4: number; discountBp: number; vatPercent: number }, mode: 'net' | 'gross'): LineCalc {
  const cents = (2n * BigInt(l.qtyMilli) * BigInt(l.priceE4) * BigInt(10_000 - l.discountBp) + 1_000_000_000n) / 2_000_000_000n; // binde × on binde × on binde → cent
  if (cents > BigInt(MAX_CENTS)) throw new Error('satır tutarı çok büyük');
  const amount = Number(cents), x = mode === 'gross' ? splitGross(amount, l.vatPercent) : { net: amount, vat: vatFromNet(amount, l.vatPercent) };
  return { amount, ...x, total: x.net + x.vat, unitNetE4: mode === 'gross' ? mulDiv(l.priceE4, 100, 100 + l.vatPercent) : l.priceE4 };
}
/** Satırın kalanından iade. Son parça kalanın tamamıdır; KDV birikimli tutardan hesaplanır, parçaların toplamı aslına eşit olur. */
export function creditShare(o: { net: number; vat: number; pct: number }, done: { net: number; vat: number }, net: number): { net: number; vat: number } {
  const after = done.net + net; return { net, vat: after === o.net ? o.vat - done.vat : Math.min(vatFromNet(after, o.pct), o.vat) - done.vat };
}
/** Teslim ayını izleyen ayın 15'i ve sonrası geçtir (05/L-037 m. 44/4). */
export function issuedLate(supply: string, issue: string): boolean {
  const m = Number(supply.slice(0, 4)) * 12 + Number(supply.slice(5, 7)); return issue >= `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, '0')}-15`;
}
export const docNumber = (kind: 'invoice' | 'credit_note' | 'quote', prefix: string, year: number, seq: number): string => `${{ invoice: '', credit_note: 'NK-', quote: 'OF-' }[kind]}${prefix}${year}-${String(seq).padStart(4, '0')}`;
/** %0 satırda basılan dayanak (05/L-037). Muhasebeci formda değiştirebilir. */
export const ZERO_NOTE: Readonly<Record<string, string>> = {
  '9': 'I liruar pa të drejtë zbritjeje, nenet 27-28, Ligji nr. 05/L-037', '10a': 'Vendi i furnizimit jashtë Kosovës, neni 20, Ligji nr. 05/L-037', '10b': 'Ngarkesë e kundërt: TVSH-në e paguan blerësi, neni 52, Ligji nr. 05/L-037',
  '10c': 'I liruar me të drejtë zbritjeje, neni 36, Ligji nr. 05/L-037', '11': 'Eksport, neni 31, Ligji nr. 05/L-037',
};
export const NO_VAT_NOTE = 'Shitësi nuk është i regjistruar për TVSH';
