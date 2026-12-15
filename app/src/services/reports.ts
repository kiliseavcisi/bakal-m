import type { DB } from '../db/db.ts';
import { formatCents } from '../core/money.ts';
import { csvCell } from '../core/keys.ts';
import { trialBalance } from './ledger.ts';

export interface VatBookRow {
  treatment: string;
  invoiceId: number;
  date: string;
  supplier: string;
  supplierTaxId: string;
  invoiceNo: string;
  base0: number;
  base8: number;
  base18: number;
  vat8: number;
  vat18: number;
  statedVat: number;
  total: number;
}

export function vatPurchaseBook(db: DB, companyId: number, period: string): { rows: VatBookRow[]; totals: Record<string, number> } {
  const inv = db.prepare('SELECT id, invoice_date, supplier_name, supplier_tax_id, invoice_no, vat_cents, total_cents, vat_treatment FROM invoices WHERE company_id = ? AND period = ? ORDER BY invoice_date, id').all(companyId, period) as Array<{
    id: number; invoice_date: string; supplier_name: string; supplier_tax_id: string; invoice_no: string; vat_cents: number; total_cents: number; vat_treatment: string;
  }>;
  const lineQ = db.prepare('SELECT net_cents, vat_percent, vat_cents FROM invoice_lines WHERE invoice_id = ?');
  const rows: VatBookRow[] = inv.map((x) => {
    const r: VatBookRow = { invoiceId: x.id, date: x.invoice_date, supplier: x.supplier_name, supplierTaxId: x.supplier_tax_id, invoiceNo: x.invoice_no, base0: 0, base8: 0, base18: 0, vat8: 0, vat18: 0, statedVat: x.vat_cents, total: x.total_cents, treatment: x.vat_treatment };
    for (const l of lineQ.all(x.id) as Array<{ net_cents: number; vat_percent: number; vat_cents: number }>) {
      if (l.vat_percent === 0) r.base0 += l.net_cents;
      else if (l.vat_percent === 8) { r.base8 += l.net_cents; r.vat8 += l.vat_cents; }
      else if (l.vat_percent === 18) { r.base18 += l.net_cents; r.vat18 += l.vat_cents; }
    }
    return r;
  });
  const sum = (f: (r: VatBookRow) => number): number => rows.reduce((s, r) => s + f(r), 0);
  return {
    rows,
    totals: { base0: sum((r) => r.base0), base8: sum((r) => r.base8), base18: sum((r) => r.base18), vat8: sum((r) => r.vat8), vat18: sum((r) => r.vat18), statedVat: sum((r) => r.statedVat), deductibleVat: sum((r) => (r.treatment === 'deductible' ? r.statedVat : 0)), suspectVat: sum((r) => (r.treatment === 'suspect' ? r.statedVat : 0)), total: sum((r) => r.total) },
  };
}

export function vatBookCsv(db: DB, companyId: number, period: string): string {
  const { rows, totals } = vatPurchaseBook(db, companyId, period);
  const head = ['Tarih', 'Satıcı', 'Satıcı no', 'Fatura no', 'Matrah %0', 'Matrah %8', 'Matrah %18', 'KDV %8 (kalem)', 'KDV %18 (kalem)', 'KDV (faturada)', 'KDV durumu', 'Toplam'];
  const m = (c: number): string => formatCents(c);
  const lines = [head.map(csvCell).join(';')];
  for (const r of rows) lines.push([r.date, r.supplier, r.supplierTaxId, r.invoiceNo, m(r.base0), m(r.base8), m(r.base18), m(r.vat8), m(r.vat18), m(r.statedVat), r.treatment === 'deductible' ? 'indirilebilir' : 'şüpheli', m(r.total)].map(csvCell).join(';'));
  lines.push(['TOPLAM', '', '', '', m(totals.base0 as number), m(totals.base8 as number), m(totals.base18 as number), m(totals.vat8 as number), m(totals.vat18 as number), m(totals.statedVat as number), `indirilebilir ${m(totals.deductibleVat as number)} / şüpheli ${m(totals.suspectVat as number)}`, m(totals.total as number)].map(csvCell).join(';'));
  return '﻿' + lines.join('\r\n') + '\r\n';
}

export function trialBalanceCsv(db: DB, companyId: number, asOf?: string): string {
  const t = trialBalance(db, companyId, asOf);
  const lines = [['Hesap', 'Ad', 'Borç', 'Alacak', 'Bakiye (B-A)'].map(csvCell).join(';')];
  for (const r of t.rows) lines.push([r.code, r.name, formatCents(r.debit), formatCents(r.credit), formatCents(r.balance)].map(csvCell).join(';'));
  lines.push(['TOPLAM', '', formatCents(t.totalDebit), formatCents(t.totalCredit), formatCents(t.totalDebit - t.totalCredit)].map(csvCell).join(';'));
  return '﻿' + lines.join('\r\n') + '\r\n';
}
