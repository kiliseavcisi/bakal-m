// Eski programın dökümlerini çözer (docs/VERI_AKTARIMI_V7.md §2). Saf hesap: veritabanına dokunmaz. Tek satır okunamazsa hiçbiri alınmaz.
import type { Cell, Table } from '../import/table.ts';
import { ASSET_FIELDS, EMPLOYEE_FIELDS, JOURNAL_FIELDS, MIZAN_FIELDS, PARTY_FIELDS, autoMap } from '../import/mapping.ts';
import type { FieldSpec, Mapping } from '../import/mapping.ts';
import { parseBankDate } from './bank.ts';
import { normalizeId, normalizeInvoiceNo, normalizeName, supplierKey } from './keys.ts';
import { centsFromNumber, parseMoney } from './money.ts';
import type { MoneyFormat } from './money.ts';

export type FileKind = 'opening' | 'journal' | 'customers' | 'suppliers' | 'assets' | 'employees' | 'check';
export const KINDS: readonly FileKind[] = ['opening', 'journal', 'customers', 'suppliers', 'assets', 'employees', 'check'];
export const SPEC: Record<FileKind, FieldSpec<string>> = { opening: MIZAN_FIELDS, check: MIZAN_FIELDS, journal: JOURNAL_FIELDS, customers: PARTY_FIELDS, suppliers: PARTY_FIELDS, assets: ASSET_FIELDS, employees: EMPLOYEE_FIELDS };
const AMOUNTS: Record<FileKind, string[]> = { opening: ['debitBal', 'creditBal', 'net', 'debit', 'credit'], check: ['debitBal', 'creditBal', 'net', 'debit', 'credit'], journal: ['debit', 'credit'], customers: ['amount', 'debit', 'credit'], suppliers: ['amount', 'debit', 'credit'], assets: ['cost', 'accum'], employees: ['gross'] };
export type Fmt = 'eu' | 'us';
export interface Raw { errors: string[]; warnings: string[] }
const newRaw = (t: Table): Raw => ({ errors: [], warnings: [...t.warnings] });
const fail = (o: Raw, m: string): void => { if (o.errors.length < 20) o.errors.push(m); };

/** Başlık: zorunlu sütunların ve en az bir tutarın tanındığı ilk satır; yoksa en çok dolu satır, sütunlar elle seçilir. */
export function findHeader(t: Table, kind: FileKind): { table: Table; offset: number; found: boolean } {
  const all: Cell[][] = [t.headers.map((s) => ({ s })), ...t.rows];
  const cut = (i: number, found: boolean) => ({ table: { ...t, headers: (all[i] as Cell[]).map((c) => c.s), rows: all.slice(i + 1) }, offset: i + 1, found });
  let best = 0, most = 0;
  for (let i = 0; i < Math.min(all.length, 40); i++) {
    const h = (all[i] as Cell[]).map((c) => c.s), a = autoMap(h, SPEC[kind]);
    if (!a.missingRequired.length && AMOUNTS[kind].some((f) => a.mapping[f] !== undefined)) return cut(i, true);
    const filled = h.filter((x) => x !== '' && !/^[-\d.,/ ]+$/.test(x)).length; if (filled > most) { most = filled; best = i; }
  }
  return cut(best, false);
}

type M = Mapping<string>;
const cell = (r: Cell[], m: M, f: string): Cell | undefined => { const i = m[f]; return i === undefined ? undefined : r[i]; };
const text = (r: Cell[], m: M, f: string): string => (cell(r, m, f)?.s ?? '').replace(/\s+/g, ' ').trim();
const cents = (c: Cell | undefined, f: MoneyFormat): number | null | 'bad' => {
  if (!c || c.s === '' || /^[-–]$/.test(c.s)) return null;
  const r = c.n !== undefined ? centsFromNumber(Math.round(c.n * 1e6) / 1e6) : parseMoney(c.s, f); return r.ok ? r.cents : 'bad';
};
/** Biçim bütün tutar hücrelerine birlikte bakılarak bulunur; hiçbiri ondalık göstermiyorsa null (sorulur). */
export function decideFormat(t: Table, map: M, kind: FileKind, fmt: MoneyFormat): Fmt | null {
  if (fmt !== 'auto') return fmt;
  const cs = t.rows.flatMap((r) => AMOUNTS[kind].map((k) => cell(r, map, k))).filter((c): c is Cell => c !== undefined && c.n === undefined && c.s !== '');
  if (!cs.some((c) => /[.,]\d{1,2}\D*$/.test(c.s)) && cs.some((c) => /[.,]\d{3}\D*$/.test(c.s))) return null;
  const bad = (f: Fmt): number => cs.filter((c) => cents(c, f) === 'bad').length;
  return bad('us') < bad('eu') ? 'us' : 'eu';
}
const TOTAL = /^(genel )?(toplam|total|totali|totali i pergjithshem|gjithsej|shuma|ukupno|zbir)( .*)?$/;
const isTotal = (...s: string[]): boolean => { const v = s.filter(Boolean); return v.length > 0 && TOTAL.test(normalizeName(v[0] as string)); };
const foreign = (r: Cell[], m: M): string | null => { const c = text(r, m, 'currency').toUpperCase(); return c === '' || c === 'EUR' || c === '€' || c === 'EURO' ? null : c.slice(0, 10); };
export const eur = (c: number): string => `${(c < 0 ? '-' : '')}${Math.floor(Math.abs(c) / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')},${String(Math.abs(c) % 100).padStart(2, '0')}`;

// ---- Hesap kodu ----
const CODE_RE = /^[0-9A-Za-z][0-9A-Za-z.\-/]{0,29}$/;
export const cleanCode = (s: string): string => s.replace(/\s+/g, '').replace(/[.\-/]+$/, '');
/** "120.01.005" → "120", "1.2.01" → "1.2.01", "12001" → "12001": ayraçla bölünen kodda en az üç rakamlı ilk parça. */
export function groupOf(code: string): string {
  const p = code.split(/([.\-/])/); let g = '';
  for (let i = 0; i < p.length; i += 2) { g += (i ? p[i - 1] : '') + (p[i] as string); if (g.replace(/[^0-9A-Za-z]/g, '').length >= 3) break; }
  return g;
}

// ---- Mizan ----
export interface MizanRow { row: number; code: string; name: string; net: number }
export interface Mizan extends Raw { rows: MizanRow[]; debit: number; credit: number; parents: Record<string, string> }
export function parseMizan(t: Table, offset: number, map: M, f: Fmt): Mizan {
  const o: Mizan = { ...newRaw(t), rows: [], debit: 0, credit: 0, parents: {} };
  const has = (k: string): boolean => map[k] !== undefined;
  const use = has('debitBal') && has('creditBal') ? ['debitBal', 'creditBal'] : has('net') ? ['net'] : has('debit') && has('credit') ? ['debit', 'credit'] : null;
  if (!use) { fail(o, 'Borç ve alacak bakiyesi ya da net bakiye sütununu seçin'); return o; }
  if (use[0] === 'debit') o.warnings.push('Bakiye sütunu yok; bakiye, borç ve alacak toplamlarının farkından hesaplandı.');
  const all: MizanRow[] = [], seen = new Set<string>(); let control: { row: number; d: number; c: number } | null = null, zero = 0;
  t.rows.forEach((r, i) => {
    const row = offset + i + 1, code = cleanCode(text(r, map, 'code')), name = text(r, map, 'name').slice(0, 120), v = use.map((k) => cents(cell(r, map, k), f));
    if (v.every((x) => x === null) && (code === '' || !CODE_RE.test(code))) return; // boş ya da ara başlık
    if (v.includes('bad')) return fail(o, `Satır ${row}: tutar okunamadı`);
    const [a, b] = [(v[0] as number | null) ?? 0, (v[1] as number | null) ?? 0];
    if (isTotal(text(r, map, 'code'), name) || (code === '' && isTotal(name || r.map((c) => c.s).find((s) => s !== '') || ''))) { if (use.length === 2) control = { row, d: a, c: b }; return; }
    if (!CODE_RE.test(code)) return a === 0 && b === 0 ? undefined : fail(o, `Satır ${row}: hesap kodu okunamadı (${code.slice(0, 30) || 'boş'})`);
    if (seen.has(code)) return fail(o, `Satır ${row}: ${code} hesabı dosyada ikinci kez geçiyor`);
    seen.add(code); all.push({ row, code, name, net: use.length === 1 ? a : a - b });
  });
  // Ana hesap: kendi tutarı, altındaki (atlanmamış) hesapların toplamına eşit
  const s = [...all].sort((x, y) => (x.code < y.code ? -1 : 1)), skip = new Set<MizanRow>();
  for (let i = s.length - 1; i >= 0; i--) {
    const p = s[i] as MizanRow, below: MizanRow[] = [];
    for (let j = i + 1; j < s.length && (s[j] as MizanRow).code.startsWith(p.code); j++) if (!skip.has(s[j] as MizanRow)) below.push(s[j] as MizanRow);
    const split = below.filter((k) => /^[.\-/]/.test(k.code.slice(p.code.length))), kids = split.length ? split : below; // 120'nin altı 120.01'dir, 1200 değil
    if (kids.some((k) => k.net !== 0) && kids.reduce((x, k) => x + k.net, 0) === p.net) { skip.add(p); o.parents[p.code] = p.name; }
  }
  for (const r of all) { if (skip.has(r)) continue; if (r.net === 0) { zero++; if (r.name) o.parents[r.code] ??= r.name; continue; } o.rows.push(r); if (r.net > 0) o.debit += r.net; else o.credit -= r.net; }
  if (o.errors.length) return o;
  if (skip.size) o.warnings.push(`${skip.size} ana hesap satırı atlandı; tutarları alt hesaplarında.`);
  if (zero) o.warnings.push(`${zero} hesabın bakiyesi sıfır, alınmadı.`);
  if (!o.rows.length) fail(o, 'Dosyada bakiyesi olan hesap bulunamadı');
  else if (o.debit !== o.credit) fail(o, `Mizan dengesiz: borç ${eur(o.debit)}, alacak ${eur(o.credit)}, fark ${eur(o.debit - o.credit)}`);
  else if (control && use[0] === 'debitBal' && !skip.size && ((control as { d: number }).d !== o.debit || (control as { c: number }).c !== o.credit)) fail(o, `Satır ${(control as { row: number }).row}: dosyadaki toplam (${eur((control as { d: number }).d)}), hesapların toplamına (${eur(o.debit)}) eşit değil`);
  return o;
}

// ---- Eski fişler ----
export interface OldLine { code: string; debit: number; credit: number }
export interface Voucher { row: number; date: string; no: string; desc: string; lines: OldLine[]; total: number }
export interface Journal extends Raw { vouchers: Voucher[]; names: Record<string, string>; from: string; to: string; total: number }
const OPENING_WORD = /\b(acilis|celje|celjes|hapje|hapjes|hapja|opening|pocetno|bilanci fillestar|gjendja fillestare)\b/;
const CLOSING_WORD = /\b(kapanis|mbyllje|mbylljes|mbyllja|closing|zatvaranje)\b/;
export const looksOpening = (v: Voucher): boolean => OPENING_WORD.test(normalizeName(v.desc));
export function parseJournal(t: Table, offset: number, map: M, f: Fmt): Journal {
  const o: Journal = { ...newRaw(t), vouchers: [], names: {}, from: '', to: '', total: 0 }; const by = new Map<string, Voucher>();
  let date = '', no = '', red = 0;
  t.rows.forEach((r, i) => {
    const row = offset + i + 1, ds = text(r, map, 'date'), ns = text(r, map, 'no'), raw = text(r, map, 'code'), code = cleanCode(raw), d0 = cents(cell(r, map, 'debit'), f), c0 = cents(cell(r, map, 'credit'), f);
    if (isTotal(ds, ns, raw) || (code === '' && isTotal(text(r, map, 'desc') || text(r, map, 'name')))) return;
    if (ds !== '') { const p = parseBankDate(ds); if (p === null) return d0 === null && c0 === null ? undefined : fail(o, `Satır ${row}: tarih okunamadı (${ds.slice(0, 20)})`); if (map.no !== undefined && ns === '' && p !== date) no = ''; date = p; }
    if (ns !== '') no = ns.slice(0, 40);
    if (d0 === null && c0 === null) return; // fiş başlığı ya da açıklama satırı
    if (d0 === 'bad' || c0 === 'bad') return fail(o, `Satır ${row}: tutar okunamadı`);
    if (!CODE_RE.test(code)) return fail(o, `Satır ${row}: hesap kodu okunamadı (${raw.slice(0, 30) || 'boş'})`);
    if (date === '') return fail(o, `Satır ${row}: tarih boş`);
    if (map.no !== undefined && no === '') return fail(o, `Satır ${row}: fiş numarası boş`);
    const cur = foreign(r, map); if (cur) return fail(o, `Satır ${row}: para birimi ${cur}; tutarlar avro olmalı`);
    let d = d0 ?? 0, c = c0 ?? 0; if (d < 0 || c < 0) { red++; const x = d - c; d = Math.max(x, 0); c = Math.max(-x, 0); }
    const nm = text(r, map, 'name').slice(0, 120); if (nm) o.names[code] ??= nm;
    if (d === 0 && c === 0) return;
    const key = `${date}|${no}`; // aynı fişin satırları dosyada ayrı yerde olsa da birleşir
    let v = by.get(key); if (!v) { v = { row, date, no, desc: '', lines: [], total: 0 }; by.set(key, v); }
    v.desc ||= text(r, map, 'desc').slice(0, 160);
    if (d) v.lines.push({ code, debit: d, credit: 0 }); if (c) v.lines.push({ code, debit: 0, credit: c });
  });
  for (const v of by.values()) {
    const d = v.lines.reduce((s, l) => s + l.debit, 0), c = v.lines.reduce((s, l) => s + l.credit, 0);
    if (d !== c) fail(o, `Satır ${v.row}: ${v.no ? `fiş ${v.no}` : `${v.date} günü`} dengesiz: borç ${eur(d)}, alacak ${eur(c)}`); v.total = d;
  }
  if (o.errors.length) return o;
  o.vouchers = [...by.values()].map((v, i) => ({ v, i })).sort((a, b) => (a.v.date < b.v.date ? -1 : a.v.date > b.v.date ? 1 : a.i - b.i)).map((x) => x.v);
  if (!o.vouchers.length) { fail(o, 'Dosyada fiş bulunamadı'); return o; }
  o.from = (o.vouchers[0] as Voucher).date; o.to = (o.vouchers.at(-1) as Voucher).date; o.total = o.vouchers.reduce((s, v) => s + v.total, 0);
  if (red) o.warnings.push(`${red} eksi tutarlı satır karşı tarafa geçirildi (kırmızı kayıt).`);
  if (map.no === undefined) o.warnings.push('Fiş numarası sütunu yok; her günün satırları tek fiş sayıldı.');
  const cl = o.vouchers.filter((v) => CLOSING_WORD.test(normalizeName(v.desc))); if (cl.length) o.warnings.push(`Kapanış fişine benzeyen ${cl.length} fiş var (${cl.slice(0, 3).map((v) => v.no || v.date).join(', ')}). Bilanço hesaplarını da kapatıyorsa dosyadan çıkarın.`);
  return o;
}

// ---- Müşteri ve satıcı bakiyeleri ----
export interface PartyRow { row: number; key: string; name: string; taxId: string; docNo: string; date: string; amount: number }
export interface Parties extends Raw { rows: PartyRow[]; total: number; people: number }
export function parseParties(t: Table, offset: number, map: M, f: Fmt, direction: 'in' | 'out', cutoff: string): Parties {
  const o: Parties = { ...newRaw(t), rows: [], total: 0, people: 0 }; const pair = map.debit !== undefined && map.credit !== undefined, seen = new Set<string>();
  if (map.amount === undefined && !pair) { fail(o, 'Kalan tutar sütununu (ya da borç ve alacak bakiyesini) seçin'); return o; }
  let control: { row: number; v: number } | null = null, undated = 0;
  t.rows.forEach((r, i) => {
    const row = offset + i + 1, name = text(r, map, 'name').slice(0, 200), taxId = text(r, map, 'taxId').slice(0, 40), v = (map.amount !== undefined ? ['amount'] : ['debit', 'credit']).map((k) => cents(cell(r, map, k), f));
    if (v.includes('bad')) return isTotal(name) ? undefined : fail(o, `Satır ${row}: tutar okunamadı`);
    const net = map.amount !== undefined ? (v[0] as number | null) ?? 0 : (((v[0] as number | null) ?? 0) - ((v[1] as number | null) ?? 0)) * (direction === 'in' ? 1 : -1);
    if (isTotal(name || r.map((c) => c.s).find((s) => s !== '') || '')) { if (v.some((x) => x !== null)) control = { row, v: net }; return; }
    if (net === 0) return;
    if (normalizeName(name) === '') return fail(o, `Satır ${row}: ünvan boş`);
    const cur = foreign(r, map); if (cur) return fail(o, `Satır ${row}: para birimi ${cur}; avro karşılığını yazın`);
    const ds = text(r, map, 'date'); let date = cutoff; if (ds === '') undated++; else { const p = parseBankDate(ds); if (p === null) return fail(o, `Satır ${row}: tarih okunamadı (${ds.slice(0, 20)})`); if (p > cutoff) return fail(o, `Satır ${row}: tarih geçiş tarihinden sonra`); date = p; }
    const key = supplierKey(taxId, name), docNo = text(r, map, 'docNo').slice(0, 40), dn = normalizeInvoiceNo(docNo); if (dn) { const k = `${key}|${dn}`; if (seen.has(k)) return fail(o, `Satır ${row}: ${docNo} numaralı fatura aynı kişide ikinci kez geçiyor`); seen.add(k); }
    o.rows.push({ row, key, name, taxId, docNo, date, amount: net }); o.total += net;
  });
  if (o.errors.length) return o;
  if (!o.rows.length) { fail(o, 'Dosyada bakiyesi olan kişi bulunamadı'); return o; }
  if (control && (control as { v: number }).v !== o.total) fail(o, `Satır ${(control as { row: number }).row}: dosyadaki toplam (${eur((control as { v: number }).v)}), satırların toplamına (${eur(o.total)}) eşit değil`);
  o.people = new Set(o.rows.map((r) => r.key)).size; const noId = new Set(o.rows.filter((r) => normalizeId(r.taxId) === '').map((r) => r.key)).size, minus = o.rows.filter((r) => r.amount < 0).length;
  if (noId) o.warnings.push(`${noId} kişinin vergi numarası yok; yeni faturada vergi numarası yazılırsa ayrı bir cari olur.`);
  if (undated) o.warnings.push(`${undated} satırda fatura tarihi yok; yaşı geçiş tarihinden sayılır.`);
  if (minus) o.warnings.push(`${minus} satır eksi: avans ya da fazla ödeme sayılır.`);
  return o;
}

// ---- Demirbaş ----
export interface AssetRowIn { row: number; name: string; code: string; inUse: string; cost: number; accum: number; years: number | null }
export function parseAssets(t: Table, offset: number, map: M, f: Fmt, cutoff: string): Raw & { rows: AssetRowIn[]; cost: number; accum: number } {
  const o = { ...newRaw(t), rows: [] as AssetRowIn[], cost: 0, accum: 0 };
  t.rows.forEach((r, i) => {
    const row = offset + i + 1, name = text(r, map, 'name').slice(0, 200), cost = cents(cell(r, map, 'cost'), f), a0 = cents(cell(r, map, 'accum'), f);
    if (isTotal(name || r.map((c) => c.s).find((s) => s !== '') || '') || (cost === null && a0 === null)) return;
    if (cost === 'bad' || a0 === 'bad') return fail(o, `Satır ${row}: tutar okunamadı`);
    const accum = Math.abs(a0 ?? 0); if (name === '') return fail(o, `Satır ${row}: demirbaşın adı boş`);
    if (cost === null || cost <= 0) return fail(o, `Satır ${row}: maliyet sıfırdan büyük olmalı`); if (accum > cost) return fail(o, `Satır ${row}: birikmiş amortisman maliyetten büyük`);
    const inUse = parseBankDate(text(r, map, 'inUse')); if (inUse === null) return fail(o, `Satır ${row}: tarih okunamadı (${text(r, map, 'inUse').slice(0, 20) || 'boş'})`); if (inUse > cutoff) return fail(o, `Satır ${row}: tarih geçiş tarihinden sonra`);
    const ys = text(r, map, 'years').replace(/[.,]0+$/, ''), years = ys === '' ? null : Number(ys); if (years !== null && (!Number.isInteger(years) || years < 1 || years > 100)) return fail(o, `Satır ${row}: süre okunamadı`);
    o.rows.push({ row, name, code: cleanCode(text(r, map, 'code')), inUse, cost, accum, years }); o.cost += cost; o.accum += accum;
  });
  if (!o.errors.length && !o.rows.length) fail(o, 'Dosyada demirbaş bulunamadı');
  return o;
}

// ---- Çalışan ----
export interface EmployeeRowIn { row: number; firstName: string; lastName: string; personalNo: string; birthDate: string; startDate: string; endDate: string | null; gross: number; hours: number }
/** Doğum tarihi 1990'dan önce olabilir; genel tarih denetimi 1990'dan başlar. */
function birth(s: string): string | null {
  const m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(s.trim()), n = m ? null : /^(\d{1,2})[./-](\d{1,2})[./-](\d{4})/.exec(s.trim()); if (!m && !n) return null;
  const [y, mo, d] = (m ? [m[1], m[2], m[3]] : [n?.[3], n?.[2], n?.[1]]).map(Number) as [number, number, number]; const x = new Date(Date.UTC(y, mo - 1, d));
  return y >= 1920 && x.getUTCMonth() === mo - 1 && x.getUTCDate() === d ? x.toISOString().slice(0, 10) : null;
}
export function parseEmployees(t: Table, offset: number, map: M, f: Fmt): Raw & { rows: EmployeeRowIn[]; total: number } {
  const o = { ...newRaw(t), rows: [] as EmployeeRowIn[], total: 0 }, seen = new Set<string>(); let split = 0, noHours = 0;
  if (map.fullName === undefined && (map.firstName === undefined || map.lastName === undefined)) { fail(o, 'Ad ve soyad sütunlarını seçin'); return o; }
  t.rows.forEach((r, i) => {
    const row = offset + i + 1, pn = text(r, map, 'personalNo').replace(/\s/g, ''), full = text(r, map, 'fullName'), gross = cents(cell(r, map, 'gross'), f);
    if (pn === '' && (gross === null || isTotal(full || text(r, map, 'firstName') || r.map((c) => c.s).find((s) => s !== '') || ''))) return;
    let first = text(r, map, 'firstName'), lastN = text(r, map, 'lastName'); if (!first || !lastN) { const k = full.lastIndexOf(' '); if (k < 1) return fail(o, `Satır ${row}: ad ve soyad ayrılamadı`); first = full.slice(0, k); lastN = full.slice(k + 1); split++; }
    if (!/^\d{10}$/.test(pn)) return fail(o, `Satır ${row}: kişisel numara 10 rakam olmalı`); if (seen.has(pn)) return fail(o, `Satır ${row}: kişisel numara dosyada ikinci kez geçiyor`); seen.add(pn);
    if (gross === 'bad' || gross === null || gross <= 0) return fail(o, `Satır ${row}: brüt ücret okunamadı`);
    const b = birth(text(r, map, 'birthDate')), s = parseBankDate(text(r, map, 'startDate')), es = text(r, map, 'endDate'), e = es === '' ? null : parseBankDate(es);
    if (b === null) return fail(o, `Satır ${row}: doğum tarihi okunamadı`); if (s === null) return fail(o, `Satır ${row}: işe giriş tarihi okunamadı`); if (es !== '' && e === null) return fail(o, `Satır ${row}: işten çıkış tarihi okunamadı`);
    const hs = text(r, map, 'hours').replace(/[.,]0+$/, ''); if (hs === '') noHours++; const hours = hs === '' ? 40 : Number(hs); if (!Number.isInteger(hours) || hours < 1 || hours > 48) return fail(o, `Satır ${row}: haftalık saat 1–48 olmalı`);
    o.rows.push({ row, firstName: first, lastName: lastN, personalNo: pn, birthDate: b, startDate: s, endDate: e, gross, hours }); o.total += gross;
  });
  if (o.errors.length) return o; if (!o.rows.length) { fail(o, 'Dosyada çalışan bulunamadı'); return o; }
  if (split) o.warnings.push(`${split} kişinin adı ve soyadı son sözcükten ayrıldı; listeyi kontrol edin.`);
  if (noHours) o.warnings.push(`${noHours} kişide haftalık saat yok; 40 yazılacak.`);
  o.warnings.push('Hepsi ana iş yeri, emeklilik katkılı ve vergiye tabi sayılacak; farklı olanı Bordro bölümünden düzeltin.');
  return o;
}

// ---- Hesap önerisi ----
export type Target = string; // Defteri hesap kodu ("1200") ya da "new:asset"
const WORDS: Array<[RegExp, Target]> = [
  [/\b(amortiz\w* (i |e )?(te )?akumul\w*|zhvleres\w* (i |e )?akumul\w*|birikmis amortisman\w*|accumulated depreciation)\b/, '1590'],
  [/\b(tvsh|kdv|vat|pdv)\b.*\b(zbrit\w*|blerj\w*|indirilecek|indirilebilir|input|ulazn\w*|kreditues\w*)\b|\b(indirilecek|input) (tvsh|kdv|vat)\b/, '1810'],
  [/\b(tvsh|kdv|vat|pdv)\b.*\b(llogaritur|shitj\w*|hesaplanan|output|izlazn\w*)\b|\b(hesaplanan|output) (tvsh|kdv|vat)\b/, '2210'],
  [/\b(avans\w*|parapagim\w*|advance\w*)\b/, ''], // yönü belli değil; öneri yok
  [/\b(shpenzim\w*|gider\w*|expense\w*|kosto\w*|cost|costs|trosk\w*)\b/, 'new:expense'],
  [/\b(te hyra\w*|te ardhura\w*|gelir\w*|revenue\w*|income|satislar|shitje\w*|sales|prihod\w*)\b/, 'new:income'],
  [/\b(furnitor\w*|satici\w*|te pagueshme|payable\w*|suppliers?|dobavljac\w*)\b/, '2010'],
  [/\b(bleres\w*|klient\w*|musteri\w*|alicilar|te arketueshme|receivable\w*|customers?|kupc\w*)\b/, '1200'],
  [/\b(arka|kesh\w*|kasa|cash|blagajna)\b/, '1010'], [/\b(banka\w*|bankat|bank|bankare)\b/, '1020'],
  [/\b(kapital\w*|ekuitet\w*|sermaye\w*|ozkaynak\w*|equity|fitim\w* (i |e |te )?(mbajtur\w*|bartur\w*)|gecmis yil\w*)\b/, 'new:equity'],
];
const SIDE: Record<string, 1 | -1> = { '1010': 1, '1020': 1, '1200': 1, '1810': 1, '1590': -1, '2010': -1, '2210': -1, 'new:income': -1, 'new:expense': 1 };
/** Ad ve bakiye yönünden öneri; yön çelişirse öneri yok. Birden çok kasa/banka hesabı kendi koduyla ayrı kalır. */
export function suggest(name: string, net: number | null, count: number): Target {
  const hit = WORDS.find(([re]) => re.test(normalizeName(name))); if (!hit || hit[1] === '') return '';
  const s = SIDE[hit[1]]; if (s !== undefined && net !== null && net * s < 0) return '';
  return count > 1 && (hit[1] === '1010' || hit[1] === '1020') ? 'new:asset' : hit[1];
}
