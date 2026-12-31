import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { IncomingMessage } from 'node:http';
import { setup } from './helpers.ts';
import { RateLimiter, assertNetwork, clientIp, isLoopback, startupProblem } from '../src/net.ts';
import { base32, matchTotp, totpAt } from '../src/core/totp.ts';
import { authenticate, login } from '../src/services/auth.ts';
import { changePassword, confirmMfa, consumeCode, disableMfa, resetPasswordLocally, startMfa } from '../src/services/mfa.ts';
import { verifyAuditChain } from '../src/services/audit.ts';

const rq = (ip: string, headers: Record<string, string> = {}): IncomingMessage => ({ socket: { remoteAddress: ip }, headers }) as unknown as IncomingMessage;
const PW = 'parola-123456';
const unb32 = (s: string): Buffer => {
  const bits = [...s].map((c) => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0')).join('');
  return Buffer.from((bits.match(/.{8}/g) as string[]).map((b) => parseInt(b, 2)));
};

test('ağ sınırı: LAN yalnız telefon yollarına erişir, bu bilgisayar her yere', () => {
  const p = { lanPhoneOnly: true };
  for (const ok of ['/m', '/m.js', '/dom.js', '/i18n.js', '/durum.js', '/api/m/summary', '/fonts/instrument-sans-latin.woff2', '/style.css', '/api/health', '/api/device/login', '/api/m/documents', '/api/m/me']) assert.doesNotThrow(() => assertNetwork(rq('192.168.1.5'), ok, p), ok);
  for (const no of ['/', '/app.js', '/ui.js', '/bordro.js', '/banka.js', '/pdf.mjs', '/fonts/../app.js', '/api/overview', '/api/login', '/api/companies', '/api/security', '/api/backup/run', '/api/m/../companies', '/api/customer-logins/1/reset']) assert.throws(() => assertNetwork(rq('192.168.1.5'), no, p), /yalnız programın/, no);
  assert.throws(() => assertNetwork(rq('::ffff:192.168.1.5'), '/', p));
  for (const ip of ['127.0.0.1', '::1', '::ffff:127.0.0.1']) assert.doesNotThrow(() => assertNetwork(rq(ip), '/api/companies', p));
  assert.equal(isLoopback('127.0.0.1.evil'), false);
  // sahte başlık LAN sınırını aşamaz
  assert.throws(() => assertNetwork(rq('192.168.1.5', { 'x-forwarded-for': '127.0.0.1' }), '/', p));
});

test('IP: X-Forwarded-For yalnız TRUST_PROXY ile ve son değer; HTTPS zorunlu', () => {
  const r = rq('10.0.0.1', { 'x-forwarded-for': '1.1.1.1, 2.2.2.2' });
  assert.equal(clientIp(r, false), '10.0.0.1');
  assert.equal(clientIp(r, true), '2.2.2.2');
  assert.equal(clientIp(rq('10.0.0.1'), true), '10.0.0.1');
  assert.throws(() => assertNetwork(rq('10.0.0.1', { 'x-forwarded-proto': 'http' }), '/api/login', { trustProxy: true }), /HTTPS/);
  assert.doesNotThrow(() => assertNetwork(rq('10.0.0.1', { 'x-forwarded-proto': 'https' }), '/api/login', { trustProxy: true }));
  assert.doesNotThrow(() => assertNetwork(rq('10.0.0.1'), '/api/health', { trustProxy: true }));
});

test('istek sınırı: aşınca 429, pencere dolunca açılır; bellek tavanı', () => {
  const l = new RateLimiter(3, 5);
  for (let i = 0; i < 3; i++) l.hit('a', 1000);
  assert.throws(() => l.hit('a', 1001), (e: any) => e.status === 429);
  assert.doesNotThrow(() => l.hit('b', 1001));
  assert.doesNotThrow(() => l.hit('a', 61_001));
  for (let i = 0; i < 50; i++) l.hit(`ip${i}`, 61_002);
  assert.ok(l.size <= 5);
});

test('başlatma kuralı: HTTPS vekili olmadan dışa açık yayın başlamaz', () => {
  assert.match(startupProblem({ NODE_ENV: 'production', HOST: '0.0.0.0' }) ?? '', /HTTPS/);
  assert.equal(startupProblem({ NODE_ENV: 'production', HOST: '0.0.0.0', TRUST_PROXY: '1' }), null);
  assert.equal(startupProblem({ NODE_ENV: 'production' }), null);
  assert.equal(startupProblem({ HOST: '0.0.0.0' }), null);
});

test('TOTP: RFC 6238 örnekleri, ±1 pencere, tekrar reddi', () => {
  const s = Buffer.from('12345678901234567890');
  assert.equal(totpAt(s, Math.floor(59 / 30)), '287082');
  assert.equal(totpAt(s, Math.floor(1111111109 / 30)), '081804');
  assert.equal(totpAt(s, Math.floor(20000000000 / 30)), '353130');
  assert.equal(base32(Buffer.from('foobar')), 'MZXW6YTBOI');
  const now = 1_000_000 * 30_000;
  assert.equal(matchTotp(s, totpAt(s, 999_999), now, 0), 999_999);
  assert.equal(matchTotp(s, totpAt(s, 1_000_001), now, 0), 1_000_001);
  assert.equal(matchTotp(s, totpAt(s, 999_998), now, 0), null);
  assert.equal(matchTotp(s, totpAt(s, 1_000_000), now, 1_000_000), null);
});

test('iki adımlı giriş: kurulum bitmeden etkin değil; kod ve kurtarma kodu tek kullanımlık; kapatma', () => {
  const c = setup(); const v = (id: number, code: string) => consumeCode(c.db, c.secret, id, code);
  const go = (code = '') => login(c.db, 'a@test.example', PW, 'ip', code, v);
  assert.throws(() => startMfa(c.db, c.secret, c.userId, 'yanlis'), /Parola yanlış/);
  const st = startMfa(c.db, c.secret, c.userId, PW);
  assert.doesNotThrow(() => go()); // yarım kurulum girişi kilitlemez
  assert.throws(() => confirmMfa(c.db, c.secret, c.userId, '000'), /yanlış/);
  const key = unb32(st.secret); const step = Math.floor(Date.now() / 30_000);
  const { recoveryCodes } = confirmMfa(c.db, c.secret, c.userId, totpAt(key, step - 1));
  assert.equal(recoveryCodes.length, 8);
  assert.ok(!JSON.stringify(c.db.prepare('SELECT * FROM users').all()).includes(st.secret));
  assert.throws(() => go(), (e: any) => e.code === 'MFA_REQUIRED');
  assert.throws(() => go(totpAt(key, step - 1)), (e: any) => e.code === 'BAD_CODE'); // kurulumda kullanılan kod
  assert.doesNotThrow(() => go(totpAt(key, step)));
  assert.throws(() => go(totpAt(key, step)), /kullanılmış/);
  assert.doesNotThrow(() => go((recoveryCodes[0] as string).toLowerCase()));
  assert.throws(() => go(recoveryCodes[0]), /kullanılmış/);
  assert.throws(() => login(c.db, 'a@test.example', PW, 'ip2', recoveryCodes[1]), (e: any) => e.code === 'BAD_CODE'); // doğrulayıcı yoksa güvenli taraf
  c.db.prepare("UPDATE login_attempts SET at = '2000-01-01'").run();
  assert.throws(() => consumeCode(c.db, Buffer.from('baska-anahtar'), c.userId, '123456'), /okunamadı/);
  disableMfa(c.db, c.secret, c.userId, PW, recoveryCodes[2] as string);
  assert.doesNotThrow(() => go());
});

test('parola: değiştirme diğer oturumları kapatır; yerel sıfırlama iki adımı kapatır; deneme sınırı', () => {
  const c = setup();
  const t1 = login(c.db, 'a@test.example', PW, 'ip').token; const t2 = login(c.db, 'a@test.example', PW, 'ip').token;
  const a1 = authenticate(c.db, t1);
  assert.throws(() => changePassword(c.db, c.userId, a1.sessionId, PW, 'kisa'), /12/);
  changePassword(c.db, c.userId, a1.sessionId, PW, 'yeni-parola-2026');
  assert.doesNotThrow(() => authenticate(c.db, t1));
  assert.throws(() => authenticate(c.db, t2));
  startMfa(c.db, c.secret, c.userId, 'yeni-parola-2026');
  assert.equal(resetPasswordLocally(c.db, 'sifirlanan-parola'), 'a@test.example');
  assert.throws(() => authenticate(c.db, t1));
  assert.doesNotThrow(() => login(c.db, 'a@test.example', 'sifirlanan-parola', 'ip'));
  for (let i = 0; i < 5; i++) assert.throws(() => startMfa(c.db, c.secret, c.userId, 'yanlis'), /Parola yanlış/);
  assert.throws(() => startMfa(c.db, c.secret, c.userId, 'sifirlanan-parola'), (e: any) => e.status === 429);
  assert.ok(verifyAuditChain(c.db, 0).ok);
});
