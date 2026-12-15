import { test } from 'node:test';
import assert from 'node:assert/strict';
import { setup, mkCompany } from './helpers.ts';
import { postEntry, reverseEntry, reconcileLedger, trialBalance, setPeriodLock, accountByCode } from '../src/services/ledger.ts';
import { tx } from '../src/db/db.ts';
import { verifyAuditChain } from '../src/services/audit.ts';

function acc(c: ReturnType<typeof setup>, co: number, code: string): number {
  return (accountByCode(c.db, co, code) as { id: number }).id;
}

test('fiş: dengeli yazılır, fiş no kesintisiz', () => {
  const c = setup();
  const co = mkCompany(c, 'Restoran A');
  for (let i = 0; i < 5; i++) {
    tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
      { accountId: acc(c, co, '5020'), debitCents: 1000 + i, creditCents: 0 },
      { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 1000 + i },
    ] }));
  }
  const r = reconcileLedger(c.db, co);
  assert.deepEqual(r, { ok: true, problems: [] });
  const t = trialBalance(c.db, co);
  assert.equal(t.balanced, true);
  assert.equal(t.totalDebit, 5010);
});

test('fiş: hata → geri alınır, numara tüketilmez', () => {
  const c = setup();
  const co = mkCompany(c, 'Restoran A');
  const ok = () => tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, co, '5020'), debitCents: 100, creditCents: 0 }, { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 100 } ] }));
  const a = ok();
  assert.throws(() => tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, co, '5020'), debitCents: 100, creditCents: 0 }, { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 99 } ] })));
  const b = ok();
  assert.equal(b.entryNo, a.entryNo + 1);
  assert.equal(reconcileLedger(c.db, co).ok, true);
});

test('DB düzeyi: doğrudan SQL ile dengesiz fiş / UPDATE / DELETE reddedilir', () => {
  const c = setup();
  const co = mkCompany(c, 'Restoran A');
  const a1 = acc(c, co, '5020');
  const a2 = acc(c, co, '2010');
  assert.throws(() => tx(c.db, () => {
    c.db.prepare(`INSERT INTO journal_entries (company_id, fiscal_year, entry_no, entry_date, period, description, source_type, line_count, total_debit, total_credit, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`).run(co, 2026, 1, '2026-12-01', '2026-12', 'x', 't', 2, 100, 100, 1, 'now');
    const id = Number((c.db.prepare('SELECT last_insert_rowid() id').get() as { id: number }).id);
    c.db.prepare('INSERT INTO journal_lines (entry_id, line_no, account_id, debit_cents, credit_cents) VALUES (?,?,?,?,?)').run(id, 1, a1, 100, 0);
    c.db.prepare('INSERT INTO journal_lines (entry_id, line_no, account_id, debit_cents, credit_cents) VALUES (?,?,?,?,?)').run(id, 2, a2, 0, 90);
  }), /unbalanced/);
  // toplamı dengesiz başlık
  assert.throws(() => c.db.prepare(`INSERT INTO journal_entries (company_id, fiscal_year, entry_no, entry_date, period, description, source_type, line_count, total_debit, total_credit, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`).run(co, 2026, 9, '2026-12-01', '2026-12', 'x', 't', 2, 100, 90, 1, 'now'));
  tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: a1, debitCents: 100, creditCents: 0 }, { accountId: a2, debitCents: 0, creditCents: 100 } ] }));
  assert.throws(() => c.db.exec('UPDATE journal_lines SET debit_cents = 1'), /immutable/);
  assert.throws(() => c.db.exec('DELETE FROM journal_lines'), /immutable/);
  assert.throws(() => c.db.exec('UPDATE journal_entries SET description = 1'), /immutable/);
  assert.throws(() => c.db.exec('DELETE FROM journal_entries'), /immutable/);
  assert.throws(() => c.db.exec('DELETE FROM audit_events'), /immutable/);
  assert.throws(() => c.db.exec("UPDATE audit_events SET payload = '{}'"), /immutable/);
});

test('çapraz firma hesabı kullanılamaz', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const b = mkCompany(c, 'B');
  assert.throws(() => tx(c.db, () => postEntry(c.db, { companyId: a, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, a, '5020'), debitCents: 100, creditCents: 0 }, { accountId: acc(c, b, '2010'), debitCents: 0, creditCents: 100 } ] })), /Hesap bu firmaya ait değil/);
});

test('dönem kilidi: servis ve DB', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  setPeriodLock(c.db, c.userId, co, '2026-11', true);
  const mk = (date: string) => tx(c.db, () => postEntry(c.db, { companyId: co, date, userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, co, '5020'), debitCents: 100, creditCents: 0 }, { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 100 } ] }));
  assert.throws(() => mk('2026-11-15'), /kilitli/);
  assert.ok(mk('2026-12-01').entryNo === 1);
  // servis kontrolü atlansa bile DB tetikleyicisi engeller
  assert.throws(() => c.db.prepare(`INSERT INTO journal_entries (company_id, fiscal_year, entry_no, entry_date, period, description, source_type, line_count, total_debit, total_credit, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`).run(co, 2026, 50, '2026-11-15', '2026-11', 'x', 't', 2, 100, 100, 1, 'now'), /period locked/);
  setPeriodLock(c.db, c.userId, co, '2026-11', false);
  assert.ok(mk('2026-11-15').entryNo === 2);
});

test('ters kayıt: net sıfırlar, ikinci ters kayıt engellenir', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  const e = tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, co, '5020'), debitCents: 500, creditCents: 0 }, { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 500 } ] }));
  reverseEntry(c.db, c.userId, co, e.entryId, '2026-12-02', 'hatalı giriş');
  const t = trialBalance(c.db, co);
  assert.ok(t.rows.every((r) => r.balance === 0));
  assert.throws(() => reverseEntry(c.db, c.userId, co, e.entryId, '2026-12-03', 'tekrar'), /zaten ters/);
  const other = mkCompany(c, 'B');
  assert.throws(() => reverseEntry(c.db, c.userId, other, e.entryId, '2026-12-03', 'x'), /bulunamadı/);
  assert.equal(reconcileLedger(c.db, co).ok, true);
});

test('denetim zinciri: doğrulanır; bozulma tespit edilir', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  tx(c.db, () => postEntry(c.db, { companyId: co, date: '2026-12-01', userId: c.userId, sourceType: 't', description: 'x', lines: [
    { accountId: acc(c, co, '5020'), debitCents: 100, creditCents: 0 }, { accountId: acc(c, co, '2010'), debitCents: 0, creditCents: 100 } ] }));
  const v = verifyAuditChain(c.db, co);
  assert.equal(v.ok, true);
  assert.ok(v.events >= 2);
  // Tetikleyiciyi kaldırıp bozarak tespiti sına (yönetici saldırısı simülasyonu)
  c.db.exec('DROP TRIGGER audit_events_no_update');
  c.db.prepare("UPDATE audit_events SET payload = '{\"tampered\":1}' WHERE company_id = ? AND seq = 1").run(co);
  const v2 = verifyAuditChain(c.db, co);
  assert.equal(v2.ok, false);
  assert.equal(v2.brokenAt, 1);
});
