export const BASE_MS = 5_000;
export const MAX_MS = 5 * 60_000;
/** Üssel geri çekilme: 5 sn, 10 sn, 20 sn … 5 dk tavan; ±20% sapma (rand ∈ [0,1)). */
export function backoffMs(attempts: number, rand: () => number = Math.random): number {
  const n = Math.max(1, Math.floor(attempts));
  const base = Math.min(BASE_MS * 2 ** (n - 1), MAX_MS);
  const jitter = 0.8 + rand() * 0.4;
  return Math.round(Math.min(base * jitter, MAX_MS));
}
