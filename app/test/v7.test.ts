// Giriş, arama, özet (docs/GIRIS_VE_PROVA_V7.md §3).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { AppError } from '../src/db/db.ts';
import { ACCOUNT_MAX_FAILS, CODE_MAX_FAILS, IP_MAX_FAILS, MAX_FAILS, createCustomerLogin, deviceLogin, ipKey, login, resetCustomerPassword } from '../src/services/auth.ts';
import { changeEmail, userEmail } from '../src/services/mfa.ts';
import { cleanPhoneAddress, phoneAddress, setPhoneAddress } from '../src/services/phone.ts';
import { search, searchCents } from '../src/services/search.ts';
import { companyStatus, vatReturn } from '../src/services/closing.ts';
import { clientSummary } from '../src/services/client.ts';
import { approveInvoice } from '../src/services/invoices.ts';
import { reverseEntry } from '../src/services/ledger.ts';
import { createApp } from '../src/server.ts';
import { jpeg, mkCompany, mkSession, setup } from './helpers.ts';
import { rejectDocument, uploadDocument } from '../src/services/documents.ts';

const is = (status: number) => (e: unknown): boolean => e instanceof AppError && e.status === status;
const OK = 'parola-123456'; const M = 'a@test.example';

test('giriş sınırı: başkası kilitlenmez, bekleme dakikası yazar, başarı sayacı sıfırlar ama satır silmez', () => {
  const c = setup(); for (let i = 0; i < MAX_FAILS; i++) assert.throws(() => login(c.db, M, 'yanlis', '1.1.1.1'), is(401));
  assert.throws(() => login(c.db, M, OK, '1.1.1.1'), (e: unknown) => is(429)(e) && /^Çok fazla yanlış deneme\. (1[0-5]|[1-9]) dakika sonra yeniden deneyin\.$/.test((e as Error).message));
  assert.ok(login(c.db, M, OK, '2.2.2.2').token);
  for (let i = 0; i < MAX_FAILS - 1; i++) assert.throws(() => login(c.db, M, 'yanlis', '3.3.3.3'), is(401)); login(c.db, M, OK, '3.3.3.3'); assert.throws(() => login(c.db, M, 'yanlis', '3.3.3.3'), is(401)); assert.ok(login(c.db, M, OK, '3.3.3.3').token);
  assert.ok((c.db.prepare('SELECT COUNT(*) n FROM login_attempts').get() as { n: number }).n >= MAX_FAILS);
});
test('giriş sınırı: süre dolunca açılır; saat ileri kaysa da bekleme 15 dakikayı aşmaz', () => {
  const c = setup(); for (let i = 0; i < MAX_FAILS; i++) assert.throws(() => login(c.db, M, 'x', '1.1.1.1'));
  c.db.prepare('UPDATE login_attempts SET at = ?').run(new Date(Date.now() + 3 * 3600_000).toISOString()); assert.throws(() => login(c.db, M, OK, '1.1.1.1'), /15 dakika/);
  c.db.prepare('UPDATE login_attempts SET at = ?').run(new Date(Date.now() - 16 * 60_000).toISOString()); assert.ok(login(c.db, M, OK, '1.1.1.1').token);
});
test('giriş sınırı: hesap geneli ve adres geneli', () => {
  const c = setup(); for (let i = 0; i < ACCOUNT_MAX_FAILS; i++) assert.throws(() => login(c.db, M, 'x', `10.0.0.${i}`), is(401)); assert.throws(() => login(c.db, M, OK, '9.9.9.9'), is(429));
  const d = setup(); for (let i = 0; i < IP_MAX_FAILS; i++) assert.throws(() => login(d.db, `k${i}@x.example`, 'x', '5.5.5.5'), is(401)); assert.throws(() => login(d.db, M, OK, '5.5.5.5'), is(429)); assert.ok(login(d.db, M, OK, '5.5.5.6').token);
});
test('giriş sınırı: iki adım açıkken dışarıdan kilitlenemez; kod denemesi hesap başına sınırlı', () => {
  const c = setup(); c.db.prepare('UPDATE users SET mfa_enabled = 1').run();
  for (let i = 0; i < ACCOUNT_MAX_FAILS + 5; i++) assert.throws(() => login(c.db, M, 'x', `10.0.0.${i}`), is(401)); assert.ok(login(c.db, M, OK, '9.9.9.9', '1', () => true).token);
  for (let i = 0; i < CODE_MAX_FAILS; i++) assert.throws(() => login(c.db, M, OK, `10.1.0.${i}`, '0', () => false), is(401)); assert.throws(() => login(c.db, M, OK, '8.8.8.8', '1', () => true), is(429));
});
test('telefon girişi: çok sayıda yanlış deneme başka müşteriyi kilitlemez; yeni parola beklemeden çalışır', () => {
  const c = setup(); const co = mkCompany(c, 'A'); const a = createCustomerLogin(c.db, c.userId, co, 'musteri.bir'); const b = createCustomerLogin(c.db, c.userId, co, 'musteri.iki'); const pw = (x: { password: string }): string => x.password.replace(/-/g, '');
  for (let i = 0; i < 60; i++) assert.throws(() => deviceLogin(c.db, 'musteri.bir', 'AAAABBBBCCCC', 't', `10.0.${i}.1`)); assert.ok(deviceLogin(c.db, 'musteri.iki', pw(b), 't', '7.7.7.7').token); assert.ok(deviceLogin(c.db, 'musteri.bir', pw(a), 't', '7.7.7.7').token);
  for (let i = 0; i < MAX_FAILS; i++) assert.throws(() => deviceLogin(c.db, 'musteri.bir', 'AAAABBBBCCCC', 't', '7.7.7.8')); assert.throws(() => deviceLogin(c.db, 'musteri.bir', pw(a), 't', '7.7.7.8'), is(429));
  const id = (c.db.prepare("SELECT id FROM customer_logins WHERE username = 'musteri.bir'").get() as { id: number }).id; assert.ok(deviceLogin(c.db, 'musteri.bir', pw(resetCustomerPassword(c.db, c.userId, id)), 't', '7.7.7.8').token);
});
test('ipKey: IPv6 ilk 64 bit, IPv4 aynen', () => { assert.equal(ipKey('1.2.3.4'), '1.2.3.4'); assert.equal(ipKey('::ffff:1.2.3.4'), '1.2.3.4'); assert.equal(ipKey('2001:db8:1:2:a:b:c:d'), ipKey('2001:db8:1:2::9')); assert.notEqual(ipKey('2001:db8:1:2::1'), ipKey('2001:db8:1:3::1')); });

test('e-posta: parola ister, biçimi denetler, yenisiyle girilir', () => {
  const c = setup(); assert.throws(() => changeEmail(c.db, c.userId, 'yanlis', 'yeni@buro.example')); assert.throws(() => changeEmail(c.db, c.userId, OK, 'bozuk')); assert.equal(userEmail(c.db, c.userId), M);
  assert.equal(changeEmail(c.db, c.userId, OK, ' Yeni@Buro.example '), 'yeni@buro.example'); assert.ok(login(c.db, 'yeni@buro.example', OK, '1.1.1.1').token); assert.throws(() => login(c.db, M, OK, '1.1.1.1'), is(401));
});
test('telefon adresi: dışarıda yalnız https; yol, sorgu, kimlik reddedilir; boş silinir', () => {
  assert.equal(cleanPhoneAddress('https://Defteri.Ornek.com/'), 'https://defteri.ornek.com'); assert.match(cleanPhoneAddress('192.168.1.20:3000'), /^http:\/\/192\.168\.1\.20:3000$/);
  for (const x of ['http://defteri.ornek.com', 'https://a:b@x.com', 'https://x.com/yol', 'https://x.com?a=1', 'ftp://x.com', 'javascript:1', 'a b']) assert.throws(() => cleanPhoneAddress(x), x);
  const c = setup(); setPhoneAddress(c.db, c.userId, 'https://x.example.com'); assert.equal(phoneAddress(c.db), 'https://x.example.com'); setPhoneAddress(c.db, c.userId, ''); assert.equal(phoneAddress(c.db), '');
});

const inv = (c: ReturnType<typeof setup>, co: number, k: number, name: string, no: string, cents: number): { entryId: number } => approveInvoice(c.db, c.userId, co, { documentId: uploadDocument(c.db, c.dir, co, mkSession(c, co), jpeg(k), null).documentId, supplierName: name, supplierTaxId: '810999888', invoiceNo: no, date: '2026-12-01', lines: [{ description: 'x', netCents: cents, vatPercent: 0 }], statedVatCents: 0, statedTotalCents: cents }) as unknown as { entryId: number };
test('arama: aksan ve harf farkı, numara, tutar; kalıp işareti düz metin; iptal işaretli', () => {
  const c = setup(); const a = mkCompany(c, 'Restoran Pëllumbi', '810123456'); mkCompany(c, 'Çerkez Şahin'); const x = inv(c, a, 1, 'Dardania Marketi', 'INV-2026/77', 123450); inv(c, a, 2, '100%_Kafe', 'B-1', 500);
  const t = (q: string): string[] => search(c.db, q).hits.map((h) => `${h.type}:${h.title}`);
  assert.deepEqual(t('PELLUMBI'), ['company:Restoran Pëllumbi']); assert.deepEqual(t('cerkez sah'), ['company:Çerkez Şahin']); assert.deepEqual(t('810123'), ['company:Restoran Pëllumbi']); for (const q of ['dardania', '2026/77', 'inv 2026', '1.234,50', '1234.5']) assert.deepEqual(t(q), ['purchase:Dardania Marketi'], q);
  for (const q of ['', 'a', '%', '__', "' OR 1=1 --", '%%']) assert.deepEqual(t(q), [], q); assert.equal(search(c.db, 'x'.repeat(5000)).hits.length, 0);
  reverseEntry(c.db, c.userId, a, x.entryId, '2026-12-02', 'yanlış'); assert.equal(search(c.db, 'dardania').hits[0]?.void, true);
});
test('arama: onay bekleyen belge okunan satıcısıyla bulunur, reddedilen çıkmaz', () => {
  const c = setup(); const a = mkCompany(c, 'Firma'); const d = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(9), null).documentId; c.db.prepare('INSERT INTO extractions (document_id, engine, engine_version, fields_json, created_at) VALUES (?,?,?,?,?)').run(d, 't', '1', JSON.stringify({ supplierName: { value: 'Prizren Çimento' }, invoiceNo: { value: 'P-9' } }), '2026-12-01T00:00:00Z');
  assert.deepEqual(search(c.db, 'cimento').hits.map((h) => [h.type, h.documentId]), [['document', d]]); rejectDocument(c.db, c.userId, a, d, 'okunmuyor', false); assert.deepEqual(search(c.db, 'cimento').hits, []);
});
test('arama: tutar yazılışları', () => { for (const [q, v] of [['1.234,50', 123450], ['1234,5', 123450], ['1234.50', 123450], ['12', 1200], ['1.234', 123400], ['€ 5', 500], ['abc', null], ['1,2,3', null], ['-5', null]] as const) assert.equal(searchCents(q), v, q); });
test('arama ve özet: yalnız büro oturumu; özetteki KDV beyandakiyle aynı', async () => {
  const c = setup(); const a = mkCompany(c, 'Firma A'); inv(c, a, 3, 'S', 'N1', 10000); const app = createApp(c.db, { dataDir: c.dir, secret: c.secret }); const srv = createServer((q, r) => void app(q, r)); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', () => r()));
  try {
    const o = `http://127.0.0.1:${(srv.address() as { port: number }).port}`; const get = (p: string, t?: string): Promise<Response> => fetch(o + p, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
    const l = createCustomerLogin(c.db, c.userId, a, 'musteri.uc'); const dev = deviceLogin(c.db, 'musteri.uc', l.password.replace(/-/g, ''), 't', '1.1.1.1').token; const me = login(c.db, M, OK, '1.1.1.1').token;
    for (const p of ['/api/search?q=firma', `/api/companies/${a}/summary?period=2026-12`, '/api/phone-address']) { assert.ok([401, 403].includes((await get(p)).status), p); assert.ok([401, 403].includes((await get(p, dev)).status), p); assert.equal((await get(p, me)).status, 200, p); }
    const s = (await (await get(`/api/companies/${a}/summary?period=2026-12`, me)).json()) as { status: { payable: number }; summary: { vat: { payable: number }; expense: number } }; const v = vatReturn(c.db, a, '2026-12');
    assert.equal(s.summary.vat.payable, companyStatus(c.db, a, '2026-12').payable); assert.equal(s.summary.vat.payable, v.carry ? (v.carry.pay || 0 - v.carry.left) : v.payable); assert.equal(s.summary.expense, (clientSummary(c.db, a, '2026-12') as { expense: number }).expense);
  } finally { srv.close(); }
});
test('kaynak: parola tarayıcıda saklanmaz; giriş sayfası parolayı adrese ya da günlüğe yazmaz', () => {
  const s = ['giris.js', 'app.js', 'm.js', 'ayarlar.js'].map((f) => readFileSync(new URL(`../public/${f}`, import.meta.url), 'utf8')).join('\n');
  for (const m of s.matchAll(/(?:local|session)Storage\.setItem\(([^)]*)\)/g)) assert.doesNotMatch(m[1]!, /pw|parola|pass/i); assert.doesNotMatch(s, /console\.|innerHTML/);
});
