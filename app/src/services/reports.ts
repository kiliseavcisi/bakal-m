import { live } from '../db/db.ts';
import type { DB } from '../db/db.ts';
import { formatCents } from '../core/money.ts';
import { ASSET_ACCOUNTS } from '../core/ledger.ts';
import { csvCell } from '../core/keys.ts';
import { trialBalance } from './ledger.ts';
import { vatFromNet } from '../core/vat.ts';
import type { VatRule } from '../core/vat.ts';

export const RULE_LABEL: Record<VatRule, string> = { suspect: 'şüpheli', deductible: 'indirilebilir', car50: '%50 (araç)', none: 'indirilemez' };

export interface VatBookRow {
  credit: boolean;
  asset: boolean; // yatırım (demirbaş) alışı
  treatment: VatRule;
  deductible: number;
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
  const inv = db.prepare(`SELECT id, kind, invoice_date, supplier_name, supplier_tax_id, invoice_no, vat_cents, total_cents, COALESCE(vat_rule, vat_treatment) AS rule, COALESCE(deductible_vat_cents, CASE vat_treatment WHEN 'deductible' THEN vat_cents ELSE 0 END) AS ded, (SELECT code FROM accounts a WHERE a.id = i.expense_account_id) AS acc FROM invoices i WHERE company_id = ? AND period = ? AND ${live('i')} ORDER BY invoice_date, id`).all(companyId, period) as Array<{
    id: number; kind: string; invoice_date: string; supplier_name: string; supplier_tax_id: string; invoice_no: string; vat_cents: number; total_cents: number; rule: VatRule; ded: number; acc: string;
  }>;
  const lineQ = db.prepare('SELECT net_cents, vat_percent, vat_cents FROM invoice_lines WHERE invoice_id = ?');
  const rows: VatBookRow[] = inv.map((x) => {
    const r: VatBookRow = { credit: x.kind === 'credit_note', asset: x.acc in ASSET_ACCOUNTS, invoiceId: x.id, date: x.invoice_date, supplier: x.supplier_name, supplierTaxId: x.supplier_tax_id, invoiceNo: x.invoice_no, base0: 0, base8: 0, base18: 0, vat8: 0, vat18: 0, statedVat: x.vat_cents, total: x.total_cents, treatment: x.rule, deductible: x.ded };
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
    totals: { base0: sum((r) => r.base0), base8: sum((r) => r.base8), base18: sum((r) => r.base18), vat8: sum((r) => r.vat8), vat18: sum((r) => r.vat18), statedVat: sum((r) => r.statedVat), deductibleVat: sum((r) => r.deductible), suspectVat: sum((r) => (r.treatment === 'suspect' ? r.statedVat : 0)), costVat: sum((r) => (r.treatment === 'suspect' ? 0 : r.statedVat - r.deductible)), total: sum((r) => r.total) },
  };
}

/** return18/return8: alıştan iadenin indirilmiş matrahı → SATIŞ defteri 16/18 (alınan alacak dekontu). salesReturn: 53/55 bu fonksiyona dışarıdan gelir. */
export interface AtkSummary { return18: number; return8: number; boxes: Record<'31' | '32' | '33' | '34' | '43' | '45' | '47' | '49' | '53' | '55' | 'K1' | 'K2' | '67', number>; undecided: number; ready: boolean }
/** ATK alış defteri kutuları (yurt içi; demirbaş alışı 32/34/47/49, diğerleri 31/33/43/45). Şüpheli fatura hiçbir kutuya girmez. car50 matrahı yarı yarıya bölünür (uzman teyidi bekliyor). */
export function atkSummary(db: DB, companyId: number, period: string, salesReturn: { b18: number; b8: number } = { b18: 0, b8: 0 }): AtkSummary {
  const { rows } = vatPurchaseBook(db, companyId, period);
  let b31 = 0, b32 = 0, b33 = 0, b34 = 0, b43 = 0, b45 = 0, b47 = 0, b49 = 0, undecided = 0, r18 = 0, r8 = 0;
  for (const r of rows) {
    if (r.treatment === 'suspect' && r.statedVat !== 0) { undecided++; continue; }
    const share = (base: number): number => (r.treatment === 'deductible' ? base : r.treatment === 'car50' ? Math.sign(base) * Math.floor(Math.abs(base) / 2) : 0);
    if (r.asset) { b32 += r.base0; b47 += share(r.base18); b49 += share(r.base8); b34 += r.base18 - share(r.base18) + (r.base8 - share(r.base8)); continue; }
    b31 += r.base0;
    if (r.credit) { r18 -= share(r.base18); r8 -= share(r.base8); } else {
    b43 += share(r.base18); b45 += share(r.base8); }
    b33 += r.base18 - share(r.base18) + (r.base8 - share(r.base8));
  }
  const k1 = vatFromNet(b43 + b47 + salesReturn.b18, 18), k2 = vatFromNet(b45 + b49 + salesReturn.b8, 8);
  return { return18: r18, return8: r8, boxes: { '53': salesReturn.b18, '55': salesReturn.b8, '31': b31, '32': b32, '33': b33, '34': b34, '43': b43, '45': b45, '47': b47, '49': b49, K1: k1, K2: k2, '67': k1 + k2 }, undecided, ready: undecided === 0 };
}

export function vatBookCsv(db: DB, companyId: number, period: string): string {
  const { rows, totals } = vatPurchaseBook(db, companyId, period);
  const head = ['Tarih', 'Satıcı', 'Satıcı no', 'Fatura no', 'Matrah %0', 'Matrah %8', 'Matrah %18', 'KDV %8 (kalem)', 'KDV %18 (kalem)', 'KDV (faturada)', 'KDV durumu', 'İndirilen KDV', 'Toplam'];
  const m = (c: number): string => formatCents(c);
  const lines = [head.map(csvCell).join(';')];
  for (const r of rows) lines.push([r.date, r.supplier, r.supplierTaxId, r.invoiceNo, m(r.base0), m(r.base8), m(r.base18), m(r.vat8), m(r.vat18), m(r.statedVat), RULE_LABEL[r.treatment], m(r.deductible), m(r.total)].map(csvCell).join(';'));
  lines.push(['TOPLAM', '', '', '', m(totals.base0 as number), m(totals.base8 as number), m(totals.base18 as number), m(totals.vat8 as number), m(totals.vat18 as number), m(totals.statedVat as number), `şüpheli ${m(totals.suspectVat as number)}`, m(totals.deductibleVat as number), m(totals.total as number)].map(csvCell).join(';'));
  return '﻿' + lines.join('\r\n') + '\r\n';
}

export function trialBalanceCsv(db: DB, companyId: number, asOf?: string): string {
  const t = trialBalance(db, companyId, asOf);
  const lines = [['Hesap', 'Ad', 'Borç', 'Alacak', 'Bakiye (B-A)'].map(csvCell).join(';')];
  for (const r of t.rows) lines.push([r.code, r.name, formatCents(r.debit), formatCents(r.credit), formatCents(r.balance)].map(csvCell).join(';'));
  lines.push(['TOPLAM', '', formatCents(t.totalDebit), formatCents(t.totalCredit), formatCents(t.totalDebit - t.totalCredit)].map(csvCell).join(';'));
  return '﻿' + lines.join('\r\n') + '\r\n';
}
