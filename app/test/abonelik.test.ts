// docs/ABONELIK_V7.md §3'teki hata kataloğunun denemeleri. İmza anahtarı her çalıştırmada yeniden üretilir.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { generateKeyPairSync, randomBytes } from 'node:crypto';
import type { KeyObject } from 'node:crypto';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { existsSync, mkdtempSync, readFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkCompany, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';
import { AppError, openDb } from '../src/db/db.ts';
import { coveredUntil, lastDayOf, newOfficeNo, parseOfficeNo, publicKey, readLicence, signLicence } from '../src/core/abonelik.ts';
import type { Licence } from '../src/core/abonelik.ts';
import { PUBLIC_KEYS } from '../src/core/abonelik-ayar.ts';
import { ALWAYS_OPEN, Subscription } from '../src/services/abonelik.ts';
import { buildRoutes, createApp } from '../src/server.ts';
import { createCustomerLogin, createInvite, createUser, deviceLogin, login } from '../src/services/auth.ts';

const pair = () => { const { publicKey: p, privateKey: k } = generateKeyPairSync('ed25519'); return { pub: p.export({ format: 'jwk' }).x as string, priv: k }; };
const K = pair();
const code = (c: string) => (e: unknown): boolean => e instanceof AppError && e.code === c;
const lic = (office: string, from: string, until: string, issued = from): Licence => ({ v: 1, id: randomBytes(8).toString('hex'), office, from, until, issued });
/** Saati ayarlanabilen abonelik */
function mk(day = '2027-01-10', keys = [K.pub], c: Ctx = setup()) {
  const clock = { day }; const cfg = { keys, now: () => new Date(`${clock.day}T10:00:00Z`) }; const s = new Subscription(c.db, cfg);
  const office = s.status().officeNo as string;
  return { c, s, cfg, office, at: (d: string) => { clock.day = d; return s.status(); }, give: (from: string, until: string, issued = from, priv: KeyObject = K.priv) => s.install(c.userId, signLicence(priv, lic(office, from, until, issued))) };
}

test('abonelik: müşteri numarası: sağlama harfi, el yazısı düzeltmesi', () => {
  for (let i = 0; i < 200; i++) { const n = newOfficeNo(); assert.match(n, /^DFT-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{4}$/); assert.equal(parseOfficeNo(n.toLowerCase().replace(/-/g, ' ').replace(/0/g, 'o')), n); }
  const n = newOfficeNo(); const bad = [...'0123456789ABCDEFGHJKMNPQRSTVWXYZ'].filter((x) => parseOfficeNo(n.slice(0, -1) + x) !== null); assert.deepEqual(bad, [n.at(-1)]);
  for (const x of ['', 'DFT-', 'DFT-ÜÜÜÜ-ÜÜÜÜ-ÜÜÜÜ', n.slice(4), n + '0']) assert.equal(parseOfficeNo(x), null);
});
test('abonelik: yıl hesabı', () => {
  assert.equal(lastDayOf('2027-01-10', 1), '2028-01-09'); assert.equal(lastDayOf('2028-02-29', 1), '2029-02-28'); assert.equal(lastDayOf('2027-01-01', 1), '2027-12-31'); assert.equal(lastDayOf('2027-03-01', 1), '2028-02-29');
});
test('abonelik: son gün dahil, ertesi gün kapalı; Kosova saati', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09');
  assert.equal(x.at('2027-12-10').daysLeft, 30); const last = x.at('2028-01-09'); assert.deepEqual([last.state, last.daysLeft, last.writable], ['active', 0, true]);
  const c = setup(); let now = new Date('2027-01-10T10:00:00Z'); const s = new Subscription(c.db, { keys: [K.pub], now: () => now }); s.install(c.userId, signLicence(K.priv, lic(s.status().officeNo as string, '2027-01-10', '2028-01-09'))); now = new Date('2028-01-09T22:59:00Z');
  assert.equal(s.status().writable, true); now = new Date('2028-01-09T23:00:00Z'); assert.equal(s.status().writable, false); // kış saati: UTC+1
  const e = x.at('2028-01-10'); assert.deepEqual([e.state, e.until, e.writable], ['ended', '2028-01-09', false]);
});
test('abonelik: kod girme: boşluklu kod geçer, aynı kod ikinci kez değişiklik yapmaz', () => {
  const x = mk(); const k = signLicence(K.priv, lic(x.office, '2027-01-10', '2028-01-09')); const spaced = `  ${k.slice(0, 40)}\r\n${k.slice(40)} \n`;
  assert.equal(x.s.install(x.c.userId, spaced).state, 'active'); assert.equal(x.s.install(x.c.userId, k).until, '2028-01-09');
  assert.equal((x.c.db.prepare('SELECT COUNT(*) n FROM subscriptions').get() as { n: number }).n, 1);
  assert.throws(() => x.c.db.exec('DELETE FROM subscriptions'), /immutable/);
});
test('abonelik: sahte ve bozuk kod reddedilir, var olan abonelik kalır', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09'); const good = signLicence(K.priv, lic(x.office, '2028-01-10', '2029-01-09'));
  const [h, p, g] = good.split('.') as [string, string, string]; const forged = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(p, 'base64url').toString()), until: '2030-01-01' })).toString('base64url');
  for (const bad of ['', 'x', p, good.slice(0, -1), `${h}.${forged}.${g}`, signLicence(pair().priv, lic(x.office, '2028-01-10', '2029-01-09'))]) assert.throws(() => x.s.install(x.c.userId, bad), code('BAD_LICENCE'));
  assert.equal(x.s.status().until, '2028-01-09');
});
test('abonelik: başka büro', () => { const x = mk(); assert.throws(() => x.s.install(x.c.userId, signLicence(K.priv, lic(newOfficeNo(), '2027-01-10', '2028-01-09'))), code('OTHER_OFFICE')); assert.equal(x.s.status().state, 'trial'); });
test('abonelik: tarih sınırları', () => {
  const o = newOfficeNo(); for (const [a, b] of [['2027-01-10', '2027-01-09'], ['2027-01-10', '2037-01-09'], ['2027-02-30', '2028-01-09'], ['', '']] as const) assert.throws(() => signLicence(K.priv, lic(o, a, b, '2027-01-01')));
  const x = mk(); assert.throws(() => x.give('2026-01-01', '2026-12-31', '2027-01-10'), code('LICENCE_EXPIRED'));
});
test('abonelik: elle eklenen satır sayılmaz', () => {
  const x = mk(); x.c.db.prepare("INSERT INTO subscriptions (licence_id, code, from_day, until_day, created_by, created_at) VALUES ('a','DFT1.sahte','2027-01-01','2099-01-01',?,'x')").run(x.c.userId);
  assert.equal(x.s.status().state, 'trial'); assert.equal(x.at('2027-01-17').writable, false);
});
test('abonelik: erken yenileme birleşir, aradaki boşluk birleşmez', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09'); assert.equal(x.give('2028-01-10', '2029-01-09', '2027-12-01').until, '2029-01-09');
  assert.equal(x.at('2028-01-10').state, 'active');
  const o = newOfficeNo(); const gap = [lic(o, '2027-01-01', '2027-06-30'), lic(o, '2027-07-02', '2027-12-31')]; assert.equal(coveredUntil(gap, '2027-03-01'), '2027-06-30'); assert.equal(coveredUntil(gap, '2027-07-01'), null); assert.equal(coveredUntil(gap, '2027-08-01'), '2027-12-31');
  const y = mk('2027-01-01'); y.at('2027-01-10'); const f = y.give('2027-02-01', '2028-01-31', '2027-01-10'); assert.deepEqual([f.state, f.startsOn, f.writable], ['ended', '2027-02-01', false]);
  for (const d of ['2027-01-11', '2027-01-12', '2027-01-13', '2027-01-14']) assert.equal(y.at(d).writable, false); assert.equal(y.at('2027-02-01').writable, true);
});
test('abonelik: saat geri alınırsa süre uzamaz', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09'); x.at('2027-12-20'); assert.equal(x.at('2027-01-15').daysLeft, 20);
  for (const d of ['2028-01-10', '2028-01-11', '2028-01-12']) assert.equal(x.at(d).writable, false);
  assert.equal(x.at('2027-06-01').writable, false); // üç günde kesinleşti
  assert.equal(x.give('2028-01-13', '2029-01-12').daysLeft, 365); // saat hâlâ geri: gün, yeni kodun veriliş gününden sayılır
});
test('abonelik: saat ileri kayıp düzelince açılır; kesinleşmişse yeni kod kurtarır', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09'); assert.equal(x.at('2035-01-01').writable, false); assert.equal(x.at('2035-01-01').writable, false); assert.equal(x.at('2027-01-11').writable, true);
  for (const d of ['2035-01-01', '2035-01-02', '2035-01-03']) x.at(d); assert.equal(x.at('2027-01-12').writable, false);
  assert.equal(x.give('2027-01-12', '2028-01-09').writable, true);
});
test('abonelik: deneme: 7 gün tam kullanım, 8. gün salt okunur, abonelikle sürer', () => {
  const x = mk('2027-02-25'); const a = x.s.status(); assert.deepEqual([a.state, a.writable, a.until, a.daysLeft], ['trial', true, '2027-03-03', 6]);
  assert.equal(x.at('2027-03-03').daysLeft, 0); assert.equal(new Subscription(x.c.db, x.cfg).status().until, '2027-03-03'); // yeniden açılış denemeyi uzatmaz
  const e = x.at('2027-03-04'); assert.deepEqual([e.state, e.writable, e.until], ['trial_ended', false, '2027-03-03']); assert.throws(() => x.s.assertWritable('POST', '/api/companies', false), code('SUBSCRIPTION_ENDED'));
  assert.equal(x.give('2027-03-04', '2028-03-03').state, 'active'); assert.equal(x.at('2028-03-04').state, 'ended');
  const y = mk('2027-02-25'); const p = y.give('2027-03-04', '2028-03-03', '2027-02-26'); assert.deepEqual([p.state, p.startsOn], ['trial', '2027-03-04']); assert.deepEqual([y.at('2027-03-03').state, y.at('2027-03-04').state], ['trial', 'active']);
});
test('abonelik: deneme: saat geri alınırsa uzamaz; yanlış saatle başlarsa kısa kod kurtarır', () => {
  const x = mk('2027-02-25'); x.at('2027-03-01'); assert.equal(x.at('2027-02-25').daysLeft, 2);
  for (const d of ['2027-03-04', '2027-03-05', '2027-03-06']) x.at(d); assert.equal(x.at('2027-02-26').writable, false);
  const y = mk('2010-01-01'); assert.equal(y.at('2027-02-25').state, 'trial_ended'); const k = y.give('2027-02-25', '2027-03-03'); assert.deepEqual([k.state, k.daysLeft], ['active', 6]);
});
test('abonelik: deneme: eski tablo: sütun eklenir, deneme ilk girişte başlar; anahtar yokken başlamaz', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'abo-')), 'm.db'); const db = openDb(p); db.exec(`DROP TABLE subscription_state; CREATE TABLE subscription_state (id INTEGER PRIMARY KEY CHECK (id = 1), office_no TEXT NOT NULL, seen_day TEXT NOT NULL, ended_days INTEGER NOT NULL, ended_day TEXT NOT NULL); INSERT INTO subscription_state VALUES (1, '${newOfficeNo()}', '', 0, '')`); db.close();
  const d2 = openDb(p); const now = () => new Date('2027-05-01T10:00:00Z'); new Subscription(d2, { keys: [], now }).status(); assert.equal((d2.prepare('SELECT trial_start t FROM subscription_state').get() as { t: string }).t, '');
  assert.deepEqual([new Subscription(d2, { keys: [K.pub], now }).status().until], ['2027-05-07']);
});
test('abonelik: anahtar yok: denetim kapalı; bozuk anahtar: salt okunur; anahtar değişimi', () => {
  const off = mk('2027-01-10', []); assert.deepEqual([off.s.status().state, off.s.status().writable], ['off', true]); assert.throws(() => off.s.install(off.c.userId, 'x'), code('SUBSCRIPTION_OFF'));
  const c = setup(); const bad = new Subscription(c.db, { keys: ['bozuk'] }); assert.deepEqual([bad.status().state, bad.status().writable], ['unknown', false]); assert.throws(() => bad.install(c.userId, 'x'), code('SUBSCRIPTION_KEY'));
  const N = pair(); const x = mk('2027-01-10', [K.pub, N.pub]); x.give('2027-01-10', '2028-01-09'); assert.equal(x.give('2028-01-10', '2029-01-09', '2027-01-10', N.priv).until, '2029-01-09');
  assert.equal(new Subscription(x.c.db, { ...x.cfg, keys: [N.pub] }).status().state, 'trial'); // sızan anahtar çıkarılınca onun kodları düşer
});
test('abonelik: durum okunamıyor: okuma açık, yazma kapalı', () => {
  const x = mk(); x.give('2027-01-10', '2028-01-09'); x.c.db.exec('DROP TABLE subscription_state'); assert.equal(x.s.status().state, 'unknown');
  x.s.assertWritable('GET', '/api/companies', false); x.s.assertWritable('POST', '/api/backup/run', false); assert.throws(() => x.s.assertWritable('POST', '/api/companies', false), code('SUBSCRIPTION_ENDED'));
});
test('abonelik: yeniden açma: numara, abonelik ve son gün veritabanında kalır', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'abo-')), 'm.db'); const db = openDb(p); const userId = createUser(db, 'a@test.example', 'T', 'parola-123456');
  const x = mk('2027-01-10', [K.pub], { db, dir: '', userId, secret: Buffer.alloc(0) }); x.give('2027-01-10', '2028-01-09'); x.at('2027-12-20'); db.close();
  const y = new Subscription(openDb(p), { keys: [K.pub], now: () => new Date('2027-02-01T10:00:00Z') }).status(); assert.deepEqual([y.officeNo, y.daysLeft], [x.office, 20]);
});

test('abonelik: bütün uçlar: bitince listede olmayan her yazma ucu 402, okuma uçları açık; telefon iletisi abonelikten söz etmez', async (t) => {
  const c = setup(); const co = mkCompany(c, 'Firma'); const clock = { day: '2027-01-10' }; const subscription = { keys: [K.pub], now: () => new Date(`${clock.day}T10:00:00Z`) };
  const cfg = { dataDir: c.dir, secret: c.secret, subscription, net: { ratePerMinute: 100_000 } }; const app = createApp(c.db, cfg);
  const srv = createServer((q, r) => void app(q, r)); await new Promise<void>((ok) => srv.listen(0, '127.0.0.1', ok)); t.after(() => srv.close());
  const base = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  const user = login(c.db, 'a@test.example', 'parola-123456', 'x').token; const cu = createCustomerLogin(c.db, c.userId, co, 'dukkan1') as { username: string; password: string }; const dev = deviceLogin(c.db, cu.username, cu.password, 'T', 'x').token;
  const hit = async (m: string, path: string, tok?: string, body?: string) => { const r = await fetch(base + path, { method: m, headers: { ...(tok ? { Authorization: `Bearer ${tok}` } : {}), 'Content-Type': 'application/json' }, ...(m === 'GET' ? {} : { body: body ?? '{}' }) }); return { s: r.status, t: await r.text() }; };
  const st = JSON.parse((await hit('GET', '/api/subscription', user)).t) as { officeNo: string; state: string }; assert.equal(st.state, 'trial'); assert.equal((await hit('POST', '/api/companies', user, '{"name":"Denemede"}')).s, 201);
  assert.equal((await hit('POST', '/api/subscription', undefined, '{"code":"x"}')).s, 401, 'giriş gerekir'); assert.equal((await hit('POST', '/api/subscription', dev, '{"code":"x"}')).s, 403);
  const k = signLicence(K.priv, lic(st.officeNo, '2027-01-10', '2028-01-09')); assert.equal((await hit('POST', '/api/subscription', user, JSON.stringify({ code: k }))).s, 200);
  assert.equal((await hit('POST', '/api/companies', user, '{"name":"İkinci"}')).s, 201); assert.equal(JSON.parse((await hit('GET', '/api/m/me', dev)).t).readOnly, false);

  clock.day = '2028-01-10'; assert.equal(JSON.parse((await hit('GET', '/api/m/me', dev)).t).readOnly, true);
  const tables = (c.db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all() as Array<{ name: string }>).map((x) => x.name).filter((n) => n !== 'subscription_state');
  const count = () => Object.fromEntries(tables.map((n) => [n, (c.db.prepare(`SELECT COUNT(*) n FROM "${n}"`).get() as { n: number }).n])); const before = count();
  const routes = buildRoutes(c.db, cfg); let closed = 0;
  for (const r of routes) {
    const path = r.path.replace(':id2', '1').replace(':id', String(co)); const tok = r.auth === 'device' ? dev : r.auth === 'user' ? user : undefined;
    if (r.method === 'GET') { assert.notEqual((await hit('GET', path, tok)).s, 402, r.path); continue; }
    if (ALWAYS_OPEN.has(r.path)) continue;
    const x = await hit(r.method, path, tok); assert.equal(x.s, 402, `${r.method} ${r.path}`); assert.match(x.t, /SUBSCRIPTION_ENDED/); if (r.auth === 'device') assert.doesNotMatch(x.t, /abonelik|Abonelik/); closed++;
  }
  assert.ok(closed > 40, `yalnız ${closed} uç`); const after = count(); assert.deepEqual({ ...after, audit_events: 0 }, { ...before, audit_events: 0 });
  const known = new Set(routes.filter((r) => r.method === 'POST').map((r) => r.path));
  assert.deepEqual([...ALWAYS_OPEN].filter((p) => !known.has(p)), [], 'izin listesinde olmayan uç adı');
  assert.equal((await hit('POST', '/api/security/sessions/revoke-others', user)).s, 200); assert.equal((await hit('POST', '/api/backup/run', user)).s, 409); // yedek bu denemede tanımlı değil; kapıdan geçti
  const inv = createInvite(c.db, c.secret, c.userId, co, 'x') as { code: string }; assert.equal((await hit('POST', '/api/device/redeem', undefined, JSON.stringify({ code: inv.code }))).s, 200);
  assert.equal((await hit('POST', '/api/subscription', user, JSON.stringify({ code: signLicence(K.priv, lic(st.officeNo, '2028-01-10', '2029-01-09')) }))).s, 200); assert.equal((await hit('POST', '/api/companies', user, '{"name":"Üçüncü"}')).s, 201);
});

test('abonelik: betikler: anahtar ve kod üretimi; parola çıktıya yazılmaz, depoya ve var olanın üstüne yazılmaz', () => {
  const run = (f: string, args: string[], pass = 'cok-gizli-parola') => { try { return { ok: true, out: execFileSync(process.execPath, [new URL(`../scripts/${f}`, import.meta.url).pathname, ...args], { env: { ...process.env, ANAHTAR_PAROLASI: pass }, encoding: 'utf8', stdio: 'pipe' }) }; } catch (e) { return { ok: false, out: String((e as { stderr: string }).stderr) }; } };
  const dir = mkdtempSync(join(tmpdir(), 'anahtar-')); const file = join(dir, 'defteri-abonelik-gizli.pem');
  assert.match(run('abonelik-anahtar.mjs', [new URL('../docs-yok', import.meta.url).pathname]).out, /Kullanım/); assert.match(run('abonelik-anahtar.mjs', [new URL('../src', import.meta.url).pathname]).out, /deposunun içinde/); assert.match(run('abonelik-anahtar.mjs', [dir], 'kisa').out, /12 karakter/);
  const a = run('abonelik-anahtar.mjs', [dir]); assert.ok(a.ok, a.out); assert.doesNotMatch(a.out, /cok-gizli/); const pem = readFileSync(file, 'utf8'); assert.match(pem, /ENCRYPTED PRIVATE KEY/); assert.match(run('abonelik-anahtar.mjs', [dir]).out, /zaten var/); assert.equal(readFileSync(file, 'utf8'), pem);
  const pub = /PUBLIC_KEYS\): (\S+)/.exec(a.out)?.[1] as string; const o = newOfficeNo(); const from = '2099-01-10';
  const u = run('abonelik-uret.mjs', ['--anahtar', file, '--musteri', o, '--baslangic', from]); assert.ok(u.ok, u.out); assert.match(u.out, /Son gün \(dahil\): 2100-01-09/); assert.doesNotMatch(u.out, /cok-gizli/);
  const l = readLicence([publicKey(pub)], u.out.trim().split('\n').at(-1) as string); assert.deepEqual([l?.office, l?.from, l?.until], [o, from, '2100-01-09']);
  assert.match(run('abonelik-uret.mjs', ['--anahtar', file, '--musteri', o, '--baslangic', from], 'yanlis-parola-1').out, /açılamadı/);
  for (const [args, re] of [[['--musteri', 'DFT-0000-0000-0001', '--baslangic', from], /Müşteri numarası/], [['--musteri', o, '--baslangic', '2027-02-30'], /Başlangıç/], [['--musteri', o, '--baslangic', '2020-01-01'], /geçmişte/], [['--musteri', o, '--baslangic', from, '--yil', '10'], /Yıl/]] as Array<[string[], RegExp]>) assert.match(run('abonelik-uret.mjs', ['--anahtar', file, ...args]).out, re);
});
test('abonelik: gizli anahtar yok, ayar dosyası geçerli', () => {
  for (const k of PUBLIC_KEYS) publicKey(k);
  const walk = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap((e) => (/^(node_modules|\.git|modeller|dist)$/.test(e.name) ? [] : e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
  const root = new URL('../..', import.meta.url).pathname; for (const f of walk(root)) { assert.doesNotMatch(f, /\.pem$/); if (/\.(ts|mjs|cjs|js|json|md|ya?ml|toml)$/.test(f)) assert.doesNotMatch(readFileSync(f, 'utf8'), new RegExp('-----BEGIN [A-Z ]*PRIVATE ' + 'KEY'), f); }
  assert.ok(existsSync(join(root, 'docs', 'ABONELIK_V7.md')));
});
