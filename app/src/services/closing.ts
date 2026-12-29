// KDV beyan özeti, ay kapanışı ve bütün firmaların durumu (docs/GELISTIRME_V2.md §2F-2G).
import type { DB } from '../db/db.ts';
import { AppError, tx } from '../db/db.ts';
import { addMonths, filingDue, todayLocalDate, workingPeriod } from '../core/dates.ts';
import { vatFromNet } from '../core/vat.ts';
import { appendAudit } from './audit.ts';
import { listDocuments } from './documents.ts';
import { isPeriodLocked } from './ledger.ts';
import { atkSummary, vatPurchaseBook } from './reports.ts';
import { salesBook } from './sales.ts';

export interface VatReturn {
  period: string; sales: Record<string, number>; purchases: Record<string, number>;
  outputVat: number; inputVat: number; payable: number; // eksi = alacak
  rounding: number; undecided: number; salesCount: number; noSales: boolean; manualVatEntries: number; prevCredit: number; exemptReturns: number;
}
export function vatReturn(db: DB, companyId: number, period: string, withPrev = true): VatReturn {
  const s = salesBook(db, companyId, period);
  const p = atkSummary(db, companyId, period, { b18: s.ret18, b8: s.ret8 });
  const b16 = s.sums['16'] + p.return18, b18 = s.sums['18'] + p.return8;
  const k1 = vatFromNet(s.sums['12'] + b16, 18), k2 = vatFromNet(s.sums['14'] + b18, 8);
  const sales = { ...s.sums, '16': b16, '18': b18, '10': s.sums['10a'] + s.sums['10b'] + s.sums['10c'], K1: k1, K2: k2, '30': k1 + k2 };
  const inputVat = p.boxes['67'], outputVat = k1 + k2;
  const booked = vatPurchaseBook(db, companyId, period).totals.deductibleVat as number;
  const noSales = (db.prepare('SELECT no_sales AS n FROM periods WHERE company_id = ? AND period = ?').get(companyId, period) as { n: number } | undefined)?.n === 1;
  const manual = (db.prepare(`SELECT COUNT(DISTINCT e.id) AS n FROM journal_entries e JOIN journal_lines l ON l.entry_id = e.id JOIN accounts a ON a.id = l.account_id
    WHERE e.company_id = ? AND e.period = ? AND e.source_type = 'manual' AND a.code IN ('1810','1820','2210') AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id)`).get(companyId, period) as { n: number }).n;
  let prevCredit = 0;
  if (withPrev) prevCredit = Math.max(0, -vatReturn(db, companyId, addMonths(period, -1), false).payable);
  return { period, sales, purchases: p.boxes, outputVat, inputVat, payable: outputVat - inputVat, rounding: (outputVat - inputVat) - (s.ledgerVat - booked), undecided: p.undecided, salesCount: s.count, noSales, manualVatEntries: manual, prevCredit, exemptReturns: s.ret0 };
}

export function setNoSales(db: DB, userId: number, companyId: number, period: string, noSales: boolean): void {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem YYYY-AA olmalı');
  tx(db, () => {
    if (isPeriodLocked(db, companyId, period)) throw new AppError(409, 'PERIOD_LOCKED', 'Dönem kilitli');
    if (noSales && salesBook(db, companyId, period).count > 0) throw new AppError(409, 'HAS_SALES', 'Bu dönemde satış kaydı var');
    db.prepare('INSERT INTO periods (company_id, period, no_sales) VALUES (?,?,?) ON CONFLICT(company_id, period) DO UPDATE SET no_sales = excluded.no_sales').run(companyId, period, noSales ? 1 : 0);
    appendAudit(db, companyId, 'NO_SALES_MARKED', { by: userId, period, noSales });
  });
}

export interface CloseStep { key: 'docs' | 'requests' | 'vat' | 'sales' | 'lock'; done: boolean; count: number }
export interface CompanyStatus { id: number; name: string; vat: boolean; period: string; due: string; daysLeft: number; steps: CloseStep[]; percent: number; payable: number; waiting: number; openRequests: number; overdueRequests: number; locked: boolean; asks: number }
export function companyStatus(db: DB, companyId: number, period: string, today = todayLocalDate()): CompanyStatus {
  const c = db.prepare('SELECT id, name, vat_registered AS vat FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId) as { id: number; name: string; vat: number } | undefined;
  if (!c) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  const waiting = (db.prepare(`SELECT COUNT(*) AS n FROM documents d WHERE d.company_id = ? AND (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE'`).get(companyId) as { n: number }).n;
  const rq = db.prepare(`SELECT COUNT(*) AS n, COALESCE(SUM(due_date IS NOT NULL AND due_date < ?),0) AS o FROM doc_requests WHERE company_id = ? AND status = 'open'`).get(today, companyId) as { n: number; o: number };
  const v = vatReturn(db, companyId, period, false);
  const locked = isPeriodLocked(db, companyId, period);
  const steps: CloseStep[] = [
    { key: 'docs', done: waiting === 0, count: waiting }, { key: 'requests', done: rq.n === 0, count: rq.n },
    ...(c.vat ? [{ key: 'vat' as const, done: v.undecided === 0, count: v.undecided }] : []),
    { key: 'sales', done: v.salesCount > 0 || v.noSales, count: v.salesCount }, { key: 'lock', done: locked, count: 0 },
  ];
  const due = filingDue(period, c.vat === 1);
  return { id: c.id, name: c.name, vat: c.vat === 1, period, due, daysLeft: Math.round((Date.parse(due) - Date.parse(today)) / 86_400_000), steps, percent: Math.round((steps.filter((s) => s.done).length / steps.length) * 100), payable: v.payable, waiting, openRequests: rq.n, overdueRequests: rq.o, locked, asks: (db.prepare("SELECT COUNT(*) AS n FROM client_asks WHERE company_id = ? AND status = 'open'").get(companyId) as { n: number }).n };
}

export function overview(db: DB, period: string | undefined, today = todayLocalDate()): { period: string; today: string; companies: CompanyStatus[]; queue: Array<Record<string, unknown>> } {
  const p = period ?? workingPeriod(today);
  const ids = db.prepare('SELECT id, name FROM companies WHERE deleted_at IS NULL ORDER BY name_norm LIMIT 500').all() as Array<{ id: number; name: string }>;
  const companies = ids.map((c) => companyStatus(db, c.id, p, today));
  const queue: Array<Record<string, unknown>> = [];
  for (const c of companies) if (c.waiting > 0) for (const d of listDocuments(db, c.id, 'INCELEMEDE')) queue.push({ ...d, companyId: c.id, company: c.name });
  queue.sort((a, b) => Number(a.id) - Number(b.id)); // en eski önce
  return { period: p, today, companies, queue: queue.slice(0, 200) };
}
