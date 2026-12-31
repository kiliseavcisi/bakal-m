// Satış faturası, günlük Z raporu ve satış iadesi (docs/GELISTIRME_V2.md §2A).
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { isValidDate, periodOf, todayLocalDate } from '../core/dates.ts';
import { csvCell, normalizeInvoiceNo, supplierKey } from '../core/keys.ts';
import { ACCOUNT_CODES, reverseLines } from '../core/ledger.ts';
import type { LineInput } from '../core/ledger.ts';
import { assertCents, formatCents } from '../core/money.ts';
import { RULES_VERSION, isAllowedRate, splitGross, vatFromNet } from '../core/vat.ts';
import { appendAudit } from './audit.ts';
import { saleToEur } from './fx.ts';
import { accountByCode, moneyAccount, postEntry, systemAccount } from './ledger.ts';

export type SaleKind = 'invoice' | 'daily' | 'credit_note';
export const ZERO_BOXES = ['9', '10a', '10b', '10c', '11'] as const;
export type ZeroBox = (typeof ZERO_BOXES)[number];
export interface SaleInput {
  kind: SaleKind; customerName: string; customerTaxId: string; docNo: string; date: string;
  priceMode: 'net' | 'gross';
  lines: Array<{ description: string; amountCents: number; vatPercent: number; zeroBox?: string | null; vatCents?: number }>; // vatCents: yalnız kesilen iade belgesinde, birikimli KDV (en çok 2 cent fark)
  incomeAccountCode?: string; paidAccountCode?: string; acknowledgePossibleDuplicate?: boolean;
  daily?: { register: string; zNo: string; cashCents?: number | null; cardCents?: number | null; documentId?: number | null; batchId?: number | null }; // docs/SATIS_VE_ATK_V5.md: kasa, Z no, nakit/kart ayrımı ve kaynağı
  batchId?: number | null; // dosyadan alınan fatura
  fx?: { currency: string; rateMicro: number } | null; // kalem tutarları bu para birimindedir; kayıt avroya çevrilir
}
const LABEL: Record<SaleKind, string> = { invoice: 'Satış faturası', daily: 'Günlük satış (Z raporu)', credit_note: 'Satış iadesi' };

export function computeSale(i: SaleInput): { net: number; vat: number; total: number; lines: Array<{ net: number; vat: number; pct: number }> } {
  const lines = i.lines.map((l) => {
    const x = i.priceMode === 'gross' ? splitGross(l.amountCents, l.vatPercent) : { net: l.amountCents, vat: vatFromNet(l.amountCents, l.vatPercent) };
    if (l.vatCents !== undefined) { if (i.priceMode !== 'net' || Math.abs(l.vatCents - x.vat) > 2 || l.vatCents < 0) throw new Error('KDV tutarı hesapla uyuşmuyor'); x.vat = l.vatCents; }
    return { ...x, pct: l.vatPercent };
  });
  const net = lines.reduce((s, l) => s + l.net, 0), vat = lines.reduce((s, l) => s + l.vat, 0);
  assertCents(net + vat, 'toplam');
  return { net, vat, total: net + vat, lines };
}

export function createSale(db: DB, userId: number, companyId: number, i0: SaleInput, today = todayLocalDate()): { saleId: number; entryId: number; entryNo: number; total: number } {
  const bad = (code: string, m: string): never => { throw new AppError(422, code, m); };
  const { input: i1, fxTotal } = saleToEur(i0); const Z = i1.daily;
  if (Z && i1.kind !== 'daily') bad('BAD_KIND', 'Kasa bilgisi yalnız günlük satışta olur');
  if (Z && (Z.register.length > 20 || Z.zNo.length > 12)) bad('TOO_LONG', 'Kasa ya da Z numarası çok uzun');
  const i = Z ? { ...i1, docNo: dailyNo(Z.register, Z.zNo) } : i1;
  if (!(i.kind in LABEL)) bad('BAD_KIND', 'Satış türü geçersiz');
  if (!isValidDate(i.date)) bad('BAD_DATE', 'Tarih geçersiz');
  if (i.date > today) bad('FUTURE_DATE', 'Tarih gelecekte olamaz');
  if (i.lines.length < 1 || i.lines.length > 100) bad('BAD_LINES', 'Kalem sayısı 1–100 olmalı');
  if (i.customerName.length > 200 || i.docNo.length > 40) bad('TOO_LONG', 'Müşteri adı veya belge no çok uzun');
  if (i.kind !== 'daily' && i.customerName.trim() === '') bad('CUSTOMER', 'Müşteri adı gerekli');
  return tx(db, () => {
    const co = db.prepare('SELECT vat_registered AS vat FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId) as { vat: number } | undefined;
    if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    i.lines.forEach((l, k) => {
      if (!Number.isSafeInteger(l.amountCents) || l.amountCents <= 0) bad('LINE_NONPOSITIVE', `Kalem ${k + 1}: tutar sıfırdan büyük olmalı`);
      if (!isAllowedRate(l.vatPercent, i.date)) bad('BAD_RATE', `Kalem ${k + 1}: %${l.vatPercent} bu tarihte tanımlı değil`);
      if (l.vatPercent > 0 && co.vat === 0) bad('NOT_VAT_REGISTERED', 'Firma KDV mükellefi değil; satışta KDV olamaz');
      if (l.vatPercent === 0 && !(ZERO_BOXES as readonly string[]).includes(l.zeroBox ?? '')) bad('ZERO_REASON', `Kalem ${k + 1}: KDV'siz satışın nedenini seçin`);
    });
    const c = computeSale(i);
    const no = Z ? dailyKey(Z.register, Z.zNo) : normalizeInvoiceNo(i.docNo);
    const sign = i.kind === 'credit_note' ? -1 : 1;
    if (no !== '') {
      const hit = db.prepare(`SELECT id FROM sales i WHERE company_id = ? AND kind = ? AND doc_no_norm = ? AND ${live('i')}`).get(companyId, i.kind, no) as { id: number } | undefined;
      if (hit) throw new AppError(409, 'DUPLICATE_SALE', `Bu numara zaten kayıtlı (satış #${hit.id})`);
    }
    if (i.kind === 'daily' && !i.acknowledgePossibleDuplicate) {
      const same = sameDay(db, companyId, i.date, Z?.register ?? '');
      if (same) throw new AppError(409, 'POSSIBLE_DUPLICATE', `${i.date.split('-').reverse().join('.')} günü için kasa satışı zaten kayıtlı (${same.no || 'numarasız'}, ${formatCents(same.total)} €). İkinci bir Z raporuysa kutuyu işaretleyin.`);
    } else if (!i.acknowledgePossibleDuplicate) {
      const sim = db.prepare(`SELECT id FROM sales i WHERE company_id = ? AND kind = ? AND sale_date = ? AND total_cents = ? AND customer_key = ? AND ${live('i')}`).get(companyId, i.kind, i.date, sign * c.total, custKey(i)) as { id: number } | undefined;
      if (sim) throw new AppError(409, 'POSSIBLE_DUPLICATE', `Aynı gün aynı tutarda kayıt var (satış #${sim.id}). Farklı bir satışsa onay kutusunu işaretleyin.`);
    }
    const incCode = i.incomeAccountCode || ACCOUNT_CODES.sales;
    if (incCode === ACCOUNT_CODES.sales) systemAccount(db, companyId, incCode);
    const inc = accountByCode(db, companyId, incCode);
    if (!inc || inc.type !== 'income') throw new AppError(422, 'BAD_ACCOUNT', 'Gelir hesabı geçersiz');
    const debtor = i.paidAccountCode ? moneyAccount(db, companyId, i.paidAccountCode) : systemAccount(db, companyId, ACCOUNT_CODES.receivables);
    const who = i.customerName.trim().slice(0, 80);
    const cash = Z?.cashCents ?? null, card = Z?.cardCents ?? null; let pays: LineInput[] = [{ accountId: debtor, debitCents: c.total, creditCents: 0, memo: who }], settled = i.paidAccountCode ? debtor : null;
    if (cash !== null || card !== null) {
      if (![cash ?? 0, card ?? 0].every((x) => Number.isSafeInteger(x) && x >= 0) || (cash ?? 0) + (card ?? 0) !== c.total) bad('PAY_SPLIT', `Nakit ile kartın toplamı günün toplamına (${formatCents(c.total)} €) eşit değil`);
      pays = ([['1010', cash ?? 0, 'Nakit'], ['1020', card ?? 0, 'Kart']] as const).filter((x) => x[1] > 0).map(([code, a, memo]) => ({ accountId: moneyAccount(db, companyId, code), debitCents: a, creditCents: 0, memo }));
      settled = (pays[0] as LineInput).accountId;
    }
    let lines: LineInput[] = [...pays, { accountId: inc.id, debitCents: 0, creditCents: c.net, memo: i.docNo }];
    if (c.vat > 0) lines.push({ accountId: systemAccount(db, companyId, ACCOUNT_CODES.vatOutput), debitCents: 0, creditCents: c.vat, memo: 'Hesaplanan KDV' });
    if (sign < 0) lines = reverseLines(lines);
    const e = postEntry(db, { companyId, date: i.date, userId, sourceType: 'sale', description: `${LABEL[i.kind]} ${i.docNo || '(no yok)'}${who ? ` - ${who}` : ''}`, lines });
    const saleId = Number(db.prepare(`INSERT INTO sales (company_id, entry_id, kind, customer_name, customer_tax_id, customer_key, doc_no, doc_no_norm, sale_date, period, net_cents, vat_cents, total_cents, settlement_account_id, rules_version, created_by, created_at, currency, fx_rate_micro, fx_total_cents)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`).run(companyId, e.entryId, i.kind, i.customerName.trim(), i.customerTaxId.trim(), custKey(i), i.docNo.trim(), no, i.date, periodOf(i.date), sign * c.net, sign * c.vat, sign * c.total, settled, RULES_VERSION, userId, nowIso(), i.fx?.currency ?? 'EUR', i.fx?.rateMicro ?? null, fxTotal === null ? null : sign * fxTotal).lastInsertRowid);
    const ins = db.prepare('INSERT INTO sale_lines (sale_id, line_no, description, net_cents, vat_percent, vat_cents, zero_box) VALUES (?,?,?,?,?,?,?)');
    c.lines.forEach((l, k) => ins.run(saleId, k + 1, (i.lines[k]?.description ?? '').slice(0, 200), sign * l.net, l.pct, sign * l.vat, l.pct === 0 ? (i.lines[k]?.zeroBox ?? null) : null));
    const batch = Z?.batchId ?? i.batchId ?? null;
    if (Z || batch !== null) db.prepare('INSERT INTO sale_sources (sale_id, document_id, batch_id, register, z_no, cash_cents, card_cents) VALUES (?,?,?,?,?,?,?)').run(saleId, Z?.documentId ?? null, batch, Z?.register.trim() ?? '', Z?.zNo.trim() ?? '', Z?.cashCents ?? null, Z?.cardCents ?? null);
    appendAudit(db, companyId, 'SALE_RECORDED', { by: userId, saleId, entryId: e.entryId, kind: i.kind, total: sign * c.total, no, documentId: Z?.documentId ?? null, batchId: batch });
    return { saleId, entryId: e.entryId, entryNo: e.entryNo, total: c.total };
  });
}
/** Birden çok kasada numaralar çakışmasın diye belge no kasa ile birlikte yazılır. */
export const dailyNo = (register: string, zNo: string): string => (register.trim() && zNo.trim() ? `K${register.trim()} Z${zNo.trim()}` : zNo.trim()).slice(0, 40);
/** Karşılaştırma anahtarı: 01 ile 1 aynı kasa, 0343 ile 343 aynı numaradır. */
export const dailyKey = (register: string, zNo: string): string => { const r = normalizeInvoiceNo(register), z = normalizeInvoiceNo(zNo); return r && z ? `K${r}Z${z}` : z; };
/** O gün için kayıtlı kasa satışı. İkisinin de kasa numarası varsa ve farklıysa ayrı kasadır, sayılmaz. */
export function sameDay(db: DB, companyId: number, date: string, register: string): { id: number; no: string; total: number; register: string } | undefined {
  const all = db.prepare(`SELECT i.id, i.doc_no AS no, i.total_cents AS total, COALESCE(x.register,'') AS register FROM sales i LEFT JOIN sale_sources x ON x.sale_id = i.id WHERE i.company_id = ? AND i.kind = 'daily' AND i.sale_date = ? AND ${live('i')} ORDER BY i.id`).all(companyId, date) as Array<{ id: number; no: string; total: number; register: string }>;
  const r = normalizeInvoiceNo(register); return all.find((s) => !r || !s.register || normalizeInvoiceNo(s.register) === r);
}
const custKey = (i: SaleInput): string => (i.customerName.trim() === '' && i.customerTaxId.trim() === '' ? 'DAILY' : supplierKey(i.customerTaxId, i.customerName));

export function listSales(db: DB, companyId: number, period: string): unknown[] {
  return db.prepare(`SELECT i.id, i.entry_id AS entryId, i.kind, i.customer_name AS party, i.customer_tax_id AS taxId, i.doc_no AS no, i.sale_date AS date, i.net_cents AS net, i.vat_cents AS vat, i.total_cents AS total,
    i.settlement_account_id IS NOT NULL AS paid, i.currency, i.fx_total_cents AS fxTotal, NOT ${live('i')} AS void,
    x.document_id AS documentId, x.batch_id AS batchId, (SELECT d.id FROM issued_docs d WHERE d.sale_id = i.id) AS issuedId, (SELECT mime FROM documents d WHERE d.id = x.document_id) AS mime FROM sales i LEFT JOIN sale_sources x ON x.sale_id = i.id WHERE i.company_id = ? AND i.period = ? ORDER BY i.sale_date DESC, i.id DESC LIMIT 1000`).all(companyId, period);
}

const COLS = ['9', '10a', '10b', '10c', '11', '12', '14', '16', '18'] as const;
type Col = (typeof COLS)[number];
/** Satış defteri: iade (verilen alacak dekontu) buraya değil alış defteri 53/55'e gider → ret18/ret8. */
export function salesBook(db: DB, companyId: number, period: string): { rows: Array<{ date: string; no: string; customer: string; buyerId: string; box: Record<Col, number>; vat: number; total: number }>; sums: Record<Col, number>; ret18: number; ret8: number; ret0: number; count: number; ledgerVat: number } {
  const zero = (): Record<Col, number> => Object.fromEntries(COLS.map((k) => [k, 0])) as Record<Col, number>;
  const sums = zero();
  let ret18 = 0, ret8 = 0, ret0 = 0, ledgerVat = 0;
  const all = db.prepare(`SELECT id, kind, customer_name AS c, customer_tax_id AS t, doc_no AS no, sale_date AS d, vat_cents AS v, total_cents AS tot FROM sales i WHERE company_id = ? AND period = ? AND ${live('i')} ORDER BY sale_date, id`).all(companyId, period) as Array<{ id: number; kind: SaleKind; c: string; t: string; no: string; d: string; v: number; tot: number }>;
  const q = db.prepare('SELECT net_cents AS n, vat_percent AS p, zero_box AS z FROM sale_lines WHERE sale_id = ?');
  const rows = [];
  for (const s of all) {
    ledgerVat += s.v;
    const box = zero();
    for (const l of q.all(s.id) as Array<{ n: number; p: number; z: Col | null }>) {
      if (s.kind === 'credit_note') { if (l.p === 18) ret18 -= l.n; else if (l.p === 8) ret8 -= l.n; else ret0 -= l.n; continue; }
      const k: Col = l.p === 18 ? '12' : l.p === 8 ? '14' : (l.z as Col);
      box[k] += l.n; sums[k] += l.n;
    }
    if (s.kind === 'credit_note') continue;
    const buyerId = s.t || (s.kind === 'daily' ? '1' : box['11'] ? '3' : box['10a'] ? '2' : '');
    rows.push({ date: s.d, no: s.no, customer: s.c, buyerId, box, vat: s.v, total: s.tot });
  }
  return { rows, sums, ret18, ret8, ret0, count: all.length, ledgerVat };
}
export function salesBookCsv(db: DB, companyId: number, period: string): string {
  const b = salesBook(db, companyId, period);
  const out = [['Tarih', 'Belge no', 'Alıcı', 'Alıcı NUI/NF (veya ATK kodu)', ...COLS.map((c) => `[${c}]`), 'KDV', 'Toplam'].map(csvCell).join(';')];
  for (const r of b.rows) out.push([r.date.split('-').reverse().join('.'), r.no, r.customer, r.buyerId, ...COLS.map((c) => formatCents(r.box[c])), formatCents(r.vat), formatCents(r.total)].map(csvCell).join(';'));
  return '\uFEFF' + out.join('\r\n') + '\r\n';
}
