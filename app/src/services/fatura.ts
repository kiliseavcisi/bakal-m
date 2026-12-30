// Fatura, iade belgesi ve teklif kesme (docs/FATURA_TEKLIF_STOK_V8.md §3A-3C). Deftere tek yoldan (createSale) yazılır; kasadan geçen satış deftere yazılmaz.
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { isValidDate, periodOf, todayLocalDate, yearOf } from '../core/dates.ts';
import { NO_VAT_NOTE, ZERO_NOTE, calcLine, creditShare, docNumber, formatDecimal, issuedLate, mulDiv } from '../core/fatura.ts';
import { normalizeId, normalizeInvoiceNo, supplierKey } from '../core/keys.ts';
import { MAX_CENTS, formatCents } from '../core/money.ts';
import { isAllowedRate } from '../core/vat.ts';
import { appendAudit } from './audit.ts';
import { isPeriodLocked, moneyAccount } from './ledger.ts';
import { ZERO_BOXES, createSale } from './sales.ts';
import { addMove, getItem, itemState } from './stok.ts';

const bad = (code: string, m: string, status = 422): never => { throw new AppError(status, code, m); };
const tr = (d: string): string => d.split('-').reverse().join('.');
const CASH_LIMIT = 200_000; // 19/2026 sayılı karar, 1 Haziran 2026'dan beri

// ---- Satıcı bilgisi ----
export interface Settings { vatNo: string; bankName: string; iban: string; prefix: string; firstYear: number; firstNo: number; dueDays: number; note: string }
export interface Seller { name: string; taxId: string; vatNo: string; vat: boolean; address: string; email: string; phone: string; bankName: string; iban: string; note: string }
const EMPTY: Settings = { vatNo: '', bankName: '', iban: '', prefix: '', firstYear: 0, firstNo: 1, dueDays: 15, note: '' };
export function getSettings(db: DB, co: number): Settings {
  const r = db.prepare('SELECT vat_no AS vatNo, bank_name AS bankName, iban, prefix, first_year AS firstYear, first_no AS firstNo, due_days AS dueDays, note FROM invoice_settings WHERE company_id = ?').get(co) as unknown as Settings | undefined;
  return r ? { ...r } : { ...EMPTY };
}
function sellerOf(db: DB, co: number): { seller: Seller; missing: string[]; settings: Settings } {
  const c = db.prepare('SELECT name, tax_id AS taxId, vat_registered AS vat, address, email, phone FROM companies WHERE id = ? AND deleted_at IS NULL').get(co) as { name: string; taxId: string; vat: number; address: string; email: string; phone: string } | undefined;
  if (!c) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  const s = getSettings(db, co), missing: string[] = [];
  if (!c.taxId.trim()) missing.push('vergi numarası'); if (!c.address.trim()) missing.push('adres'); if (c.vat && !s.vatNo.trim()) missing.push('KDV numarası');
  return { seller: { ...c, vat: c.vat === 1, vatNo: c.vat ? s.vatNo : '', bankName: s.bankName, iban: s.iban, note: s.note }, missing, settings: s };
}
const issuedCount = (db: DB, co: number, year: number): number => (db.prepare("SELECT COUNT(*) AS n FROM issued_docs WHERE company_id = ? AND kind = 'invoice' AND fiscal_year = ?").get(co, year) as { n: number }).n;
export function settingsView(db: DB, co: number, today = todayLocalDate()): Settings & { missing: string[]; next: string; canSetFirst: boolean; year: number } {
  const { missing, settings } = sellerOf(db, co), year = yearOf(today);
  return { ...settings, firstNo: settings.firstYear === year ? settings.firstNo : 1, missing, next: docNumber('invoice', settings.prefix, year, nextSeq(db, co, 'invoice', year, settings)), canSetFirst: issuedCount(db, co, year) === 0, year };
}
export function saveSettings(db: DB, userId: number, co: number, i: Omit<Settings, 'firstYear'>, today = todayLocalDate()): void {
  const iban = i.iban.replace(/\s/g, '').toUpperCase(), prefix = i.prefix.trim().toUpperCase(), year = yearOf(today);
  if (i.vatNo.trim() && !/^[A-Z0-9]{6,15}$/.test(normalizeId(i.vatNo))) bad('BAD_VAT_NO', 'KDV numarası 6-15 harf ya da rakam olmalı');
  if (iban && !ibanOk(iban)) bad('BAD_IBAN', 'IBAN geçersiz; rakamları kontrol edin');
  if (!/^[A-Z0-9]{0,6}(-?)$/.test(prefix) || prefix === '-' || /^(NK|OF)-?$/.test(prefix)) bad('BAD_PREFIX', 'Ön ek en çok 6 harf ya da rakam olabilir; NK ve OF kullanılamaz');
  if (!Number.isSafeInteger(i.firstNo) || i.firstNo < 1 || i.firstNo > 999_999) bad('BAD_FIRST', 'Başlangıç numarası 1-999999 olmalı');
  if (!Number.isSafeInteger(i.dueDays) || i.dueDays < 0 || i.dueDays > 365) bad('BAD_DUE', 'Vade 0-365 gün olmalı');
  tx(db, () => {
    sellerOf(db, co); const old = getSettings(db, co), cur = old.firstYear === year ? old.firstNo : 1;
    if (issuedCount(db, co, year) > 0 && (cur !== i.firstNo || old.prefix !== prefix)) bad('SERIES_STARTED', `${year} için fatura kesilmiş; ön ek ve başlangıç numarası yıl sonuna kadar değişmez`, 409);
    db.prepare(`INSERT INTO invoice_settings (company_id, vat_no, bank_name, iban, prefix, first_year, first_no, due_days, note, updated_by, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(company_id) DO UPDATE SET vat_no = excluded.vat_no, bank_name = excluded.bank_name, iban = excluded.iban, prefix = excluded.prefix, first_year = excluded.first_year, first_no = excluded.first_no, due_days = excluded.due_days, note = excluded.note, updated_by = excluded.updated_by, updated_at = excluded.updated_at`)
      .run(co, i.vatNo.trim(), i.bankName.trim().slice(0, 80), iban, prefix, year, i.firstNo, i.dueDays, i.note.trim().slice(0, 300), userId, nowIso());
    appendAudit(db, co, 'INVOICE_SETTINGS', { by: userId, vatNo: i.vatNo.trim(), iban, prefix, firstNo: i.firstNo, year });
  });
}
/** ISO 7064 mod 97: tek rakam hatasını yakalar. */
export function ibanOk(s: string): boolean {
  if (!/^[A-Z]{2}\d{2}[A-Z0-9]{10,30}$/.test(s) || (s.startsWith('XK') && s.length !== 20)) return false;
  let m = 0; for (const ch of s.slice(4) + s.slice(0, 4)) for (const d of String(parseInt(ch, 36))) m = (m * 10 + Number(d)) % 97; return m === 1;
}
type Series = 'invoice' | 'credit_note' | 'quote';
function nextSeq(db: DB, co: number, kind: Series, year: number, s: Settings): number {
  const r = db.prepare('SELECT value AS v FROM counters WHERE company_id = ? AND fiscal_year = ? AND name = ?').get(co, year, `doc:${kind}`) as { v: number } | undefined;
  return r ? r.v + 1 : kind === 'invoice' && s.firstYear === year ? s.firstNo : 1;
}
/** Numara aynı işlemde harcanır; işlem geri dönerse numara da döner. */
function takeSeq(db: DB, co: number, kind: Series, year: number, s: Settings): number {
  const n = nextSeq(db, co, kind, year, s);
  db.prepare('INSERT INTO counters (company_id, fiscal_year, name, value) VALUES (?,?,?,?) ON CONFLICT(company_id, fiscal_year, name) DO UPDATE SET value = excluded.value').run(co, year, `doc:${kind}`, n); return n;
}

// ---- Ortak belge girdisi ----
export interface Customer { kind: 'business' | 'person'; name: string; taxId: string; vatNo: string; address: string }
export interface DocLine { itemId: number | null; description: string; unit: string; qtyMilli: number; priceE4: number; discountBp: number; vatPercent: number; zeroBox: string; zeroNote: string }
export interface DocInput { date: string; customer: Customer; priceMode: 'net' | 'gross'; lines: DocLine[]; note: string }
export interface Computed { lines: Array<DocLine & { amount: number; net: number; vat: number; total: number; unitNetE4: number }>; net: number; vat: number; total: number; rates: Array<{ pct: number; net: number; vat: number }> }
const rates = (l: Array<{ vatPercent: number; net: number; vat: number }>): Computed['rates'] => [18, 8, 0].filter((p) => l.some((x) => x.vatPercent === p)).map((pct) => ({ pct, net: l.filter((x) => x.vatPercent === pct).reduce((s, x) => s + x.net, 0), vat: l.filter((x) => x.vatPercent === pct).reduce((s, x) => s + x.vat, 0) }));
function compute(db: DB, co: number, i: DocInput, vatReg: boolean, quote = false): Computed { // teklifte adres ve vergi no sonradan tamamlanabilir
  const c = i.customer;
  if (i.priceMode !== 'net' && i.priceMode !== 'gross') bad('BAD_INPUT', 'Fiyat türü geçersiz');
  if (c.kind !== 'business' && c.kind !== 'person') bad('BAD_INPUT', 'Alıcı türü geçersiz');
  if (!c.name.trim() || c.name.length > 200) bad('CUSTOMER', 'Müşteri adı gerekli');
  if ((!quote && !c.address.trim()) || c.address.length > 300) bad('CUSTOMER_ADDRESS', 'Müşterinin adresi gerekli');
  if (!quote && c.kind === 'business' && !normalizeId(c.taxId)) bad('CUSTOMER_TAX', 'İşletmeye kesilen faturada vergi numarası gerekli');
  if (i.lines.length < 1 || i.lines.length > 100) bad('BAD_LINES', 'Kalem sayısı 1–100 olmalı');
  const lines = i.lines.map((l0, k) => {
    const at = `Kalem ${k + 1}: `, it = l0.itemId === null ? null : getItem(db, co, l0.itemId);
    const l = { ...l0, description: l0.description.trim() || it?.name || '', unit: it?.unit ?? l0.unit.trim(), zeroBox: l0.vatPercent === 0 ? l0.zeroBox : '', zeroNote: l0.vatPercent === 0 ? l0.zeroNote.trim() : '' };
    if (it?.archived) bad('ITEM_ARCHIVED', `${at}ürün kullanımdan kaldırılmış`);
    if (!l.description || l.description.length > 200) bad('LINE_TEXT', `${at}açıklama gerekli`);
    if (!l.unit || l.unit.length > 12) bad('LINE_UNIT', `${at}birim gerekli`);
    if (![l.qtyMilli, l.priceE4, l.discountBp].every((x) => Number.isSafeInteger(x) && x >= 0) || l.qtyMilli === 0 || l.discountBp > 9999) bad('LINE_NUMBERS', `${at}miktar, fiyat ya da indirim geçersiz`);
    if (!isAllowedRate(l.vatPercent, i.date)) bad('BAD_RATE', `${at}%${l.vatPercent} bu tarihte tanımlı değil`);
    if (!vatReg) { if (l.vatPercent > 0) bad('NOT_VAT_REGISTERED', 'Firma KDV mükellefi değil; satışta KDV olamaz'); l.zeroBox = '9'; l.zeroNote = NO_VAT_NOTE; }
    if (l.vatPercent === 0) { if (!(ZERO_BOXES as readonly string[]).includes(l.zeroBox)) bad('ZERO_REASON', `${at}KDV'siz satışın nedenini seçin`); l.zeroNote = (l.zeroNote || (ZERO_NOTE[l.zeroBox] as string)).slice(0, 200); }
    let x; try { x = calcLine(l, i.priceMode); } catch { return bad('LINE_BIG', `${at}tutar çok büyük`); }
    if (x.net <= 0) bad('LINE_NONPOSITIVE', `${at}tutar sıfırdan büyük olmalı`);
    return { ...l, ...x };
  });
  const net = lines.reduce((s, l) => s + l.net, 0), vat = lines.reduce((s, l) => s + l.vat, 0); if (net + vat > MAX_CENTS) bad('LINE_BIG', 'Toplam çok büyük');
  return { lines, net, vat, total: net + vat, rates: rates(lines) };
}

// ---- Fatura ----
export interface IssueInput extends DocInput { supplyDate: string; dueDate: string; paidAccountCode: string; couponNo: string; quoteId: number | null; quoteRev: number | null }
export interface Warning { code: string; message: string }
export interface IssuePreview extends Computed { number: string; seller: Seller; warnings: Warning[]; date: string; supplyDate: string; dueDate: string }

function check(db: DB, co: number, i: IssueInput, today: string): IssuePreview & { settings: Settings; bookDate: string } {
  const { seller, missing, settings } = sellerOf(db, co);
  if (missing.length) bad('SELLER_MISSING', `Fatura kesmek için firmanın eksik bilgisi var: ${missing.join(', ')}`);
  if (!isValidDate(i.date) || !isValidDate(i.supplyDate)) bad('BAD_DATE', 'Tarih geçersiz');
  if (i.date > today) bad('FUTURE_DATE', 'Fatura tarihi gelecekte olamaz');
  if (i.supplyDate > i.date) bad('SUPPLY_LATER', 'Teslim tarihi fatura tarihinden sonra olamaz');
  if (i.dueDate && (!isValidDate(i.dueDate) || i.dueDate < i.date)) bad('BAD_DUE', 'Vade fatura tarihinden önce olamaz');
  const year = yearOf(i.date), prev = db.prepare("SELECT issue_date AS d, number AS no FROM issued_docs WHERE company_id = ? AND kind = 'invoice' ORDER BY issue_date DESC, id DESC LIMIT 1").get(co) as { d: string; no: string } | undefined;
  if (prev && prev.d > i.date) bad('BEFORE_LAST', `Son fatura (${prev.no}) ${tr(prev.d)} tarihli; yeni fatura ondan eski tarihli olamaz. Teslim tarihini ayrıca yazabilirsiniz.`);
  const period = periodOf(i.supplyDate); if (isPeriodLocked(db, co, period)) bad('PERIOD_LOCKED', `${period} dönemi kilitli. Fatura kesilmedi; teslim o aydaysa önce kilidi açın.`, 409);
  if (i.couponNo.length > 40) bad('TOO_LONG', 'Kupon numarası çok uzun'); if (i.paidAccountCode) moneyAccount(db, co, i.paidAccountCode);
  const c = compute(db, co, i, seller.vat), number = docNumber('invoice', settings.prefix, year, nextSeq(db, co, 'invoice', year, settings)), warnings: Warning[] = [], w = (code: string, message: string): void => { warnings.push({ code, message }); };
  const hit = db.prepare(`SELECT id FROM sales i WHERE company_id = ? AND kind = 'invoice' AND doc_no_norm = ? AND ${live('i')}`).get(co, normalizeInvoiceNo(number)) as { id: number } | undefined;
  if (hit) bad('NUMBER_TAKEN', `${number} numarası elle girilmiş bir satışta kullanılmış (satış #${hit.id}). Ayarlardan başlangıç numarasını yükseltin ya da o kaydı düzeltin.`, 409);
  const coupon = i.couponNo.trim() !== '';
  if (i.customer.kind === 'person' && !coupon) w('CONSUMER', 'Son tüketiciye satışta fiskal kupon zorunludur. Satış kasadan geçtiyse kupon numarasını yazın; yoksa KDV iki kez sayılır ya da kupon eksik kalır.');
  if (i.customer.kind === 'person' && i.paidAccountCode === '1010' && c.total > CASH_LIMIT) w('CASH_LIMIT', 'Tüketiciyle 2.000 € üstü işlem nakit olamaz; banka ya da kart gerekir.');
  const z = db.prepare(`SELECT 1 FROM sales i WHERE company_id = ? AND kind = 'daily' AND sale_date = ? AND ${live('i')}`).get(co, i.supplyDate);
  if (z && !coupon) w('Z_DAY', `${tr(i.supplyDate)} günü için kasa satışı kayıtlı. Bu satış kasadan da geçtiyse kupon numarasını yazın; yoksa iki kez sayılır.`);
  if (!z && coupon) w('NO_Z', `${tr(i.supplyDate)} gününün Z raporu henüz girilmemiş. Bu fatura deftere yazılmaz; satış ancak Z raporuyla deftere girer.`);
  if (issuedLate(i.supplyDate, i.date)) w('LATE', 'Fatura, teslim ayını izleyen ayın 15\'inden önce kesilmeliydi (05/L-037 m. 44).');
  if (!coupon) { const s = db.prepare(`SELECT id, doc_no AS no FROM sales i WHERE company_id = ? AND kind = 'invoice' AND sale_date = ? AND total_cents = ? AND customer_key = ? AND ${live('i')}`).get(co, i.supplyDate, c.total, supplierKey(i.customer.taxId, i.customer.name)) as { id: number; no: string } | undefined; if (s) w('SIMILAR', `Bu müşteriye aynı gün aynı tutarda satış zaten kayıtlı (${s.no || `#${s.id}`}).`); }
  const need = new Map<number, number>(); for (const l of c.lines) if (l.itemId !== null) need.set(l.itemId, (need.get(l.itemId) ?? 0) + l.qtyMilli);
  for (const [id, q] of need) { const it = getItem(db, co, id); if (!it.track) continue; const left = itemState(db, id).qty - q; if (left < 0) w(`STOCK:${id}`, `${it.name}: stok yetmiyor, ${formatDecimal(left, 3)} ${it.unit} olur.`); }
  if (i.quoteId !== null) {
    const q = getQuote(db, co, i.quoteId); if (q.status !== 'open') bad('QUOTE_CLOSED', 'Bu teklif açık değil', 409); if (q.rev !== i.quoteRev) bad('CHANGED', 'Teklif bu arada değişti; yeniden açın', 409);
    if (q.validUntil < i.date) w('QUOTE_EXPIRED', `Teklifin süresi ${tr(q.validUntil)} günü bitti.`);
  }
  return { ...c, number, seller, warnings, settings, bookDate: i.supplyDate, date: i.date, supplyDate: i.supplyDate, dueDate: i.dueDate };
}
export function previewIssue(db: DB, co: number, i: IssueInput, today = todayLocalDate()): IssuePreview { const { settings: _s, bookDate: _b, ...p } = check(db, co, i, today); return p; }
const ackAll = (w: Warning[], acks: string[]): void => { const open = w.filter((x) => !acks.includes(x.code)); if (open.length) throw new AppError(409, 'CONFIRM', (open[0] as Warning).message, open); };

const INS = `INSERT INTO issued_docs (company_id, kind, fiscal_year, seq, number, issue_date, supply_date, due_date, customer_kind, customer_name, customer_tax_id, customer_vat_no, customer_address, customer_key, price_mode, net_cents, vat_cents, total_cents, paid_code, coupon_no, note, seller_json, quote_id, original_id, reason, credit_mode, sale_id, acks, created_by, created_at) VALUES (${Array(30).fill('?').join(',')})`;
const INSL = `INSERT INTO issued_lines (doc_id, line_no, item_id, description, unit, qty_milli, price_e4, unit_net_e4, discount_bp, net_cents, vat_percent, vat_cents, zero_box, zero_note, original_line_id) VALUES (${Array(15).fill('?').join(',')})`;
export interface Issued { id: number; number: string; total: number; entryNo: number | null }
export function issueInvoice(db: DB, userId: number, co: number, i: IssueInput, o: { expectedTotal: number; acks: string[] }, today = todayLocalDate()): Issued {
  return tx(db, () => {
    const p = check(db, co, i, today); if (p.total !== o.expectedTotal) bad('CHANGED', 'Toplam ekrandakinden farklı çıktı; yeniden önizleyin', 409); ackAll(p.warnings, o.acks);
    const c = i.customer, year = yearOf(i.date), seq = takeSeq(db, co, 'invoice', year, p.settings), number = docNumber('invoice', p.settings.prefix, year, seq), coupon = i.couponNo.trim();
    const sale = coupon ? null : createSale(db, userId, co, { kind: 'invoice', customerName: c.name.trim(), customerTaxId: c.taxId.trim(), docNo: number, date: p.bookDate, priceMode: i.priceMode, paidAccountCode: i.paidAccountCode || undefined, acknowledgePossibleDuplicate: true,
      lines: p.lines.map((l) => ({ description: l.description, amountCents: l.amount, vatPercent: l.vatPercent, zeroBox: l.zeroBox || null })) }, today);
    if (sale && sale.total !== p.total) throw new Error('fatura ile defter toplamı farklı');
    const id = Number(db.prepare(INS).run(co, 'invoice', year, seq, number, i.date, i.supplyDate, i.dueDate, c.kind, c.name.trim(), c.taxId.trim(), c.vatNo.trim(), c.address.trim(), supplierKey(c.taxId, c.name), i.priceMode, p.net, p.vat, p.total, i.paidAccountCode, coupon, i.note.trim().slice(0, 500), JSON.stringify(p.seller), i.quoteId, null, '', null, sale?.saleId ?? null, o.acks.join(',').slice(0, 500), userId, nowIso()).lastInsertRowid);
    const ins = db.prepare(INSL);
    p.lines.forEach((l, k) => {
      ins.run(id, k + 1, l.itemId, l.description, l.unit, l.qtyMilli, l.priceE4, l.unitNetE4, l.discountBp, l.net, l.vatPercent, l.vat, l.zeroBox, l.zeroNote, null);
      if (l.itemId !== null && getItem(db, co, l.itemId).track) addMove(db, userId, co, { itemId: l.itemId, date: i.supplyDate, kind: 'sale', qty: l.qtyMilli, docId: id }, today);
    });
    if (i.quoteId !== null) db.prepare("UPDATE quotes SET status = 'invoiced', updated_at = ? WHERE id = ?").run(nowIso(), i.quoteId);
    appendAudit(db, co, 'INVOICE_ISSUED', { by: userId, id, number, total: p.total, saleId: sale?.saleId ?? null, coupon, quoteId: i.quoteId, acks: o.acks });
    return { id, number, total: p.total, entryNo: sale?.entryNo ?? null };
  });
}

// ---- Okuma ----
interface Row { id: number; kind: 'invoice' | 'credit_note'; number: string; date: string; supplyDate: string; dueDate: string; cKind: 'business' | 'person'; cName: string; cTax: string; cVat: string; cAddr: string; net: number; vat: number; total: number; paid: string; coupon: string; note: string; seller: string; quoteId: number | null; originalId: number | null; reason: string; creditMode: 'return' | 'price' | null; saleId: number | null }
const DOC = `SELECT id, kind, number, issue_date AS date, supply_date AS supplyDate, due_date AS dueDate, customer_kind AS cKind, customer_name AS cName, customer_tax_id AS cTax, customer_vat_no AS cVat, customer_address AS cAddr, net_cents AS net, vat_cents AS vat, total_cents AS total, paid_code AS paid, coupon_no AS coupon, note, seller_json AS seller, quote_id AS quoteId, original_id AS originalId, reason, credit_mode AS creditMode, sale_id AS saleId FROM issued_docs WHERE company_id = ? AND id = ?`;
export interface IssuedLine { id: number; itemId: number | null; description: string; unit: string; qtyMilli: number; priceE4: number; unitNetE4: number; discountBp: number; net: number; vatPercent: number; vat: number; zeroBox: string; zeroNote: string; creditedQty: number; creditedNet: number; creditedVat: number }
const docRow = (db: DB, co: number, id: number): Row => (db.prepare(DOC).get(co, id) as unknown as Row | undefined) ?? bad('NOT_FOUND', 'Fatura bulunamadı', 404);
const linesOf = (db: DB, id: number): IssuedLine[] => db.prepare(`SELECT l.id, l.item_id AS itemId, l.description, l.unit, l.qty_milli AS qtyMilli, l.price_e4 AS priceE4, l.unit_net_e4 AS unitNetE4, l.discount_bp AS discountBp, l.net_cents AS net, l.vat_percent AS vatPercent, l.vat_cents AS vat, l.zero_box AS zeroBox, l.zero_note AS zeroNote,
  (SELECT COALESCE(SUM(c.qty_milli),0) FROM issued_lines c WHERE c.original_line_id = l.id) AS creditedQty, (SELECT COALESCE(SUM(c.net_cents),0) FROM issued_lines c WHERE c.original_line_id = l.id) AS creditedNet, (SELECT COALESCE(SUM(c.vat_cents),0) FROM issued_lines c WHERE c.original_line_id = l.id) AS creditedVat FROM issued_lines l WHERE l.doc_id = ? ORDER BY l.line_no`).all(id) as unknown as IssuedLine[];
export function getIssued(db: DB, co: number, id: number): unknown {
  const { seller, cKind, cName, cTax, cVat, cAddr, ...r } = docRow(db, co, id), lines = linesOf(db, id);
  return { ...r, seller: JSON.parse(seller) as Seller, customer: { kind: cKind, name: cName, taxId: cTax, vatNo: cVat, address: cAddr }, lines, rates: rates(lines), original: r.originalId === null ? null : db.prepare('SELECT id, number, issue_date AS date FROM issued_docs WHERE id = ?').get(r.originalId), credits: db.prepare('SELECT id, number, issue_date AS date, total_cents AS total FROM issued_docs WHERE original_id = ? ORDER BY id').all(id) };
}
export const listIssued = (db: DB, co: number, period: string): unknown[] => db.prepare(`SELECT d.id, d.kind, d.number, d.issue_date AS date, d.supply_date AS supplyDate, d.due_date AS dueDate, d.customer_name AS customer, d.net_cents AS net, d.vat_cents AS vat, d.total_cents AS total, d.coupon_no AS coupon, d.paid_code AS paid, (SELECT number FROM issued_docs o WHERE o.id = d.original_id) AS original,
  (SELECT COALESCE(SUM(c.total_cents),0) FROM issued_docs c WHERE c.original_id = d.id) AS credited FROM issued_docs d WHERE d.company_id = ? AND substr(d.issue_date,1,7) = ? ORDER BY d.issue_date DESC, d.id DESC LIMIT 2000`).all(co, period);
/** Formu doldurmak için bilinen müşteriler: en son kullanılan bilgi geçerli. */
export function knownCustomers(db: DB, co: number): Customer[] {
  const m = new Map<string, Customer>();
  for (const r of db.prepare("SELECT customer_key AS k, 'business' AS kind, customer_name AS name, customer_tax_id AS taxId, '' AS vatNo, '' AS address FROM sales WHERE company_id = ? AND customer_name <> '' ORDER BY id").all(co) as unknown as Array<Customer & { k: string }>) m.set(r.k, { kind: r.taxId ? 'business' : 'person', name: r.name, taxId: r.taxId, vatNo: '', address: '' });
  for (const r of db.prepare('SELECT customer_key AS k, customer_kind AS kind, customer_name AS name, customer_tax_id AS taxId, customer_vat_no AS vatNo, customer_address AS address FROM issued_docs WHERE company_id = ? ORDER BY id').all(co) as unknown as Array<Customer & { k: string }>) { const { k, ...c } = r; m.set(k, { ...c }); }
  return [...m.values()].sort((a, b) => a.name.localeCompare(b.name, 'tr')).slice(0, 3000);
}
/** Kesilen faturanın fişi Defter'den iptal edilmez; numara boşta kalırdı. */
export function assertNotIssued(db: DB, entryId: number): void {
  const d = db.prepare('SELECT d.number AS no FROM issued_docs d JOIN sales s ON s.id = d.sale_id WHERE s.entry_id = ?').get(entryId) as { no: string } | undefined;
  if (d) bad('ISSUED_DOC', `${d.no} kesilmiş bir belge; iptal edilemez. Düzeltmek için "Fatura ve teklif" bölümünden iade belgesi kesin.`, 409);
}

// ---- İade belgesi (nota kreditore) ----
export interface CreditInput { date: string; mode: 'return' | 'price'; reason: string; restock: boolean; paidAccountCode: string; couponNo: string; lines: Array<{ lineId: number; qtyMilli?: number; netCents?: number }> }
export interface CreditPreview { number: string; net: number; vat: number; total: number; lines: Array<IssuedLine & { cQty: number; cNet: number; cVat: number }>; warnings: Warning[] }
function checkCredit(db: DB, co: number, id: number, i: CreditInput, today: string): CreditPreview & { doc: Row; settings: Settings } {
  const doc = docRow(db, co, id), settings = getSettings(db, co); if (doc.kind !== 'invoice') bad('NOT_INVOICE', 'İade belgesi yalnız faturaya kesilir', 409);
  if (i.mode !== 'return' && i.mode !== 'price') bad('BAD_INPUT', 'İade türü geçersiz'); if (i.reason.trim().length < 3 || i.reason.length > 200) bad('REASON_REQUIRED', 'İade nedenini yazın');
  if (!isValidDate(i.date) || i.date > today) bad('BAD_DATE', 'Tarih geçersiz veya gelecekte'); if (i.date < doc.date) bad('BEFORE_INVOICE', 'İade tarihi faturadan önce olamaz');
  const prev = db.prepare("SELECT issue_date AS d, number AS no FROM issued_docs WHERE company_id = ? AND kind = 'credit_note' ORDER BY issue_date DESC, id DESC LIMIT 1").get(co) as { d: string; no: string } | undefined;
  if (prev && prev.d > i.date) bad('BEFORE_LAST', `Son iade belgesi (${prev.no}) ${tr(prev.d)} tarihli; yenisi ondan eski tarihli olamaz.`);
  if (isPeriodLocked(db, co, periodOf(i.date))) bad('PERIOD_LOCKED', `${periodOf(i.date)} dönemi kilitli. İade belgesi kesilmedi.`, 409);
  if (doc.coupon && !i.couponNo.trim()) bad('COUPON_REQUIRED', 'Fatura kasadan geçmiş; önce kasada iade alın ve iade kuponunun numarasını yazın'); if (!doc.coupon && i.couponNo.trim()) bad('BAD_INPUT', 'Bu fatura kasadan geçmemiş; kupon numarası yazılmaz');
  if (i.couponNo.length > 40) bad('TOO_LONG', 'Kupon numarası çok uzun'); if (i.paidAccountCode) moneyAccount(db, co, i.paidAccountCode);
  const all = linesOf(db, id), seen = new Set<number>(); if (i.lines.length < 1 || i.lines.length > 100) bad('BAD_LINES', 'İade edilecek kalemi seçin');
  const lines = i.lines.map((x) => {
    const l = all.find((y) => y.id === x.lineId) ?? bad('NOT_FOUND', 'Fatura kalemi bulunamadı', 404); if (seen.has(l.id)) bad('BAD_LINES', 'Aynı kalem iki kez seçilmiş'); seen.add(l.id);
    const leftNet = l.net - l.creditedNet, leftQty = l.qtyMilli - l.creditedQty; let net: number, qty = 0;
    if (i.mode === 'return') {
      qty = x.qtyMilli ?? 0; if (!Number.isSafeInteger(qty) || qty <= 0) bad('BAD_QTY', `${l.description}: iade miktarını yazın`);
      if (qty > leftQty) bad('OVER_CREDIT', `${l.description}: en çok ${formatDecimal(leftQty, 3)} ${l.unit} iade edilebilir`); net = mulDiv(leftNet, qty, leftQty);
      if (net <= 0) bad('OVER_CREDIT', `${l.description}: iade edilecek tutar kalmamış`);
    } else {
      net = x.netCents ?? 0; if (!Number.isSafeInteger(net) || net <= 0) bad('BAD_AMOUNT', `${l.description}: indirim tutarını yazın`);
      if (net > leftNet) bad('OVER_CREDIT', `${l.description}: en çok ${formatCents(leftNet)} € indirilebilir`);
    }
    const s = creditShare({ net: l.net, vat: l.vat, pct: l.vatPercent }, { net: l.creditedNet, vat: l.creditedVat }, net); return { ...l, cQty: qty, cNet: s.net, cVat: s.vat };
  });
  const net = lines.reduce((s, l) => s + l.cNet, 0), vat = lines.reduce((s, l) => s + l.cVat, 0), year = yearOf(i.date), warnings: Warning[] = [];
  if (i.paidAccountCode && !doc.coupon && !doc.paid) warnings.push({ code: 'REFUND_UNPAID', message: 'Fatura kesilirken tahsil edilmemişti. Para gerçekten geri ödendiyse işaretleyin; yoksa "alacaktan düş" seçin.' });
  const number = docNumber('credit_note', settings.prefix, year, nextSeq(db, co, 'credit_note', year, settings));
  if (db.prepare(`SELECT 1 FROM sales i WHERE company_id = ? AND kind = 'credit_note' AND doc_no_norm = ? AND ${live('i')}`).get(co, normalizeInvoiceNo(number))) bad('NUMBER_TAKEN', `${number} numarası elle girilmiş bir iadede kullanılmış; önce o kaydı düzeltin.`, 409);
  return { number, net, vat, total: net + vat, lines, warnings, doc, settings };
}
export function previewCredit(db: DB, co: number, id: number, i: CreditInput, today = todayLocalDate()): CreditPreview { const { doc: _d, settings: _s, ...p } = checkCredit(db, co, id, i, today); return p; }
export function issueCredit(db: DB, userId: number, co: number, id: number, i: CreditInput, o: { expectedTotal: number; acks: string[] }, today = todayLocalDate()): Issued {
  return tx(db, () => {
    const p = checkCredit(db, co, id, i, today), d = p.doc; if (p.total !== o.expectedTotal) bad('CHANGED', 'Toplam ekrandakinden farklı çıktı; yeniden önizleyin', 409); ackAll(p.warnings, o.acks);
    const { seller } = sellerOf(db, co), year = yearOf(i.date), seq = takeSeq(db, co, 'credit_note', year, p.settings), number = docNumber('credit_note', p.settings.prefix, year, seq), coupon = i.couponNo.trim();
    const sale = coupon ? null : createSale(db, userId, co, { kind: 'credit_note', customerName: d.cName, customerTaxId: d.cTax, docNo: number, date: i.date, priceMode: 'net', paidAccountCode: i.paidAccountCode || undefined, acknowledgePossibleDuplicate: true,
      lines: p.lines.map((l) => ({ description: l.description, amountCents: l.cNet, vatPercent: l.vatPercent, zeroBox: l.zeroBox || null, vatCents: l.cVat })) }, today);
    if (sale && sale.total !== p.total) throw new Error('iade ile defter toplamı farklı');
    const nid = Number(db.prepare(INS).run(co, 'credit_note', year, seq, number, i.date, d.supplyDate, '', d.cKind, d.cName, d.cTax, d.cVat, d.cAddr, supplierKey(d.cTax, d.cName), 'net', p.net, p.vat, p.total, i.paidAccountCode, coupon, '', JSON.stringify(seller), null, id, i.reason.trim(), i.mode, sale?.saleId ?? null, o.acks.join(','), userId, nowIso()).lastInsertRowid);
    const ins = db.prepare(INSL);
    p.lines.forEach((l, k) => {
      ins.run(nid, k + 1, l.itemId, l.description, l.unit, l.cQty, l.priceE4, l.unitNetE4, l.discountBp, l.cNet, l.vatPercent, l.cVat, l.zeroBox, l.zeroNote, l.id);
      const it = l.itemId === null ? null : getItem(db, co, l.itemId); if (i.mode === 'return' && i.restock && it?.track) addMove(db, userId, co, { itemId: it.id, date: i.date, kind: 'sale_return', qty: l.cQty, docId: nid }, today);
    });
    appendAudit(db, co, 'CREDIT_NOTE_ISSUED', { by: userId, id: nid, number, original: d.number, total: p.total, mode: i.mode, saleId: sale?.saleId ?? null, coupon });
    return { id: nid, number, total: p.total, entryNo: sale?.entryNo ?? null };
  });
}

// ---- Teklif ----
export interface QuoteInput extends DocInput { validUntil: string }
export interface Quote extends QuoteInput, Computed { id: number; number: string; status: 'open' | 'rejected' | 'invoiced'; rev: number; seller: Seller; lines: Computed['lines']; invoice: { id: number; number: string } | null }
export function previewQuote(db: DB, co: number, i: QuoteInput): Computed & { seller: Seller; number: string } {
  const { seller, settings } = sellerOf(db, co); if (!isValidDate(i.date)) bad('BAD_DATE', 'Tarih geçersiz');
  if (!isValidDate(i.validUntil) || i.validUntil < i.date) bad('BAD_VALID', 'Geçerlilik tarihi tekliften önce olamaz');
  const y = yearOf(i.date); return { ...compute(db, co, i, seller.vat, true), seller, number: docNumber('quote', settings.prefix, y, nextSeq(db, co, 'quote', y, settings)) };
}
export function saveQuote(db: DB, userId: number, co: number, id: number | null, rev: number | null, i: QuoteInput, today = todayLocalDate()): { id: number; number: string; rev: number; total: number } {
  if (i.date > today) bad('FUTURE_DATE', 'Teklif tarihi gelecekte olamaz');
  return tx(db, () => {
    const p = previewQuote(db, co, i), data = JSON.stringify({ customer: { ...i.customer, name: i.customer.name.trim(), address: i.customer.address.trim() }, priceMode: i.priceMode, note: i.note.trim().slice(0, 500), lines: p.lines.map(({ itemId, description, unit, qtyMilli, priceE4, discountBp, vatPercent, zeroBox, zeroNote }) => ({ itemId, description, unit, qtyMilli, priceE4, discountBp, vatPercent, zeroBox, zeroNote })) }), seller = JSON.stringify(p.seller), at = nowIso();
    if (id === null) {
      const y = yearOf(i.date), st = getSettings(db, co), seq = takeSeq(db, co, 'quote', y, st), number = docNumber('quote', st.prefix, y, seq);
      const nid = Number(db.prepare('INSERT INTO quotes (company_id, fiscal_year, seq, number, quote_date, valid_until, customer_name, total_cents, data_json, seller_json, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)').run(co, y, seq, number, i.date, i.validUntil, i.customer.name.trim(), p.total, data, seller, userId, at, at).lastInsertRowid);
      appendAudit(db, co, 'QUOTE_SAVED', { by: userId, id: nid, number, rev: 1, total: p.total }); return { id: nid, number, rev: 1, total: p.total };
    }
    const q = getQuote(db, co, id); if (q.status !== 'open') bad('QUOTE_CLOSED', 'Bu teklif açık değil', 409); if (q.rev !== rev) bad('CHANGED', 'Teklif bu arada değişti; yeniden açın', 409);
    db.prepare('UPDATE quotes SET quote_date = ?, valid_until = ?, customer_name = ?, total_cents = ?, data_json = ?, seller_json = ?, rev = rev + 1, updated_at = ? WHERE id = ?').run(i.date, i.validUntil, i.customer.name.trim(), p.total, data, seller, at, id);
    appendAudit(db, co, 'QUOTE_SAVED', { by: userId, id, number: q.number, rev: q.rev + 1, total: p.total }); return { id, number: q.number, rev: q.rev + 1, total: p.total };
  });
}
export function getQuote(db: DB, co: number, id: number): Quote {
  const r = db.prepare('SELECT id, number, quote_date AS date, valid_until AS validUntil, status, rev, data_json AS data, seller_json AS seller FROM quotes WHERE company_id = ? AND id = ?').get(co, id) as { id: number; number: string; date: string; validUntil: string; status: Quote['status']; rev: number; data: string; seller: string } | undefined;
  if (!r) return bad('NOT_FOUND', 'Teklif bulunamadı', 404);
  const d = JSON.parse(r.data) as { customer: Customer; priceMode: 'net' | 'gross'; note: string; lines: DocLine[] }, lines = d.lines.map((l) => ({ ...l, ...calcLine(l, d.priceMode) })), net = lines.reduce((s, l) => s + l.net, 0), vat = lines.reduce((s, l) => s + l.vat, 0);
  return { id: r.id, number: r.number, date: r.date, validUntil: r.validUntil, status: r.status, rev: r.rev, customer: d.customer, priceMode: d.priceMode, note: d.note, seller: JSON.parse(r.seller) as Seller, lines, net, vat, total: net + vat, rates: rates(lines), invoice: (db.prepare('SELECT id, number FROM issued_docs WHERE quote_id = ?').get(id) as { id: number; number: string } | undefined) ?? null };
}
export const listQuotes = (db: DB, co: number, today = todayLocalDate()): unknown[] => db.prepare(`SELECT q.id, q.number, q.quote_date AS date, q.valid_until AS validUntil, q.status, q.rev, q.customer_name AS customer, q.total_cents AS total, (q.status = 'open' AND q.valid_until < ?) AS expired, (SELECT number FROM issued_docs d WHERE d.quote_id = q.id) AS invoice FROM quotes q WHERE q.company_id = ? ORDER BY q.id DESC LIMIT 1000`).all(today, co);
export function setQuoteStatus(db: DB, userId: number, co: number, id: number, status: string): void {
  if (status !== 'open' && status !== 'rejected') bad('BAD_INPUT', 'Durum geçersiz');
  tx(db, () => { const q = getQuote(db, co, id); if (q.status === 'invoiced') bad('QUOTE_CLOSED', 'Teklif faturalanmış', 409); db.prepare('UPDATE quotes SET status = ?, rev = rev + 1, updated_at = ? WHERE id = ?').run(status, nowIso(), id); appendAudit(db, co, 'QUOTE_STATUS', { by: userId, id, status }); });
}
