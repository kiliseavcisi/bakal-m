// docs/VERI_AKTARIMI_V7.md §3'teki hata kataloğunun denemeleri (eski programdan geçiş)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtempSync, readFileSync } from 'node:fs';
import type { AddressInfo } from 'node:net';
import { DatabaseSync } from 'node:sqlite';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkCompany, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { KINDS, SPEC, decideFormat, findHeader, groupOf, parseJournal, parseMizan, suggest } from '../src/core/aktarim.ts';
import type { FileKind } from '../src/core/aktarim.ts';
import { AppError, openDb } from '../src/db/db.ts';
import { autoMap } from '../src/import/mapping.ts';
import { MAX_ROWS, readTable } from '../src/import/table.ts';
import { createApp } from '../src/server.ts';
import { completeTransfer, importTransfer, previewTransfer, reopenTransfer, saveSetup, templateCsv, transferFile, transferStatus, undoTransfer } from '../src/services/aktarim.ts';
import type { Options, Preview } from '../src/services/aktarim.ts';
import { listAssets, postDepreciation, previewDepreciation } from '../src/services/assets.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { voidEntry } from '../src/services/corrections.ts';
import { reconcileLedger, trialBalance } from '../src/services/ledger.ts';
import { partyBalances, recordPayment } from '../src/services/payments.ts';
import { listEmployees, postPayroll, previewPayroll } from '../src/services/payroll.ts';
import { search } from '../src/services/search.ts';
import { createSale } from '../src/services/sales.ts';

const T = '2026-12-30', CUT = '2026-11-30';
const code = (c: string) => (e: unknown): boolean => e instanceof AppError && e.code === c;
const open = async (kind: FileKind, data: string | Buffer, map?: Record<string, number>) => {
  const buf = typeof data === 'string' ? Buffer.from(data) : data, h = findHeader(await readTable(buf, 'eski.csv', true), kind);
  return { buf, file: { table: h.table, offset: h.offset, mapping: map ?? autoMap(h.table.headers, SPEC[kind]).mapping, fmt: 'auto' as const } };
};
const start = (c: Ctx, name = 'A', src = 'AlphaX', cut = CUT): number => { const co = mkCompany(c, name); saveSetup(c.db, c.userId, co, cut, src, T); return co; };
const look = async (c: Ctx, co: number, kind: FileKind, data: string | Buffer, o: Options = {}): Promise<Preview> => previewTransfer(c.db, co, kind, (await open(kind, data)).file, o, T);
const load = async (c: Ctx, co: number, kind: FileKind, data: string | Buffer, o: Options = {}): Promise<number> => {
  const { file, buf } = await open(kind, data), p = previewTransfer(c.db, co, kind, file, o, T); assert.deepEqual(p.errors, [], kind);
  return importTransfer(c.db, c.userId, co, kind, file, o, 'eski.csv', buf, { count: p.count, total: p.total }, T).batchId;
};
const bal = (c: Ctx, co: number, k: string): number => { const r = trialBalance(c.db, co).rows.find((x: { code: string }) => x.code === k) as { debit: number; credit: number } | undefined; return r ? r.debit - r.credit : 0; };
const entries = (c: Ctx, co: number): number => (c.db.prepare('SELECT COUNT(*) AS n FROM journal_entries WHERE company_id = ?').get(co) as { n: number }).n;
const sample = (f: string): Buffer => readFileSync(new URL(`../samples/eski-program/${f}.csv`, import.meta.url));
const DEC = { '1200': 'new:asset', '253': '1520' }, OPEN: Options = { openingDate: '2025-12-31', decisions: DEC };
const M = (rows: string): string => `Hesap kodu;Hesap adı;Borç bakiye;Alacak bakiye\n${rows}`;
const BASE = M('100;Kasa;500,00;\n120.01;Müşteriler Ali;300,00;\n320;Satıcılar;;200,00\n500;Sermaye;;600,00');
const all = async (c: Ctx, co: number): Promise<Record<FileKind, number>> => ({
  opening: await load(c, co, 'opening', sample('1-acilis-mizani'), OPEN), journal: await load(c, co, 'journal', sample('2-eski-fisler'), { decisions: DEC }),
  customers: await load(c, co, 'customers', sample('3-musteri-bakiyeleri')), suppliers: await load(c, co, 'suppliers', sample('4-satici-bakiyeleri')),
  assets: await load(c, co, 'assets', sample('5-demirbaslar'), { firstYear: 2026 }), employees: await load(c, co, 'employees', sample('6-calisanlar')), check: await load(c, co, 'check', sample('7-karsilastirma-mizani')),
});

test('örnek firma baştan sona geçer: defter, cari, demirbaş, çalışan ve karşılaştırma tutar', async () => {
  const c = setup(), co = start(c); await all(c, co);
  assert.equal(bal(c, co, '1200'), 1202100); assert.equal(bal(c, co, 'E-1200'), 650000); assert.equal(bal(c, co, '2010'), -693888); assert.equal(bal(c, co, '1520'), 1200000); assert.equal(bal(c, co, '1590'), -240000);
  assert.equal(partyBalances(c.db, co, 'in', T).reduce((s, x) => s + x.balance, 0), 1202100); assert.equal(partyBalances(c.db, co, 'out', T).length, 2);
  assert.equal(listAssets(c.db, co).length, 2); assert.equal(listEmployees(c.db, co).length, 2); assert.equal(reconcileLedger(c.db, co).ok, true); assert.equal(verifyAuditChain(c.db, co).ok, true);
  const s = transferStatus(c.db, co, T); assert.deepEqual(s.problems, []); assert.equal(s.ready, true);
});

test('ayar: tarih ay sonu olmalı, gelecekte olamaz; dosya varken değişmez', async () => {
  const c = setup(), co = mkCompany(c, 'A');
  assert.throws(() => saveSetup(c.db, c.userId, co, '2026-11-15', '', T), code('NOT_MONTH_END')); assert.throws(() => saveSetup(c.db, c.userId, co, '2026-12-31', '', T), code('BAD_DATE'));
  await assert.rejects(look(c, co, 'opening', BASE), code('NO_SETUP')); saveSetup(c.db, c.userId, co, CUT, '', T); const b = await load(c, co, 'opening', BASE);
  assert.throws(() => saveSetup(c.db, c.userId, co, '2026-10-31', '', T), code('HAS_FILES')); undoTransfer(c.db, c.userId, co, b); saveSetup(c.db, c.userId, co, '2026-10-31', '', T);
});

test('eşleme: kod çakışması: eski 1200 (stok) Defteri\'nin Müşteriler hesabına karışmaz', async () => {
  const c = setup(), co = start(c); const p = await look(c, co, 'opening', sample('1-acilis-mizani'), OPEN); assert.match(p.groups.find((g) => g.group === '1200')?.note ?? '', /E-1200/);
  await load(c, co, 'opening', sample('1-acilis-mizani'), OPEN); assert.equal(bal(c, co, 'E-1200'), 650000); assert.equal(bal(c, co, '1200'), 420000);
});
test('eşleme: karar zorunlu; yön çelişirse öneri yok; geçersiz hesap kabul edilmez', async () => {
  const c = setup(), co = start(c), x = M('100;Kasa;500,00;\n999;Bilinmeyen;;500,00');
  const p = await look(c, co, 'opening', x); assert.equal(p.undecided, 1); assert.equal(p.groups[0]?.group, '999'); await assert.rejects(load(c, co, 'opening', x), code('UNDECIDED')); assert.equal(entries(c, co), 0);
  assert.equal((await look(c, co, 'opening', x, { decisions: { '999': 'yok-boyle' } })).undecided, 1); assert.equal((await look(c, co, 'opening', x, { decisions: { '999': 'new:unclassified' } })).undecided, 1);
  assert.equal(suggest('Kasa', -100, 1), ''); assert.equal(suggest('Alınan avanslar müşteri', null, 1), ''); assert.equal(suggest('Shpenzimet e bankës', 100, 1), 'new:expense'); assert.equal(suggest('Blerësit vendorë', 5, 1), '1200');
  assert.deepEqual(['120.01.005', '1.2.01', '12001', '120-5'].map(groupOf), ['120', '1.2.01', '12001', '120']);
});
test('eşleme: hafıza: aynı programdan geçen sonraki firmaya önerilir, adı yazılmayan programda önerilmez', async () => {
  const c = setup(), a = start(c), x = M('100;Kasa;500,00;\n999;Bilinmeyen;;500,00'); await load(c, a, 'opening', x, { decisions: { '999': 'new:equity' } });
  const b = start(c, 'B'), g = (await look(c, b, 'opening', x)).groups.find((k) => k.group === '999'); assert.equal(g?.target, 'new:equity'); assert.equal(g?.from, 'hafiza');
  assert.equal((await look(c, start(c, 'C', 'Başka'), 'opening', x)).undecided, 1); assert.equal((await look(c, start(c, 'D', ''), 'opening', x)).undecided, 1);
});

const mz = async (s: string) => { const { file } = await open('opening', s); return parseMizan(file.table, file.offset, file.mapping, decideFormat(file.table, file.mapping, 'opening', 'auto') ?? 'eu'); };
test('mizan: ana hesaplar iki kez sayılmaz; 120 ile 1200 karışmaz', async () => {
  const m = await mz(sample('1-acilis-mizani').toString()); assert.deepEqual(m.errors, []); assert.equal(m.debit, 3545000); assert.equal(m.rows.length, 13); assert.equal(m.parents['120'], 'Blerësit');
  const n3 = await mz(M('1;Varlık;300,00;\n12;Alacak;300,00;\n120;Müşteri;300,00;\n120.1;Ali;100,00;\n120.2;Veli;200,00;\n5;Sermaye;;300,00')); assert.deepEqual(n3.errors, []); assert.deepEqual(n3.rows.map((r) => r.code), ['120.1', '120.2', '5']);
});
test('mizan: denge: dengesiz, eksik satırlı, tekrarlı ve okunamayan dosya reddedilir', async () => {
  assert.match((await mz(M('100;Kasa;500,00;\n500;Sermaye;;400,00'))).errors[0] ?? '', /dengesiz.*100,00/); assert.match((await mz(M('100;Kasa;500,00;\n500;Sermaye;;500,00\n;Toplam;700,00;700,00'))).errors[0] ?? '', /Satır 4: dosyadaki toplam/);
  assert.match((await mz(M('100;Kasa;500,00;\n100;Kasa;500,00;'))).errors[0] ?? '', /ikinci kez/); assert.match((await mz(M('100;Kasa;abc;'))).errors[0] ?? '', /Satır 2: tutar/); assert.match((await mz(M('100;Kasa;0,00;0,00'))).errors[0] ?? '', /bulunamadı/);
});
test('mizan: sütunlar: bakiye sütunu öncelikli, yoksa toplamların farkı alınır ve söylenir', async () => {
  const a = await mz('Hesap kodu;Hesap adı;Borç;Alacak;Borç bakiye;Alacak bakiye\n100;Kasa;900,00;400,00;500,00;\n500;Sermaye;;500,00;;500,00'); assert.equal(a.debit, 50000);
  const b = await mz('Hesap kodu;Hesap adı;Borç;Alacak\n100;Kasa;900,00;400,00\n500;Sermaye;0,00;500,00'); assert.deepEqual(b.errors, []); assert.equal(b.debit, 50000); assert.match(b.warnings.join(), /farkından/);
});
test('mizan: kalıntı: Excel\'in 0,30000004 artığı yuvarlanır, gerçek üçüncü ondalık reddedilir', () => {
  const t = (n: number) => ({ headers: ['k', 'a', 'n'], rows: [[{ s: '100' }, { s: 'Kasa' }, { s: String(n), n }], [{ s: '500' }, { s: 'Sermaye' }, { s: '-0.3', n: -0.3 }]], warnings: [] }) as never;
  const m = { code: 0, name: 1, net: 2 }; assert.deepEqual(parseMizan(t(0.1 + 0.2), 1, m, 'eu').errors, []); assert.match(parseMizan(t(0.305), 1, m, 'eu').errors[0] ?? '', /okunamadı/);
});

const J = 'Tarih;Fiş no;Hesap kodu;Hesap adı;Açıklama;Borç;Alacak\n';
const js = async (s: string) => { const { file } = await open('journal', J + s); return parseJournal(file.table, file.offset, file.mapping, 'eu'); };
test('fiş: denge: dengesiz fiş numarasıyla söylenir; devam satırı ve kırmızı kayıt çözülür', async () => {
  assert.match((await js('05.01.2026;7;100;Kasa;x;100,00;\n;;600;Satış;;;90,00')).errors[0] ?? '', /fiş 7 dengesiz/);
  const j = await js('05.01.2026;7;100;Kasa;x;100,00;\n;;600;Satış;;;100,00\n06.01.2026;8;100;Kasa;iade;-40,00;\n;;600;Satış;;;-40,00'); assert.deepEqual(j.errors, []); assert.equal(j.vouchers.length, 2); assert.deepEqual(j.vouchers[1]?.lines[0], { code: '100', debit: 0, credit: 4000 });
});
test('fiş: tarih: gün önce okunur, olmazsa ret; geçiş tarihinden sonrası ret', async () => {
  assert.equal((await js('03.04.2026;1;100;K;x;1,00;\n;;600;S;;;1,00')).from, '2026-04-03'); assert.match((await js('12/31/2026;1;100;K;x;1,00;\n;;600;S;;;1,00')).errors[0] ?? '', /tarih okunamadı/);
  const c = setup(), co = start(c); assert.match((await look(c, co, 'journal', `${J}05.12.2026;1;100;Kasa;x;1,00;\n;;600;Satış;;;1,00`)).errors.join(), /geçiş tarihinden/);
});
test('fiş: açılış ve çakışma: açılış iki kez, aynı ay ikinci kez alınmaz', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', BASE, { openingDate: '2025-12-31' });
  const f = (d: string, ds: string): string => `${J}${d};1;100;Kasa;${ds};10,00;\n;;500;Sermaye;;;10,00`;
  assert.match((await look(c, co, 'journal', f('01.01.2026', 'Açılış fişi'))).errors.join(), /açılış fişine benziyor/); assert.match((await look(c, co, 'journal', f('31.12.2025', 'x'))).errors.join(), /mizanın içindedir/);
  await load(c, co, 'journal', f('05.01.2026', 'x')); assert.match((await look(c, co, 'journal', f('05.01.2026', 'x'))).errors.join(), /daha sonra başlamalı/); await load(c, co, 'journal', f('05.02.2026', 'x')); assert.equal(bal(c, co, '1010'), 52000);
  assert.match((await look(c, co, 'opening', BASE)).errors.join(), /zaten açılış fişi var/);
});
test('fiş: tek iptal: aktarılan fiş defterden iptal edilemez', async () => {
  const c = setup(), co = start(c); await all(c, co); const e = c.db.prepare("SELECT id FROM journal_entries WHERE company_id = ? AND source_type = 'transfer' LIMIT 1").get(co) as { id: number };
  assert.throws(() => voidEntry(c.db, c.userId, co, e.id, 'yanlış'), code('TRANSFERRED'));
});

test('cari: fark varsa alınmaz ve fark yazılır', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', BASE); const p = await look(c, co, 'customers', 'Ünvan;Bakiye\nAli;290,00'); assert.match(p.errors[0] ?? '', /fark -10,00/); assert.equal(transferStatus(c.db, co, T).ready, false);
});
test('cari: numarasız kişi sayılır, avans düşülür, tekrar eden fatura ve döviz reddedilir', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', BASE); const H = 'Ünvan;Vergi no;Fatura no;Tarih;Kalan tutar;Para birimi\n';
  const p = await look(c, co, 'customers', `${H}Ali;;;01.10.2026;350,00;EUR\nVeli;810111222;;;-50,00;`); assert.deepEqual(p.errors, []); assert.match(p.warnings.join('|'), /1 kişinin vergi numarası yok.*1 satır eksi/);
  assert.match((await look(c, co, 'customers', `${H}Ali;;F-1;;100,00;\nAli;;F1;;200,00;`)).errors.join(), /ikinci kez/); assert.match((await look(c, co, 'customers', `${H}Ali;;;;300,00;USD`)).errors.join(), /para birimi USD/);
});
test('cari: devreden borca tahsilat girilir ve yaşı belge tarihinden işler', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', BASE); await load(c, co, 'customers', 'Ünvan;Tarih;Kalan tutar\nAli;01.08.2026;300,00'); const p = partyBalances(c.db, co, 'in', T)[0]; assert.ok(p); assert.equal(p.aging[3], 30000);
  recordPayment(c.db, c.userId, co, { direction: 'in', partyKey: p.key, date: '2026-12-10', amountCents: 10000, accountCode: '1010', note: '' }, T); assert.equal(partyBalances(c.db, co, 'in', T)[0]?.balance, 20000); assert.equal(bal(c, co, '1200'), 20000);
});

test('dosya: utf-16 ve sayı biçimi: Excel\'in Unicode metni okunur, 1.234 sorulur, 1,234.56 tanınır', async () => {
  const m = await mz(M('100;Kasa;500,00;\n500;Sermaye;;500,00')); assert.equal(m.rows[1]?.name, 'Sermaye');
  const u = await open('opening', Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from(M('100;Shpenzimë;500,00;\n500;Sermaye;;500,00'), 'utf16le')])); assert.equal(u.file.table.rows[0]?.[1]?.s, 'Shpenzimë');
  const c = setup(), co = start(c); const q = await look(c, co, 'opening', M('100;Kasa;1.234;\n500;Sermaye;;1.234')); assert.equal(q.needFormat, true); assert.equal(q.count, 0);
  assert.equal((await look(c, co, 'opening', M('100;Kasa;1,234.56;\n500;Sermaye;;1,234.56'))).total, 123456);
});
test('dosya: sınır: 20.000 satırdan büyük dosya reddedilir', async () => { await assert.rejects(readTable(Buffer.from('a;b\n' + '1;2\n'.repeat(MAX_ROWS + 5)), 'x.csv', true)); });

test('hata: hiçbiri: kayıt ortada durursa geriye yarım kayıt kalmaz', async () => {
  const c = setup(), co = start(c); c.db.exec("CREATE TRIGGER deneme BEFORE INSERT ON transfer_items WHEN (SELECT COUNT(*) FROM transfer_items) >= 5 BEGIN SELECT RAISE(ABORT, 'elektrik kesildi'); END");
  await load(c, co, 'opening', sample('1-acilis-mizani'), OPEN); await assert.rejects(load(c, co, 'journal', sample('2-eski-fisler'), { decisions: DEC }), /elektrik/);
  assert.equal(entries(c, co), 1); assert.equal(transferStatus(c.db, co, T).batches.length, 1); assert.equal(reconcileLedger(c.db, co).ok, true);
});
test('geçiş: eski veri: önceki sürümün veritabanı açılınca çalışanlar durur, yeni tablolar eklenir', () => {
  const f = join(mkdtempSync(join(tmpdir(), 'muh-')), 'eski.db'); const db = openDb(f); db.exec('DROP TABLE transfer_items; DROP TABLE opening_parties; DROP TABLE transfer_accounts; DROP TABLE transfer_batches; DROP TABLE transfer_setup; DROP TABLE transfer_memory; ALTER TABLE employees DROP COLUMN cancelled_at'); db.close();
  const raw = new DatabaseSync(f); assert.equal((raw.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE name LIKE 'transfer_%'").get() as { n: number }).n, 0); raw.close();
  const again = openDb(f); again.prepare('SELECT * FROM transfer_batches').all(); again.prepare('SELECT cancelled_at FROM employees').all(); again.close();
});
test('değişen önizleme: onaydaki sayı ya da toplam farklıysa yazılmaz', async () => {
  const c = setup(), co = start(c), { file, buf } = await open('opening', BASE); assert.throws(() => importTransfer(c.db, c.userId, co, 'opening', file, {}, 'x.csv', buf, { count: 4, total: 1 }, T), code('CHANGED')); assert.equal(entries(c, co), 0);
});
test('firma ayrımı ve denetim kaydı: başka firmanın dosyası görünmez, günlükte içerik yok', async () => {
  const c = setup(), a = start(c), b = start(c, 'B'); const id = await load(c, a, 'employees', sample('6-calisanlar')); assert.throws(() => transferFile(c.db, b, id), code('NOT_FOUND')); assert.throws(() => undoTransfer(c.db, c.userId, b, id), code('NOT_FOUND'));
  assert.deepEqual(transferFile(c.db, a, id).data, sample('6-calisanlar')); const log = JSON.stringify(c.db.prepare('SELECT * FROM audit_events').all()); assert.doesNotMatch(log, /1234567890|Krasniqi/); assert.match(log, /TRANSFER_IMPORTED/);
});

test('geri al: ters sırada hepsi alınır, bakiyeler sıfırlanır, aynı dosyalar yeniden aktarılabilir', async () => {
  const c = setup(), co = start(c); const b = await all(c, co); assert.throws(() => undoTransfer(c.db, c.userId, co, b.opening), code('LATER_FILES'));
  for (const k of ['assets', 'employees', 'customers', 'suppliers', 'journal', 'opening'] as const) undoTransfer(c.db, c.userId, co, b[k]); assert.throws(() => undoTransfer(c.db, c.userId, co, b.opening), code('ALREADY_UNDONE'));
  for (const k of ['1010', '1200', 'E-1200', '2010', '1520']) assert.equal(bal(c, co, k), 0, k); assert.equal(partyBalances(c.db, co, 'in', T).length, 0); assert.equal(listEmployees(c.db, co).length, 0); assert.equal(search(c.db, 'Krasniqi').hits.length, 0); assert.equal(transferStatus(c.db, co, T).batches.length, 0);
  await all(c, co); assert.equal(bal(c, co, '1200'), 1202100); assert.equal(listEmployees(c.db, co).length, 2); assert.equal(transferStatus(c.db, co, T).ready, true); assert.equal(verifyAuditChain(c.db, co).ok, true);
});
test('geri al: tahsilat girilmiş cari, amortismanı ve bordrosu yapılmış kayıt geri alınmaz', async () => {
  const c = setup(), co = start(c), b = await all(c, co); const p = partyBalances(c.db, co, 'in', T).find((x) => /Besa/.test(x.name)); assert.ok(p);
  recordPayment(c.db, c.userId, co, { direction: 'in', partyKey: p.key, date: '2026-12-10', amountCents: 100, accountCode: '1010', note: '' }, T); assert.throws(() => undoTransfer(c.db, c.userId, co, b.customers), code('HAS_PAYMENTS'));
  const pv = previewPayroll(c.db, co, '2026-12', [], T); postPayroll(c.db, c.userId, co, '2026-12', pv.lines.map((l) => ({ employeeId: l.employeeId })), pv.totals.net, true, T); assert.throws(() => undoTransfer(c.db, c.userId, co, b.employees), code('HAS_PAYROLL'));
  const d = previewDepreciation(c.db, co, T); if (d && !d.blocked && d.total) { postDepreciation(c.db, c.userId, co, d.year, d.total, T); assert.throws(() => undoTransfer(c.db, c.userId, co, b.assets), AppError); }
});
test('tamamla: eksik varken olmaz; aylar kilitlenir, eski döneme fatura girilmez; yeniden açılır', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', sample('1-acilis-mizani'), OPEN); assert.throws(() => completeTransfer(c.db, c.userId, co, T), code('NOT_READY'));
  await load(c, co, 'journal', sample('2-eski-fisler'), { decisions: DEC }); assert.equal(transferStatus(c.db, co, T).needCheck, true); await load(c, co, 'customers', sample('3-musteri-bakiyeleri')); await load(c, co, 'suppliers', sample('4-satici-bakiyeleri')); await load(c, co, 'assets', sample('5-demirbaslar'), { firstYear: 2026 });
  assert.throws(() => completeTransfer(c.db, c.userId, co, T), code('NOT_READY')); const chk = await load(c, co, 'check', sample('7-karsilastirma-mizani')); assert.ok(chk);
  assert.equal(completeTransfer(c.db, c.userId, co, T).locked, 23); assert.throws(() => undoTransfer(c.db, c.userId, co, chk), code('COMPLETED')); await assert.rejects(look(c, co, 'employees', sample('6-calisanlar')), code('COMPLETED'));
  const sale = (date: string) => createSale(c.db, c.userId, co, { kind: 'invoice', customerName: 'Yeni', customerTaxId: '', docNo: '9', date, priceMode: 'net', paidAccountCode: '', lines: [{ description: 'x', amountCents: 1000, vatPercent: 18 }] } as never, T);
  assert.throws(() => sale('2026-11-10'), AppError); sale('2026-12-10'); reopenTransfer(c.db, c.userId, co); assert.equal(transferStatus(c.db, co, T).setup?.completedAt, null); assert.doesNotThrow(() => createSale(c.db, c.userId, co, { kind: 'invoice', customerName: 'Yeni', customerTaxId: '', docNo: '10', date: '2026-11-10', priceMode: 'net', paidAccountCode: '', lines: [{ description: 'x', amountCents: 1000, vatPercent: 18 }] } as never, T));
  assert.match(transferStatus(c.db, co, T).problems.join(), /girilmiş 1 fiş var/);
});
test('karşılaştırma: farklı hesap iki rakamla listelenir ve kaydedilmez', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', BASE); const p = await look(c, co, 'check', BASE.replace('500,00', '490,00').replace('600,00', '590,00'));
  assert.deepEqual(p.differences.map((d) => [d.code, d.old, d.ours]), [['1010', 49000, 50000], ['500', -59000, -60000]]); await assert.rejects(load(c, co, 'check', BASE.replace('500,00', '490,00').replace('600,00', '590,00')));
});
test('demirbaş: yıl ve sınıf seçtirilir, tutar deftere uymazsa ret; 31 Aralık geçişinde yıl sorulmaz', async () => {
  const c = setup(), co = start(c); await load(c, co, 'opening', sample('1-acilis-mizani'), OPEN); const A = sample('5-demirbaslar').toString();
  assert.equal((await look(c, co, 'assets', A)).needFirstYear, true); await assert.rejects(load(c, co, 'assets', A), code('NEED_YEAR')); assert.match((await look(c, co, 'assets', A.replace('2.000,00;400,00', '1.900,00;400,00'), { firstYear: 2026 })).errors.join(), /1520 hesabı: listede 11.900,00/);
  const noCode = A.replace(/;253\.0\d/g, ';').replace('Konto', 'Konto'); assert.equal((await look(c, co, 'assets', noCode, { firstYear: 2026 })).needAssetCode, true); await load(c, co, 'assets', noCode, { firstYear: 2026, assetCode: '1520' });
  const y = start(c, 'Y', '', '2025-12-31'); await load(c, y, 'opening', sample('1-acilis-mizani'), { decisions: DEC }); assert.equal((await look(c, y, 'assets', A)).needFirstYear, false);
});
test('çalışan: numara, tarih ve zaten kayıtlı denetimi', async () => {
  const c = setup(), co = start(c), H = 'Ad;Soyad;Kişisel no;Doğum tarihi;İşe giriş tarihi;Brüt ücret\n'; assert.match((await look(c, co, 'employees', `${H}A;B;123;01.01.1980;01.01.2020;500,00`)).errors.join(), /10 rakam/); assert.match((await look(c, co, 'employees', `${H}A;B;1234567890;31.02.1980;01.01.2020;500,00`)).errors.join(), /doğum tarihi/);
  await load(c, co, 'employees', `${H}A;B;1234567890;01.01.1980;01.01.2020;500,00`); assert.match((await look(c, co, 'employees', `${H}A;B;1234567890;01.01.1980;01.01.2020;500,00`)).errors.join(), /hepsi zaten kayıtlı/);
});
test('boş örnek dosyaların başlıkları üç dilde de tanınır', async () => {
  for (const k of KINDS) for (const l of ['tr', 'sq', 'en'] as const) { const h = templateCsv(k, l).replace('\uFEFF', '').trim().split(';'), a = autoMap(h, SPEC[k]); assert.deepEqual([a.missingRequired, a.ambiguous, Object.keys(a.mapping).length], [[], [], h.length], `${k}/${l}`); }
});

test('çift istek: aynı anahtarla gelen ikinci onay ikinci fiş yazmaz; girişsiz istek reddedilir', async () => {
  const c = setup(), co = start(c), app = createApp(c.db, { dataDir: c.dir, secret: c.secret }), srv = createServer((q, r) => void app(q, r)); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', r)); const url = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  try {
    const H: Record<string, string> = { 'content-type': 'application/json', origin: url }; const post = (p: string, b: unknown, x: Record<string, string> = {}) => fetch(url + p, { method: 'POST', headers: { ...H, ...x }, body: JSON.stringify(b) });
    const body = { kind: 'opening', filename: 'eski.csv', contentBase64: Buffer.from(BASE).toString('base64') }; assert.equal((await post(`/api/companies/${co}/transfer/preview`, body)).status, 401);
    const l = await post('/api/login', { email: 'a@test.example', password: 'parola-123456' }); assert.equal(l.status, 200); H.authorization = `Bearer ${(await l.json() as { token: string }).token}`;
    const p = (await (await post(`/api/companies/${co}/transfer/preview`, body)).json() as { mapping: unknown; preview: Preview }); assert.deepEqual(p.preview.errors, []);
    const send = () => post(`/api/companies/${co}/transfer/import`, { ...body, mapping: p.mapping, expectedCount: p.preview.count, expectedTotal: p.preview.total }, { 'idempotency-key': 'k-1234567890123456' });
    const r1 = await send(), r2 = await send(); assert.equal(r1.status, 201); assert.deepEqual(await r1.json(), await r2.json()); assert.equal(entries(c, co), 1);
  } finally { srv.close(); }
});
