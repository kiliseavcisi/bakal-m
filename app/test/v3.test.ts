import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import ExcelJS from 'exceljs';
import { setup, mkCompany, mkSession } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { computePay, daysIn, wageTax } from '../src/core/payroll.ts';
import type { PayTerms } from '../src/core/payroll.ts';
import { getPayroll, listEmployees, payPayroll, postPayroll, previewPayroll, saveEmployee } from '../src/services/payroll.ts';
import type { EmployeeInput, PayRow } from '../src/services/payroll.ts';
import { answerAsk, clientFile, clientSummary, createAsk, financeLogin, listAsks, setFinance } from '../src/services/client.ts';
import { approveFiling, filingFile, findLayout, listFilings, prepareFiling, recordReceipt, saveTemplate } from '../src/services/atk.ts';
import { createCustomerLogin, deviceLogin } from '../src/services/auth.ts';
import { voidEntry } from '../src/services/corrections.ts';
import { reconcileLedger, setPeriodLock, trialBalance } from '../src/services/ledger.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import { createSale } from '../src/services/sales.ts';
import { assertNetwork, clientIp } from '../src/net.ts';
import { createApp } from '../src/server.ts';
import type { IncomingMessage } from 'node:http';

const T = '2026-12-29', P = '2026-11', PW = 'parola-123456';
const code = (k: string) => (e: unknown): boolean => (e as { code?: string }).code === k;
const E = (o: Partial<EmployeeInput> = {}): EmployeeInput => ({ firstName: 'Arta', lastName: 'Gashi', personalNo: '1234567890', birthDate: '1990-05-05', startDate: '2025-01-01', endDate: null, grossCents: 100000, weeklyHours: 40, primary: true, pension: true, taxable: true, ...o });
const terms = (o: Partial<PayTerms> = {}): PayTerms => ({ gross: 100000, weeklyHours: 40, primary: true, pension: true, taxable: true, employerFloor: 0, ...o });
const only = (base: number) => ({ base, overtimeH: 0, holidayH: 0, nightH: 0, bonus: 0, deduction: 0 });
const bal = (c: Ctx, co: number, k: string): number => trialBalance(c.db, co).rows.find((r) => r.code === k)?.balance ?? 0;
const healthy = (c: Ctx, co: number): void => { assert.deepEqual(reconcileLedger(c.db, co).problems, []); assert.ok(verifyAuditChain(c.db, co).ok); assert.ok(trialBalance(c.db, co).balanced); };
const run = (c: Ctx, co: number, period = P, rows?: PayRow[]) => { const r = rows ?? previewPayroll(c.db, co, period, [], T).lines.map((l) => ({ employeeId: l.employeeId })); return postPayroll(c.db, c.userId, co, period, r, previewPayroll(c.db, co, period, r, T).totals.net, false, T); };
const taxId = (c: Ctx, co: number): void => { c.db.prepare("UPDATE companies SET tax_id = '811111118' WHERE id = ?").run(co); };

test('vergi örnekleri: dilim sınırları, ikinci işveren, bilinen net tutarlar', () => {
  for (const [b, t] of [[0, 0], [25000, 0], [25001, 0], [25100, 8], [45000, 1600], [45100, 1610], [95000, 6600]] as const) assert.equal(wageTax(b, true), t, String(b));
  assert.equal(wageTax(95000, false), 9500); // kaynak örneği: 1.000 € brüt → ikinci işverende 95 €
  const m = computePay(only(50000), terms({ gross: 50000 })); // 500 € asgari ücret → 25 € katkı, 18,50 € vergi, 456,50 € net
  assert.deepEqual([m.employeePension, m.tax, m.net], [2500, 1850, 45650]);
  assert.equal(computePay(only(100000), terms()).net, 100000 - 5000 - 6600);
  assert.equal(computePay(only(30000), terms({ employerFloor: 50000 })).employerPension, 2500);
  const x = computePay({ ...only(104000), overtimeH: 1000, holidayH: 800, nightH: 1000, bonus: 5000, deduction: 1000 }, terms({ gross: 104000 })); // saat ücreti 6,00 €
  assert.deepEqual([x.overtime, x.holiday, x.night], [7800, 7200, 1800]);
  assert.throws(() => computePay(only(-1), terms()));
  for (let k = 0; k < 2000; k++) {
    const g = 1 + Math.floor(Math.random() * 500000); const r = computePay(only(g), terms({ gross: g, primary: k % 5 !== 0 }));
    assert.equal(r.gross, r.net + r.tax + r.employeePension + r.deduction); assert.ok(r.net > 0 && Number.isInteger(r.net));
  }
});

test('çalışan: biçim, mükerrer, denetim kaydında ücret ve kimlik yok', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const { id } = saveEmployee(c.db, c.userId, co, null, E(), T);
  assert.throws(() => saveEmployee(c.db, c.userId, co, null, E(), T), code('EMPLOYEE_EXISTS'));
  assert.throws(() => saveEmployee(c.db, c.userId, co, null, E({ personalNo: '123' }), T), code('BAD_PERSONAL_NO'));
  assert.throws(() => saveEmployee(c.db, c.userId, co, null, E({ personalNo: '1234567891', endDate: '2024-01-01' }), T), code('BAD_DATE'));
  assert.throws(() => saveEmployee(c.db, c.userId, co, null, E({ personalNo: '1234567891', birthDate: '2020-01-01' }), T), code('BAD_AGE'));
  saveEmployee(c.db, c.userId, co, id, E({ grossCents: 123456 }), T);
  assert.equal(listEmployees(c.db, co)[0]?.grossCents, 123456);
  assert.throws(() => saveEmployee(c.db, c.userId, mkCompany(c, 'G'), id, E(), T), code('NOT_FOUND'));
  const log = JSON.stringify(c.db.prepare("SELECT payload FROM audit_events WHERE type LIKE 'EMPLOYEE%'").all());
  assert.ok(!log.includes('123456') && !log.includes('Gashi') && log.includes('grossCents'));
});

test('dönem: gelecek ve kuralı olmayan ay reddedilir, ay ortası giriş güne göre, sonraki yılda uyarı', () => {
  const c = setup(); const co = mkCompany(c, 'F'); saveEmployee(c.db, c.userId, co, null, E({ startDate: '2026-11-16' }), T);
  assert.deepEqual(daysIn('2026-11', '2026-11-16', null), { days: 15, of: 30 });
  assert.deepEqual(daysIn('2028-02', '2020-01-01', '2028-02-10'), { days: 10, of: 29 });
  const l = previewPayroll(c.db, co, P, [], T).lines[0]; assert.equal(l?.base, 50000); assert.match(l?.warnings[0] ?? '', /15 günü/);
  assert.equal(previewPayroll(c.db, co, '2026-10', [], T).lines.length, 0);
  assert.throws(() => previewPayroll(c.db, co, '2027-01', [], T), code('FUTURE_PERIOD'));
  assert.throws(() => previewPayroll(c.db, co, '2024-08', [], T), code('NO_RULES'));
  assert.match(previewPayroll(c.db, co, '2027-01', [], '2027-01-31').warnings[0] ?? '', /2027 için değişip/);
});

test('bordro fişi: hesaplar, tek canlı bordro, kilitli dönem, ödeme ve iptal sırası', () => {
  const c = setup(); const co = mkCompany(c, 'F');
  const a = saveEmployee(c.db, c.userId, co, null, E(), T).id, b = saveEmployee(c.db, c.userId, co, null, E({ personalNo: '1234567899', firstName: 'Besa', grossCents: 60000, primary: false }), T).id;
  const rows = [{ employeeId: a, deduction: 10000 }, { employeeId: b }];
  assert.throws(() => postPayroll(c.db, c.userId, co, P, rows, 1, false, T), code('CHANGED'));
  assert.equal(getPayroll(c.db, co, P), null);
  const r = run(c, co, P, rows);
  assert.equal(bal(c, co, '5110'), 160000); assert.equal(bal(c, co, '5120'), 8000); assert.equal(bal(c, co, '2320'), -(6600 + 5700)); assert.equal(bal(c, co, '2330'), -16000); assert.equal(bal(c, co, '1310'), -10000);
  assert.equal(bal(c, co, '2310'), -(100000 - 5000 - 6600 - 10000 + 60000 - 3000 - 5700));
  assert.throws(() => run(c, co, P, rows), code('PAYROLL_EXISTS'));
  assert.throws(() => c.db.prepare('INSERT INTO payrolls SELECT NULL, company_id, entry_id, period, gross_cents, employee_pension_cents, employer_pension_cents, tax_cents, deduction_cents, net_cents, rules_version, created_by, created_at FROM payrolls').run(), /duplicate payroll/);
  assert.throws(() => c.db.prepare('UPDATE payroll_lines SET net_cents = 1').run(), /immutable/);
  const pay = payPayroll(c.db, c.userId, co, r.payrollId, 'net', '2026-12-01', '1020', T); payPayroll(c.db, c.userId, co, r.payrollId, 'state', '2026-12-10', '1020', T);
  assert.equal(bal(c, co, '2310') + bal(c, co, '2320') + bal(c, co, '2330'), 0);
  assert.throws(() => payPayroll(c.db, c.userId, co, r.payrollId, 'net', '2026-12-02', '1020', T), code('ALREADY_PAID'));
  assert.throws(() => voidEntry(c.db, c.userId, co, r.entryId, 'yanlış'), code('PAYROLL_PAID'));
  voidEntry(c.db, c.userId, co, pay.entryId, 'yanlış'); voidEntry(c.db, c.userId, co, getPayroll(c.db, co, P)?.payments[0]?.entryId as number, 'yanlış'); voidEntry(c.db, c.userId, co, r.entryId, 'yanlış');
  assert.equal(getPayroll(c.db, co, P), null); assert.equal(bal(c, co, '5110'), 0);
  setPeriodLock(c.db, c.userId, co, P, true); assert.throws(() => run(c, co), code('PERIOD_LOCKED')); assert.equal(getPayroll(c.db, co, P), null);
  setPeriodLock(c.db, c.userId, co, P, false); run(c, co); healthy(c, co);
});

test('asgari ücret: altında ise bilinçli onay ister; kesinti neti eksiye düşüremez', () => {
  const c = setup(); const co = mkCompany(c, 'F'); const id = saveEmployee(c.db, c.userId, co, null, E({ grossCents: 40000 }), T).id; const rows = [{ employeeId: id }];
  const net = previewPayroll(c.db, co, P, rows, T).totals.net;
  assert.throws(() => postPayroll(c.db, c.userId, co, P, rows, net, false, T), code('BELOW_MIN'));
  assert.throws(() => previewPayroll(c.db, co, P, [{ employeeId: id, deduction: 40000 }], T), code('NEGATIVE_NET'));
  assert.throws(() => previewPayroll(c.db, co, P, [...rows, ...rows], T), code('DUPLICATE_ROW'));
  postPayroll(c.db, c.userId, co, P, rows, net, true, T); assert.equal(getPayroll(c.db, co, P)?.employerPension, 2500);
});

test('istek: açık istek tekrarı, sınır, yanıt, dosya türü', () => {
  const c = setup(); const co = mkCompany(c, 'F'); const l = createCustomerLogin(c.db, c.userId, co, 'arta').id;
  const a = createAsk(c.db, co, l, 'payslip', 'Kasım').id; assert.equal(createAsk(c.db, co, l, 'payslip', 'Kasım ').id, a);
  assert.throws(() => createAsk(c.db, co, l, 'other', ''), code('NOTE')); assert.throws(() => createAsk(c.db, co, l, 'x', ''), code('BAD_INPUT'));
  for (let k = 0; k < 19; k++) createAsk(c.db, co, l, 'other', `istek ${k}`);
  assert.throws(() => createAsk(c.db, co, l, 'other', 'fazla'), code('TOO_MANY_ASKS'));
  const pdf = Buffer.from('%PDF-1.4 deneme');
  assert.throws(() => answerAsk(c.db, c.userId, co, a, { reject: false, reply: '', file: null }), code('REPLY'));
  assert.throws(() => answerAsk(c.db, c.userId, co, a, { reject: false, reply: '', file: { name: 'a.exe', data: Buffer.from('MZ') } }), code('BAD_TYPE'));
  answerAsk(c.db, c.userId, co, a, { reject: false, reply: 'Hazır', file: { name: '../"x.html', data: pdf } });
  assert.throws(() => answerAsk(c.db, c.userId, co, a, { reject: false, reply: 'x', file: null }), code('ANSWERED'));
  const f = (listAsks(c.db, co).find((x) => x.id === a) as { files: Array<{ id: number; name: string }> }).files[0]; assert.equal(f?.name, '..x.pdf');
  assert.deepEqual(clientFile(c.db, co, f?.id as number).data, pdf);
  assert.throws(() => clientFile(c.db, mkCompany(c, 'G'), f?.id as number), code('NOT_FOUND'));
});

test('özet: gelir, gider, KDV ve yaklaşan ödeme deftere uyar', () => {
  const c = setup(); const co = mkCompany(c, 'F'); saveEmployee(c.db, c.userId, co, null, E(), T);
  approveInvoice(c.db, c.userId, co, { supplierName: 'S', supplierTaxId: '811234567', invoiceNo: 'A1', date: '2026-11-05', lines: [{ description: 'x', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, vatTreatment: 'deductible' });
  createSale(c.db, c.userId, co, { kind: 'invoice', customerName: 'M', customerTaxId: '812222222', docNo: '1', date: '2026-11-06', priceMode: 'net', lines: [{ description: 'y', amountCents: 500000, vatPercent: 18 }] }, T);
  run(c, co);
  const s = clientSummary(c.db, co, P, '2026-12-05') as { income: number; expense: number; result: number; final: boolean; vat: { payable: number }; due: Array<{ kind: string; amount: number }>; months: unknown[]; receivable: number; payable: number };
  assert.deepEqual([s.income, s.expense, s.result, s.final], [500000, 115000, 385000, false]); assert.equal(s.vat.payable, 88200); assert.equal(s.months.length, 6); assert.deepEqual([s.receivable, s.payable], [590000, 11800]);
  assert.deepEqual(s.due.map((d) => [d.kind, d.amount]), [['payroll', 16600], ['vat', 88200]]);
});

test('yalıtım: yetkisiz, davetli ve başka firmanın telefonu bordro göremez; yetki anında kapanır; tünel paneli açmaz', async () => {
  const c = setup(); const co = mkCompany(c, 'F'), other = mkCompany(c, 'G'); saveEmployee(c.db, c.userId, co, null, E(), T); run(c, co);
  const mk = (f: number, u: string) => { const l = createCustomerLogin(c.db, c.userId, f, u); return { id: l.id, token: deviceLogin(c.db, u, l.password, 't', '1').token }; };
  const a = mk(co, 'sahip'), kasa = mk(co, 'kasiyer'), g = mk(other, 'baska'); setFinance(c.db, c.userId, a.id, true); setFinance(c.db, c.userId, g.id, true);
  assert.equal(financeLogin(c.db, mkSession(c, co)), null);
  const app = createApp(c.db, { dataDir: c.dir, secret: c.secret }); let net: object | undefined;
  const srv = createServer((q, s) => void app(q, s, net)); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  const get = async (path: string, t: string, h: Record<string, string> = {}) => { const r = await fetch(base + path, { headers: { Authorization: `Bearer ${t}`, ...h } }); return { s: r.status, b: await r.text() }; };
  try {
    const mine = await get(`/api/m/payroll?period=${P}`, a.token); assert.equal(mine.s, 200); assert.match(mine.b, /Gashi/); assert.ok(!mine.b.includes('entryId'));
    for (const p of [`payroll?period=${P}`, 'payrolls', `summary?period=${P}`, 'asks', 'file?id=1']) assert.equal((await get(`/api/m/${p}`, kasa.token)).s, 403, p);
    assert.equal((await get(`/api/m/payroll?period=${P}`, g.token)).s, 404); assert.ok(!(await get(`/api/m/summary?period=${P}`, g.token)).b.includes('100000'));
    assert.equal(JSON.parse((await get('/api/m/me', kasa.token)).b).finance, false);
    setFinance(c.db, c.userId, a.id, false); assert.equal((await get(`/api/m/payroll?period=${P}`, a.token)).s, 403);
    assert.equal((await get(`/api/companies/${co}/payroll?period=${P}`, a.token)).s, 403);
    net = { tunnel: true, trustProxy: true };
    const https = { 'x-forwarded-proto': 'https', 'cf-connecting-ip': '9.9.9.9' };
    assert.equal((await get('/', '', https)).s, 403); assert.equal((await get('/api/companies', a.token, https)).s, 403); assert.equal((await get('/api/login', '', https)).s, 403);
    assert.equal((await get('/api/m/me', a.token)).s, 403); assert.equal((await get('/api/m/me', a.token, https)).s, 200);
  } finally { srv.close(); }
});

test('tünel yanlış kapıya bağlanırsa büro paneli yine kapalı; istemci adresi Cloudflare başlığından', () => {
  const rq = (h: Record<string, string>) => ({ socket: { remoteAddress: '127.0.0.1' }, headers: h }) as unknown as IncomingMessage;
  for (const h of ['cf-connecting-ip', 'cf-ray', 'x-forwarded-for', 'forwarded']) assert.throws(() => assertNetwork(rq({ [h]: 'x' }), '/', { lanPhoneOnly: true }), /yalnız programın/, h);
  assert.doesNotThrow(() => assertNetwork(rq({}), '/', { lanPhoneOnly: true }));
  assert.equal(clientIp(rq({ 'cf-connecting-ip': '9.9.9.9', 'x-forwarded-for': '1.1.1.1' }), true, true), '9.9.9.9');
  assert.equal(clientIp(rq({ 'cf-connecting-ip': '9.9.9.9', 'x-forwarded-for': '1.1.1.1' }), true), '1.1.1.1'); // Cloudflare dışı vekilde uydurulabilir
  assert.throws(() => assertNetwork(rq({ 'x-forwarded-proto': 'http' }), '/m', { tunnel: true, trustProxy: true }), /HTTPS/);
  assert.equal(clientIp(rq({ 'cf-connecting-ip': '9.9.9.9' }), false), '127.0.0.1');
});

const inv = (o: object = {}) => ({ supplierName: '=HYPERLINK("x")', supplierTaxId: '811234567', invoiceNo: 'A1', date: '2026-11-05', lines: [{ description: 'x', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, vatTreatment: 'deductible', ...o });
async function mostra(order: string[]): Promise<Buffer> {
  const wb = new ExcelJS.Workbook(); const ws = wb.addWorksheet('Libri');
  ws.addRow(['Libri i Blerjes']); ws.addRow(['Nr.', 'Data', 'Numri i faturës', 'Emri i shitësit', 'Numri Unik Identifikues / Fiskal', 'Numri i TVSH-së', ...order.map(() => 'Shuma')]); ws.addRow(['', '', '', '', '', '', ...order.map((k) => `[${k}]`)]); ws.addRow([1, '01.01.2020', 'MOSTRA', 'MOSTRA', '810000000', '', ...order.map(() => 5)]);
  return Buffer.from(await wb.xlsx.writeBuffer());
}
test('denetim ve şablon: eksik no onayı kapatır; Mostra sütunu sıradan bağımsız dolar, formül metin kalır', async () => {
  const c = setup(); const co = mkCompany(c, 'F'); taxId(c, co);
  approveInvoice(c.db, c.userId, co, inv({ supplierName: 'Nosuz', supplierTaxId: '', invoiceNo: 'B9' }));
  assert.match(prepareFiling(c.db, co, 'purchases', P, T).errors.join(), /Nosuz.*vergi numarası yok/);
  await assert.rejects(approveFiling(c.db, c.userId, co, 'purchases', P, 'x', PW, T), code('NOT_READY'));
  const c2 = setup(); const f = mkCompany(c2, 'F'); taxId(c2, f); approveInvoice(c2.db, c2.userId, f, inv());
  const order = ['31', '32', '33', '34', '35', '39', '43', '47', '53', '57', '61', '65', 'K1', '37', '41', '45', '49', '51', '55', '59', '63', 'K2', '67'];
  await assert.rejects(saveTemplate(c2.db, c2.userId, 'purchases', await mostra(order.slice(1))), code('UNKNOWN_TEMPLATE'));
  await assert.rejects(saveTemplate(c2.db, c2.userId, 'sales', await mostra(order)), code('UNKNOWN_TEMPLATE'));
  await assert.rejects(saveTemplate(c2.db, c2.userId, 'purchases', Buffer.from('bozuk dosya bozuk dosya bozuk')));
  await saveTemplate(c2.db, c2.userId, 'purchases', await mostra(order));
  const p = prepareFiling(c2.db, f, 'purchases', P, T); assert.deepEqual(p.errors, []);
  const { id } = await approveFiling(c2.db, c2.userId, f, 'purchases', P, p.hash, PW, T);
  const wb = new ExcelJS.Workbook(); await wb.xlsx.load(filingFile(c2.db, f, id).data as unknown as ArrayBuffer); const ws = wb.worksheets[0] as ExcelJS.Worksheet;
  assert.equal(ws.getCell(4, 2).value, '05.11.2026'); assert.equal(ws.getCell(4, 4).value, '=HYPERLINK("x")'); assert.equal(typeof ws.getCell(4, 4).value, 'string');
  const at = (k: string) => ws.getCell(4, 7 + order.indexOf(k)).value; assert.equal(at('43'), 100); assert.equal(at('K1'), 18); assert.equal(at('67'), 18); assert.equal(at('35'), null);
  assert.equal(findLayout(ws, 'sales'), null);
});

test('onay: parola, değişen veri, dosya onaysız inmez, değişince düzeltme, makbuz bir kez', async () => {
  const c = setup(); const co = mkCompany(c, 'F'); taxId(c, co); const id = saveEmployee(c.db, c.userId, co, null, E({ firstName: '=1+1' }), T).id;
  assert.match(prepareFiling(c.db, co, 'payroll', P, T).errors.join(), /bordrosu kayıtlı değil/);
  const r = run(c, co); const p = prepareFiling(c.db, co, 'payroll', P, T); assert.equal(p.due, '2026-12-15'); assert.deepEqual(p.errors, []);
  await assert.rejects(approveFiling(c.db, c.userId, co, 'payroll', P, p.hash, 'yanlis', T), code('BAD_PASSWORD'));
  await assert.rejects(approveFiling(c.db, c.userId, co, 'payroll', P, 'eski', PW, T), code('CHANGED'));
  assert.equal(listFilings(c.db, co, P).length, 0); assert.throws(() => filingFile(c.db, co, 1), code('NOT_FOUND'));
  const a = await approveFiling(c.db, c.userId, co, 'payroll', P, p.hash, PW, T); assert.equal(a.correction, false);
  await assert.rejects(approveFiling(c.db, c.userId, co, 'payroll', P, p.hash, PW, T), code('ALREADY_APPROVED'));
  const wb = new ExcelJS.Workbook(); await wb.xlsx.load(filingFile(c.db, co, a.id).data as unknown as ArrayBuffer);
  assert.deepEqual((wb.worksheets[0]?.getRow(2).values as unknown[]).slice(1), ['=1+1', 'Gashi', '1234567890', 1000, 50, 50, 0, 0, 'PO', 'PO']);
  assert.throws(() => filingFile(c.db, mkCompany(c, 'G'), a.id), code('NOT_FOUND'));
  recordReceipt(c.db, c.userId, co, a.id, 'EDI-123', '2026-12-10', T); assert.throws(() => recordReceipt(c.db, c.userId, co, a.id, 'EDI-124', '2026-12-10', T), code('ALREADY_FILED'));
  voidEntry(c.db, c.userId, co, r.entryId, 'zam unutuldu'); run(c, co, P, [{ employeeId: id, bonus: 5000 }]);
  const n = prepareFiling(c.db, co, 'payroll', P, T); assert.notEqual(n.hash, p.hash);
  assert.equal((await approveFiling(c.db, c.userId, co, 'payroll', P, n.hash, PW, T)).correction, true);
  assert.throws(() => c.db.prepare('DELETE FROM filings').run(), /immutable/); healthy(c, co);
});

test('KDV mükellefi olmayan firmaya defter dosyası yok; hareketsiz ay tek satır', () => {
  const c = setup(); const co = mkCompany(c, 'F'); taxId(c, co);
  const p = prepareFiling(c.db, co, 'purchases', P, T); assert.deepEqual(p.rows.map((r) => r.text[3]), ['0']); assert.deepEqual(p.errors, []);
  assert.match(prepareFiling(c.db, co, 'sales', P, T).errors.join(), /Satış girilmedi/);
  c.db.prepare('UPDATE companies SET vat_registered = 0 WHERE id = ?').run(co);
  assert.throws(() => prepareFiling(c.db, co, 'sales', P, T), code('NOT_VAT_REGISTERED')); assert.doesNotThrow(() => prepareFiling(c.db, co, 'payroll', P, T));
});
