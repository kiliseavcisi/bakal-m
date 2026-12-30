// Panel dili (docs/PANEL_DILI_V6.md §2C-D). Türkçe metin anahtardır; karşılığı bulunmayan metin olduğu gibi kalır.
import { SQ } from '/i18n.js';
import { PANEL } from '/dil-sq.js';

/** Sözlükten çevirici: tam eşleşme → kalıp (sabit yazısı uzun olan önce) → cümle ve virgül parçaları. */
export function translator(dict) {
  const letters = (s) => s.replace(/\{\d\}/g, '').replace(/[^\p{L}]/gu, '').length; const cache = new Map();
  const rules = Object.keys(dict).filter((k) => k.includes('{')).sort((a, b) => letters(b) - letters(a)).map((k) => { const ids = []; const re = k.split(/(\{\d\})/).map((x) => (/^\{\d\}$/.test(x) ? (ids.push(x), '(.+?)') : x.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&'))).join(''); return { re: new RegExp(`^${re}$`, 's'), ids, to: dict[k], short: letters(k) < 10 && !k.includes(': ') }; });
  const done = new Set(Object.values(dict)); const known = (x) => /\d/.test(x) || Object.hasOwn(dict, x.trim()) || done.has(x.trim()); // ay adı gibi önceden çevrilmiş parça da bilinir
  function whole(s, depth) { // bulunamazsa null
    if (Object.hasOwn(dict, s)) return dict[s];
    for (const r of rules) { const m = r.re.exec(s); if (!m || (r.short && !m.slice(1).every(known))) continue; return r.to.replace(/\{\d\}/g, (x) => { const v = m[1 + r.ids.indexOf(x)]; return depth > 3 ? v : text(v, depth + 1); }); }
    return null;
  }
  /** Metin sonundaki nokta ya da iki nokta sözlükte olmayabilir (iletiler birleştirilirken düşer). */
  const loose = (s, depth) => whole(s, depth) ?? ((v) => (v?.endsWith('.') ? v.slice(0, -1) : null))(whole(`${s}.`, depth)) ?? ((v) => (v?.endsWith(':') ? v.slice(0, -1) : null))(Object.hasOwn(dict, `${s}:`) ? dict[`${s}:`] : null) ?? (/[^.]\.$/.test(s) ? ((v) => (v === null ? null : `${v}.`))(whole(s.slice(0, -1), depth)) : null);
  function text(s, depth) {
    const [, a, core, z] = /^([\s,·‹›]*)([\s\S]*?)(\s*)$/.exec(s); if (/^%\d+([.,]\d+)?$/.test(core)) return `${a}${core.slice(1)}%${z}`; if (!/\p{L}{2}/u.test(core)) return s;
    const w = loose(core, depth); if (w !== null) return a + w + z; if (depth > 6) return s;
    const no = /^(\d[\d./]*\s+)(\D[\s\S]*)$/.exec(core); if (no) { const v = loose(no[2], depth); if (v !== null) return a + no[1] + v + z; } // "1010 Kasa", "2026/7 Alış faturası …"
    const sum = /^(\D*?\p{L})(\s+[−-]?\d[\d.,/-]*(?: ?€)?)$/u.exec(core); if (sum) { const v = whole(sum[1], depth); if (v !== null) return a + v + sum[2] + z; } // "Brüt ücret 2.150,00 €"
    for (const sep of [/(\n+)/, /((?<=[.!?])\s+)/, /(; )/, /( · )/, /( - )/, /(: )/, /(, )/]) { const p = core.split(sep); if (p.length > 1) return a + p.map((x, i) => (i % 2 ? x : text(x, depth + 1))).join('') + z; }
    if (no) return a + no[1] + text(no[2], depth + 1) + z;
    return s;
  }
  return (s) => { let v = cache.get(s); if (v === undefined) { v = text(s, 0); if (cache.size >= 5000) cache.clear(); cache.set(s, v); } return v; };
}
/** Bordro kâğıdı gibi iki dilli yerler bu sözlükten geçmez; telefon sözlüğünün üstüne panelinki yazılır. */
const sq = translator({ ...SQ, ...PANEL });

const ok = (x) => x === 'tr' || x === 'sq'; const KEY = 'dil';
const read = (store) => { try { return globalThis[store]?.getItem(KEY); } catch { return null; } };
/** Oturum → masaüstünün sakladığı → tarayıcıda saklı → bilgisayarın dili Arnavutça mı → Türkçe */
export const firstLang = (...c) => { const locale = c.pop(); return c.find(ok) ?? (String(locale || '').toLowerCase().startsWith('sq') ? 'sq' : 'tr'); };
let cur = firstLang(read('sessionStorage'), globalThis.window?.masaustu?.dilIlk, read('localStorage'), globalThis.navigator?.language);
export const lang = () => cur;
export function setLang(l) { if (!ok(l)) return; cur = l; for (const s of ['sessionStorage', 'localStorage']) try { globalThis[s]?.setItem(KEY, l); } catch { /* saklanamazsa bu oturumda geçerli */ } globalThis.window?.masaustu?.dil?.(l); }
export const t = (s) => (cur === 'sq' && typeof s === 'string' ? sq(s) : s);

/** CSV'de yalnız bilinen başlık, hesap adı ve karar adları çevrilir; tırnaklı hücreye ve satıcı adlarına dokunulmaz. */
const CSV = { 'Tarih': 'Data', 'Satıcı': 'Furnitori', 'Satıcı no': 'Nr. fiskal i furnitorit', 'Fatura no': 'Numri i faturës', 'Matrah %0': 'Baza 0%', 'Matrah %8': 'Baza 8%', 'Matrah %18': 'Baza 18%', 'KDV %8 (kalem)': 'TVSH 8% (artikujt)', 'KDV %18 (kalem)': 'TVSH 18% (artikujt)', 'KDV': 'TVSH', 'KDV (faturada)': 'TVSH (në faturë)', 'KDV durumu': 'Trajtimi i TVSH-së', 'İndirilen KDV': 'TVSH e zbritur', 'Toplam': 'Totali', 'TOPLAM': 'TOTALI', 'Hesap': 'Llogaria', 'Ad': 'Emri', 'Borç': 'Debi', 'Alacak': 'Kredi', 'Bakiye (B-A)': 'Saldoja (D-K)', 'Belge no': 'Nr. i dokumentit', 'Alıcı': 'Blerësi', 'Alıcı NUI/NF (veya ATK kodu)': 'NUI/NF i blerësit (ose kodi i ATK-së)', 'indirilebilir': 'e zbritshme', 'indirilemez': 'jo e zbritshme', 'şüpheli': 'e dyshimtë', '%50 (araç)': '50% (automjet)', 'Bölüm': 'Pjesa', 'Gelir': 'Të ardhura', 'Gider': 'Shpenzim', 'Toplam gelir': 'Totali i të ardhurave', 'Toplam gider': 'Totali i shpenzimeve', 'Sonuç': 'Rezultati', 'Tutar': 'Shuma' };
export function csvText(s) {
  if (cur !== 'sq') return s; const plan = /(^|;)Hesap;/.test(s.split('\r\n')[0]); // hesap adı yalnız hesap kodunun yanında çevrilir
  return s.split('\r\n').map((row) => (row.includes('"') ? row : row.split(';').map((c, i, r) => (Object.hasOwn(CSV, c) ? CSV[c] : /^şüpheli \S+$/.test(c) ? c.replace('şüpheli', 'e dyshimtë') : plan && /^\d{2,10}$/.test(r[i - 1] ?? '') && Object.hasOwn(PANEL, c) ? PANEL[c] : c)).join(';'))).join('\r\n');
}
