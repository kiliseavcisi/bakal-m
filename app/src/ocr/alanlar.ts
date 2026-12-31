// Saf (yan etkisiz) alan seçici: konumlu yazı parçaları → ALAN ÖNERİLERİ (docs/OKUMA_MOTORU_V1.md §2, adım 6-8). Bulunamayan alan boş kalır, uydurulmaz.
import { isValidDate } from '../core/dates.ts';
import { formatCents, parseMoney } from '../core/money.ts';
import type { ExtractedField } from './index.ts';

/** Yazı parçası. Konum yoksa her parça ayrı satır sayılır. */
export interface Part { text: string; conf: number; x?: number; y?: number; w?: number; h?: number; ang?: number }
/** Belgenin yüklendiği firma: numarası ve adı satıcı olarak ÖNERİLMEZ. */
export interface Own { taxId?: string | null; name?: string | null; hint?: string } // hint 'z': telefondan Z raporu diye gönderildi
interface Cell { text: string; f: string; conf: number; x: number; y: number; w: number; h: number; row: number }
interface Money { cents: number; conf: number; cell: Cell; x: number; label: string; head: string; pct: number | null }

export const fold = (s: string): string => s.replace(/[ıİ]/g, 'i').replace(/[đĐ]/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// Etiketler sq / tr / sr / en. Hepsi `fold` sonrası metinde aranır.
const BUYER = /\b(bler[ea]si|bleres|klient[i]?|konsumatori|pranuesi|marresi|buyer|bill(ed)? to|customer|client|sold to|ship to|sayin|alici|musteri|kupac|primalac|per:)/;
const SELLER = /\b(shitesi|furnitori|furnizuesi|leshuesi|seller|supplier|vendor|satici|prodavac|dobavljac)\b/;
const VATNO = /\b(n(umri|r)?\.? ?(i )?tvsh|ntvsh|pdv br|tvsh nr)/;
const TAXNO = /(\b(?:nui|nrf|nf|nipt|pib|vkn)(?![a-z])|fiskal(?!e? nr)|fiscal|\bvat ?(id|no|nr|reg)|\btax ?(id|no)|vergi ?(no|kimlik)|nr\.? ?unik|numri unik|identifikues|nr\.? ?(i )?biznesi)/;
const DUE = /(afati|skad|due|valuta|vade|rok |dospec|pages|dorezim|delivery|son odeme|isporuk)/;
const DATE = /\b(data|date|datum|tarih|tarihi|dt)\b/;
const VAT = /\b(tvsh|tvs|vat|kdv|pdv|ddv)\b/;
const EXCL = /(\b(pa|without|excl\w*|haric|bez) ?\.? ?(tvsh|vat|kdv|pdv)\b|\bneto\b|\bnet\b|nentotal|subtotal|sub total|ara toplam|osnovic|\bbaza\b|matrah|tatueshme|taxable)/;
const INCL = /(\b(me|with|incl\w*|dahil|sa) ?\.? ?(tvsh|vat|kdv|pdv)\b|kdv dahil|\bbruto\b)/;
const STRONG = /(per pagese|per t[ei] paguar|total due|amount due|grand total|genel toplam|odenecek|gjithsej|za uplatu|za placanje|totali? eur|total payable)/;
const TOTAL = /(\btotal[i]?\b|\btotale\b|\bshuma\b|\btoplam\b|\bukupno\b)/;
const PAID = /(\bkesh\b|\bcash\b|kusur|kthim|\bchange\b|nakit|para ustu|gotovina|kartel|\bcard\b|kredi kart|paguar me|zbritj|discount|iskonto|rabat|avans|mbetj|borxh)/;
const NOLABEL = /(?:kupon(?:it?)? ?fiskal ?(?:nr|no)?|(?:nr|no|numri|numer)\.? ?(?:i |e )?(?:fatur\w*|kuponi\w*|dokument\w*)|fatur\w*(?: ?\/ ?\w+)* ?(?:tatimore|shitje\w*)? ?(?:nr|no|numri|numarasi)?|invoice ?(?:no|nr|number|#)?|(?:racun|faktura) ?(?:br|broj)?|belge no|fis no)\s*[.:#-]*\s*/g;
const LEGAL = /(sh\.? ?p\.? ?k|\bshpk\b|l\.? ?l\.? ?c\b|\bb\.? ?i\.?$|\bn\.? ?t\.? ?p\b|\bn\.? ?t\.? ?sh\b|\bn\.? ?p\.? ?t\b|sh\.? ?a\.?$|\bd\.? ?o\.? ?o\b|\bltd\b|\bgmbh\b|a\.? ?s\.?$|ltd\.? ?sti)/;
const NOTNAME = /(fatur|invoice|racun|faktura|kupon|\bnui\b|\bnrf\b|\bpib\b|\btel\b|telefon|www|@|\bdata\b|\bdate\b|datum|tarih|\brr\b|rruga|adres|\bnr\b|total|shuma|tvsh|\bvat\b|\bkdv\b|\bpdv\b|pershkrim|description|sasia|cmimi|fiskal|vergi|banka|iban|llogari|faqja|page|euro?\b|artikull|kodi|njesia|\borigjinal|kopje)/;

const squash = (s: string): string => s.replace(/[\s.]/g, '');
const MONEY_RE = /(?<![\d.,/-])-?(\d{1,3}(?:[.,' ]\d{3})+[.,]\d{2}|\d+[.,]\d{2})(?![\d%]|[.,/-]\d| ?%)/g;
/** Kuruşu yazılı tutarlar. Okumada karışan binlik ayraçları ("1.092.87") düzeltilir; "1,234" gibi belirsiz tutar alınmaz. */
export function moneyCandidates(text: string): Array<{ cents: number; raw: string; at: number }> {
  const out: Array<{ cents: number; raw: string; at: number }> = [];
  for (const m of text.matchAll(MONEY_RE)) {
    const raw = m[1] as string, digits = raw.replace(/\D/g, ''), r = parseMoney(`${digits.slice(0, -2)}.${digits.slice(-2)}`, 'us');
    if (r.ok) out.push({ cents: r.cents, raw, at: m.index });
  }
  return out;
}

const MONTHS: Array<[RegExp, number]> = [[/^(jan|oca|sij)/, 1], [/^(shk|feb|sub)/, 2], [/^mar/, 3], [/^(pri|apr|nis)/, 4], [/^(maj|may)/, 5], [/^(qer|jun|haz)/, 6], [/^(kor|jul|tem)/, 7], [/^(gus|aug|agu|avg)/, 8], [/^(sht|sep|eyl)/, 9], [/^(tet|oct|okt|eki)/, 10], [/^(nen|nov|kas)/, 11], [/^(dhj|dec|ara)/, 12]];
export function dates(text: string, now = new Date()): Array<{ iso: string; at: number }> {
  const out: Array<{ iso: string; at: number }> = [], max = `${now.getUTCFullYear() + 1}-12-31`;
  const add = (y: number, m: number, d: number, at: number): void => { const iso = `${y < 100 ? 2000 + y : y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`; if (isValidDate(iso) && iso >= '2015-01-01' && iso <= max) out.push({ iso, at }); };
  for (const m of text.matchAll(/(?<!\d)(20\d{2}) ?[-./] ?(\d{1,2}) ?[-./] ?(\d{1,2})(?!\d)/g)) add(Number(m[1]), Number(m[2]), Number(m[3]), m.index);
  for (const m of text.matchAll(/(?<![\d./-])(\d{1,2}) ?[-./,] ?(\d{1,2}) ?[-./,] ?(20\d{2}(?=\d\d:\d\d)|(?:20\d{2}|\d{2})(?![\d/-]|[.,]\d))/g)) add(Number(m[3]), Number(m[2]), Number(m[1]), m.index);
  for (const m of fold(text).matchAll(/(?<!\d)(\d{1,2})[. ]+([a-z]{3,10})[., ]+(20\d{2})(?!\d)/g)) { const k = MONTHS.find(([r]) => r.test(m[2] as string)); if (k) add(Number(m[3]), k[1], Number(m[1]), m.index); }
  return out;
}

/** Sayfa eğimini (perspektif dahil) yazı açılarından çıkarıp satırları yatay hizaya getirir, sonra satırlara böler. */
export function layout(parts: Part[]): Cell[] {
  const cells: Cell[] = parts.filter((p) => p.text.trim()).map((p, i) => ({ text: p.text.trim(), f: fold(p.text.trim()), conf: p.conf, x: p.x ?? 0, y: p.y ?? i * 30, w: p.w ?? p.text.length * 10, h: p.h ?? 20, row: 0 }));
  const src = parts.filter((p) => p.text.trim()); const use = src.map((p, i) => ({ c: cells[i] as Cell, s: Math.tan(p.ang ?? 0) })).filter((u) => u.c.w > 4 * u.c.h);
  if (use.length >= 3) {
    // eğim = a + b·x + c·y ; genişlikle ağırlıklı en küçük kareler, aykırılar bir kez atılır
    const S = Math.max(...cells.map((c) => c.x + c.w), 1); let set = use, k = [0, 0, 0];
    for (let pass = 0; pass < 2; pass++) {
      const M = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
      for (const u of set) { const v = [1, (u.c.x + u.c.w / 2) / S, (u.c.y + u.c.h / 2) / S], q = u.c.w; for (let i = 0; i < 3; i++) { for (let j = 0; j < 3; j++) (M[i] as number[])[j] = ((M[i] as number[])[j] as number) + q * (v[i] as number) * (v[j] as number); (M[i] as number[])[3] = ((M[i] as number[])[3] as number) + q * (v[i] as number) * u.s; } }
      const tr = (M[0] as number[])[0] as number; for (let i = 1; i < 3; i++) (M[i] as number[])[i] = ((M[i] as number[])[i] as number) + tr * 0.01; k = solve3(M);
      const e = (u: { c: Cell; s: number }): number => Math.abs(u.s - (k[0] as number) - (k[1] as number) * (u.c.x + u.c.w / 2) / S - (k[2] as number) * (u.c.y + u.c.h / 2) / S);
      const med = set.map(e).sort((a, b) => a - b)[set.length >> 1] as number; const keep = set.filter((u) => e(u) <= 3 * med + 0.004); if (keep.length < 3) break; set = keep;
    }
    // Yerel eğim: yakın yazıların açısı (buruşuk, dalgalı kâğıt); uzakta genel eğim geçerli. Her hücre bu alan boyunca sayfa ortasına taşınır.
    const lh = cells.map((c) => c.h).sort((p, q) => p - q)[cells.length >> 1] as number, src2 = use.map((u) => ({ x: u.c.x + u.c.w / 2, y: u.c.y + u.c.h / 2, s: u.s, w: u.c.w / S }));
    const slope = (x: number, y: number): number => {
      const g = (k[0] as number) + (k[1] as number) * x / S + (k[2] as number) * y / S; let a = 0.05 * g, b = 0.05;
      for (const q of src2) { const dy = (q.y - y) / (3 * lh), dx = (q.x - x) / (0.2 * S), e = dx * dx + dy * dy; if (e < 9) { const f = q.w * Math.exp(-e / 2); a += f * Math.max(g - 0.12, Math.min(g + 0.12, q.s)); b += f; } }
      return a / b;
    };
    const mid = S / 2, moved = cells.map((c) => { let x = c.x + c.w / 2, y = c.y + c.h / 2; const st = (mid - x) / 16; for (let i = 0; i < 16; i++) { y += st * slope(x + st / 2, y); x += st; } return y - c.h / 2; });
    cells.forEach((c, i) => { c.y = moved[i] as number; });
  }
  cells.sort((a, b) => a.y + a.h / 2 - b.y - b.h / 2); let row = -1, cy = 0, n = 0, hh = 0;
  for (const c of cells) { const m = c.y + c.h / 2; if (row < 0 || m - cy > 0.5 * Math.min(hh, c.h)) { row++; cy = m; n = 1; hh = c.h; } else { cy = (cy * n + m) / (n + 1); hh = (hh * n + c.h) / (n + 1); n++; } c.row = row; }
  // Bölünmüş kelimeler: bitişik parçalar birleşir ("SHPRESA" + "TEKSTIL"); kesim yerinde iki kez okunan karakter bir kez alınır.
  const out: Cell[] = [];
  for (const c of cells.sort((a, b) => a.row - b.row || a.x - b.x)) {
    const p = out.at(-1), gap = p ? c.x - p.x - p.w : 0, h = p ? Math.min(p.h, c.h) : 0;
    if (p && p.row === c.row && gap < 0.45 * h && gap > -1.5 * h && Math.max(p.h, c.h) < 1.5 * h && !(moneyCandidates(p.text).length && moneyCandidates(c.text).length)) { const cut = gap < -0.25 * h && p.text.at(-1) === c.text[0]; p.text = cut ? p.text + c.text.slice(1) : `${p.text} ${c.text}`; p.f = fold(p.text); p.conf = Math.min(p.conf, c.conf); p.w = Math.max(p.w, c.x + c.w - p.x); } else out.push(c);
  }
  return out;
}
function solve3(M: number[][]): number[] {
  const at = (i: number, j: number): number => (M[i] as number[])[j] as number;
  for (let i = 0; i < 3; i++) { if (Math.abs(at(i, i)) < 1e-9) return [0, 0, 0]; for (let j = 0; j < 3; j++) if (j !== i) { const r = at(j, i) / at(i, i); for (let c = i; c < 4; c++) (M[j] as number[])[c] = at(j, c) - r * at(i, c); } }
  return [0, 1, 2].map((i) => at(i, 3) / at(i, i));
}

const overlap = (a: Cell, x0: number, x1: number): number => Math.min(a.x + a.w, x1) - Math.max(a.x, x0);
type Kind = 'net' | 'vat' | 'total' | 'paid' | '';
/** Etiketin türü ve gücü. Sıra önemli: "TOTALI PA TVSH" KDV'sizdir, "me TVSH" toplamdır. */
export function kind(label: string): [Kind, number] {
  if (!label) return ['', 0]; if (PAID.test(label)) return ['paid', 3]; if (EXCL.test(label)) return ['net', 3]; if (INCL.test(label)) return ['total', 4];
  if (VAT.test(label)) return ['vat', 3]; if (STRONG.test(label)) return ['total', 5]; if (TOTAL.test(label)) return ['total', 3]; return ['', 0];
}

export function parseInvoiceFields(parts: Part[], own: Own = {}, now = new Date()): Record<string, ExtractedField> {
  const cells = layout(parts), F: Record<string, ExtractedField> = {}; if (!cells.length) return F;
  const rows: Cell[][] = []; for (const c of cells) (rows[c.row] ??= []).push(c);
  const lh = cells.map((c) => c.h).sort((a, b) => a - b)[cells.length >> 1] as number, bottom = Math.max(...cells.map((c) => c.y + c.h));
  const put = (k: string, value: string, conf: number, c: Cell | undefined, extra: Partial<ExtractedField> = {}): void => { F[k] = { value, confidence: Math.max(0, Math.min(1, conf)), ...(c ? { source: c.text.slice(0, 200) } : {}), ...extra }; };
  const above = (c: Cell, x0: number, x1: number, lines: number): Cell | undefined => { for (let r = c.row - 1; r >= Math.max(0, c.row - lines); r--) { const q = (rows[r] ?? []).filter((o) => overlap(o, x0, x1) > 0).sort((a, b) => overlap(b, x0, x1) - overlap(a, x0, x1))[0]; if (q) return q; } return undefined; };

  // ---- Tutarlar ----
  const money: Money[] = []; const header = new Map<number, Cell[]>(); // sütun başlığı satırları
  for (const [r, row] of rows.entries()) if (row.filter((c) => /(sasia|cmimi|vlera|shuma|qty|price|amount|miktar|fiyat|tutar|kolicina|cena|iznos|tvsh|kdv|total|pershkrim|emertim|artikull|naziv|description)/.test(c.f) && !/\d{3}/.test(c.f)).length >= 3) header.set(r, row);
  for (const [r, row] of rows.entries()) {
    let label = '', used = false; // kullanılmış etikete yeni yazı eklenmez
    for (const c of row) {
      let end = 0;
      for (const m of moneyCandidates(c.text)) {
        const inner = c.f.slice(end, m.at), own2 = /[a-z]{2}/.test(inner) ? inner : ''; if (own2) label = own2;
        const x = c.x + c.w * (m.at + m.raw.length / 2) / c.text.length, hr = [...header.keys()].filter((k) => k < r).at(-1), half = c.w * m.raw.length / c.text.length / 2;
        const head = hr === undefined ? undefined : (header.get(hr) as Cell[]).map((q) => [q, Math.max(overlap(q, x - half, x + half), 0) - Math.abs(q.x + q.w / 2 - x) * 0.05] as const).sort((a, b) => b[1] - a[1])[0]?.[0];
        const pct = /(\d{1,2}) ?%|% ?(\d{1,2})/.exec(label); money.push({ cents: m.cents, conf: c.conf, cell: c, x, label, head: head?.f ?? '', pct: pct ? Number(pct[1] ?? pct[2]) : null }); end = m.at + m.raw.length; used = true;
      }
      const wrap = end === 0 && kind(c.f)[0] === 'total' ? (rows[r + 1] ?? []).find((o) => overlap(o, c.x, c.x + c.w) > 0 && VAT.test(o.f) && o.text.length < 12) : undefined; // iki satıra bölünmüş etiket: "Totali pa / TVSH"
      const cf = wrap && !(rows[r + 1] ?? []).some((o) => moneyCandidates(o.text).length) ? `${c.f} ${wrap.f}` : c.f;
      if (end === 0 && /[a-z]{2}/.test(c.f)) { label = !used && (/(\d{1,2}) ?%/.test(label) || TOTAL.test(label) || EXCL.test(label)) && c.w < 3 * lh ? `${label} ${cf}` : cf; used = false; } else if (end === 0 && /\d ?%|% ?\d/.test(c.text)) label += ` ${c.f}`;
    }
  }
  const cls = money.map((m): [Kind, number] => {
    const k = kind(m.label), sib = money.filter((o) => o.cell.row === m.cell.row).length;
    if (sib >= 2 && m.head && (k[0] === 'total' || k[0] === '') && money.some((o) => o !== m && o.cell.row === m.cell.row && o.label === m.label)) { const g = kind(m.head); return k[0] === 'total' && g[0] ? [g[0], g[1] + 2] : ['', 0]; }
    return k;
  });
  const table = [...header.keys()].at(-1) ?? -1, last = Math.max(0, ...money.map((m) => m.cell.row));
  type Cand = { cents: number; conf: number; m: Money; score: number };
  const cands = (want: Kind): Cand[] => money.map((m, i) => { const [k, s] = cls[i] as [Kind, number]; return { cents: m.cents, conf: m.conf, m, score: k === want ? s : k === '' ? 0 : -3 }; }).filter((c) => (c.score >= 0 || (want !== 'net' && c.cents > 500)) && c.cents > 0);
  const T = cands('total'), N = cands('net'), V = cands('vat');
  const vl = V.filter((v) => v.score > 0); // iki oranlı fatura: KDV satırlarının toplamı
  for (let i = 0; i < vl.length; i++) for (let j = i + 1; j < vl.length; j++) { const a = vl[i] as Cand, b = vl[j] as Cand; if (a.m.pct !== b.m.pct && a.m.pct && b.m.pct) V.push({ cents: a.cents + b.cents, conf: Math.min(a.conf, b.conf), m: a.m, score: 4 }); }
  const biggest = Math.max(0, ...T.map((t) => t.cents));
  const rate = (net: number, vat: number, tol = 1): number => { for (const p of [18, 8]) if (Math.abs(net * p / 100 - vat) <= tol + 0.5) return 3; const r = vat / net; return r > 0.0799 && r < 0.1801 ? 1 : -6; };
  let best: { n?: Cand; v?: Cand; t?: Cand; s: number; ok: boolean } | null = null;
  const consider = (c: NonNullable<typeof best>): void => { if (!best || c.s > best.s + 1e-9) best = c; };
  const byNet = new Map<number, Cand[]>(); for (const n of N) byNet.set(n.cents, [...(byNet.get(n.cents) ?? []), n]);
  for (const t of T) {
    const base = t.score + (t.cents === biggest ? 2 : 0) + (last ? t.m.cell.row / last : 0) + (table >= 0 && t.m.cell.row <= table ? -4 : 0);
    if (t.score > 0) consider({ t, s: base, ok: false });
    for (const v of V) {
      if (v.cents >= t.cents || v.m === t.m) continue; const near = -Math.min(3, Math.abs(v.m.cell.row - t.m.cell.row) * 0.15);
      for (let e = -1; e <= 1; e++) for (const n of byNet.get(t.cents - v.cents + e) ?? []) { if (n.m === t.m || n.m === v.m) continue; const q = rate(n.cents, v.cents); if (q < 0 && n.score + v.score + t.score < 7) continue; if (v.score < 0 || t.score < 0) continue; consider({ n, v, t, s: base + n.score + v.score + 4 + q + near - Math.abs(e), ok: q > 0 }); }
      if (v.score <= 0 || t.score <= 0) { // etiketler kaymış olabilir: yalnız oran kuruşu kuruşuna tutuyorsa ve sarı işaretle
        if (v.cents > 500 && rate(t.cents - v.cents, v.cents, 0) === 3) consider({ v, t, s: base + v.score + 5 + near, ok: false }); continue;
      }
      const net = t.cents - v.cents, q = rate(net, v.cents, 1); consider({ v, t, s: base + v.score + q + near, ok: q === 3 });
    }
  }
  const pickd = best as { n?: Cand; v?: Cand; t?: Cand; ok: boolean } | null;
  if (pickd) {
    const { n, v, t, ok } = pickd, conf = (c: Cand): number => ok ? Math.max(0.75, Math.min(1, c.conf + 0.05)) : Math.min(c.conf, c.score > 2 && !v ? 0.55 : 0.4), sus = ok ? {} : { suspicious: true };
    if (t) put('total', formatCents(t.cents), conf(t), t.m.cell, sus); if (v) put('vat', formatCents(v.cents), conf(v), v.m.cell, sus);
    if (n) put('net', formatCents(n.cents), conf(n), n.m.cell, sus); else if (v && t) put('net', formatCents(t.cents - v.cents), ok ? 0.75 : 0.4, t.m.cell, { derived: true, ...sus });
    if (ok && v && t) { // oran dağılımı: yalnız belgede yazan matrahlar
      const net = t.cents - v.cents, a = Math.round((v.cents * 100 - 8 * net) / 10);
      if (rate(net, v.cents) === 1) { const hit = (want: number): Money | undefined => money.filter((m) => Math.abs(m.cents - want) <= 15).sort((p, q) => Math.abs(p.cents - want) - Math.abs(q.cents - want))[0]; const A = hit(a), B = hit(net - a); const a18 = A?.cents ?? (B ? net - B.cents : null); if (a18 !== null && a18 > 0 && a18 < net && Math.abs(Math.round(a18 * 18 / 100) + Math.round((net - a18) * 8 / 100) - v.cents) <= 2) { put('net18', formatCents(a18), 0.7, A?.cell ?? B?.cell); put('net8', formatCents(net - a18), 0.7, B?.cell ?? A?.cell); } }
    }
  }

  // ---- Taraflar ve vergi no ----
  const anchors = (re: RegExp): Cell[] => cells.filter((c) => re.test(c.f)); const buyers = anchors(BUYER), sellers = anchors(SELLER);
  /** Başlıktan c'ye uzaklık (satır yüksekliği cinsinden); c başlığın üstündeyse veya başka sütundaysa çok uzak. */
  const dist = (as: Cell[], c: Cell): number => Math.min(99, ...as.map((a) => { const dy = (c.y - a.y) / lh, col = Math.min(Math.abs(c.x - a.x), Math.max(0, -overlap(a, c.x, c.x + c.w))) / lh; if (dy < -0.7) return 99; if (dy < 0.7) return c.x + c.w * 0.5 < a.x ? 99 : Math.max(0, c.x - a.x - a.w) / lh * 0.2; return dy + Math.max(0, col - 1) * 1.5; }));
  const partyOf = (c: Cell): 'b' | 's' | '' => { const b = dist(buyers, c), s = dist(sellers, c); return b < 12 && b < s ? 'b' : s < 12 ? 's' : ''; };
  const ids: Array<{ v: string; c: Cell; at: Cell; p: string }> = []; const ownTax = own.taxId?.replace(/\D/g, '') || '-';
  const idIn = (s: string): string | null => { const m = /(?<![\d.,/])(\d(?: ?\d){7,12})(?![\d/]|[.,]\d)/.exec(s); const d = m?.[1]?.replace(/ /g, ''); return d && d.length >= 8 && d.length <= 13 ? d : null; };
  for (const c of cells) {
    let hits = [...c.f.matchAll(new RegExp(TAXNO.source, 'g'))].filter((m) => !VATNO.test(c.f.slice(Math.max(0, m.index - 3), m.index + 8))); if (!hits.length) continue;
    hits = hits.slice(-1); const h = hits[0] as RegExpMatchArray; const rest = c.text.slice((h.index ?? 0) + h[0].length); let v = idIn(rest.split(/(?=ntvsh|nr\.? ?tvsh)/i)[0] as string), at = c;
    if (!v && !/\d{4}/.test(rest)) { const row = rows[c.row] as Cell[], nx = row[row.indexOf(c) + 1]; if (nx && !/[a-z]{3}/.test(nx.f) && nx.x - c.x - c.w < 6 * lh) { v = idIn(nx.text); at = nx; } if (!v) for (let r = c.row + 1; r <= c.row + 2 && !v; r++) for (const o of rows[r] ?? []) if (overlap(o, c.x, c.x + c.w) > 0 && !/[a-z]{4}/.test(o.f) && (v = idIn(o.text))) { at = o; break; } }
    if (v) ids.push({ v, c, at, p: partyOf(at) || partyOf(c) });
  }
  const known = ids.filter((i) => i.v === ownTax); // firmanın kendi numarası görülen yer alıcı tarafıdır
  const cand = ids.filter((i) => i.v !== ownTax && !known.some((k) => k.c === i.c)); const sup = cand.find((i) => i.p === 's') ?? cand.find((i) => i.p === '');
  if (sup) put('supplierTaxId', sup.v, Math.min(sup.at.conf, sup.v.length === 9 ? 1 : 0.55), sup.at); else if (cand[0] && !known.length && !buyers.length) put('supplierTaxId', cand[0].v, 0.5, cand[0].at);

  // ---- Satıcı adı ----
  const ownName = own.name ? squash(fold(own.name)) : '-'; const firstMoney = money.length ? Math.min(...money.map((m) => m.cell.row)) : Infinity, stop = Math.min(firstMoney, ...header.keys()); let name: { t: string; c: Cell; s: number } | null = null;
  for (const c of cells) {
    let t = c.text; const tag = SELLER.exec(c.f); if (tag) t = t.slice(tag.index + tag[0].length).replace(/^[\s:/.\-–]*(seller|supplier|shitesi)?[\s:/.\-–]*/i, '');
    t = t.replace(/\s*[—–-]?\s*\b(FATUR\S*|INVOICE)\s*(TATIMORE|SHITJE)?\s*$/i, '').trim(); const f = fold(t); if ((f.match(/[a-z]/g)?.length ?? 0) < 3 || squash(f) === ownName) continue;
    const legal = LEGAL.test(f); if ((NOTNAME.test(f) && !legal) || BUYER.test(f) || (SELLER.test(f) && !tag) || moneyCandidates(t).length || dates(t, now).length) continue; if (c.row >= stop && !legal) continue;
    const p = partyOf(c); let s = (legal ? 4 : 0) + (p === 's' ? 5 - Math.min(4, dist(sellers, c)) * 0.5 : p === 'b' ? -8 : 0) + Math.min(3, (c.h / lh - 1) * 4) + 2 * (1 - c.y / bottom) + (c.row >= stop ? -6 : 0) + (/\d/.test(f) ? -1.5 : 0) + (tag && f ? 2 : 0) + (c.row <= 1 ? 1 : 0);
    if (sup) { const dy = (sup.c.y - c.y) / lh, dx = Math.max(0, -overlap(c, sup.c.x, sup.c.x + sup.c.w)) / lh; if (dy >= 0 && dy < 8 && dx < 6) s += 2.5 - dy * 0.2; }
    if (!name || s > name.s) name = { t, c, s };
  }
  if (name && name.s > 0) put('supplierName', name.t.replace(/^[\s:.,-]+|[\s:,-]+$/g, '').slice(0, 200), name.c.conf * (name.s >= 5 ? 0.95 : 0.55), name.c);

  // ---- Tarih ----
  const ds = cells.flatMap((c) => dates(c.text, now).map((d) => {
    const before = c.f.slice(0, d.at), prev = (rows[c.row] as Cell[]).filter((o) => o.x < c.x).at(-1), up = above(c, c.x, c.x + c.w, 2); let lab = /[a-z]{2}/.test(before) ? before.split(/\d{4}/).at(-1) as string : prev && /[a-z]{2}/.test(prev.f) && !dates(prev.text, now).length ? prev.f : ''; const uplab = up && !/\d{4}/.test(up.f) ? up.f : '';
    if (!DATE.test(lab) && !DUE.test(lab)) lab = DATE.test(uplab) || DUE.test(uplab) ? uplab : lab;
    return { ...d, c, s: (DUE.test(lab) ? -5 : DATE.test(lab) ? 4 : 0) + (1 - c.y / bottom) };
  })).sort((a, b) => b.s - a.s);
  const d0 = ds[0]; if (d0 && d0.s > -4) { const rival = ds.some((d) => d.iso !== d0.iso && d.s > d0.s - 2); put('date', d0.iso, d0.s >= 3.9 && !rival ? d0.c.conf : Math.min(0.55, d0.c.conf), d0.c); }

  // ---- Fatura no ----
  const NO = /^([a-z0-9][a-z0-9\-/.]{0,24})/i, taxes = new Set(ids.map((i) => i.v)); let no: { v: string; c: Cell; s: number } | null = null;
  const tryNo = (text: string, c: Cell, s: number): void => { const v = NO.exec(text.trim())?.[1]?.replace(/[.\-/]+$/, ''); if (!v || !/\d/.test(v) || dates(v, now).length || taxes.has(v) || /^\d+[.,]\d{2}$/.test(v) || /^(1|18|8|20\d\d)$/.test(v) && s < 5) return; if (!no || s > no.s) no = { v: v.toUpperCase(), c, s }; };
  for (const c of cells) {
    if (c.row > stop && !/kupon|fatur|invoice/.test(c.f)) continue; const row = rows[c.row] as Cell[], nx = row[row.indexOf(c) + 1];
    for (const m of c.f.matchAll(NOLABEL)) {
      const explicit = /\b(nr|no|numri|number|br|broj|numarasi|numer)\b|#/.test(m[0]) ? 6 : 4, rest = c.text.slice(m.index + m[0].length);
      if (rest.trim()) tryNo(rest, c, explicit); else { if (nx && !/[a-z]{4,}/.test(nx.f.replace(/^[a-z]+(?=[-\d])/, ''))) tryNo(nx.text, nx, explicit - 0.5); if (explicit === 6) for (let r = c.row + 1; r <= c.row + 2; r++) { const o = (rows[r] ?? []).filter((q) => overlap(q, c.x, c.x + c.w) > 0)[0]; if (o) { tryNo(o.text, o, 5); break; } } }
    }
  }
  if (no) { const x = no as { v: string; c: Cell; s: number }; put('invoiceNo', x.v, x.s >= 5 ? x.c.conf : Math.min(x.c.conf, 0.7), x.c); }
  return F;
}
