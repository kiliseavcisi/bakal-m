// Amortisman hesabı (docs/KALAN_KONULAR_V4.md §2C). Düz oran; ilk yıl: ilk altı ayda kullanıma giren tam, sonra giren yarım (ATK rehberi).
export const DEP_RULES_VERSION = 'xk-dep-2026-12-29';
export interface DepAsset { cost: number; rateBp: number; inUse: string }
/** O yılın amortismanı; accum = o yıldan önce birikmiş. Kalan değeri aşamaz. */
export function depreciationFor(a: DepAsset, year: number, accum: number): number {
  const start = Number(a.inUse.slice(0, 4));
  if (year < start || a.rateBp === 0) return 0;
  const half = year === start && Number(a.inUse.slice(5, 7)) >= 7;
  const full = Math.round((a.cost * a.rateBp) / (half ? 20_000 : 10_000));
  return Math.max(0, Math.min(full, a.cost - accum));
}
