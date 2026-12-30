// Banka ekstresi: al, öner, eşle, geri al, mutabakat (docs/KALAN_KONULAR_V4.md §2A). Öneri deftere kendiliğinden işlenmez.
import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { todayLocalDate } from '../core/dates.ts';
import { nameInText, numberInText, parseBank, skeleton, wordHint } from '../core/bank.ts';
import type { BankField, BankParse } from '../core/bank.ts';
import type { MoneyFormat } from '../core/money.ts';
import type { Mapping } from '../import/mapping.ts';
import type { Table } from '../import/table.ts';
import { appendAudit } from './audit.ts';
import { voidEntry } from './corrections.ts';
import { accountByCode, moneyAccount, postEntry, systemAccount } from './ledger.ts';
import { DEMO_PLAN } from '../core/ledger.ts';
import { partyBalances, recordPayment } from './payments.ts';
import { payPayroll } from './payroll.ts';

const need = (db: DB, co: number): void => { if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(co)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı'); };
/** Bağ, fişi ters çevrilmemişse ve geri alınmamışsa geçerlidir. */
const liveMatch = (a: string): string => `${a}.closed_at IS NULL AND ${live(a)}`;
const ledgerSum = `(SELECT COALESCE(SUM(jl.debit_cents - jl.credit_cents),0) FROM journal_lines jl WHERE jl.entry_id = m.entry_id AND jl.account_id = m.account_id)`;
/** Hareket ancak bağlı fişlerin tutarı kendisine eşitse eşlenmiş sayılır. */
const matched = (l: string): string => `COALESCE((SELECT SUM(${ledgerSum}) FROM bank_matches m WHERE m.line_id = ${l}.id AND ${liveMatch('m')}),0) = ${l}.amount_cents`;
const activeLine = (l: string): string => `(SELECT undone_at FROM bank_batches b WHERE b.id = ${l}.batch_id) IS NULL`;

export interface BankPreview extends Omit<BankParse, 'moves'> { fresh: number; known: number; total: number; sample: Array<{ date: string; description: string; amount: number; balance: number | null; known: boolean }> }
function split(db: DB, account: number, p: BankParse): Set<string> {
  const q = db.prepare(`SELECT 1 FROM bank_lines l WHERE l.account_id = ? AND l.fingerprint = ? AND ${activeLine('l')}`);
  return new Set(p.moves.filter((m) => q.get(account, m.fp)).map((m) => m.fp));
}
export function previewBank(db: DB, companyId: number, code: string, t: Table, offset: number, map: Mapping<BankField>, fmt: MoneyFormat, today = todayLocalDate()): BankPreview {
  need(db, companyId); const acc = moneyAccount(db, companyId, code);
  const { moves, ...p } = parseBank(t, offset, map, fmt, today); const known = split(db, acc, { moves, ...p });
  return { ...p, total: moves.length, known: known.size, fresh: moves.length - known.size, sample: moves.slice(0, 200).map((m) => ({ date: m.date, description: m.description, amount: m.amount, balance: m.balance, known: known.has(m.fp) })) };
}
export function importBank(db: DB, userId: number, companyId: number, code: string, t: Table, offset: number, map: Mapping<BankField>, fmt: MoneyFormat, filename: string, buf: Buffer, i: { expectedNew: number; acknowledgeGap: boolean }, today = todayLocalDate()): { batchId: number; added: number } {
  return tx(db, () => {
    need(db, companyId); const acc = moneyAccount(db, companyId, code); const p = parseBank(t, offset, map, fmt, today);
    if (p.errors.length) throw new AppError(422, 'BANK_FILE', p.errors[0] as string, p.errors);
    if (p.chain === 'broken' && !i.acknowledgeGap) throw new AppError(409, 'BANK_GAP', 'Bakiyeler hareketlerle tutmuyor. Dosyayı kontrol edin; doğruysa onay kutusunu işaretleyin.');
    const known = split(db, acc, p); const fresh = p.moves.filter((m) => !known.has(m.fp));
    if (fresh.length === 0) throw new AppError(409, 'BANK_KNOWN', 'Bu dosyadaki hareketlerin hepsi daha önce alınmış');
    if (fresh.length !== i.expectedNew) throw new AppError(409, 'CHANGED', 'Hareket sayısı önizlemeden farklı çıktı; yeniden önizleyin');
    const batchId = Number(db.prepare('INSERT INTO bank_batches (company_id, account_id, filename, sha256, from_date, to_date, line_count, closing_cents, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, acc, filename.slice(0, 200), createHash('sha256').update(buf).digest('hex'), p.from, p.to, fresh.length, p.closing, userId, nowIso()).lastInsertRowid);
    const ins = db.prepare('INSERT INTO bank_lines (batch_id, company_id, account_id, line_no, line_date, description, reference, amount_cents, balance_cents, fingerprint) VALUES (?,?,?,?,?,?,?,?,?,?)');
    for (const m of fresh) ins.run(batchId, companyId, acc, m.row, m.date, m.description, m.reference, m.amount, m.balance, m.fp);
    appendAudit(db, companyId, 'BANK_IMPORTED', { by: userId, batchId, account: code, lines: fresh.length, from: p.from, to: p.to });
    return { batchId, added: fresh.length };
  });
}
export function undoBankImport(db: DB, userId: number, companyId: number, batchId: number): void {
  tx(db, () => {
    const b = db.prepare('SELECT undone_at AS u FROM bank_batches WHERE id = ? AND company_id = ?').get(batchId, companyId) as { u: string | null } | undefined;
    if (!b) throw new AppError(404, 'NOT_FOUND', 'Ekstre bulunamadı');
    if (b.u) throw new AppError(409, 'ALREADY_UNDONE', 'Bu ekstre zaten geri alınmış');
    if (db.prepare(`SELECT 1 FROM bank_matches m JOIN bank_lines l ON l.id = m.line_id WHERE l.batch_id = ? AND ${liveMatch('m')}`).get(batchId)) throw new AppError(409, 'HAS_MATCHES', 'Eşlenmiş hareket var; önce eşlemeleri geri alın');
    db.prepare('UPDATE bank_batches SET undone_at = ? WHERE id = ?').run(nowIso(), batchId);
    appendAudit(db, companyId, 'BANK_IMPORT_UNDONE', { by: userId, batchId });
  });
}

// ---- Öneriler ----
export interface Choice { kind: 'existing' | 'payroll' | 'party' | 'account'; label: string; strong: boolean; entryIds?: number[]; payrollId?: number; payKind?: 'net' | 'state'; partyKey?: string; balance?: number; code?: string }
interface Line { id: number; date: string; description: string; reference: string; amount: number; accountId: number }
export interface BankRow extends Line { matched: boolean; choices: Choice[]; done: Array<{ entryId: number; no: string; description: string }> }
interface Ledger { id: number; date: string; no: string; description: string; amount: number }
/** Hesapta olup hiçbir harekete bağlanmamış, iptal edilmemiş fişler (açılış fişi hariç). */
function freeEntries(db: DB, companyId: number, account: number): Ledger[] {
  return db.prepare(`SELECT e.id, e.entry_date AS date, e.fiscal_year || '/' || e.entry_no AS no, e.description, SUM(l.debit_cents - l.credit_cents) AS amount FROM journal_entries e JOIN journal_lines l ON l.entry_id = e.id
    WHERE e.company_id = ? AND l.account_id = ? AND e.source_type NOT IN ('opening','transfer','reversal') AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id)
      AND NOT EXISTS (SELECT 1 FROM bank_matches m JOIN bank_lines bl ON bl.id = m.line_id WHERE m.entry_id = e.id AND m.account_id = l.account_id AND m.closed_at IS NULL AND ${matched('bl')}) GROUP BY e.id HAVING amount <> 0 ORDER BY e.entry_date, e.id`).all(companyId, account) as unknown as Ledger[];
}
const gap = (a: string, b: string): number => Math.abs(Date.parse(a) - Date.parse(b)) / 86_400_000;

function suggest(db: DB, companyId: number, lines: Line[], free: Ledger[], today: string): Map<number, Choice[]> {
  const out = new Map<number, Choice[]>(); if (!lines.length) return out;
  const parties = { in: partyBalances(db, companyId, 'in', today), out: partyBalances(db, companyId, 'out', today) };
  const invs = db.prepare(`SELECT supplier_key AS k, invoice_no AS no, total_cents AS t FROM invoices i WHERE company_id = ? AND settlement_account_id IS NULL AND kind = 'invoice' AND ${live('i')}`).all(companyId) as Array<{ k: string; no: string; t: number }>;
  const sls = db.prepare(`SELECT customer_key AS k, doc_no AS no, total_cents AS t FROM sales i WHERE company_id = ? AND settlement_account_id IS NULL AND kind = 'invoice' AND ${live('i')}`).all(companyId) as Array<{ k: string; no: string; t: number }>;
  const pays = db.prepare(`SELECT id, period, net_cents AS net, tax_cents + employee_pension_cents + employer_pension_cents AS state FROM payrolls i WHERE company_id = ? AND ${live('i')}`).all(companyId) as Array<{ id: number; period: string; net: number; state: number }>;
  const paid = db.prepare(`SELECT 1 FROM payroll_payments i WHERE payroll_id = ? AND kind = ? AND ${live('i')}`);
  const past = new Map<string, string>(); // aynı açıklamanın son hesap kararı
  for (const r of db.prepare(`SELECT l.description AS d, l.amount_cents AS a, m.choice FROM bank_matches m JOIN bank_lines l ON l.id = m.line_id WHERE m.company_id = ? AND m.choice LIKE 'account:%' AND ${liveMatch('m')} ORDER BY m.id DESC LIMIT 2000`).all(companyId) as Array<{ d: string; a: number; choice: string }>) { const k = `${Math.sign(r.a)}|${skeleton(r.d)}`; if (skeleton(r.d) && !past.has(k)) past.set(k, r.choice.slice(8)); }
  const names = new Map((db.prepare('SELECT code, name FROM accounts WHERE company_id = ?').all(companyId) as Array<{ code: string; name: string }>).map((a) => [a.code, a.name]));
  for (const l of lines) {
    const c: Choice[] = []; const text = `${l.description} ${l.reference}`; const abs = Math.abs(l.amount);
    const ex = free.filter((e) => e.amount === l.amount && gap(e.date, l.date) <= 10).sort((a, b) => gap(a.date, l.date) - gap(b.date, l.date));
    const near = ex.filter((e) => gap(e.date, l.date) <= 5);
    for (const e of ex.slice(0, 3)) c.push({ kind: 'existing', entryIds: [e.id], label: `Defterde var: ${e.no} ${e.description}`, strong: ex.length === 1 && near.length === 1 && lines.filter((x) => x.amount === l.amount && gap(x.date, e.date) <= 5).length === 1 });
    if (l.amount < 0) for (const p of pays) for (const k of ['net', 'state'] as const) if (p[k] === abs && l.date.slice(0, 7) >= p.period && !paid.get(p.id, k)) c.push({ kind: 'payroll', payrollId: p.id, payKind: k, label: `${k === 'net' ? 'Maaş ödemesi' : 'Ücret vergisi ve emeklilik'} ${p.period}`, strong: false });
    const dir = l.amount < 0 ? 'out' : 'in'; const docs = dir === 'out' ? invs : sls;
    const found = parties[dir].filter((p) => p.balance > 0).map((p) => {
      const name = nameInText(p.name, text), mine = docs.filter((d) => d.k === p.key), byNo = mine.some((d) => numberInText(d.no, text)), exact = p.balance === abs || mine.some((d) => d.t === abs);
      return { p, exact, name, byNo, score: (byNo ? 4 : 0) + (name ? 3 : 0) + (exact ? 2 : 0) };
    }).filter((x) => x.score > 0 && (abs <= x.p.balance || x.score >= 3)).sort((a, b) => b.score - a.score);
    const top = found.filter((x) => x.exact && (x.name || x.byNo));
    for (const x of found.slice(0, 3)) c.push({ kind: 'party', partyKey: x.p.key, balance: x.p.balance, label: `${dir === 'out' ? 'Satıcıya ödeme' : 'Müşteriden tahsilat'}: ${x.p.name}`, strong: top.length === 1 && top[0] === x && !ex.length && abs <= x.p.balance });
    const old = past.get(`${Math.sign(l.amount)}|${skeleton(l.description)}`);
    if (old && names.has(old)) c.push({ kind: 'account', code: old, label: `${old} ${names.get(old)} (geçen seferki gibi)`, strong: !c.length });
    const w = wordHint(l.description, l.amount); if (w && w.code !== old) c.push({ kind: 'account', code: w.code, label: names.has(w.code) ? `${w.label}: ${w.code} ${names.get(w.code)}` : w.label, strong: false });
    out.set(l.id, c);
  }
  return out;
}

export function bankView(db: DB, companyId: number, code: string, filter: 'open' | 'all', today = todayLocalDate()): Record<string, unknown> {
  need(db, companyId); const acc = moneyAccount(db, companyId, code);
  const rows = db.prepare(`SELECT l.id, l.line_date AS date, l.description, l.reference, l.amount_cents AS amount, l.account_id AS accountId, (${matched('l')}) AS matched FROM bank_lines l WHERE l.company_id = ? AND l.account_id = ? AND ${activeLine('l')} ORDER BY l.line_date DESC, l.id DESC`).all(companyId, acc) as unknown as Array<Line & { matched: number }>;
  const open = rows.filter((r) => !r.matched); const shown = (filter === 'open' ? open : rows).slice(0, 300);
  const free = freeEntries(db, companyId, acc); const sug = suggest(db, companyId, shown.filter((r) => !r.matched), free, today);
  const doneQ = db.prepare(`SELECT m.entry_id AS entryId, e.fiscal_year || '/' || e.entry_no AS no, e.description FROM bank_matches m JOIN journal_entries e ON e.id = m.entry_id WHERE m.line_id = ? AND ${liveMatch('m')}`);
  const batches = db.prepare('SELECT id, filename, from_date AS "from", to_date AS "to", line_count AS count, closing_cents AS closing, created_at AS createdAt FROM bank_batches WHERE company_id = ? AND account_id = ? AND undone_at IS NULL ORDER BY to_date DESC, id DESC LIMIT 50').all(companyId, acc) as Array<{ from: string; to: string; closing: number | null }>;
  let rec: Record<string, unknown> | null = null;
  if (batches.length) {
    const to = batches[0]?.to as string, from = batches.map((b) => b.from).sort()[0] as string;
    const ledger = (db.prepare('SELECT COALESCE(SUM(l.debit_cents - l.credit_cents),0) AS b FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id WHERE l.account_id = ? AND e.entry_date <= ?').get(acc, to) as { b: number }).b;
    const missing = free.filter((e) => e.date >= from && e.date <= to); const openTo = open.filter((r) => r.date <= to).reduce((s, r) => s + r.amount, 0); const closing = batches[0]?.closing ?? null;
    rec = { from, to, ledger, bank: closing, openSum: openTo, missing: missing.slice(0, 200), missingSum: missing.reduce((s, e) => s + e.amount, 0), rest: closing === null ? null : closing - ledger - openTo + missing.reduce((s, e) => s + e.amount, 0) };
  }
  return { rows: shown.map((r) => ({ ...r, matched: !!r.matched, choices: sug.get(r.id) ?? [], done: doneQ.all(r.id) })), openCount: open.length, total: rows.length, batches, reconciliation: rec };
}

// ---- Eşleme ----
export interface MatchInput { kind: Choice['kind']; entryIds?: number[]; payrollId?: number; payKind?: string; partyKey?: string; code?: string; note?: string; acknowledgeAdvance?: boolean; acknowledgeDuplicate?: boolean; closeFx?: boolean }
/** Cari ve KDV alış hesapları doğrudan yazılamaz: cari listesi ve KDV defteri belgeden beslenir. */
const BLOCKED = new Set(['1200', '2010', '1810', '1820', '1590', '2310', '2320', '2330']);
export function matchLine(db: DB, userId: number, companyId: number, lineId: number, i: MatchInput, today = todayLocalDate()): { entryIds: number[] } {
  return tx(db, () => {
    const l = db.prepare(`SELECT l.id, l.line_date AS date, l.description, l.reference, l.amount_cents AS amount, l.account_id AS accountId, (${matched('l')}) AS done, a.code FROM bank_lines l JOIN accounts a ON a.id = l.account_id WHERE l.id = ? AND l.company_id = ? AND ${activeLine('l')}`).get(lineId, companyId) as (Line & { done: number; code: string }) | undefined;
    if (!l) throw new AppError(404, 'NOT_FOUND', 'Hareket bulunamadı');
    if (l.done) throw new AppError(409, 'ALREADY_MATCHED', 'Bu hareket zaten eşlenmiş');
    db.prepare(`UPDATE bank_matches SET closed_at = ? WHERE company_id = ? AND closed_at IS NULL AND EXISTS (SELECT 1 FROM bank_lines l WHERE l.id = bank_matches.line_id AND NOT (${matched('l')}))`).run(nowIso(), companyId); // iptal edilmiş fişten kalan yarım bağlar
    const abs = Math.abs(l.amount); const free = freeEntries(db, companyId, l.accountId); let ids: number[]; let created = 1; let choice: string;
    if (i.kind === 'existing') {
      ids = [...new Set(i.entryIds ?? [])]; if (!ids.length || ids.length > 60) throw new AppError(400, 'BAD_INPUT', 'Fiş seçin');
      const pick = ids.map((id) => free.find((e) => e.id === id)); if (pick.some((x) => !x)) throw new AppError(409, 'ENTRY_TAKEN', 'Fiş bulunamadı, iptal edilmiş ya da başka harekete bağlı');
      if (pick.reduce((s, e) => s + (e as Ledger).amount, 0) !== l.amount) throw new AppError(422, 'SUM_MISMATCH', 'Seçilen fişlerin toplamı hareketin tutarına eşit değil');
      created = 0; choice = 'existing';
    } else {
      if (!i.acknowledgeDuplicate && free.some((e) => e.amount === l.amount && gap(e.date, l.date) <= 10)) throw new AppError(409, 'MAYBE_RECORDED', 'Defterde aynı tutarda, eşlenmemiş bir kayıt var. Aynı işlemse onu seçin; ayrıysa onay kutusunu işaretleyin.');
      const note = (i.note || l.reference || l.description).slice(0, 80);
      if (i.kind === 'party') { const r = recordPayment(db, userId, companyId, { direction: l.amount < 0 ? 'out' : 'in', partyKey: i.partyKey ?? '', date: l.date, amountCents: abs, accountCode: l.code, note, acknowledgeAdvance: i.acknowledgeAdvance, closeFx: i.closeFx }, today); ids = [r.entryId]; choice = `party:${i.partyKey}`; }
      else if (i.kind === 'payroll') { if (l.amount > 0) throw new AppError(422, 'BAD_DIRECTION', 'Bordro ödemesi çıkan hareket olmalı'); ids = [payPayroll(db, userId, companyId, i.payrollId ?? 0, i.payKind ?? '', l.date, l.code, today).entryId]; choice = 'payroll'; }
      else if (i.kind === 'account') {
        const code = i.code ?? ''; if (code === l.code || BLOCKED.has(code) || /^15\d\d$/.test(code)) throw new AppError(422, 'BAD_ACCOUNT', 'Bu hesap ekstreden doğrudan seçilemez. Satıcı ve müşteri için cariyi, bordro için bordro ödemesini, demirbaş için alış faturasını kullanın.');
        const other = DEMO_PLAN.some((a) => a.code === code) ? systemAccount(db, companyId, code) : accountByCode(db, companyId, code)?.id; if (!other) throw new AppError(422, 'BAD_ACCOUNT', 'Hesap bulunamadı');
        const lines = l.amount < 0 ? [{ accountId: other, debitCents: abs, creditCents: 0 }, { accountId: l.accountId, debitCents: 0, creditCents: abs }] : [{ accountId: l.accountId, debitCents: abs, creditCents: 0 }, { accountId: other, debitCents: 0, creditCents: abs }];
        ids = [postEntry(db, { companyId, userId, date: l.date, sourceType: 'bank', sourceId: lineId, description: `Banka: ${(i.note || l.description || l.reference || 'hareket').slice(0, 200)}`, lines }).entryId]; choice = `account:${code}`;
      } else throw new AppError(400, 'BAD_INPUT', 'Eşleme türü geçersiz');
      const got = db.prepare('SELECT COALESCE(SUM(debit_cents - credit_cents),0) AS s FROM journal_lines WHERE entry_id = ? AND account_id = ?').get(ids[0] as number, l.accountId) as { s: number };
      if (got.s !== l.amount) throw new AppError(422, 'SUM_MISMATCH', 'Kaydın tutarı hareketin tutarına eşit değil; yazılmadı');
    }
    const ins = db.prepare('INSERT INTO bank_matches (company_id, line_id, account_id, entry_id, created_entry, choice, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)');
    for (const id of ids) ins.run(companyId, lineId, l.accountId, id, created, choice.slice(0, 300), userId, nowIso());
    appendAudit(db, companyId, 'BANK_MATCHED', { by: userId, lineId, entryIds: ids, choice: i.kind });
    return { entryIds: ids };
  });
}
/** Geri alma: ekstreden doğan fiş ters çevrilir, var olan fiş yalnız serbest kalır. */
export function unmatchLine(db: DB, userId: number, companyId: number, lineId: number): void {
  tx(db, () => {
    const ms = db.prepare(`SELECT m.id, m.entry_id AS e, m.created_entry AS c FROM bank_matches m WHERE m.line_id = ? AND m.company_id = ? AND ${liveMatch('m')}`).all(lineId, companyId) as Array<{ id: number; e: number; c: number }>;
    if (!ms.length) throw new AppError(409, 'NOT_MATCHED', 'Bu hareket eşlenmemiş');
    for (const m of ms) { if (m.c) voidEntry(db, userId, companyId, m.e, 'Banka eşlemesi geri alındı'); db.prepare('UPDATE bank_matches SET closed_at = ? WHERE id = ?').run(nowIso(), m.id); }
    appendAudit(db, companyId, 'BANK_UNMATCHED', { by: userId, lineId });
  });
}
