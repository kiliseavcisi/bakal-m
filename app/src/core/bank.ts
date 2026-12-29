// Banka ekstresini hareketlere çevirir (docs/KALAN_KONULAR_V4.md §2A). Saf hesap: veritabanına dokunmaz. Tek satır okunamazsa hiçbiri alınmaz.
import { createHash } from 'node:crypto';
import type { Cell, Table } from '../import/table.ts';
import { BANK_FIELDS, autoMap } from '../import/mapping.ts';
import type { Mapping } from '../import/mapping.ts';
import { isValidDate } from './dates.ts';
import { normalizeName } from './keys.ts';
import { centsFromNumber, parseMoney } from './money.ts';
import type { MoneyFormat } from './money.ts';

export type BankField = keyof typeof BANK_FIELDS;
export interface BankMove { row: number; date: string; description: string; reference: string; amount: number; balance: number | null; fp: string }
export interface BankParse { moves: BankMove[]; errors: string[]; warnings: string[]; skipped: number; chain: 'ok' | 'broken' | 'none'; closing: number | null; from: string; to: string; needFormat: boolean }

/** Başlık satırı: tarih ve tutar sütunu tanınan ilk satır. Bulunamazsa en çok dolu ilk satır başlık sayılır, sütunlar elle seçilir. */
export function findBankHeader(t: Table): { table: Table; offset: number; found: boolean } {
  const all: Cell[][] = [t.headers.map((s) => ({ s })), ...t.rows];
  const cut = (i: number, found: boolean) => ({ table: { ...t, headers: (all[i] as Cell[]).map((c) => c.s), rows: all.slice(i + 1) }, offset: i + 1, found });
  let best = 0, most = 0;
  for (let i = 0; i < Math.min(all.length, 40); i++) {
    const h = (all[i] as Cell[]).map((c) => c.s); const m = autoMap(h, BANK_FIELDS).mapping;
    if (m.date !== undefined && (m.amount !== undefined || m.debit !== undefined || m.credit !== undefined)) return cut(i, true);
    const filled = h.filter((x) => x !== '' && !/^[-\d.,/ ]+$/.test(x)).length;
    if (filled > most) { most = filled; best = i; }
  }
  return cut(best, false);
}

/** gün.ay.yıl veya yıl-ay-gün; saat varsa atılır. Belirsizlikte gün önce gelir. */
export function parseBankDate(s: string): string | null {
  const t = s.trim();
  let m = /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ].*)?$/.exec(t); let y: string, mo: string, d: string;
  if (m) [y, mo, d] = [m[1] as string, m[2] as string, m[3] as string];
  else { m = /^(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})(?:[ ,T].*)?$/.exec(t); if (!m) return null; [d, mo, y] = [m[1] as string, m[2] as string, m[3] as string]; if (y.length === 2) y = `20${y}`; }
  const iso = `${y}-${mo.padStart(2, '0')}-${d.padStart(2, '0')}`;
  return isValidDate(iso) ? iso : null;
}
const val = (c: Cell | undefined, f: MoneyFormat): number | null | 'bad' => {
  if (!c || c.s === '' || c.s === '-') return null;
  const s = c.s.replace(/\s*(EUR|€)\s*/gi, '').replace(/^\+/, '').trim();
  const r = c.n !== undefined ? centsFromNumber(Math.round(c.n * 1e6) / 1e6) : parseMoney(s, f);
  return r.ok ? r.cents : 'bad';
};

export function parseBank(t: Table, offset: number, map: Mapping<BankField>, fmt: MoneyFormat, today: string): BankParse {
  const out: BankParse = { moves: [], errors: [], warnings: [...t.warnings], skipped: 0, chain: 'none', closing: null, from: '', to: '', needFormat: false };
  const at = (r: Cell[], f: BankField): Cell | undefined => { const i = map[f]; return i === undefined ? undefined : r[i]; };
  if (map.amount === undefined && map.debit === undefined && map.credit === undefined) { out.errors.push('Tutar sütunu seçilmedi (tek tutar ya da çıkan/giren)'); return out; }
  if (map.amount !== undefined && (map.debit !== undefined || map.credit !== undefined)) { out.errors.push('Ya tek tutar sütunu ya da çıkan/giren sütunları seçin, ikisini birden değil'); return out; }
  const MF: BankField[] = ['amount', 'debit', 'credit', 'balance'];
  // Tarihi boş satır (ara başlık, toplam) hareket değildir
  const rows = t.rows.map((r, i) => ({ r, no: offset + i + 1 })).filter(({ r }) => { const ok = (at(r, 'date')?.s ?? '') !== ''; if (!ok) out.skipped++; return ok; });
  let f: MoneyFormat = fmt;
  if (fmt === 'auto') {
    const cells = rows.flatMap(({ r }) => MF.map((k) => at(r, k))).filter((c): c is Cell => c !== undefined && c.n === undefined && c.s !== '');
    const fits = (['eu', 'us'] as const).filter((x) => cells.every((c) => val(c, x) !== 'bad'));
    // Hiçbir hücre ondalık göstermiyorsa (hepsi 1.234 gibi) binlik mi ondalık mı tahmin edilmez
    if (!cells.some((c) => /[.,]\d{1,2}\D*$/.test(c.s)) && cells.some((c) => /[.,]\d{3}\D*$/.test(c.s))) { out.needFormat = true; out.errors.push('Tutarlardaki nokta binlik mi ondalık mı belli değil; sayı biçimini seçin'); return out; }
    f = fits[0] ?? 'eu';
  }
  const seen = new Map<string, number>();
  for (const { r, no } of rows) {
    const date = parseBankDate(at(r, 'date')?.s ?? '');
    const err = (m: string): void => { if (out.errors.length < 20) out.errors.push(`Satır ${no}: ${m}`); };
    const cur = (at(r, 'currency')?.s ?? '').toUpperCase();
    if (/^[A-Z]{3}$/.test(cur) && cur !== 'EUR') { err(`para birimi ${cur}; yalnız avro hesabı alınır`); continue; }
    const v = Object.fromEntries(MF.map((k) => [k, val(at(r, k), f)])) as Record<string, number | null | 'bad'>;
    // Rakamsız tarih hücresi ("Totali") toplam satırıdır, atlanır
    if (date === null) { if (!/\d/.test(at(r, 'date')?.s ?? '') || MF.every((k) => v[k] === null || v[k] === 'bad')) { out.skipped++; continue; } err(`tarih okunamadı (${(at(r, 'date')?.s ?? '').slice(0, 20)})`); continue; }
    if (date > today) { err('tarih gelecekte'); continue; }
    if (MF.some((k) => v[k] === 'bad')) { err('tutar okunamadı'); continue; }
    let amount: number;
    if (map.amount !== undefined) amount = (v.amount as number | null) ?? 0;
    else { const d = Math.abs((v.debit as number | null) ?? 0), c = Math.abs((v.credit as number | null) ?? 0); if (d && c) { err('hem çıkan hem giren dolu'); continue; } amount = c - d; }
    if (amount === 0) { out.skipped++; continue; } // açılış/kapanış bakiyesi satırı
    const description = [at(r, 'party')?.s, at(r, 'description')?.s].filter(Boolean).join(' · ').replace(/\s+/g, ' ').slice(0, 400);
    const reference = (at(r, 'reference')?.s ?? '').slice(0, 80); const balance = (v.balance as number | null) ?? null;
    const base = [date, amount, normalizeName(description), normalizeName(reference), balance ?? ''].join('|');
    const k = (seen.get(base) ?? 0) + 1; seen.set(base, k); // aynı günkü birebir aynı hareketler sayıyla ayrılır
    out.moves.push({ row: no, date, description, reference, amount, balance, fp: createHash('sha256').update(`${base}|${k}`).digest('hex') });
  }
  if (out.errors.length) { out.moves = []; return out; }
  if (!out.moves.length) { out.errors.push('Dosyada hareket bulunamadı'); return out; }
  const M = out.moves; const dates = M.map((m) => m.date).sort(); out.from = dates[0] as string; out.to = dates.at(-1) as string;
  if (M.every((m) => m.balance !== null)) {
    const ok = (asc: boolean, sign: 1 | -1): boolean => M.every((m, i) => { const p = asc ? M[i - 1] : M[i + 1]; return !p || (p.balance as number) + sign * m.amount === m.balance; });
    const up = ok(true, 1), down = ok(false, 1);
    if (M.length > 1 && !up && !down) {
      if (ok(true, -1) || ok(false, -1)) { out.moves = []; out.errors.push('Giren ve çıkan ters görünüyor: bakiye tam tersi yönde değişiyor. Çıkan ve giren sütunlarını değiştirin.'); return out; }
      out.chain = 'broken'; out.warnings.push('Bakiyeler hareketlerle tutmuyor; dosyada eksik satır olabilir.');
    } else out.chain = 'ok';
    const asc = up && !(down && (M[0] as BankMove).date > (M.at(-1) as BankMove).date);
    out.closing = out.chain === 'ok' ? (asc ? M.at(-1) : M[0])?.balance ?? null : null;
  } else if (map.balance === undefined) out.warnings.push('Dosyada bakiye sütunu yok; eksik satır denetlenemedi.');
  if (out.skipped) out.warnings.push(`${out.skipped} satır hareket olmadığı için atlandı (başlık, toplam, bakiye satırı).`);
  return out;
}

// ---- Öneri sözcükleri (yalnız öneri; karar muhasebecide) ----
const has = (s: string, re: RegExp): boolean => re.test(normalizeName(s));
export function wordHint(description: string, amount: number): { code: string; label: string } | null {
  if (amount < 0 && has(description, /\b(komision|komisioni|provizion|provizioni|provizija|commission|fee|fees|tarif|tarifa|mirembajtj\w*|maintenance|masraf|komisyon)\b/)) return { code: '5040', label: 'Banka gideri' };
  if (amount < 0 && has(description, /\b(tvsh|vat|kdv|pdv)\b/)) return { code: '2210', label: 'KDV ödemesi' };
  if (has(description, /\b(aksionar\w*|ortak\w*|pronar\w*|kapital\w*|shareholder|owner)\b/)) return null; // ortağın parası kasa hareketi değildir
  if (has(description, /\b(atm|bankomat|terheqje|cash withdrawal|para cekme|depozitim|cash deposit|para yatirma)\b/)) return { code: '1010', label: amount < 0 ? 'Kasaya çekilen para' : 'Kasadan yatırılan para' };
  return null;
}
const STOP = new Set(['shpk', 'sh', 'p', 'k', 'llc', 'doo', 'ltd', 'nt', 'ntp', 'dpz', 'dhe', 'and', 've', 'the']);
/** Cari adının anlamlı sözcüklerinin hepsi açıklamada geçiyor mu? */
export function nameInText(name: string, text: string): boolean {
  const w = normalizeName(name).split(' ').filter((x) => x.length > 2 && !STOP.has(x)); const t = new Set(normalizeName(text).split(' '));
  return w.length > 0 && w.every((x) => t.has(x));
}
/** Belge numarası açıklamada geçiyor mu? En az 3 karakter, sözcük sınırında; yoksa kısa numaralar rastgele tutar. */
export function numberInText(no: string, text: string): boolean {
  const n = no.normalize('NFKC').toUpperCase().replace(/[^A-Z0-9]/g, ''); if (n.length < 3) return false;
  const parts = text.normalize('NFKC').toUpperCase().split(/[\s,;:()]+/).map((x) => x.replace(/[^A-Z0-9]/g, ''));
  return parts.includes(n);
}
/** Aynı türden hareketi tanımak için rakamsız açıklama. */
export const skeleton = (s: string): string => normalizeName(s).replace(/\S*\d\S*/g, '').replace(/\s+/g, ' ').trim();
