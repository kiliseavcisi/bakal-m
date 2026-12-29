// Dövizli belge ve kur defteri (docs/KALAN_KONULAR_V4.md §2D). Kuru muhasebeci yazar; internetten kur çekilmez.
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { isValidDate, todayLocalDate } from '../core/dates.ts';
import { formatRate, isCurrency, parseRate, toEur } from '../core/fx.ts';
import { validateInvoiceTotals } from '../core/vat.ts';
import type { Issue } from '../core/vat.ts';
import type { InvoiceInput } from './invoices.ts';
import { computeSale } from './sales.ts';
import type { SaleInput } from './sales.ts';

/** Belgenin özgün tutarları (artı yazılır); issues: özgün para birimindeki denetim sonucu. */
export interface FxInfo { currency: string; rateMicro: number; totalCents: number; vatCents: number; lineCents: number[]; issues: Issue[] }

export function lastRate(db: DB, currency: string, date: string): { date: string; rateMicro: number; text: string } | null {
  const r = db.prepare('SELECT date, rate_micro AS m FROM fx_rates WHERE currency = ? AND date <= ? ORDER BY date DESC, id DESC LIMIT 1').get(currency, date) as { date: string; m: number } | undefined;
  return r ? { date: r.date, rateMicro: r.m, text: formatRate(r.m) } : null;
}
/** Kuru doğrular ve deftere ekler. Son kayıttan %10'dan çok sapan kur (ters yazım vb.) onay ister. */
export function useRate(db: DB, userId: number, currency: string, date: string, rate: string, acknowledge: boolean, save = true): number {
  if (!isCurrency(currency)) throw new AppError(422, 'BAD_CURRENCY', 'Para birimi listede yok');
  if (!isValidDate(date) || date > todayLocalDate()) throw new AppError(422, 'BAD_DATE', 'Tarih geçersiz veya gelecekte');
  const m = parseRate(rate); if (m === null) throw new AppError(422, 'BAD_RATE', `Kur geçersiz: "1 € = kaç ${currency}" biçiminde yazın, örneğin 1,0662`);
  const last = lastRate(db, currency, date) ?? (db.prepare('SELECT date, rate_micro AS rateMicro FROM fx_rates WHERE currency = ? ORDER BY date LIMIT 1').get(currency) as { date: string; rateMicro: number } | undefined);
  if (last && Math.abs(m - last.rateMicro) * 10 > last.rateMicro && !acknowledge) throw new AppError(409, 'RATE_JUMP', `Kur, ${last.date.split('-').reverse().join('.')} kaydından (${formatRate(last.rateMicro)}) çok farklı. "1 € = ${currency}" yönünde yazdığınızı kontrol edin; doğruysa onay kutusunu işaretleyin.`);
  if (save && !(last && last.date === date && last.rateMicro === m)) tx(db, () => { db.prepare('INSERT INTO fx_rates (date, currency, rate_micro, created_by, created_at) VALUES (?,?,?,?,?)').run(date, currency, m, userId, nowIso()); });
  return m;
}
/** Özgün para biriminde denetler, kalem kalem avroya çevirir; toplam = çevrilmiş kalemler + KDV. */
export function invoiceToEur(i: InvoiceInput, currency: string, rateMicro: number): InvoiceInput {
  const t = validateInvoiceTotals({ date: i.date, lines: i.lines, statedVatCents: i.statedVatCents, statedTotalCents: i.statedTotalCents });
  const lines = i.lines.map((l) => ({ ...l, netCents: toEur(l.netCents, rateMicro) })); const vat = toEur(i.statedVatCents, rateMicro);
  return { ...i, lines, statedVatCents: vat, statedTotalCents: lines.reduce((s, l) => s + l.netCents, 0) + vat, fx: { currency, rateMicro, totalCents: i.statedTotalCents, vatCents: i.statedVatCents, lineCents: i.lines.map((l) => l.netCents), issues: t.issues } };
}
export function saleToEur(i: SaleInput): { input: SaleInput; fxTotal: number | null } {
  if (!i.fx) return { input: i, fxTotal: null };
  const r = i.fx.rateMicro;
  if (i.lines.some((l) => !Number.isSafeInteger(l.amountCents) || !Number.isInteger(l.vatPercent) || l.vatPercent < 0 || l.vatPercent > 100)) throw new AppError(422, 'LINE_NONPOSITIVE', 'Kalem tutarı geçersiz');
  return { fxTotal: computeSale(i).total, input: { ...i, lines: i.lines.map((l) => ({ ...l, amountCents: toEur(l.amountCents, r) })) } };
}
