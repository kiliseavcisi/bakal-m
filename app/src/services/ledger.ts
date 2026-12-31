import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { DEMO_PLAN, validateEntryLines } from '../core/ledger.ts';
import type { LineInput } from '../core/ledger.ts';
import { isValidDate, periodOf, yearOf } from '../core/dates.ts';
import { appendAudit } from './audit.ts';

export interface PostEntryInput {
  companyId: number;
  date: string;
  description: string;
  sourceType: string;
  sourceId?: number | null;
  reversesEntryId?: number | null;
  lines: LineInput[];
  userId: number;
}

export function seedPlan(db: DB, companyId: number): void {
  const ins = db.prepare('INSERT OR IGNORE INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,?)');
  for (const a of DEMO_PLAN) ins.run(companyId, a.code, a.name, a.type, 'plan');
}

export function accountByCode(db: DB, companyId: number, code: string): { id: number; code: string; name: string; type: string } | undefined {
  return db.prepare('SELECT id, code, name, type FROM accounts WHERE company_id = ? AND code = ?').get(companyId, code) as
    | { id: number; code: string; name: string; type: string }
    | undefined;
}

/** Sistem hesabı: yoksa açar; aynı kod başka türdeyse (içe aktarılmış plan) kayıt yazılmaz. */
export function systemAccount(db: DB, companyId: number, code: string): number {
  const p = DEMO_PLAN.find((a) => a.code === code);
  if (!p) throw new AppError(500, 'PLAN_MISSING', 'Hesap planı eksik');
  db.prepare('INSERT OR IGNORE INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,?)').run(companyId, p.code, p.name, p.type, 'plan');
  const a = accountByCode(db, companyId, code);
  if (!a || a.type !== p.type) throw new AppError(422, 'ACCOUNT_CONFLICT', `${code} kodu bu firmada başka bir hesap için kullanılıyor (${a?.name ?? ''}). Defter bölümünden hesabın türünü kontrol edin.`);
  return a.id;
}
/** Ödemenin yapıldığı para hesabı: varlık türünde ve KDV/alacak hesabı olmayan. */
export function moneyAccount(db: DB, companyId: number, code: string): number {
  if (code === '1010' || code === '1020') return systemAccount(db, companyId, code);
  const a = accountByCode(db, companyId, code);
  if (!a || a.type !== 'asset' || ['1200', '1310', '1320', '1400', '1810', '1820'].includes(code) || /^15\d\d$/.test(code)) throw new AppError(422, 'BAD_ACCOUNT', 'Kasa/banka hesabı geçersiz');
  return a.id;
}

export function isPeriodLocked(db: DB, companyId: number, period: string): boolean {
  const r = db.prepare('SELECT locked FROM periods WHERE company_id = ? AND period = ?').get(companyId, period) as { locked: number } | undefined;
  return r?.locked === 1;
}

export function setPeriodLock(db: DB, userId: number, companyId: number, period: string, locked: boolean): void {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem YYYY-AA olmalı');
  tx(db, () => {
    db.prepare('INSERT INTO periods (company_id, period, locked) VALUES (?,?,?) ON CONFLICT(company_id, period) DO UPDATE SET locked = excluded.locked').run(companyId, period, locked ? 1 : 0);
    appendAudit(db, companyId, locked ? 'PERIOD_LOCKED' : 'PERIOD_UNLOCKED', { by: userId, period });
  });
}

/**
 * Fişi kaydeder. ÇAĞIRAN transaction içinde olmalı (fatura/açılış ile aynı atomik birim).
 * Fiş numarası burada, KAYITLI aşamada atanır (sayaç tablosu; sequence yok).
 */
export function postEntry(db: DB, inp: PostEntryInput): { entryId: number; entryNo: number; fiscalYear: number } {
  if (!isValidDate(inp.date)) throw new AppError(400, 'BAD_DATE', 'Geçersiz tarih');
  const period = periodOf(inp.date);
  const fiscalYear = yearOf(inp.date);
  if (isPeriodLocked(db, inp.companyId, period)) throw new AppError(409, 'PERIOD_LOCKED', `${period} dönemi kilitli. Kayıt yazılmadı; önce kapanış bölümünden kilidi açın.`);
  const v = validateEntryLines(inp.lines);
  const errs = v.issues.filter((i) => i.level === 'error');
  if (errs.length) throw new AppError(422, 'BAD_ENTRY', errs.map((e) => e.message).join('; '));
  for (const l of inp.lines) {
    const a = db.prepare('SELECT company_id FROM accounts WHERE id = ?').get(l.accountId) as { company_id: number } | undefined;
    if (!a || a.company_id !== inp.companyId) throw new AppError(422, 'BAD_ACCOUNT', 'Hesap bu firmaya ait değil');
  }
  db.prepare('INSERT INTO counters (company_id, fiscal_year, name, value) VALUES (?,?,?,0) ON CONFLICT DO NOTHING').run(inp.companyId, fiscalYear, 'entry');
  db.prepare("UPDATE counters SET value = value + 1 WHERE company_id = ? AND fiscal_year = ? AND name = 'entry'").run(inp.companyId, fiscalYear);
  const entryNo = (db.prepare("SELECT value FROM counters WHERE company_id = ? AND fiscal_year = ? AND name = 'entry'").get(inp.companyId, fiscalYear) as { value: number }).value;
  const r = db.prepare(
    `INSERT INTO journal_entries (company_id, fiscal_year, entry_no, entry_date, period, description, source_type, source_id, reverses_entry_id, line_count, total_debit, total_credit, created_by, created_at)
     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
  ).run(inp.companyId, fiscalYear, entryNo, inp.date, period, inp.description.slice(0, 300), inp.sourceType, inp.sourceId ?? null, inp.reversesEntryId ?? null, inp.lines.length, v.totalDebit, v.totalCredit, inp.userId, nowIso());
  const entryId = Number(r.lastInsertRowid);
  const insLine = db.prepare('INSERT INTO journal_lines (entry_id, line_no, account_id, debit_cents, credit_cents, memo) VALUES (?,?,?,?,?,?)');
  inp.lines.forEach((l, i) => insLine.run(entryId, i + 1, l.accountId, l.debitCents, l.creditCents, (l.memo ?? '').slice(0, 200)));
  appendAudit(db, inp.companyId, 'ENTRY_POSTED', { entryId, entryNo, fiscalYear, sourceType: inp.sourceType, sourceId: inp.sourceId ?? null, total: v.totalDebit });
  return { entryId, entryNo, fiscalYear };
}

/** Ters kayıt: silme yerine. Aynı fiş iki kez ters çevrilemez (benzersiz indeks). Tarih: ters kaydın tarihi. */
export function reverseEntry(db: DB, userId: number, companyId: number, entryId: number, date: string, reason: string): { entryId: number; entryNo: number } {
  return tx(db, () => {
    const e = db.prepare('SELECT id, company_id, description FROM journal_entries WHERE id = ?').get(entryId) as { id: number; company_id: number; description: string } | undefined;
    if (!e || e.company_id !== companyId) throw new AppError(404, 'NOT_FOUND', 'Fiş bulunamadı');
    if (db.prepare('SELECT 1 FROM journal_entries WHERE reverses_entry_id = ?').get(entryId)) throw new AppError(409, 'ALREADY_REVERSED', 'Bu fiş zaten ters çevrilmiş');
    const lines = db.prepare('SELECT account_id, debit_cents, credit_cents, memo FROM journal_lines WHERE entry_id = ? ORDER BY line_no').all(entryId) as Array<{
      account_id: number; debit_cents: number; credit_cents: number; memo: string;
    }>;
    const res = postEntry(db, {
      companyId, date, userId, sourceType: 'reversal', sourceId: entryId, reversesEntryId: entryId,
      description: `Ters kayıt: ${e.description} (${reason.slice(0, 100)})`,
      lines: lines.map((l) => ({ accountId: l.account_id, debitCents: l.credit_cents, creditCents: l.debit_cents, memo: l.memo })),
    });
    return { entryId: res.entryId, entryNo: res.entryNo };
  });
}

/** Gece mutabakatı: dengeler, eksik satırlar, numara boşlukları. */
export function reconcileLedger(db: DB, companyId: number): { ok: boolean; problems: string[] } {
  const problems: string[] = [];
  const bad = db.prepare(
    `SELECT e.id, e.total_debit td, e.total_credit tc, e.line_count lc,
            (SELECT COUNT(*) FROM journal_lines l WHERE l.entry_id = e.id) n,
            (SELECT COALESCE(SUM(debit_cents),0) FROM journal_lines l WHERE l.entry_id = e.id) d,
            (SELECT COALESCE(SUM(credit_cents),0) FROM journal_lines l WHERE l.entry_id = e.id) c
     FROM journal_entries e WHERE e.company_id = ?`,
  ).all(companyId) as Array<{ id: number; td: number; tc: number; lc: number; n: number; d: number; c: number }>;
  for (const r of bad) {
    if (r.n !== r.lc) problems.push(`Fiş ${r.id}: satır sayısı ${r.n} ≠ ${r.lc}`);
    if (r.d !== r.c || r.d !== r.td || r.c !== r.tc) problems.push(`Fiş ${r.id}: borç/alacak tutarsız`);
  }
  const nos = db.prepare('SELECT fiscal_year y, entry_no n FROM journal_entries WHERE company_id = ? ORDER BY fiscal_year, entry_no').all(companyId) as Array<{ y: number; n: number }>;
  const next = new Map<number, number>();
  for (const { y, n } of nos) {
    const exp = (next.get(y) ?? 0) + 1;
    if (n !== exp) problems.push(`${y} yılı fiş numarası boşluğu: beklenen ${exp}, bulunan ${n}`);
    next.set(y, n);
  }
  return { ok: problems.length === 0, problems };
}

export interface TrialRow {
  code: string;
  name: string;
  debit: number;
  credit: number;
  balance: number; // borç - alacak
}
export function trialBalance(db: DB, companyId: number, asOf?: string): { rows: TrialRow[]; totalDebit: number; totalCredit: number; balanced: boolean } {
  const rows = db.prepare(
    `SELECT a.code, a.name,
            COALESCE(SUM(l.debit_cents),0) debit, COALESCE(SUM(l.credit_cents),0) credit
     FROM accounts a
     LEFT JOIN journal_lines l ON l.account_id = a.id
       AND l.entry_id IN (SELECT id FROM journal_entries WHERE company_id = ? AND (? IS NULL OR entry_date <= ?))
     WHERE a.company_id = ?
     GROUP BY a.id HAVING debit <> 0 OR credit <> 0
     ORDER BY a.code`,
  ).all(companyId, asOf ?? null, asOf ?? null, companyId) as Array<{ code: string; name: string; debit: number; credit: number }>;
  const out = rows.map((r) => ({ ...r, balance: r.debit - r.credit }));
  const totalDebit = out.reduce((s, r) => s + r.debit, 0);
  const totalCredit = out.reduce((s, r) => s + r.credit, 0);
  return { rows: out, totalDebit, totalCredit, balanced: totalDebit === totalCredit };
}

export function listEntries(db: DB, companyId: number, limit = 100, offset = 0): Array<{ id: number; by: string | null; reversedBy: number | null; fiscalYear: number; entryNo: number; date: string; description: string; sourceType: string; total: number; reverses: number | null; lines: Array<{ code: string; name: string; debit: number; credit: number }> }> {
  const es = db.prepare('SELECT id, fiscal_year, entry_no, entry_date, description, source_type, total_debit, reverses_entry_id, (SELECT r.id FROM journal_entries r WHERE r.reverses_entry_id = journal_entries.id) AS rb, (SELECT u.name FROM users u WHERE u.id = journal_entries.created_by) AS by_name FROM journal_entries WHERE company_id = ? ORDER BY id DESC LIMIT ? OFFSET ?').all(companyId, Math.min(Math.max(limit, 1), 500), Math.max(offset, 0)) as Array<{
    id: number; fiscal_year: number; entry_no: number; entry_date: string; description: string; source_type: string; total_debit: number; reverses_entry_id: number | null; rb: number | null; by_name: string | null;
  }>;
  const q = db.prepare('SELECT a.code, a.name, l.debit_cents d, l.credit_cents c FROM journal_lines l JOIN accounts a ON a.id = l.account_id WHERE l.entry_id = ? ORDER BY l.line_no');
  return es.map((e) => ({
    id: e.id, fiscalYear: e.fiscal_year, entryNo: e.entry_no, date: e.entry_date, description: e.description, sourceType: e.source_type, total: e.total_debit, reverses: e.reverses_entry_id, reversedBy: e.rb, by: e.by_name,
    lines: (q.all(e.id) as Array<{ code: string; name: string; d: number; c: number }>).map((l) => ({ code: l.code, name: l.name, debit: l.d, credit: l.c })),
  }));
}
