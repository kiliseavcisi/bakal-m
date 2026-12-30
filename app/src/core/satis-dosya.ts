// Kasa/POS dosyasını günlere ya da faturalara çevirir (docs/SATIS_VE_ATK_V5.md §2A). Saf hesap: veritabanına dokunmaz. Tek satır okunamazsa hiçbiri alınmaz.
import type { Cell, Table } from '../import/table.ts';
import { SALES_FIELDS, autoMap } from '../import/mapping.ts';
import type { Mapping } from '../import/mapping.ts';
import { parseBankDate } from './bank.ts';
import { normalizeInvoiceNo, normalizeName } from './keys.ts';
import { centsFromNumber, parseMoney } from './money.ts';
import type { MoneyFormat } from './money.ts';
import { isAllowedRate, splitGross, vatFromNet } from './vat.ts';

export type SalesField = keyof typeof SALES_FIELDS;
export type SalesMode = 'daily' | 'invoice';
export type Rate = 18 | 8 | 0;
const RATES: readonly Rate[] = [18, 8, 0];
/** Bir gün (kasa + Z no) ya da bir fatura. gross: oran → KDV dahil cent. Fatura iadesinde credit doğru, tutarlar artıdır. */
export interface SaleGroup { key: string; date: string; register: string; zNo: string; docNo: string; party: string; taxId: string; rows: number; gross: Partial<Record<Rate, number>>; total: number; vat: number; cash: number | null; card: number | null; credit: boolean; note: string }
export interface SalesParse { mode: SalesMode; groups: SaleGroup[]; errors: string[]; warnings: string[]; needFormat: boolean; from: string; to: string }

/** Başlık: tarih ile en az bir tutar sütununun tanındığı ilk satır. */
export function findSalesHeader(t: Table): { table: Table; offset: number; found: boolean } {
  const all: Cell[][] = [t.headers.map((s) => ({ s })), ...t.rows];
  const cut = (i: number, found: boolean) => ({ table: { ...t, headers: (all[i] as Cell[]).map((c) => c.s), rows: all.slice(i + 1) }, offset: i + 1, found });
  let best = 0, most = 0;
  for (let i = 0; i < Math.min(all.length, 40); i++) {
    const h = (all[i] as Cell[]).map((c) => c.s), m = autoMap(h, SALES_FIELDS).mapping;
    if (m.date !== undefined && [m.gross, m.net, m.g18, m.g8, m.g0].some((x) => x !== undefined)) return cut(i, true);
    const filled = h.filter((x) => x !== '' && !/^[-\d.,/ ]+$/.test(x)).length; if (filled > most) { most = filled; best = i; }
  }
  return cut(best, false);
}

/** "18", "%18", "18,00", "0.18", "E", "TVSH E" → oran; tanınmazsa null (tahmin yok). */
export function parseRate(c: Cell | undefined): Rate | null {
  if (!c || c.s.trim() === '') return null;
  const s = c.s.trim().toUpperCase().replace(',', '.'); const l = /^(?:NORMA|GRUPI|GR\.?|TVSH|TAX|VAT)?\s*([ACDE])$/.exec(s)?.[1];
  if (l) return l === 'E' ? 18 : l === 'D' ? 8 : 0;
  const m = /^(?:TVSH|KDV|VAT)?\s*%?\s*(\d+(?:\.\d+)?)\s*%?$/.exec(s); if (!m) return null;
  let v = c.n ?? Number(m[1]); if (v > 0 && v < 1 && !s.includes('%')) v = Math.round(v * 10_000) / 100;
  return RATES.find((r) => r === v) ?? null;
}
/** loose: KDV'siz ve KDV sütunları kasada çok ondalıklı durabilir ("10,1695"); sente yuvarlanır. KDV dahil tutarda yuvarlama yok. */
const val = (c: Cell | undefined, f: MoneyFormat, loose = false): number | null | 'bad' => {
  if (!c || c.s === '' || c.s === '-') return null;
  if (loose) { const n = c.n ?? (/^-?\d+[.,]\d{4,}$/.test(c.s) ? Number(c.s.replace(',', '.')) : NaN); if (Number.isFinite(n) && Math.abs(n) < 1e9) return Math.sign(n) * Math.round(Math.abs(n) * 100) + 0; }
  const r = c.n !== undefined ? centsFromNumber(Math.round(c.n * 1e4) / 1e4) : parseMoney(c.s.replace(/\s*(EUR|€)\s*/gi, '').trim(), f);
  return r.ok ? r.cents : 'bad';
};
const vatOf = (gross: number, r: number): number => Math.sign(gross) * splitGross(Math.abs(gross), r).vat;
const CANCEL = /(anul|cancel|void|iptal)/, REFUND = /(kthim|refund|return|iade|storno)/;
const CASH = /(kesh|cash|nakit|gatshme|gotovina)/, CARD = /(kartel|kart|card|\bpos\b|bank)/;

export function parseSales(t: Table, offset: number, map: Mapping<SalesField>, fmt: MoneyFormat, mode: SalesMode, vatFirm: boolean, today: string): SalesParse {
  const out: SalesParse = { mode, groups: [], errors: [], warnings: [...t.warnings], needFormat: false, from: '', to: '' };
  const fail = (m: string): SalesParse => { out.errors.push(m); out.groups = []; return out; };
  const at = (r: Cell[], f: SalesField): Cell | undefined => { const i = map[f]; return i === undefined ? undefined : r[i]; };
  const perRate = (['g18', 'g8', 'g0'] as const).filter((k) => map[k] !== undefined);
  if (!perRate.length && map.gross === undefined && map.net === undefined) return fail('Tutar sütunu seçilmedi (KDV dahil, KDV\'siz ya da oran başına)');
  if (!perRate.length && vatFirm && map.rate === undefined && map.vat === undefined && !(map.gross !== undefined && map.net !== undefined)) return fail('KDV oranı belli değil: oran ya da KDV sütununu seçin');
  if (mode === 'invoice' && map.docNo === undefined) return fail('Fatura numarası sütununu seçin');
  if (mode === 'invoice' && map.party === undefined) return fail('Müşteri sütununu seçin');
  const MF = ['gross', 'net', 'vat', 'g18', 'g8', 'g0', 'cash', 'card'] as const;
  const rows = t.rows.map((r, i) => ({ r, no: offset + i + 1 }));
  let f: MoneyFormat = fmt;
  if (fmt === 'auto') {
    const cells = rows.filter(({ r }) => /\d/.test(at(r, 'date')?.s ?? '')).flatMap(({ r }) => MF.map((k) => at(r, k))).filter((c): c is Cell => c !== undefined && c.n === undefined && c.s !== '' && !/^-?\d+[.,]\d{4,}$/.test(c.s));
    if (!cells.some((c) => /[.,]\d{1,2}\D*$/.test(c.s)) && cells.some((c) => /[.,]\d{3}\D*$/.test(c.s))) { out.needFormat = true; return fail('Tutarlardaki nokta binlik mi ondalık mı belli değil; sayı biçimini seçin'); }
    f = (['eu', 'us'] as const).find((x) => cells.every((c) => val(c, x) !== 'bad')) ?? 'eu';
  }
  const G = new Map<string, SaleGroup & { stated: number | null; pays: Set<string>; open: number }>(); let empty = 0, cancelled = 0, unchecked = false;
  for (const { r, no } of rows) {
    const err = (m: string): void => { if (out.errors.length < 20) out.errors.push(`Satır ${no}: ${m}`); };
    const ds = at(r, 'date')?.s ?? '', date = parseBankDate(ds), v = Object.fromEntries(MF.map((k) => [k, val(at(r, k), f, k === 'net' || k === 'vat')])) as Record<(typeof MF)[number], number | null | 'bad'>;
    if (date === null) { if (/\d/.test(ds)) err(`tarih okunamadı (${ds.slice(0, 20)})`); else empty++; continue; } // başlık, toplam satırı
    if (date > today) { err('tarih gelecekte'); continue; }
    const cur = (at(r, 'currency')?.s ?? '').trim().toUpperCase(); if (cur !== '' && cur !== 'EUR' && cur !== '€' && cur !== 'EURO') { err(`para birimi ${cur.slice(0, 10)}; yalnız avro alınır`); continue; }
    if (MF.some((k) => v[k] === 'bad')) { err('tutar okunamadı'); continue; }
    const m = v as Record<(typeof MF)[number], number | null>; const st = normalizeName(at(r, 'status')?.s ?? '');
    const amounts = [m.gross, m.net, m.g18, m.g8, m.g0];
    if (CANCEL.test(st)) { if (amounts.some((x) => (x ?? 0) < 0)) err('iptal satırı eksi tutarlı; düzeltme mi iptal mi belli değil'); else cancelled++; continue; }
    if (amounts.every((x) => x === null || x === 0)) { empty++; continue; }
    if (REFUND.test(st) && amounts.some((x) => (x ?? 0) > 0)) { err('iade satırı artı tutarlı; kasadan iadeleri eksi gösteren dosya alın'); continue; }
    // Tutar ve oran
    const part: Partial<Record<Rate, number>> = {}; let stated: number | null = m.vat;
    if (perRate.length) {
      for (const [k, p] of [['g18', 18], ['g8', 8], ['g0', 0]] as const) if (m[k]) part[p] = m[k];
      const s = Object.values(part).reduce((a, b) => a + b, 0); if (m.gross !== null && Math.abs(m.gross - s) > 2) { err('oranların toplamı KDV dahil toplama eşit değil'); continue; }
      if (m.gross === null && m.vat === null) unchecked = true;
    } else {
      let gross = m.gross; const rc = at(r, 'rate'); let rate = map.rate === undefined ? null : parseRate(rc);
      if (map.rate !== undefined && rate === null) { err(`KDV oranı tanınmadı (${(rc?.s ?? 'boş').slice(0, 15)})`); continue; }
      if (stated === null && gross !== null && m.net !== null) stated = gross - m.net;
      if (gross === null && m.net !== null && stated !== null) gross = m.net + stated;
      if (rate === null && !vatFirm && !stated) rate = 0;
      if (rate === null) {
        if (gross === null || stated === null) { err('KDV oranı bulunamadı'); continue; }
        const fit = RATES.filter((p) => Math.abs(vatOf(gross as number, p) - (stated as number)) <= 1);
        if (fit.length !== 1) { err(fit.length ? 'tutar küçük, KDV oranı tek değil; oran sütunu gerekli' : 'KDV tek bir orana uymuyor (karışık oranlı satır); oran sütunu gerekli'); continue; }
        rate = fit[0] as Rate;
      }
      if (gross === null) gross = (m.net as number) + vatFromNet(m.net as number, rate);
      if (m.gross !== null && m.net !== null && m.vat !== null && Math.abs(m.net + m.vat - m.gross) > 1) { err('KDV\'siz + KDV, toplama eşit değil'); continue; }
      if (stated === null && m.net === null) unchecked = true;
      part[rate] = gross;
    }
    const bad = RATES.find((p) => part[p] !== undefined && !isAllowedRate(p, date)); if (bad !== undefined) { err(`%${bad} bu tarihte tanımlı değil`); continue; }
    if (!vatFirm && (part[18] || part[8])) { err('firma KDV mükellefi değil; satışta KDV olamaz'); continue; }
    const total = Object.values(part).reduce((a, b) => a + b, 0), txt = (k: SalesField, n: number): string => (at(r, k)?.s ?? '').replace(/\s+/g, ' ').trim().slice(0, n);
    const register = mode === 'daily' ? txt('register', 20) : '', zNo = mode === 'daily' ? txt('zNo', 12) : '', docNo = mode === 'invoice' ? txt('docNo', 40) : '', party = mode === 'invoice' ? txt('party', 200) : '', taxId = mode === 'invoice' ? txt('taxId', 40) : '';
    if (mode === 'invoice' && normalizeInvoiceNo(docNo) === '') { err('fatura numarası boş'); continue; }
    if (mode === 'invoice' && party === '') { err('müşteri adı boş'); continue; }
    const key = mode === 'daily' ? [date, normalizeInvoiceNo(register), normalizeInvoiceNo(zNo)].join('|') : normalizeInvoiceNo(docNo);
    let g = G.get(key); if (!g) G.set(key, g = { key, date, register, zNo, docNo, party, taxId, rows: 0, gross: {}, total: 0, vat: 0, cash: 0, card: 0, credit: false, note: '', stated: 0, pays: new Set(), open: 0 });
    if (mode === 'invoice' && (g.date !== date || normalizeName(g.party) !== normalizeName(party))) { err(`${docNo} numarası dosyada iki ayrı fatura için geçiyor`); continue; }
    g.rows++; g.total += total; for (const [p, a] of Object.entries(part)) g.gross[Number(p) as Rate] = (g.gross[Number(p) as Rate] ?? 0) + a;
    g.stated = g.stated === null || stated === null ? null : g.stated + stated;
    const pay = normalizeName(at(r, 'pay')?.s ?? '');
    if (map.cash !== undefined || map.card !== undefined) { const c = m.cash ?? (map.cash === undefined ? total - (m.card ?? 0) : 0), k = m.card ?? (map.card === undefined ? total - c : 0); g.cash = (g.cash as number) + c; g.card = (g.card as number) + k; if (c + k !== total) g.open++; }
    else if (CASH.test(pay)) g.cash = (g.cash as number) + total; else if (CARD.test(pay)) g.card = (g.card as number) + total; else g.open++;
  }
  if (out.errors.length) return { ...out, groups: [] };
  for (const g of G.values()) {
    const name = mode === 'daily' ? g.date.split('-').reverse().join('.') : g.docNo;
    for (const p of RATES) if (g.gross[p] === 0) delete g.gross[p];
    if (g.total === 0 && Object.keys(g.gross).length === 0) { out.warnings.push(`${name}: satış sıfır, kayıt yazılmaz`); continue; }
    const vals: number[] = Object.values(g.gross); const neg = vals.every((x) => x < 0);
    if (neg && mode === 'invoice') { g.credit = true; g.total = -g.total; for (const p of RATES) if (g.gross[p] !== undefined) g.gross[p] = -(g.gross[p] as number); if (g.stated !== null) g.stated = -g.stated; g.cash = -(g.cash as number); g.card = -(g.card as number); }
    else if (vals.some((x) => x < 0)) { out.errors.push(`${name}: iadeler satışı aşıyor; bu kaydı elle girin`); continue; }
    g.vat = RATES.reduce<number>((s, p) => s + (g.gross[p] === undefined ? 0 : splitGross(g.gross[p] as number, p).vat), 0);
    if (g.stated !== null) {
      const d = Math.abs(g.stated - g.vat); // fiş fiş yuvarlama farkı satır sayısıyla büyür
      if (d > Math.max(5, Math.min(g.rows, 5 + Math.ceil(g.vat / 100)))) { out.errors.push(`${name}: dosyadaki KDV ile hesaplanan KDV tutmuyor; oran ya da tutar sütunu yanlış olabilir`); continue; }
      if (d) g.note = `KDV'de ${d} sent yuvarlama farkı`;
    }
    if (g.open || (g.cash as number) + (g.card as number) !== g.total || (g.cash as number) < 0 || (g.card as number) < 0) { g.cash = null; g.card = null; }
    const { stated: _s, pays: _p, open: _o, ...clean } = g; out.groups.push(clean);
  }
  if (mode === 'daily') for (const a of out.groups) for (const b of out.groups) if (a.key < b.key && a.date === b.date && !(a.register && b.register && normalizeInvoiceNo(a.register) !== normalizeInvoiceNo(b.register)) && !(a.zNo && b.zNo && normalizeInvoiceNo(a.zNo) !== normalizeInvoiceNo(b.zNo))) out.errors.push(`${a.date.split('-').reverse().join('.')}: aynı gün iki kez geçiyor, kasa ya da Z numarası eksik`);
  if (out.errors.length) { out.errors = out.errors.slice(0, 20); return { ...out, groups: [] }; }
  if (!out.groups.length) return fail('Dosyada satış bulunamadı');
  out.groups.sort((a, b) => a.date.localeCompare(b.date) || a.key.localeCompare(b.key)); out.from = (out.groups[0] as SaleGroup).date; out.to = (out.groups.at(-1) as SaleGroup).date;
  if (mode === 'daily' && new Set(out.groups.map((g) => g.date)).size > 366) return fail('Dosyada 366 günden fazlası var; yıl yıl alın');
  if (empty) out.warnings.push(`${empty} satır satış olmadığı için atlandı (başlık, toplam, boş satır).`);
  if (cancelled) out.warnings.push(`${cancelled} iptal satırı atlandı.`);
  if (unchecked) out.warnings.push('Dosyada karşılaştıracak KDV tutarı yok; tutarların KDV dahil olduğunu kontrol edin.');
  return out;
}
