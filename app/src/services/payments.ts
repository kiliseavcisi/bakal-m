// Ödeme/tahsilat ve cari bakiyeler (docs/GELISTIRME_V2.md §2C).
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { isValidDate, todayLocalDate } from '../core/dates.ts';
import { ACCOUNT_CODES } from '../core/ledger.ts';
import { formatCents } from '../core/money.ts';
import { appendAudit } from './audit.ts';
import { moneyAccount, postEntry, systemAccount } from './ledger.ts';

export interface PartyBalance { key: string; name: string; taxId: string; invoiced: number; paid: number; balance: number; aging: [number, number, number, number] }
const days = (a: string, b: string): number => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);

/** direction 'out': satıcılara borç; 'in': müşterilerden alacak. Peşin (para hesabına yazılan) belgeler cariye girmez. */
export function partyBalances(db: DB, companyId: number, direction: 'in' | 'out', today = todayLocalDate(), onlyKey?: string): PartyBalance[] {
  const src = direction === 'out'
    ? `SELECT supplier_key AS k, supplier_name AS n, supplier_tax_id AS t, invoice_date AS d, total_cents AS c FROM invoices i WHERE company_id = ? AND settlement_account_id IS NULL AND ${live('i')}`
    : `SELECT customer_key AS k, customer_name AS n, customer_tax_id AS t, sale_date AS d, total_cents AS c FROM sales i WHERE company_id = ? AND settlement_account_id IS NULL AND ${live('i')}`;
  const m = new Map<string, PartyBalance & { items: Array<{ d: string; c: number }> }>();
  const get = (k: string, n: string, t: string) => {
    let p = m.get(k);
    if (!p) { p = { key: k, name: n || 'Günlük satışlar', taxId: t, invoiced: 0, paid: 0, balance: 0, aging: [0, 0, 0, 0], items: [] }; m.set(k, p); }
    return p;
  };
  for (const r of db.prepare(`${src} ORDER BY d`).all(companyId) as Array<{ k: string; n: string; t: string; d: string; c: number }>) {
    if (onlyKey !== undefined && r.k !== onlyKey) continue;
    const p = get(r.k, r.n, r.t); if (r.n) p.name = r.n; p.invoiced += r.c; p.items.push({ d: r.d, c: r.c });
  }
  for (const r of db.prepare(`SELECT party_key AS k, party_name AS n, SUM(amount_cents) AS c FROM payments i WHERE company_id = ? AND direction = ? AND ${live('i')} GROUP BY party_key`).all(companyId, direction) as Array<{ k: string; n: string; c: number }>) {
    if (onlyKey !== undefined && r.k !== onlyKey) continue;
    get(r.k, r.n, '').paid += r.c;
  }
  return [...m.values()].map(({ items, ...p }) => {
    // Ödeme ve iadeler en eski belgeden düşülür
    let credit = p.paid - items.filter((x) => x.c < 0).reduce((s, x) => s + x.c, 0);
    for (const it of items) {
      if (it.c <= 0) continue;
      const use = Math.min(credit, it.c); credit -= use;
      const age = days(it.d, today);
      p.aging[age <= 30 ? 0 : age <= 60 ? 1 : age <= 90 ? 2 : 3] += it.c - use;
    }
    p.balance = p.invoiced - p.paid;
    return p;
  }).sort((a, b) => b.balance - a.balance || a.name.localeCompare(b.name, 'tr'));
}

export interface PaymentInput { direction: 'in' | 'out'; partyKey: string; date: string; amountCents: number; accountCode: string; note: string; acknowledgeAdvance?: boolean }
export function recordPayment(db: DB, userId: number, companyId: number, i: PaymentInput, today = todayLocalDate()): { paymentId: number; entryId: number; entryNo: number; remaining: number } {
  if (i.direction !== 'in' && i.direction !== 'out') throw new AppError(400, 'BAD_INPUT', 'Yön geçersiz');
  if (!isValidDate(i.date) || i.date > today) throw new AppError(422, 'BAD_DATE', 'Tarih geçersiz veya gelecekte');
  if (!Number.isSafeInteger(i.amountCents) || i.amountCents <= 0) throw new AppError(422, 'BAD_AMOUNT', 'Tutar sıfırdan büyük olmalı');
  return tx(db, () => {
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const p = partyBalances(db, companyId, i.direction, today, i.partyKey)[0];
    if (!p) throw new AppError(404, 'NO_PARTY', 'Bu tarafın kaydı yok; önce fatura girin');
    if (i.amountCents > p.balance && !i.acknowledgeAdvance) throw new AppError(409, 'ADVANCE', `Tutar açık bakiyeyi (${formatCents(Math.max(p.balance, 0))} €) aşıyor. Avanssa onay kutusunu işaretleyin.`);
    const money = moneyAccount(db, companyId, i.accountCode);
    const party = systemAccount(db, companyId, i.direction === 'out' ? ACCOUNT_CODES.payables : ACCOUNT_CODES.receivables);
    const [dr, cr] = i.direction === 'out' ? [party, money] : [money, party];
    const e = postEntry(db, { companyId, date: i.date, userId, sourceType: 'payment', description: `${i.direction === 'out' ? 'Ödeme' : 'Tahsilat'} - ${p.name.slice(0, 80)}${i.note ? ` (${i.note.slice(0, 80)})` : ''}`,
      lines: [{ accountId: dr, debitCents: i.amountCents, creditCents: 0, memo: p.name.slice(0, 60) }, { accountId: cr, debitCents: 0, creditCents: i.amountCents, memo: p.name.slice(0, 60) }] });
    const paymentId = Number(db.prepare('INSERT INTO payments (company_id, entry_id, direction, party_key, party_name, pay_date, amount_cents, note, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, e.entryId, i.direction, i.partyKey, p.name, i.date, i.amountCents, i.note.slice(0, 200), userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'PAYMENT_RECORDED', { by: userId, paymentId, entryId: e.entryId, direction: i.direction, amount: i.amountCents });
    return { paymentId, entryId: e.entryId, entryNo: e.entryNo, remaining: p.balance - i.amountCents };
  });
}
export function listPayments(db: DB, companyId: number): unknown[] {
  return db.prepare(`SELECT i.id, i.entry_id AS entryId, i.direction, i.party_name AS party, i.pay_date AS date, i.amount_cents AS amount, i.note, NOT ${live('i')} AS void FROM payments i WHERE i.company_id = ? ORDER BY i.pay_date DESC, i.id DESC LIMIT 200`).all(companyId);
}
