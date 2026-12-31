// Satış verisini alma: Z raporu belgesi ve kasa dosyası (docs/SATIS_VE_ATK_V5.md §2A-2C). Deftere yalnız muhasebeci onayıyla, tek yoldan (createSale) yazılır.
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { lastDayOf } from '../core/payroll.ts';
import { periodOf, todayLocalDate } from '../core/dates.ts';
import { normalizeInvoiceNo, supplierKey } from '../core/keys.ts';
import type { MoneyFormat } from '../core/money.ts';
import { parseSales } from '../core/satis-dosya.ts';
import type { SaleGroup, SalesField, SalesMode, SalesParse } from '../core/satis-dosya.ts';
import type { Mapping } from '../import/mapping.ts';
import type { Table } from '../import/table.ts';
import { appendAudit } from './audit.ts';
import { voidEntry } from './corrections.ts';
import { addEvent, currentStatus } from './documents.ts';
import { createSale, dailyKey, sameDay } from './sales.ts';
import type { SaleInput } from './sales.ts';

// ---- Z raporu ----
type Fields = Record<string, { value: string } | undefined>;
/** Elle ya da belgeden günlük satış. Belge varsa incelemede olmalı; X raporu ayrıca onay ister. */
export function recordDaily(db: DB, userId: number, companyId: number, i: SaleInput, o: { acknowledgeX: boolean }, today = todayLocalDate()): ReturnType<typeof createSale> {
  return tx(db, () => {
    const doc = i.daily?.documentId ?? null;
    if (doc !== null) {
      if (!db.prepare('SELECT 1 FROM documents WHERE id = ? AND company_id = ?').get(doc, companyId)) throw new AppError(404, 'NOT_FOUND', 'Belge bulunamadı');
      const st = currentStatus(db, doc); if (st !== 'INCELEMEDE') throw new AppError(409, 'BAD_STATE', `Belge onaylanamaz (durum: ${st})`);
      const fj = (db.prepare('SELECT fields_json AS f FROM extractions WHERE document_id = ? ORDER BY id DESC LIMIT 1').get(doc) as { f: string } | undefined)?.f;
      if (fj && (JSON.parse(fj) as Fields).docType?.value === 'x' && !o.acknowledgeX) throw new AppError(409, 'X_REPORT', 'Bu belge X raporuna (ara rapor) benziyor; gün sonu Z raporu değil. Eminseniz kutuyu işaretleyin.');
    }
    const r = createSale(db, userId, companyId, i, today);
    if (doc !== null) addEvent(db, doc, 'ONAYLANDI', `user:${userId}`, `Günlük satış #${r.saleId}`);
    return r;
  });
}
/** İptal edilmiş son günlük satışın değerleri: form bunlarla yeniden açılır. */
export function dailyAsInput(db: DB, companyId: number, documentId: number): Record<string, unknown> | null {
  const s = db.prepare('SELECT s.id, s.sale_date AS date, x.register, x.z_no AS zNo, x.cash_cents AS cash, x.card_cents AS card FROM sale_sources x JOIN sales s ON s.id = x.sale_id WHERE x.document_id = ? AND s.company_id = ? ORDER BY s.id DESC LIMIT 1').get(documentId, companyId) as { id: number; date: string } & Record<string, unknown> | undefined;
  if (!s) return null;
  const { id, ...rest } = s; return { ...rest, lines: db.prepare('SELECT vat_percent AS vatPercent, net_cents + vat_cents AS gross, zero_box AS zeroBox FROM sale_lines WHERE sale_id = ? ORDER BY line_no').all(id) };
}
/** Kasa satışı girilmeyen günler ve atlanan Z numaraları. Yalnız bilgi: kapalı gün olabilir, karar muhasebecide. */
export function dailyGaps(db: DB, companyId: number, period: string, today = todayLocalDate()): { days: string[]; numbers: Array<{ register: string; missing: number[] }> } {
  const rows = db.prepare(`SELECT i.sale_date AS d, COALESCE(x.register,'') AS r, COALESCE(NULLIF(x.z_no,''), i.doc_no) AS z FROM sales i LEFT JOIN sale_sources x ON x.sale_id = i.id WHERE i.company_id = ? AND i.period = ? AND i.kind = 'daily' AND ${live('i')}`).all(companyId, period) as Array<{ d: string; r: string; z: string }>;
  if (!rows.length) return { days: [], numbers: [] };
  const have = new Set(rows.map((r) => r.d)), first = [...have].sort()[0] as string, before = db.prepare(`SELECT 1 FROM sales i WHERE company_id = ? AND kind = 'daily' AND sale_date < ? AND ${live('i')}`).get(companyId, `${period}-01`);
  const start = before ? `${period}-01` : first, end = lastDayOf(period) < today ? lastDayOf(period) : today, days: string[] = [];
  for (let k = Number(start.slice(8)); k <= Number(end.slice(8)); k++) { const d = `${period}-${String(k).padStart(2, '0')}`; if (!have.has(d) && d < today) days.push(d); }
  const by = new Map<string, number[]>(); for (const r of rows) { const n = Number(/(\d+)\D*$/.exec(r.z)?.[1] ?? NaN); if (Number.isSafeInteger(n)) by.set(r.r, [...(by.get(r.r) ?? []), n]); }
  const numbers = [...by].flatMap(([register, ns]) => { const s = [...new Set(ns)].sort((a, b) => a - b), missing: number[] = []; for (let i = 1; i < s.length; i++) { const a = s[i - 1] as number, b = s[i] as number; if (b - a > 40) return []; for (let n = a + 1; n < b; n++) missing.push(n); } return missing.length ? [{ register, missing: missing.slice(0, 40) }] : []; });
  return { days, numbers };
}

// ---- Kasa dosyası ----
export type DayState = 'new' | 'same' | 'conflict' | 'locked' | 'today' | 'old';
export type PlannedSale = SaleGroup & { state: DayState; why: string };
export interface SalesPreview extends Omit<SalesParse, 'groups'> { fresh: number; freshTotal: number; needsZero: boolean; needsPay: boolean; counts: Record<DayState, number>; sample: PlannedSale[] }
/** since: bu günden öncesi alınmaz (kasa klasörünün başlangıç günü). inboxId: dosyanın geldiği klasör kaydı. */
export interface SalesOptions { zeroBox: string; paidAccountCode: string; since?: string; inboxId?: number }

function plan(db: DB, companyId: number, t: Table, offset: number, map: Mapping<SalesField>, fmt: MoneyFormat, mode: SalesMode, today: string, since = ''): { parse: SalesParse; list: PlannedSale[] } {
  const co = db.prepare('SELECT vat_registered AS vat FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId) as { vat: number } | undefined;
  if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  const parse = parseSales(t, offset, map, fmt, mode, co.vat === 1, today);
  const locked = db.prepare('SELECT 1 FROM periods WHERE company_id = ? AND period = ? AND locked = 1');
  const byNo = db.prepare(`SELECT i.sale_date AS d, i.total_cents AS t FROM sales i WHERE i.company_id = ? AND i.kind = ? AND i.doc_no_norm = ? AND i.doc_no_norm <> '' AND ${live('i')}`);
  const noNumber = db.prepare(`SELECT 1 FROM sales i WHERE i.company_id = ? AND i.kind = ? AND i.doc_no_norm = '' AND i.sale_date = ? AND i.total_cents = ? AND i.customer_key = ? AND ${live('i')}`);
  const eur = (c: number): string => `${(c / 100).toFixed(2).replace('.', ',')} €`;
  const list = parse.groups.map((g): PlannedSale => {
    const kind = mode === 'daily' ? 'daily' : g.credit ? 'credit_note' : 'invoice', total = g.credit ? -g.total : g.total;
    const no = byNo.get(companyId, kind, mode === 'daily' ? dailyKey(g.register, g.zNo) : normalizeInvoiceNo(g.docNo)) as { d: string; t: number } | undefined;
    const s = (state: DayState, why = ''): PlannedSale => ({ ...g, state, why });
    if (g.date < since) return s('old', 'Başlangıç gününden önce');
    if (no) return no.d === g.date && no.t === total ? s('same') : s('conflict', `Bu numara ${no.d.split('-').reverse().join('.')} günü ${eur(Math.abs(no.t))} ile kayıtlı`);
    if (mode === 'daily') { const d = sameDay(db, companyId, g.date, g.register); if (d) return d.total === total && !(d.no && dailyKey(g.register, g.zNo)) ? s('same') : s('conflict', `Bu gün için ${eur(d.total)} kayıtlı${d.no ? ` (${d.no})` : ''}`); }
    else if (noNumber.get(companyId, kind, g.date, total, supplierKey(g.taxId, g.party))) return s('conflict', 'Aynı gün, müşteri ve tutarda numarasız bir kayıt var');
    if (locked.get(companyId, periodOf(g.date))) return s('locked', 'Ay kilitli');
    if (mode === 'daily' && g.date === today && !g.zNo) return s('today', 'Gün bitmedi, yarın alın');
    return s('new');
  });
  if (mode === 'invoice' && parse.groups.length) {
    const days = new Set((db.prepare(`SELECT DISTINCT sale_date AS d FROM sales i WHERE company_id = ? AND kind = 'daily' AND sale_date BETWEEN ? AND ? AND ${live('i')}`).all(companyId, parse.from, parse.to) as Array<{ d: string }>).map((x) => x.d));
    const n = list.filter((g) => g.state === 'new' && days.has(g.date)).length;
    if (n) parse.warnings.push(`${n} faturanın gününde kasa satışı da kayıtlı. Bu faturalar kasadan da geçtiyse Z raporunun içindedir; ikisini birden almayın.`);
  }
  return { parse, list };
}
export function previewSales(db: DB, companyId: number, t: Table, offset: number, map: Mapping<SalesField>, fmt: MoneyFormat, mode: SalesMode, today = todayLocalDate(), since = ''): SalesPreview {
  const { parse: { groups: _g, ...p }, list } = plan(db, companyId, t, offset, map, fmt, mode, today, since); const fresh = list.filter((g) => g.state === 'new');
  const counts: Record<DayState, number> = { new: 0, same: 0, conflict: 0, locked: 0, today: 0, old: 0 }; for (const g of list) counts[g.state]++;
  return { ...p, fresh: fresh.length, freshTotal: fresh.reduce((s, g) => s + (g.credit ? -g.total : g.total), 0), needsZero: fresh.some((g) => g.gross[0] !== undefined), needsPay: fresh.some((g) => g.cash === null), counts, sample: list.slice(0, 400) };
}
export function importSales(db: DB, userId: number, companyId: number, t: Table, offset: number, map: Mapping<SalesField>, fmt: MoneyFormat, mode: SalesMode, filename: string, buf: Buffer, i: { expectedNew: number; expectedTotal: number } & SalesOptions, today = todayLocalDate()): { batchId: number; added: number; total: number } {
  return tx(db, () => {
    const { parse, list } = plan(db, companyId, t, offset, map, fmt, mode, today, i.since);
    if (parse.errors.length) throw new AppError(422, 'SALES_FILE', parse.errors[0] as string, parse.errors);
    const fresh = list.filter((g) => g.state === 'new'), total = fresh.reduce((s, g) => s + (g.credit ? -g.total : g.total), 0);
    if (!fresh.length) throw new AppError(409, 'SALES_KNOWN', 'Bu dosyada alınacak yeni satış yok');
    if (fresh.length !== i.expectedNew || total !== i.expectedTotal) throw new AppError(409, 'CHANGED', 'Kayıtlar önizlemeden sonra değişti; yeniden önizleyin');
    if (mode === 'daily' && !i.paidAccountCode && fresh.some((g) => g.cash === null)) throw new AppError(422, 'PAY', 'Tahsilatın nereye girdiğini seçin');
    const batchId = Number(db.prepare('INSERT INTO sale_batches (company_id, mode, filename, sha256, from_date, to_date, sale_count, total_cents, created_by, created_at, inbox_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, mode, filename.slice(0, 200), createHash('sha256').update(buf).digest('hex'), parse.from, parse.to, fresh.length, total, userId, nowIso(), i.inboxId ?? null).lastInsertRowid);
    for (const g of fresh) {
      const lines = ([18, 8, 0] as const).filter((p) => g.gross[p] !== undefined).map((p) => ({ description: `%${p} satışlar`, amountCents: g.gross[p] as number, vatPercent: p, zeroBox: p === 0 ? i.zeroBox : null }));
      const base = { customerName: g.party, customerTaxId: g.taxId, date: g.date, priceMode: 'gross' as const, lines, acknowledgePossibleDuplicate: true }; // mükerrer denetimi plan() içinde, aynı işlemde yapıldı
      if (mode === 'daily') createSale(db, userId, companyId, { ...base, kind: 'daily', docNo: '', paidAccountCode: g.cash === null ? i.paidAccountCode : '1010', daily: { register: g.register, zNo: g.zNo, cashCents: g.cash, cardCents: g.card, batchId } }, today);
      else createSale(db, userId, companyId, { ...base, kind: g.credit ? 'credit_note' : 'invoice', docNo: g.docNo, paidAccountCode: (g.cash === g.total ? '1010' : g.card === g.total ? '1020' : i.paidAccountCode) || undefined, batchId }, today);
    }
    appendAudit(db, companyId, 'SALES_IMPORTED', { by: userId, batchId, mode, sales: fresh.length, total, from: parse.from, to: parse.to });
    return { batchId, added: fresh.length, total };
  });
}
export const listSaleBatches = (db: DB, companyId: number): unknown[] => db.prepare('SELECT id, mode, filename, from_date AS "from", to_date AS "to", sale_count AS count, total_cents AS total, created_at AS createdAt FROM sale_batches WHERE company_id = ? AND undone_at IS NULL ORDER BY id DESC LIMIT 50').all(companyId);
export function undoSalesImport(db: DB, userId: number, companyId: number, batchId: number): { voided: number } {
  return tx(db, () => {
    const b = db.prepare('SELECT undone_at AS u, inbox_id AS inbox FROM sale_batches WHERE id = ? AND company_id = ?').get(batchId, companyId) as { u: string | null; inbox: number | null } | undefined;
    if (!b) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı');
    if (b.u) throw new AppError(409, 'ALREADY_UNDONE', 'Bu dosya zaten geri alınmış');
    const es = db.prepare(`SELECT i.entry_id AS e FROM sales i JOIN sale_sources x ON x.sale_id = i.id WHERE x.batch_id = ? AND ${live('i')} ORDER BY i.id`).all(batchId) as Array<{ e: number }>;
    for (const { e } of es) voidEntry(db, userId, companyId, e, 'Satış dosyası geri alındı');
    db.prepare('UPDATE sale_batches SET undone_at = ? WHERE id = ?').run(nowIso(), batchId);
    if (b.inbox !== null) db.prepare("UPDATE sale_inbox SET state = CASE WHEN data IS NULL THEN 'replaced' ELSE 'waiting' END, handled_at = NULL, handled_by = NULL WHERE id = ? AND company_id = ?").run(b.inbox, companyId); // klasörden gelen dosya yeniden bekler
    appendAudit(db, companyId, 'SALES_IMPORT_UNDONE', { by: userId, batchId, voided: es.length });
    return { voided: es.length };
  });
}
