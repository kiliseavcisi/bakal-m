// Demirbaş kartı, yıllık amortisman, elden çıkarma (docs/KALAN_KONULAR_V4.md §2C).
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { DEP_RULES_VERSION, depreciationFor } from '../core/assets.ts';
import { isValidDate, todayLocalDate } from '../core/dates.ts';
import { ACCOUNT_CODES as A, ASSET_ACCOUNTS } from '../core/ledger.ts';
import { appendAudit } from './audit.ts';
import { postEntry, systemAccount } from './ledger.ts';
import { createSale } from './sales.ts';

const bad = (code: string, m: string): never => { throw new AppError(422, code, m); };
const liveAsset = (a: string): string => `${a}.cancelled_at IS NULL AND (${a}.entry_id IS NULL OR ${live(a)})`;
const yearOf = (d: string): number => Number(d.slice(0, 4));

/** 1540 dışında oran kanundaki sınıftan gelir; 1540'ta karta yazılan süreden. */
function rateFor(code: string, rateBp: number | undefined): number {
  const law = ASSET_ACCOUNTS[code]; if (law === undefined) return bad('BAD_ACCOUNT', 'Demirbaş hesabı geçersiz');
  if (code !== '1540' || rateBp === undefined) return law;
  if (!Number.isInteger(rateBp) || rateBp < 500 || rateBp > 10_000) bad('BAD_RATE', 'Süre 1-20 yıl olmalı');
  return rateBp;
}
export function createAssetFromInvoice(db: DB, userId: number, companyId: number, i: { invoiceId: number; entryId: number; accountId: number; code: string; cost: number; date: string; name: string; inUse: string; rateBp?: number }): number {
  if (!isValidDate(i.inUse) || i.inUse < i.date) bad('BAD_DATE', 'Kullanıma alma tarihi fatura tarihinden önce olamaz');
  const done = lastRun(db, companyId); if (done !== null && yearOf(i.inUse) <= done) throw new AppError(409, 'YEAR_DONE', `${done} amortismanı yazılmış. O yıla demirbaş eklemek için önce amortismanı iptal edin.`);
  if (yearOf(i.inUse) > yearOf(todayLocalDate()) + 1) bad('BAD_DATE', 'Kullanıma alma tarihi çok ileride');
  return Number(db.prepare('INSERT INTO assets (company_id, entry_id, invoice_id, account_id, name, in_use_date, cost_cents, rate_bp, opening_accum_cents, first_year, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,0,?,?,?)')
    .run(companyId, i.entryId, i.invoiceId, i.accountId, i.name.slice(0, 200), i.inUse, i.cost, rateFor(i.code, i.rateBp), yearOf(i.inUse), userId, nowIso()).lastInsertRowid);
}
export interface OpeningAsset { code: string; name: string; inUse: string; costCents: number; accumCents: number; firstYear: number; rateBp?: number }
/** Programdan önce alınmış demirbaş. Fiş yazmaz: tutarlar açılış mizanındadır. */
export function addOpeningAsset(db: DB, userId: number, companyId: number, i: OpeningAsset, today = todayLocalDate()): { id: number } {
  if (i.name.trim() === '' || i.name.length > 200) bad('BAD_NAME', 'Demirbaşın adını yazın');
  if (!isValidDate(i.inUse) || i.inUse > today) bad('BAD_DATE', 'Kullanıma alma tarihi geçersiz veya gelecekte');
  if (!Number.isSafeInteger(i.costCents) || i.costCents <= 0) bad('BAD_AMOUNT', 'Maliyet sıfırdan büyük olmalı');
  if (!Number.isSafeInteger(i.accumCents) || i.accumCents < 0 || i.accumCents > i.costCents) bad('BAD_AMOUNT', 'Birikmiş amortisman 0 ile maliyet arasında olmalı');
  if (!Number.isInteger(i.firstYear) || i.firstYear < yearOf(i.inUse) || i.firstYear > yearOf(today) + 1) bad('BAD_YEAR', 'Programda amortismanın başlayacağı yıl geçersiz');
  if (i.accumCents > 0 && i.firstYear === yearOf(i.inUse)) bad('BAD_YEAR', 'Birikmiş amortisman varsa programda başlayan yıl, alındığı yıldan sonra olmalı');
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const rate = rateFor(i.code, i.rateBp); const done = lastRun(db, companyId); if (done !== null && i.firstYear <= done) bad('YEAR_DONE', `${done} amortismanı yazılmış; önce onu iptal edin ya da daha sonraki yılı seçin`);
    const id = Number(db.prepare('INSERT INTO assets (company_id, account_id, name, in_use_date, cost_cents, rate_bp, opening_accum_cents, first_year, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)').run(companyId, systemAccount(db, companyId, i.code), i.name.trim(), i.inUse, i.costCents, rate, i.accumCents, i.firstYear, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'ASSET_ADDED', { by: userId, assetId: id, cost: i.costCents, accum: i.accumCents }); return { id };
  });
}
export function cancelOpeningAsset(db: DB, userId: number, companyId: number, assetId: number): void {
  tx(db, () => {
    const a = db.prepare(`SELECT entry_id AS e FROM assets a WHERE id = ? AND company_id = ? AND ${liveAsset('a')}`).get(assetId, companyId) as { e: number | null } | undefined;
    if (!a) throw new AppError(404, 'NOT_FOUND', 'Demirbaş bulunamadı');
    if (a.e !== null) throw new AppError(409, 'FROM_INVOICE', 'Bu kart faturadan açıldı; faturayı iptal edin');
    if (used(db, assetId)) throw new AppError(409, 'ASSET_USED', 'Amortismanı ya da çıkışı kayıtlı; önce onları iptal edin');
    db.prepare('UPDATE assets SET cancelled_at = ? WHERE id = ?').run(nowIso(), assetId); appendAudit(db, companyId, 'ASSET_CANCELLED', { by: userId, assetId });
  });
}
const used = (db: DB, assetId: number): boolean => !!db.prepare(`SELECT 1 FROM dep_lines d JOIN dep_runs i ON i.id = d.run_id WHERE d.asset_id = ? AND ${live('i')} UNION ALL SELECT 1 FROM disposals i WHERE i.asset_id = ? AND ${live('i')}`).get(assetId, assetId);
const lastRun = (db: DB, companyId: number): number | null => (db.prepare(`SELECT MAX(year) AS y FROM dep_runs i WHERE company_id = ? AND ${live('i')}`).get(companyId) as { y: number | null }).y;

export interface AssetRow { id: number; name: string; code: string; inUse: string; cost: number; rateBp: number; accum: number; book: number; firstYear: number; invoiceId: number | null; documentId: number | null; disposedOn: string | null; disposalEntryId: number | null }
export function listAssets(db: DB, companyId: number): AssetRow[] {
  return (db.prepare(`SELECT a.id, a.name, ac.code, a.in_use_date AS inUse, a.cost_cents AS cost, a.rate_bp AS rateBp, a.first_year AS firstYear, a.invoice_id AS invoiceId, (SELECT document_id FROM invoices v WHERE v.id = a.invoice_id) AS documentId,
      a.opening_accum_cents + COALESCE((SELECT SUM(d.amount_cents) FROM dep_lines d JOIN dep_runs i ON i.id = d.run_id WHERE d.asset_id = a.id AND ${live('i')}),0) AS accum,
      (SELECT date FROM disposals i WHERE i.asset_id = a.id AND ${live('i')}) AS disposedOn, (SELECT entry_id FROM disposals i WHERE i.asset_id = a.id AND ${live('i')}) AS disposalEntryId
    FROM assets a JOIN accounts ac ON ac.id = a.account_id WHERE a.company_id = ? AND ${liveAsset('a')} ORDER BY disposedOn IS NOT NULL, a.in_use_date, a.id`).all(companyId) as unknown as AssetRow[]).map((r) => ({ ...r, book: r.cost - r.accum }));
}
export interface DepPreview { year: number; lines: Array<{ assetId: number; name: string; rateBp: number; amount: number; accumAfter: number; half: boolean }>; total: number; blocked: string | null }
/** Yazılması gereken en eski yıl (varlık başladığı yıldan beri), yoksa null. */
function dueYear(db: DB, companyId: number, rows: AssetRow[]): number | null {
  const last = lastRun(db, companyId); const open = rows.filter((r) => r.rateBp > 0 && r.book > 0 && r.disposedOn === null); if (!open.length) return null;
  const first = Math.min(...open.map((r) => r.firstYear)); return last === null ? first : Math.max(last + 1, first);
}
export function previewDepreciation(db: DB, companyId: number, today = todayLocalDate()): DepPreview | null {
  const rows = listAssets(db, companyId); const year = dueYear(db, companyId, rows); if (year === null) return null;
  // O yıl içinde ya da önce çıkarılan varlığa amortisman yazılmaz: kalan değer çıkış fişindedir
  const lines = rows.filter((r) => r.firstYear <= year && (r.disposedOn === null || yearOf(r.disposedOn) > year)).map((r) => ({ assetId: r.id, name: r.name, rateBp: r.rateBp, amount: depreciationFor({ cost: r.cost, rateBp: r.rateBp, inUse: r.inUse }, year, r.accum), half: yearOf(r.inUse) === year && Number(r.inUse.slice(5, 7)) >= 7, accumAfter: 0 })).filter((l) => l.amount > 0);
  for (const l of lines) l.accumAfter = (rows.find((r) => r.id === l.assetId) as AssetRow).accum + l.amount;
  return { year, lines, total: lines.reduce((s, l) => s + l.amount, 0), blocked: `${year}-12-31` > today ? `${year} yılı bitmeden yazılmaz; 31 Aralık ${year} günü açılır.` : null };
}
export function postDepreciation(db: DB, userId: number, companyId: number, year: number, expectedTotal: number, today = todayLocalDate()): { entryId: number; entryNo: number; total: number } {
  return tx(db, () => {
    const p = previewDepreciation(db, companyId, today);
    if (!p || p.lines.length === 0) throw new AppError(422, 'NOTHING_DUE', 'Yazılacak amortisman yok');
    if (p.year !== year || p.total !== expectedTotal) throw new AppError(409, 'CHANGED', 'Hesap ekrandakinden farklı çıktı; sayfayı yenileyin');
    if (p.blocked) bad('YEAR_OPEN', p.blocked);
    const e = postEntry(db, { companyId, userId, date: `${year}-12-31`, sourceType: 'depreciation', description: `Amortisman ${year} (${p.lines.length} demirbaş)`, lines: [{ accountId: systemAccount(db, companyId, A.depreciation), debitCents: p.total, creditCents: 0 }, { accountId: systemAccount(db, companyId, A.accumulated), debitCents: 0, creditCents: p.total }] });
    const run = Number(db.prepare('INSERT INTO dep_runs (company_id, year, entry_id, total_cents, rules_version, created_by, created_at) VALUES (?,?,?,?,?,?,?)').run(companyId, year, e.entryId, p.total, DEP_RULES_VERSION, userId, nowIso()).lastInsertRowid);
    const ins = db.prepare('INSERT INTO dep_lines (run_id, asset_id, amount_cents) VALUES (?,?,?)'); for (const l of p.lines) ins.run(run, l.assetId, l.amount);
    appendAudit(db, companyId, 'DEPRECIATION_POSTED', { by: userId, year, entryId: e.entryId, total: p.total, rules: DEP_RULES_VERSION });
    return { entryId: e.entryId, entryNo: e.entryNo, total: p.total };
  });
}
export const listRuns = (db: DB, companyId: number): unknown[] => db.prepare(`SELECT i.year, i.entry_id AS entryId, i.total_cents AS total, (SELECT COUNT(*) FROM dep_lines d WHERE d.run_id = i.id) AS count FROM dep_runs i WHERE company_id = ? AND ${live('i')} ORDER BY year DESC`).all(companyId);

export interface DisposalInput { date: string; sale: null | { customerName: string; customerTaxId: string; docNo: string; netCents: number; vatPercent: number; zeroBox?: string | null; paidAccountCode?: string } }
/** Satış faturası (varsa) ve kalan değerin çıkışı tek işlemde. */
export function disposeAsset(db: DB, userId: number, companyId: number, assetId: number, i: DisposalInput, today = todayLocalDate()): { entryId: number; entryNo: number; book: number } {
  if (!isValidDate(i.date) || i.date > today) bad('BAD_DATE', 'Tarih geçersiz veya gelecekte');
  return tx(db, () => {
    const rows = listAssets(db, companyId); const a = rows.find((r) => r.id === assetId); if (!a) throw new AppError(404, 'NOT_FOUND', 'Demirbaş bulunamadı');
    if (a.disposedOn) throw new AppError(409, 'DISPOSED', 'Bu demirbaş zaten çıkarılmış'); if (i.date < a.inUse) bad('BAD_DATE', 'Çıkış tarihi kullanıma alma tarihinden önce olamaz');
    const y = yearOf(i.date), last = lastRun(db, companyId), due = dueYear(db, companyId, [a]);
    if (last !== null && last >= y) throw new AppError(409, 'YEAR_DONE', `${last} amortismanı yazılmış. Önce onu iptal edin, sonra çıkışı girip yeniden yazın.`);
    if (due !== null && due < y) throw new AppError(409, 'YEAR_MISSING', `Önce ${due} amortismanını yazın`);
    const s = i.sale ? createSale(db, userId, companyId, { kind: 'invoice', customerName: i.sale.customerName, customerTaxId: i.sale.customerTaxId, docNo: i.sale.docNo, date: i.date, priceMode: 'net', incomeAccountCode: (systemAccount(db, companyId, A.assetSale), A.assetSale), paidAccountCode: i.sale.paidAccountCode, lines: [{ description: a.name, amountCents: i.sale.netCents, vatPercent: i.sale.vatPercent, zeroBox: i.sale.zeroBox ?? null }] }, today) : null;
    const lines = [{ accountId: systemAccount(db, companyId, A.accumulated), debitCents: a.accum, creditCents: 0 }, { accountId: systemAccount(db, companyId, A.assetBook), debitCents: a.book, creditCents: 0 }, { accountId: systemAccount(db, companyId, a.code), debitCents: 0, creditCents: a.cost }].filter((l) => l.debitCents + l.creditCents > 0);
    const e = postEntry(db, { companyId, userId, date: i.date, sourceType: 'asset_disposal', sourceId: assetId, description: `Demirbaş çıkışı - ${a.name.slice(0, 120)}${i.sale ? '' : ' (hurda)'}`, lines });
    db.prepare('INSERT INTO disposals (company_id, asset_id, entry_id, sale_id, date, book_cents, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)').run(companyId, assetId, e.entryId, s?.saleId ?? null, i.date, a.book, userId, nowIso());
    appendAudit(db, companyId, 'ASSET_DISPOSED', { by: userId, assetId, entryId: e.entryId, saleId: s?.saleId ?? null, book: a.book });
    return { entryId: e.entryId, entryNo: e.entryNo, book: a.book };
  });
}
/** İptal sırası: çıkış → son yıl → … → fatura. Çıkış iptal edilirken birlikte iptal edilecek satış fişini döndürür. */
export function assertAssetVoidable(db: DB, companyId: number, entryId: number): number | null {
  const inv = db.prepare('SELECT id FROM assets WHERE entry_id = ?').get(entryId) as { id: number } | undefined;
  if (inv && used(db, inv.id)) throw new AppError(409, 'ASSET_USED', 'Bu faturadan açılan demirbaşın amortismanı ya da çıkışı kayıtlı; önce onları iptal edin');
  const run = db.prepare('SELECT year FROM dep_runs WHERE entry_id = ?').get(entryId) as { year: number } | undefined;
  if (run && (lastRun(db, companyId) as number) > run.year) throw new AppError(409, 'LATER_RUN', 'Daha sonraki yılın amortismanı yazılmış; önce onu iptal edin');
  if (run && db.prepare(`SELECT 1 FROM disposals i WHERE company_id = ? AND date > ? AND ${live('i')}`).get(companyId, `${run.year}-12-31`)) throw new AppError(409, 'LATER_DISPOSAL', 'Bu yıldan sonra çıkarılmış demirbaş var; önce çıkışı iptal edin');
  const sold = db.prepare(`SELECT 1 FROM disposals i JOIN sales s ON s.id = i.sale_id WHERE s.entry_id = ? AND ${live('i')}`).get(entryId);
  if (sold) throw new AppError(409, 'ASSET_SALE', 'Bu satış bir demirbaş çıkışına bağlı; Demirbaşlar bölümünden çıkışı iptal edin');
  const d = db.prepare('SELECT s.entry_id AS e FROM disposals i JOIN sales s ON s.id = i.sale_id WHERE i.entry_id = ?').get(entryId) as { e: number } | undefined;
  return d && !db.prepare('SELECT 1 FROM journal_entries WHERE reverses_entry_id = ?').get(d.e) ? d.e : null;
}
