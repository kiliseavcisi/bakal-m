// Ürün kartı, stok hareketi ve stok değerinin deftere yazılması (docs/FATURA_TEKLIF_STOK_V8.md §3D-3E). Hareketler deftere dokunmaz; deftere yalnız postValuation yazar.
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { formatDecimal } from '../core/fatura.ts';
import { csvCell, normalizeId, normalizeName } from '../core/keys.ts';
import { ACCOUNT_CODES, ASSET_ACCOUNTS } from '../core/ledger.ts';
import { MAX_CENTS, formatCents } from '../core/money.ts';
import { lastDayOf } from '../core/payroll.ts';
import { replay } from '../core/stok.ts';
import type { Move, MoveKind, StockState } from '../core/stok.ts';
import { isAllowedRate } from '../core/vat.ts';
import { appendAudit } from './audit.ts';
import { accountByCode, isPeriodLocked, postEntry, systemAccount } from './ledger.ts';

const bad = (code: string, m: string, status = 422): never => { throw new AppError(status, code, m); };
const liveMove = (a: string): string => `${a}.kind <> 'cancel' AND NOT EXISTS (SELECT 1 FROM stock_moves rv WHERE rv.reverses_id = ${a}.id)`;
const assertCompany = (db: DB, co: number): void => { if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(co)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı'); };

// ---- Ürünler ----
export interface ItemInput { code: string; name: string; unit: string; vatPercent: number; priceE4: number; track: boolean }
export interface Item extends ItemInput { id: number; archived: boolean; moves: number }
const ITEM = 'SELECT id, code, name, unit, vat_percent AS vatPercent, price_e4 AS priceE4, track, archived_at IS NOT NULL AS archived, (SELECT COUNT(*) FROM stock_moves m WHERE m.item_id = i.id) AS moves FROM items i WHERE company_id = ?';
const toItem = (x: Item): Item => ({ ...x, track: !!x.track, archived: !!x.archived });
export const listItems = (db: DB, co: number, all = false): Item[] => (db.prepare(`${ITEM} ${all ? '' : 'AND archived_at IS NULL'} ORDER BY name_norm, id`).all(co) as unknown as Item[]).map(toItem);
export function getItem(db: DB, co: number, id: number): Item {
  const x = db.prepare(`${ITEM} AND id = ?`).get(co, id) as unknown as Item | undefined; return x ? toItem(x) : bad('NOT_FOUND', 'Ürün bulunamadı', 404);
}
export function saveItem(db: DB, userId: number, co: number, id: number | null, i: ItemInput, today = todayLocalDate()): number {
  const name = i.name.trim(), unit = i.unit.trim(), code = i.code.trim(), codeNorm = normalizeId(code), nameNorm = normalizeName(name);
  if (!name || !nameNorm || name.length > 200) bad('ITEM_NAME', 'Ürün adı gerekli (en çok 200 harf)');
  if (!unit || unit.length > 12) bad('ITEM_UNIT', 'Birim gerekli (en çok 12 harf)');
  if (code.length > 40) bad('ITEM_CODE', 'Ürün kodu çok uzun');
  if (!Number.isSafeInteger(i.priceE4) || i.priceE4 < 0) bad('ITEM_PRICE', 'Fiyat geçersiz');
  if (!isAllowedRate(i.vatPercent, today)) bad('BAD_RATE', `KDV oranı %${i.vatPercent} tanımlı değil`);
  return tx(db, () => {
    assertCompany(db, co); const old = id === null ? null : getItem(db, co, id);
    if (old?.archived) bad('ITEM_ARCHIVED', 'Ürün kullanımdan kaldırılmış; önce geri alın', 409);
    if (codeNorm && db.prepare('SELECT 1 FROM items WHERE company_id = ? AND code_norm = ? AND archived_at IS NULL AND id <> ?').get(co, codeNorm, id ?? 0)) bad('DUPLICATE_ITEM', 'Bu kod başka bir üründe kullanılıyor', 409);
    if (db.prepare('SELECT 1 FROM items WHERE company_id = ? AND name_norm = ? AND unit = ? AND archived_at IS NULL AND id <> ?').get(co, nameNorm, unit, id ?? 0)) bad('DUPLICATE_ITEM', 'Aynı ad ve birimde ürün zaten var', 409);
    if (old && old.moves > 0 && (old.unit !== unit || old.track !== i.track)) bad('ITEM_USED', 'Stok hareketi olan ürünün birimi ve stok takibi değişmez; yeni ürün açın', 409);
    let out = id;
    if (id === null) out = Number(db.prepare('INSERT INTO items (company_id, code, code_norm, name, name_norm, unit, vat_percent, price_e4, track, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)').run(co, code, codeNorm, name, nameNorm, unit, i.vatPercent, i.priceE4, i.track ? 1 : 0, userId, nowIso()).lastInsertRowid);
    else db.prepare('UPDATE items SET code = ?, code_norm = ?, name = ?, name_norm = ?, unit = ?, vat_percent = ?, price_e4 = ?, track = ? WHERE id = ?').run(code, codeNorm, name, nameNorm, unit, i.vatPercent, i.priceE4, i.track ? 1 : 0, id);
    appendAudit(db, co, id === null ? 'ITEM_CREATED' : 'ITEM_UPDATED', { by: userId, itemId: out, code, name, unit, vat: i.vatPercent, priceE4: i.priceE4, track: i.track });
    return out as number;
  });
}
export function archiveItem(db: DB, userId: number, co: number, id: number, archived: boolean): void {
  tx(db, () => {
    const x = getItem(db, co, id); if (x.archived === archived) return;
    if (archived && x.track && itemState(db, id).qty !== 0) bad('ITEM_IN_STOCK', 'Elde stoğu olan ürün kaldırılamaz; önce sayımla sıfırlayın', 409);
    if (!archived && db.prepare("SELECT 1 FROM items i JOIN items o ON o.id = ? WHERE i.company_id = o.company_id AND i.id <> o.id AND i.archived_at IS NULL AND ((o.code_norm <> '' AND i.code_norm = o.code_norm) OR (i.name_norm = o.name_norm AND i.unit = o.unit))").get(id)) bad('DUPLICATE_ITEM', 'Aynı kod ya da adda başka bir ürün açılmış', 409);
    db.prepare('UPDATE items SET archived_at = ? WHERE id = ?').run(archived ? nowIso() : null, id);
    appendAudit(db, co, archived ? 'ITEM_ARCHIVED' : 'ITEM_RESTORED', { by: userId, itemId: id });
  });
}

// ---- Hareketler ----
function movesOf(db: DB, itemId: number, asOf?: string): Move[] {
  return db.prepare(`SELECT id, move_date AS date, kind, qty_milli AS qty, cost_cents AS cost FROM stock_moves m WHERE item_id = ? AND ${liveMove('m')} ${asOf ? 'AND move_date <= ?' : ''} ORDER BY id`).all(...(asOf ? [itemId, asOf] : [itemId])) as unknown as Move[];
}
export const itemState = (db: DB, itemId: number, asOf?: string): StockState => replay(movesOf(db, itemId, asOf));

export interface MoveInput { itemId: number; date: string; kind: MoveKind; qty: number; cost?: number | null; docId?: number | null; invoiceId?: number | null; note?: string }
/** Tek yazma yolu. Çağıran işlem (tx) içindedir. */
export function addMove(db: DB, userId: number, co: number, m: MoveInput, today = todayLocalDate()): number {
  if (!isValidDate(m.date) || m.date > today) bad('BAD_DATE', 'Tarih geçersiz veya gelecekte');
  if (!Number.isSafeInteger(m.qty) || m.qty < 0 || (m.qty === 0 && m.kind !== 'count')) bad('BAD_QTY', 'Miktar sıfırdan büyük olmalı');
  const costed = m.kind === 'opening' || m.kind === 'purchase' || m.kind === 'purchase_return', cost = costed ? m.cost ?? null : null;
  if (costed && (cost === null || !Number.isSafeInteger(cost) || cost < 0 || cost > MAX_CENTS)) bad('BAD_COST', 'Maliyet gerekli');
  const it = getItem(db, co, m.itemId); if (!it.track) bad('NOT_TRACKED', `${it.name}: stok takibi kapalı`);
  if (isPeriodLocked(db, co, periodOf(m.date))) bad('PERIOD_LOCKED', `${periodOf(m.date)} dönemi kilitli. Stok hareketi yazılmadı.`, 409);
  const id = Number(db.prepare('INSERT INTO stock_moves (company_id, item_id, move_date, kind, qty_milli, cost_cents, doc_id, invoice_id, note, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
    .run(co, m.itemId, m.date, m.kind, m.qty, cost, m.docId ?? null, m.invoiceId ?? null, (m.note ?? '').trim().slice(0, 200), userId, nowIso()).lastInsertRowid);
  appendAudit(db, co, 'STOCK_MOVED', { by: userId, moveId: id, itemId: m.itemId, kind: m.kind, date: m.date, qty: m.qty, cost, docId: m.docId ?? null, invoiceId: m.invoiceId ?? null });
  return id;
}
/** Elle hareket: açılış, sayım, fire. */
export function manualMove(db: DB, userId: number, co: number, m: { itemId: number; date: string; kind: string; qty: number; cost: number | null; note: string }, today = todayLocalDate()): { moveId: number; qty: number; value: number } {
  if (m.kind !== 'opening' && m.kind !== 'count' && m.kind !== 'waste') return bad('BAD_KIND', 'Hareket türü geçersiz');
  const kind: MoveKind = m.kind;
  if (kind === 'waste' && m.note.trim().length < 3) bad('REASON_REQUIRED', 'Fire için neden yazın');
  return tx(db, () => {
    assertCompany(db, co); getItem(db, co, m.itemId);
    if (kind === 'opening' && db.prepare(`SELECT 1 FROM stock_moves m WHERE item_id = ? AND kind = 'opening' AND ${liveMove('m')}`).get(m.itemId)) bad('OPENING_EXISTS', 'Bu ürünün açılış stoğu zaten girilmiş; önce onu iptal edin', 409);
    if (kind === 'waste' && isValidDate(m.date) && itemState(db, m.itemId, m.date).qty < m.qty) bad('NOT_ENOUGH', 'O gün elde bu kadar stok yok');
    const moveId = addMove(db, userId, co, { ...m, kind }, today), s = itemState(db, m.itemId);
    return { moveId, qty: s.qty, value: s.value };
  });
}
function cancelRow(db: DB, userId: number, co: number, id: number): void {
  const m = db.prepare('SELECT item_id AS itemId, move_date AS d FROM stock_moves WHERE id = ?').get(id) as { itemId: number; d: string };
  if (isPeriodLocked(db, co, periodOf(m.d))) bad('PERIOD_LOCKED', `${periodOf(m.d)} dönemi kilitli. Stok hareketi iptal edilmedi.`, 409);
  db.prepare("INSERT INTO stock_moves (company_id, item_id, move_date, kind, qty_milli, reverses_id, created_by, created_at) VALUES (?,?,?,'cancel',0,?,?,?)").run(co, m.itemId, m.d, id, userId, nowIso());
  appendAudit(db, co, 'STOCK_MOVE_CANCELLED', { by: userId, moveId: id });
}
export function cancelMove(db: DB, userId: number, co: number, id: number): void {
  tx(db, () => {
    const m = db.prepare(`SELECT kind, doc_id AS doc, ${liveMove('m')} AS live FROM stock_moves m WHERE id = ? AND company_id = ? AND kind <> 'cancel'`).get(id, co) as { kind: MoveKind; doc: number | null; live: number } | undefined;
    if (!m) throw new AppError(404, 'NOT_FOUND', 'Stok hareketi bulunamadı');
    if (!m.live) bad('ALREADY_CANCELLED', 'Bu hareket zaten iptal edilmiş', 409);
    if (m.doc !== null) bad('FROM_INVOICE', 'Bu hareket kesilen faturadan geliyor; iade belgesiyle düzeltin', 409);
    cancelRow(db, userId, co, id);
  });
}
export interface StockLine { id: number; code: string; name: string; unit: string; qty: number; value: number; avgE4: number | null; negative: boolean; noCost: boolean; archived: boolean }
export function stockList(db: DB, co: number, asOf: string): { asOf: string; items: StockLine[]; total: number } {
  if (!isValidDate(asOf)) bad('BAD_DATE', 'Tarih geçersiz');
  const items = listItems(db, co, true).filter((x) => x.track).map((x) => { const s = itemState(db, x.id, asOf); return { id: x.id, code: x.code, name: x.name, unit: x.unit, qty: s.qty, value: s.value, avgE4: s.qty > 0 ? Math.round((s.value * 100_000) / s.qty) : null, negative: s.negative, noCost: s.noCost, archived: x.archived }; }).filter((x) => !x.archived || x.qty !== 0);
  return { asOf, items, total: items.reduce((s, x) => s + x.value, 0) };
}
export function stockCsv(db: DB, co: number, asOf: string): string {
  const l = stockList(db, co, asOf); const rows = [['Kod', 'Ürün', 'Birim', 'Miktar', 'Ortalama maliyet', 'Stok değeri'], ...l.items.map((x) => [x.code, x.name, x.unit, formatDecimal(x.qty, 3), x.avgE4 === null ? '' : formatDecimal(x.avgE4, 4, 2), formatCents(x.value)]), ['TOPLAM', '', '', '', '', formatCents(l.total)]];
  return '\uFEFF' + rows.map((r) => r.map(csvCell).join(';')).join('\r\n') + '\r\n';
}
export function itemMoves(db: DB, co: number, id: number): { item: Item; state: Omit<StockState, 'rows'>; moves: unknown[] } {
  const item = getItem(db, co, id), { rows, ...state } = itemState(db, id); const at = new Map(rows.map((r) => [r.id, r]));
  const all = db.prepare(`SELECT m.id, m.move_date AS date, m.kind, m.qty_milli AS entered, m.note, m.doc_id AS docId, m.invoice_id AS invoiceId, NOT (${liveMove('m')}) AS void, COALESCE((SELECT number FROM issued_docs d WHERE d.id = m.doc_id), (SELECT supplier_name || ' ' || invoice_no FROM invoices v WHERE v.id = m.invoice_id), '') AS ref
    FROM stock_moves m WHERE m.item_id = ? AND m.kind <> 'cancel' ORDER BY m.move_date DESC, m.id DESC LIMIT 1000`).all(id) as Array<{ id: number }>;
  return { item, state, moves: all.map((m) => ({ ...m, ...(at.has(m.id) ? { delta: at.get(m.id)?.delta, cost: at.get(m.id)?.cost, qty: at.get(m.id)?.qty, value: at.get(m.id)?.value } : { delta: null, cost: null, qty: null, value: null }) })) };
}

// ---- Alıştan stoğa ----
interface Purchase { id: number; kind: string; party: string; no: string; date: string; expense: number; stocked: number; code: string; void: number }
/** expense: gidere yazılan tutar = net + indirilemeyen KDV (kararsız KDV girmez). */
const PURCHASE = `SELECT i.id, i.kind, i.supplier_name AS party, i.invoice_no AS no, i.invoice_date AS date, a.code, NOT ${live('i')} AS void,
  ABS(i.net_cents) + CASE COALESCE(i.vat_rule, i.vat_treatment) WHEN 'suspect' THEN 0 ELSE ABS(i.vat_cents) - ABS(COALESCE(i.deductible_vat_cents, CASE i.vat_treatment WHEN 'deductible' THEN i.vat_cents ELSE 0 END)) END AS expense,
  (SELECT COALESCE(SUM(m.cost_cents),0) FROM stock_moves m WHERE m.invoice_id = i.id AND ${liveMove('m')}) AS stocked FROM invoices i JOIN accounts a ON a.id = i.expense_account_id WHERE i.company_id = ?`;
const isStockable = (p: Purchase): boolean => !p.void && !(p.code in ASSET_ACCOUNTS);
export function stockPurchases(db: DB, co: number, period: string): unknown[] {
  return (db.prepare(`${PURCHASE} AND i.period = ? ORDER BY i.invoice_date DESC, i.id DESC LIMIT 1000`).all(co, period) as unknown as Purchase[]).filter(isStockable).map((p) => ({ ...p, lines: db.prepare('SELECT description, ABS(net_cents) AS net, vat_percent AS vatPercent FROM invoice_lines WHERE invoice_id = ? ORDER BY line_no').all(p.id) }));
}
export function stockFromInvoice(db: DB, userId: number, co: number, invoiceId: number, lines: Array<{ itemId: number; qty: number; cost: number }>, today = todayLocalDate()): { moves: number; left: number } {
  if (lines.length < 1 || lines.length > 100) bad('BAD_LINES', 'Kalem sayısı 1–100 olmalı');
  return tx(db, () => {
    const p = db.prepare(`${PURCHASE} AND i.id = ?`).get(co, invoiceId) as unknown as Purchase | undefined; if (!p) throw new AppError(404, 'NOT_FOUND', 'Fatura bulunamadı');
    if (!isStockable(p)) bad('NOT_STOCKABLE', p.void ? 'Bu alış iptal edilmiş' : 'Demirbaş alışı stoğa alınmaz', 409);
    const sum = lines.reduce((s, l) => s + l.cost, 0), left = p.expense - p.stocked;
    if (!Number.isSafeInteger(sum) || sum > left) bad('OVER_COST', `Stoğa yazılan maliyet, faturadan kalan tutarı (${formatCents(left)} €) aşıyor`, 409);
    for (const l of lines) addMove(db, userId, co, { itemId: l.itemId, date: p.date, kind: p.kind === 'credit_note' ? 'purchase_return' : 'purchase', qty: l.qty, cost: l.cost, invoiceId }, today);
    return { moves: lines.length, left: left - sum };
  });
}
/** Alış iptal edilince stok girişleri de iptal olur. Çağıran işlem içindedir. */
export function cancelInvoiceStock(db: DB, userId: number, co: number, invoiceId: number): MoveInput[] {
  const rows = db.prepare(`SELECT id, item_id AS itemId, move_date AS date, kind, qty_milli AS qty, cost_cents AS cost FROM stock_moves m WHERE invoice_id = ? AND ${liveMove('m')} ORDER BY id`).all(invoiceId) as unknown as Array<MoveInput & { id: number }>;
  for (const r of rows) cancelRow(db, userId, co, r.id); return rows;
}
/** KDV kararı değişen faturanın stok girişleri yeni kayda taşınır; maliyet yeni gider tutarına oranlanır. */
export function carryStock(db: DB, userId: number, co: number, rows: MoveInput[], oldExpense: number, invoiceId: number): void {
  if (!rows.length) return; const p = db.prepare(`${PURCHASE} AND i.id = ?`).get(co, invoiceId) as unknown as Purchase; let left = p.expense;
  const whole = rows.reduce((s, r) => s + (r.cost ?? 0), 0) === oldExpense;
  rows.forEach((r, k) => { const c = Math.min(left, whole && k === rows.length - 1 ? left : Math.round(((r.cost ?? 0) * p.expense) / oldExpense)); left -= c; addMove(db, userId, co, { itemId: r.itemId, date: r.date, kind: r.kind, qty: r.qty, cost: c, invoiceId }); });
}
export const purchaseExpense = (db: DB, co: number, invoiceId: number): number => (db.prepare(`${PURCHASE} AND i.id = ?`).get(co, invoiceId) as unknown as Purchase).expense;

// ---- Değeri deftere yazma ----
const liveVal = (db: DB, co: number): { asOf: string; entryId: number } | undefined => db.prepare(`SELECT as_of AS asOf, entry_id AS entryId FROM stock_valuations i WHERE company_id = ? AND ${live('i')} ORDER BY as_of DESC, id DESC LIMIT 1`).get(co) as { asOf: string; entryId: number } | undefined;
export const stockAccount = (db: DB, co: number): string => (db.prepare('SELECT account_code AS c FROM stock_setup WHERE company_id = ?').get(co) as { c: string } | undefined)?.c ?? ACCOUNT_CODES.stock;
const stockable = (a: { code: string; type: string } | undefined): boolean => a?.type === 'asset' && !['1010', '1020', '1200', '1310', '1810', '1820'].includes(a.code) && !/^15\d\d$/.test(a.code);
export function setStockAccount(db: DB, userId: number, co: number, code: string): void {
  tx(db, () => {
    assertCompany(db, co); if (code === stockAccount(db, co)) return;
    if (liveVal(db, co)) bad('ACCOUNT_FIXED', 'Stok değeri deftere yazılmış; hesap artık değişmez', 409);
    if (code === ACCOUNT_CODES.stock) systemAccount(db, co, code); if (!stockable(accountByCode(db, co, code))) bad('BAD_ACCOUNT', 'Stok hesabı geçersiz');
    db.prepare('INSERT INTO stock_setup (company_id, account_code, updated_by, updated_at) VALUES (?,?,?,?) ON CONFLICT(company_id) DO UPDATE SET account_code = excluded.account_code, updated_by = excluded.updated_by, updated_at = excluded.updated_at').run(co, code, userId, nowIso());
    appendAudit(db, co, 'STOCK_ACCOUNT_SET', { by: userId, code });
  });
}
export interface ValuationPreview { asOf: string; account: string; accounts: Array<{ code: string; name: string }>; fixed: boolean; value: number; ledger: number; diff: number; opening: number; needsChoice: boolean; blocked: string[]; last: string | null }
export function previewValuation(db: DB, co: number, asOf: string, today = todayLocalDate()): ValuationPreview {
  if (!isValidDate(asOf)) bad('BAD_DATE', 'Tarih geçersiz'); assertCompany(db, co);
  const account = stockAccount(db, co), l = stockList(db, co, asOf), last = liveVal(db, co)?.asOf ?? null, blocked: string[] = [];
  const ledger = (db.prepare('SELECT COALESCE(SUM(j.debit_cents - j.credit_cents),0) AS b FROM journal_lines j JOIN journal_entries e ON e.id = j.entry_id JOIN accounts a ON a.id = j.account_id WHERE a.company_id = ? AND a.code = ? AND e.entry_date <= ?').get(co, account, asOf) as { b: number }).b;
  if (asOf !== lastDayOf(periodOf(asOf))) blocked.push('Ayın son gününü seçin'); if (asOf >= today) blocked.push('Ay henüz bitmedi');
  if (last && last > asOf) blocked.push('Daha sonraki bir ayın stok değeri yazılmış; önce onu iptal edin');
  if (isPeriodLocked(db, co, periodOf(asOf))) blocked.push('Ay kilitli');
  for (const x of l.items) if (x.negative) blocked.push(`${x.name}: stok eksi (${formatDecimal(x.qty, 3)} ${x.unit}); eksik alışı ya da sayımı girin`); else if (x.noCost) blocked.push(`${x.name}: maliyeti yok; açılış stoğunu ya da alışını girin`);
  const opening = (db.prepare(`SELECT COALESCE(SUM(cost_cents),0) AS s FROM stock_moves m WHERE company_id = ? AND kind = 'opening' AND move_date <= ? AND ${liveMove('m')}`).get(co, asOf) as { s: number }).s;
  const accounts = (db.prepare("SELECT code, name, type FROM accounts WHERE company_id = ? AND type = 'asset' ORDER BY code").all(co) as Array<{ code: string; name: string; type: string }>).filter(stockable).map(({ code, name }) => ({ code, name }));
  if (!accounts.some((a) => a.code === ACCOUNT_CODES.stock)) accounts.unshift({ code: ACCOUNT_CODES.stock, name: 'Mal stoku' });
  return { asOf, account, accounts, fixed: last !== null, value: l.total, ledger, diff: l.total - ledger, opening, needsChoice: last === null && ledger === 0 && opening > 0, blocked, last };
}
/** openingTo: defterde hiç yokken girilen açılış stoğunun karşı hesabı. */
export function postValuation(db: DB, userId: number, co: number, i: { asOf: string; expectedDiff: number; openingTo: string }, today = todayLocalDate()): { entryId: number; entryNo: number; diff: number } {
  return tx(db, () => {
    const p = previewValuation(db, co, i.asOf, today); if (p.blocked.length) throw new AppError(409, 'STOCK_BLOCKED', p.blocked[0] as string, p.blocked);
    if (p.diff !== i.expectedDiff) bad('CHANGED', 'Hesap ekrandakinden farklı çıktı; sayfayı yenileyin', 409);
    if (p.diff === 0) bad('NOTHING_DUE', 'Defterdeki stok zaten bu değerde', 409);
    if (p.needsChoice && i.openingTo !== 'equity' && i.openingTo !== 'goods') bad('OPENING_CHOICE', 'Açılış stoğunun karşı hesabını seçin');
    const acc = p.account === ACCOUNT_CODES.stock ? systemAccount(db, co, p.account) : (accountByCode(db, co, p.account)?.id ?? bad('BAD_ACCOUNT', 'Stok hesabı geçersiz'));
    const toEquity = p.needsChoice && i.openingTo === 'equity' ? p.opening : 0, goods = p.diff - toEquity; // artı: 5010 alacak
    const side = (accountId: number, x: number) => ({ accountId, debitCents: Math.max(x, 0), creditCents: Math.max(-x, 0), memo: 'Stok değeri' });
    const lines = [side(acc, p.diff), ...(toEquity ? [side(systemAccount(db, co, ACCOUNT_CODES.equity), -toEquity)] : []), ...(goods ? [side(systemAccount(db, co, ACCOUNT_CODES.goods), -goods)] : [])];
    const e = postEntry(db, { companyId: co, userId, date: i.asOf, sourceType: 'stock', description: `Stok değeri ${i.asOf.split('-').reverse().join('.')}`, lines });
    db.prepare('INSERT INTO stock_valuations (company_id, as_of, entry_id, value_cents, created_by, created_at) VALUES (?,?,?,?,?,?)').run(co, i.asOf, e.entryId, p.value, userId, nowIso());
    appendAudit(db, co, 'STOCK_VALUED', { by: userId, asOf: i.asOf, value: p.value, diff: p.diff, openingTo: toEquity ? 'equity' : 'goods', entryId: e.entryId });
    return { entryId: e.entryId, entryNo: e.entryNo, diff: p.diff };
  });
}
/** Sonraki ayın değeri yazılmışken öncekinin fişi iptal edilmez. */
export function assertStockVoidable(db: DB, co: number, entryId: number): void {
  const v = db.prepare('SELECT as_of AS d FROM stock_valuations WHERE entry_id = ?').get(entryId) as { d: string } | undefined, last = v && liveVal(db, co);
  if (v && last && last.asOf > v.d) bad('LATER_STOCK', 'Daha sonraki bir ayın stok değeri yazılmış; önce onu iptal edin', 409);
}
