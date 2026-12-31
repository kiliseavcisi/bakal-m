// Kâr/zarar, bilanço, hesap ekstresi (docs/GELISTIRME_V2.md §2H).
import type { DB } from '../db/db.ts';
import { AppError } from '../db/db.ts';
import { isValidDate } from '../core/dates.ts';
import { csvCell } from '../core/keys.ts';
import { formatCents } from '../core/money.ts';

interface Row { code: string; name: string; type: string; bal: number }
function sums(db: DB, companyId: number, from: string | null, to: string): Row[] {
  return db.prepare(`SELECT a.code, a.name, a.type, SUM(l.debit_cents) - SUM(l.credit_cents) AS bal FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id
    WHERE e.company_id = ? AND (? IS NULL OR e.entry_date >= ?) AND e.entry_date <= ? GROUP BY a.id HAVING bal <> 0 ORDER BY a.code`).all(companyId, from, from, to) as unknown as Row[];
}
const d = (s: string, l: string): string => { if (!isValidDate(s)) throw new AppError(400, 'BAD_DATE', `${l} geçersiz`); return s; };
type Line = { code: string; name: string; amount: number };
const pick = (rows: Row[], t: string, sign: 1 | -1): Line[] => rows.filter((r) => r.type === t).map((r) => ({ code: r.code, name: r.name, amount: sign * r.bal }));
const tot = (l: Line[]): number => l.reduce((s, x) => s + x.amount, 0);

export function profitLoss(db: DB, companyId: number, from: string, to: string): { income: Line[]; expense: Line[]; totalIncome: number; totalExpense: number; result: number; unclassified: number } {
  d(from, 'Başlangıç'); d(to, 'Bitiş');
  if (from > to) throw new AppError(400, 'BAD_RANGE', 'Başlangıç bitişten sonra olamaz');
  const r = sums(db, companyId, from, to);
  const income = pick(r, 'income', -1), expense = pick(r, 'expense', 1);
  return { income, expense, totalIncome: tot(income), totalExpense: tot(expense), result: tot(income) - tot(expense), unclassified: r.filter((x) => x.type === 'unclassified').length };
}
export function balanceSheet(db: DB, companyId: number, asOf: string): { assets: Line[]; liabilities: Line[]; equity: Line[]; result: number; totalAssets: number; totalLiabEquity: number; balanced: boolean; unclassified: Line[] } {
  const r = sums(db, companyId, null, d(asOf, 'Tarih'));
  const assets = pick(r, 'asset', 1), liabilities = pick(r, 'liability', -1), equity = pick(r, 'equity', -1), unclassified = pick(r, 'unclassified', 1);
  const result = tot(pick(r, 'income', -1)) - tot(pick(r, 'expense', 1));
  const totalAssets = tot(assets), totalLiabEquity = tot(liabilities) + tot(equity) + result;
  return { assets, liabilities, equity, result, totalAssets, totalLiabEquity, balanced: totalAssets === totalLiabEquity, unclassified };
}
export function accountStatement(db: DB, companyId: number, accountId: number, from: string, to: string): { account: { code: string; name: string }; opening: number; closing: number; rows: Array<{ entryId: number; date: string; no: string; description: string; debit: number; credit: number; balance: number }>; truncated: boolean } {
  d(from, 'Başlangıç'); d(to, 'Bitiş');
  const account = db.prepare('SELECT code, name FROM accounts WHERE id = ? AND company_id = ?').get(accountId, companyId) as { code: string; name: string } | undefined;
  if (!account) throw new AppError(404, 'NOT_FOUND', 'Hesap bulunamadı');
  const opening = (db.prepare('SELECT COALESCE(SUM(l.debit_cents - l.credit_cents),0) AS b FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id WHERE l.account_id = ? AND e.entry_date < ?').get(accountId, from) as { b: number }).b;
  const raw = db.prepare(`SELECT e.id AS entryId, e.entry_date AS date, e.fiscal_year || '/' || e.entry_no AS no, e.description, l.debit_cents AS debit, l.credit_cents AS credit FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id
    WHERE l.account_id = ? AND e.entry_date BETWEEN ? AND ? ORDER BY e.entry_date, e.id, l.line_no LIMIT 2001`).all(accountId, from, to) as Array<{ entryId: number; date: string; no: string; description: string; debit: number; credit: number }>;
  let b = opening;
  const rows = raw.slice(0, 2000).map((x) => ({ ...x, balance: (b += x.debit - x.credit) }));
  return { account, opening, closing: b, rows, truncated: raw.length > 2000 };
}
export function plCsv(db: DB, companyId: number, from: string, to: string): string {
  const p = profitLoss(db, companyId, from, to);
  const rows: Array<Array<string>> = [['Bölüm', 'Hesap', 'Ad', 'Tutar'], ...p.income.map((l) => ['Gelir', l.code, l.name, formatCents(l.amount)]), ['Toplam gelir', '', '', formatCents(p.totalIncome)],
    ...p.expense.map((l) => ['Gider', l.code, l.name, formatCents(l.amount)]), ['Toplam gider', '', '', formatCents(p.totalExpense)], ['Sonuç', '', '', formatCents(p.result)]];
  return '\uFEFF' + rows.map((r) => r.map(csvCell).join(';')).join('\r\n') + '\r\n';
}
