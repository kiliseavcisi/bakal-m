// Son özetin telefonda saklanması (docs/BORDRO_MUKELLEF_ATK_V3.md §2C-3). Bordro ve istekler SAKLANMAZ.
import type { Summary } from './api.ts';
export interface Store { getItem(k: string): Promise<string | null>; setItem(k: string, v: string): Promise<void>; removeItem(k: string): Promise<void> }
const KEY = 'cache-summary-v1';
/** Telefonda duran bütün müşteri verisi: çıkışta ve adres değişince silinir. */
export const NEWS_KEY = 'news-seen-v1';
export const CACHE_KEYS = ['cache-lists-v1', KEY, NEWS_KEY];

export async function saveSummary(st: Store, s: Summary): Promise<void> { await st.setItem(KEY, JSON.stringify(s)).catch(() => {}); }
/** İstenen ayın son görülen özeti; başka ay, bozuk veya yok → null (yanlış ayın rakamı gösterilmez). */
export async function loadSummary(st: Store, period: string): Promise<Summary | null> {
  try { const s = JSON.parse((await st.getItem(KEY)) ?? 'null') as Summary | null; return s && s.period === period && typeof s.asOf === 'string' && Array.isArray(s.months) ? s : null; } catch { return null; }
}
export async function clearCaches(st: Store): Promise<void> { for (const k of CACHE_KEYS) await st.removeItem(k).catch(() => {}); }

export const esc = (x: string): string => x.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
/** Yazdırma/PDF için bordro kâğıdı. Bütün metinler kaçışlanır. */
export function slipHtml(company: string, period: string, name: string, personalNo: string, rows: Array<[string, string, boolean]>, title: string): string {
  return `<!doctype html><html><head><meta charset="utf-8"><style>body{font:14px sans-serif;padding:32px;color:#17211c}h1{font-size:20px}table{width:100%;border-collapse:collapse}td{padding:9px 0;border-bottom:1px solid #dde}td+td{text-align:right}.t td{font-weight:bold}</style></head><body><h1>${esc(title)}</h1><p>${esc(company)}<br>${esc(period)}</p><p><b>${esc(name)}</b> ${esc(personalNo)}</p><table>${rows.map(([a, b, t]) => `<tr${t ? ' class="t"' : ''}><td>${esc(a)}</td><td>${esc(b)}</td></tr>`).join('')}</table></body></html>`;
}
