// Stok oynatma: ağırlıklı ortalama (docs/FATURA_TEKLIF_STOK_V8.md §3D). Sonuç saklanmaz; hareketlerden her seferinde hesaplanır.
import { mulDiv } from './fatura.ts';

export type MoveKind = 'opening' | 'purchase' | 'purchase_return' | 'sale' | 'sale_return' | 'waste' | 'count';
/** qty: artı binde bir birim (yön türden gelir); count'ta sayılan miktarın kendisi. cost: yalnız açılış, alış ve alış iadesinde. */
export interface Move { id: number; date: string; kind: MoveKind; qty: number; cost: number | null }
export interface StockRow { id: number; delta: number; cost: number; qty: number; value: number }
export interface StockState { qty: number; value: number; negative: boolean; noCost: boolean; rows: StockRow[] }
const ORDER: Record<MoveKind, number> = { opening: 0, purchase: 1, sale_return: 1, sale: 2, purchase_return: 2, waste: 2, count: 3 };

export function replay(moves: Move[]): StockState {
  const list = [...moves].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : ORDER[a.kind] - ORDER[b.kind] || a.id - b.id));
  let qty = 0, value = 0, noCost = false; let last: { v: number; q: number } | null = null; const rows: StockRow[] = [];
  const atAvg = (q: number): number => { if (qty > 0 && value > 0) return mulDiv(value, q, qty); if (last) return mulDiv(last.v, q, last.q); if (q > 0) noCost = true; return 0; };
  const add = (q: number, cost: number): void => { const n = qty + q; value = qty >= 0 ? value + cost : n > 0 ? mulDiv(cost, n, q) : 0; qty = n; };
  const out = (q: number, fixed: number | null): void => {
    const have = Math.max(qty, 0), c = q >= have ? value : Math.min(value, fixed ?? mulDiv(value, q, have)); value -= c; qty -= q;
  };
  for (const m of list) {
    const q0 = qty, v0 = value;
    if (m.kind === 'opening' || m.kind === 'purchase') add(m.qty, m.cost ?? 0);
    else if (m.kind === 'sale_return') add(m.qty, atAvg(m.qty));
    else if (m.kind === 'count') { if (m.qty > qty) { const d = m.qty - Math.max(qty, 0), c = atAvg(d); qty = m.qty; value += c; } else if (m.qty < qty) out(qty - m.qty, null); }
    else out(m.qty, m.kind === 'purchase_return' ? m.cost : null);
    if (qty > 0 && value > 0) { last = { v: value, q: qty }; noCost = false; }
    if (qty <= 0) noCost = false;
    rows.push({ id: m.id, delta: qty - q0, cost: value - v0, qty, value });
  }
  return { qty, value, negative: qty < 0, noCost, rows };
}
