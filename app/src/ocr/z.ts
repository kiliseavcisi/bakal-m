// Saf (yan etkisiz) Z raporu okuyucusu: yazı parçaları → alan ÖNERİLERİ (docs/SATIS_VE_ATK_V5.md §2B). Bulunamayan alan boş kalır; sağlaması tutmayan işaretlenir.
import { splitGross } from '../core/vat.ts';
import { formatCents } from '../core/money.ts';
import { dates, fold, layout, moneyCandidates, parseInvoiceFields } from './alanlar.ts';
import type { Own, Part } from './alanlar.ts';
import type { ExtractedField } from './index.ts';

type Slot = 'net' | 'vat' | 'gross';
interface Val { c: number; conf: number; src: string }
type Trio = Partial<Record<Slot, Val>> & { letter?: boolean };
const HEAD_Z = /(raport\w* ?ditor ?(fiskal)? ?z?\b|raport\w* ?["']?z\b|\bz ?-? ?rapor|\bz ?report|gunluk (mali )?(z )?rapor|dnevni (fiskalni )?izvestaj|daily (fiscal|z) report|z ditor)/;
const HEAD_X = /(raport\w* ?["']?x\b|\bx ?-? ?rapor|\bx ?report|pa fshirje|raport\w* i nderm|presek stanja)/;
const CUMUL = /(kumulat|kumule|fiskalizim|progresiv|grand total|perpetual|memorj\w* fiskale totali|ukupno od)/;
const RESET = /(pef i fshir|norma|grupi|raport|ditor)/;
const RATE = /(?<![\d.,])(18|8|0)(?:[.,]00?)? ?%|% ?(18|8|0)(?:[.,]00?)?(?![\d.,]|\d)/;
const LETTER = /(?:\b(?:norma|grupi|gr|tatimi|tax|grup|shkalla)\.? ?|^)\(?([acde])\)?(?=$|[ :.)=-])/;
const CASHBOX = /(ne arke|ne kase|sirtar|drawer|depozit|terheqj|hyrje|dalje|in cash box|kasada)/;
const CASH = /(\bkesh\b|\bkeshi\b|\bcash\b|para (te|ne) gatshme|nakit|gotovina|te gatshme)/, CARD = /(kartel|\bcard\b|kredi kart|\bkart\b|kartica|\bpos\b)/;
const RETURN = /(kthim|refund|\breturn|\biade|storno|povrat)/, VOID = /(anulim|anuluar|\bvoid|iptal|zbritj|discount|numri i kuponave|nr\.? ?i kupon)/;
const TOTAL = /(total|gjithsej|qarkullim|bruto|toplam|ukupno|promet|ciro|shitje)/, VATW = /\b(tvsh|tvs|kdv|vat|pdv)\b/;
const slot = (f: string): Slot | null => (/\b(pa|without|excl\w*|haric|bez) ?\.? ?(e )?(tvsh|kdv|vat|pdv)/.test(f) ? 'net' : /(\b(me|with|incl\w*|dahil|sa) ?\.? ?(tvsh|kdv|vat|pdv)|dahil|bruto|gross)/.test(f) ? 'gross' : /\bnorma\b.*tvsh/.test(f) && !/(shuma|vlera) e? ?tvsh/.test(f) ? null : VATW.test(f) ? 'vat' : /\bneto?\b|matrah|\bbaza\b/.test(f) ? 'net' : null);
const near = (net: number, vat: number, r: number): boolean => Math.abs((net * r) / 100 - vat) <= Math.max(5, Math.abs(vat) / 100);

/** Başlıktan rapor türü: z, x ya da yok. X yazısı Z'den önce gelir: şüphede gün sonu sayılmaz. */
export function reportKind(rows: string[]): 'z' | 'x' | null { const h = rows.slice(0, 30); if (h.some((r) => HEAD_X.test(r))) return 'x'; return h.some((r) => HEAD_Z.test(r)) ? 'z' : null; }

export function parseZ(parts: Part[], now = new Date()): Record<string, ExtractedField> {
  const cells = layout(parts), F: Record<string, ExtractedField> = {}; if (!cells.length) return F;
  const rows: Array<{ t: string; f: string; conf: number }> = [];
  for (const c of cells) { const r = (rows[c.row] ??= { t: '', f: '', conf: 1 }); r.t += (r.t ? '   ' : '') + c.text; r.conf = Math.min(r.conf, c.conf); }
  for (const r of rows) r.f = fold(r.t).replace(/ {2,}/g, ' ');
  const put = (k: string, v: string, conf: number, src?: string, x: Partial<ExtractedField> = {}): void => { F[k] = { value: v, confidence: Math.max(0, Math.min(1, conf)), ...(src ? { source: src.slice(0, 200) } : {}), ...x }; };
  const k = reportKind(rows.map((r) => r.f)); put('docType', k ?? 'z', k ? 0.95 : 0.3);

  const G = new Map<number, Trio>(), D: Trio = {}; let rate: number | null = null, letter = false, cum = false, own = false, cash: Val | null = null, card: Val | null = null, back: Val | null = null;
  const set = (o: Trio, s: Slot, v: Val): boolean => { if (o[s]) return false; o[s] = v; return true; };
  for (const [i, r] of rows.entries()) {
    const f = r.f, ms = moneyCandidates(r.t).map((m): Val => ({ c: m.cents, conf: r.conf, src: r.t }));
    // Kimlik alanları
    if (!F.zNo) { const m = /(?:raport\w* ?(?:ditor)? ?(?:fiskal)? ?["']?z["']?|\brfd|\bz ?(?:raport\w*|rapor\w*|report)|\bz ?(?:nr|no|numri)|nr\.? ?(?:i )?(?:raport\w*|z))[^\d\n]{0,14}(\d{1,6})(?![\d.,/:-])/.exec(f); if (m) put('zNo', m[1] as string, r.conf, r.t); else if (HEAD_Z.test(f) && !ms.length) { const nx = /^\D{0,8}(\d{1,6})$/.exec(rows[i + 1]?.f ?? ''); if (nx) put('zNo', nx[1] as string, r.conf * 0.8, rows[i + 1]?.t); } }
    // Kasa sırası (1, 2…) cihaz seri numarasından önce gelir: kasa dosyasında da o yazar
    if (!ms.length) { const m = /(?:\barka|\bkasa|\bpos|\bregister|\bterminal\w*) ?(?:nr|no|numri)?\.? ?[:#.]? ?([a-z]{0,4}-?\d{1,12})\b/.exec(f), q = /(?:nr\.? ?(?:i )?(?:pef|serik|serial)\w*|numri serik|serial no|\bpef(?: nr)?)\.? ?[:#]? ?([a-z]{0,4}-?\d{4,14})\b/.exec(f); if (m && !own) { own = true; put('register', (m[1] as string).toUpperCase(), r.conf, r.t); } else if (q && !F.register) put('register', (q[1] as string).toUpperCase(), r.conf, r.t); }
    if (!F.taxId) { const m = /\b(?:nui|nrf|nr\.? ?fiskal|numri fiskal|nipt)\D{0,6}(\d{9})(?!\d)/.exec(f); if (m) put('taxId', m[1] as string, r.conf, r.t); }
    const d = dates(r.t, now)[0]; if (d && (!F.date || (/\bdat/.test(f) && !/\bdat/.test(fold(F.date.source ?? ''))))) put('date', d.iso, r.conf, r.t);
    // Birikimli bölüm: mali bellekten beri toplamlar günün satışı değildir
    if (CUMUL.test(f)) { if (!ms.length) cum = true; continue; } if (cum) { if (RESET.test(f)) cum = false; else continue; }
    const pm = RATE.exec(f), lm = pm ? null : LETTER.exec(f);
    if (pm) { rate = Number(pm[1] ?? pm[2]); letter = false; } else if (lm && (VATW.test(f) || /norma|grup|gr\b/.test(f) || ms.length >= 2)) { rate = lm[1] === 'e' ? 18 : lm[1] === 'd' ? 8 : 0; letter = true; }
    if (!ms.length) { if (!pm && !lm && /(totali? (ditor|i dites)|gjithsej|menyra|pagesa|odeme)/.test(f)) rate = null; continue; }
    if (CASHBOX.test(f) || VOID.test(f)) { rate = null; continue; }
    if (RETURN.test(f)) { back ??= ms.at(-1) as Val; rate = null; continue; }
    if (CASH.test(f)) { cash ??= ms.at(-1) as Val; rate = null; continue; } if (CARD.test(f)) { card ??= ms.at(-1) as Val; rate = null; continue; }
    if (/(ditor|gjithsej|i dites)/.test(f) && !pm && !lm) rate = null;
    const s = slot(f);
    if (rate !== null) {
      const g = G.get(rate) ?? {}; if (letter && !Object.keys(g).length) g.letter = true; let took = false;
      if (ms.length >= 3) { const [a, b, c] = ms.slice(-3) as [Val, Val, Val]; const hit = ([[a, b, c], [b, a, c], [c, b, a], [a, c, b]] as const).find(([n, v, t]) => Math.abs(n.c + v.c - t.c) <= 1 && near(n.c, v.c, rate as number)); if (hit && !g.gross) { g.net = hit[0]; g.vat = hit[1]; g.gross = hit[2]; took = true; } }
      else if (ms.length === 2) { const [a, b] = ms as [Val, Val]; for (const [x, y] of [[a, b], [b, a]] as const) if (!took && y.c <= x.c) { if (near(x.c, y.c, rate) && !g.net) { g.net = x; g.vat = y; took = true; } else if (Math.abs(splitGross(Math.max(0, x.c), rate).vat - y.c) <= Math.max(5, y.c / 100) && !g.gross) { g.gross = x; g.vat = y; took = true; } } }
      else if (s) took = set(g, s, ms[0] as Val); else if (pm || lm || TOTAL.test(f)) took = set(g, 'gross', { ...(ms[0] as Val), conf: (ms[0] as Val).conf * 0.6 });
      if (took) { G.set(rate, g); continue; }
      if (pm || lm) continue; rate = null; // aynı alan ikinci kez: artık gün toplamı bölümündeyiz
    }
    if (ms.length === 1 && s) set(D, s, ms[0] as Val); else if (ms.length === 1 && TOTAL.test(f)) set(D, 'gross', { ...(ms[0] as Val), conf: (ms[0] as Val).conf * 0.8 });
    else if (ms.length >= 3 && TOTAL.test(f)) { const [a, b, c] = ms.slice(-3) as [Val, Val, Val]; if (Math.abs(a.c + b.c - c.c) <= 1) { set(D, 'net', a); set(D, 'vat', b); set(D, 'gross', c); } }
  }
  // Eksik üçüncüyü tamamla, sağla
  const close = (o: Trio, r: number | null): { ok: boolean; derived: boolean } => {
    let derived = false; const { net: n, vat: v, gross: g } = o;
    if (!g && n && v) { o.gross = { c: n.c + v.c, conf: Math.min(n.conf, v.conf), src: `${n.src} + ${v.src}` }; derived = true; } else if (!g && n && r !== null) { if (r === 0) { o.gross = n; derived = true; } } else if (!n && g && v) o.net = { c: g.c - v.c, conf: g.conf, src: g.src };
    if (!o.vat && r === 0 && o.gross) o.vat = { c: 0, conf: 1, src: '' };
    const full = o.net && o.vat && o.gross; return { derived, ok: !!full && Math.abs((o.net as Val).c + (o.vat as Val).c - (o.gross as Val).c) <= 1 && (r === null || near((o.net as Val).c, (o.vat as Val).c, r)) };
  };
  const day = close(D, null); let sum = 0, count = 0, all = true;
  const checked = [...G].map(([r, g]) => { const q = close(g, r); if (g.gross) { sum += g.gross.c; count++; } else all = false; return { r, g, ...q }; });
  const sumOk = D.gross !== undefined && count > 0 && all && Math.abs(sum - D.gross.c) <= 1;
  for (const { r, g, ok, derived } of checked) {
    if (g.gross && g.gross.c !== 0) { const good = sumOk && (ok || r === 0); put(`g${r}`, formatCents(g.gross.c), good ? (g.letter ? 0.55 : Math.max(0.9, g.gross.conf)) : 0.4, g.gross.src, { ...(good ? {} : { suspicious: true }), ...(derived ? { derived: true } : {}) }); if (g.letter) (F[`g${r}`] as ExtractedField).source = `${g.gross.src} (oran harften bulundu)`.slice(0, 200); }
    if (g.vat && g.vat.c !== 0) put(`vat${r}`, formatCents(g.vat.c), ok ? Math.max(0.9, g.vat.conf) : 0.4, g.vat.src, ok ? {} : { suspicious: true });
  }
  if (D.gross) put('total', formatCents(D.gross.c), sumOk ? Math.max(0.9, D.gross.conf) : count ? 0.4 : D.gross.conf * 0.7, D.gross.src, { ...(count && !sumOk ? { suspicious: true } : {}), ...(day.derived ? { derived: true } : {}) });
  else if (count && all) put('total', formatCents(sum), 0.5, undefined, { derived: true });
  const T = D.gross?.c ?? (count && all ? sum : null), paid = (cash?.c ?? 0) + (card?.c ?? 0), pOk = T !== null && paid === T;
  if (cash) put('cash', formatCents(cash.c), pOk ? Math.max(0.9, cash.conf) : 0.4, cash.src, pOk ? {} : { suspicious: true });
  if (card) put('card', formatCents(card.c), pOk ? Math.max(0.9, card.conf) : 0.4, card.src, pOk ? {} : { suspicious: true });
  if (back && back.c !== 0) put('returns', formatCents(back.c), back.conf * 0.8, back.src);
  return F;
}

/** Belgenin türüne göre okuyucu: telefondan Z diye gelen ya da başlığı Z/X raporu olan belge Z, diğerleri fatura. */
export function readFields(parts: Part[], own: Own = {}, now = new Date()): Record<string, ExtractedField> {
  if (own.hint === 'z') return parseZ(parts, now);
  const rows: string[] = []; for (const c of layout(parts)) rows[c.row] = `${rows[c.row] ?? ''} ${c.f}`.trim();
  return reportKind(rows) ? parseZ(parts, now) : parseInvoiceFields(parts, own, now);
}
