// Birden çok kullanıcı ve yetki (docs/KULLANICILAR_V8.md §3)
import { after, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync, readFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { buildRoutes, createApp } from '../src/server.ts';
import { openDb } from '../src/db/db.ts';
import type { DB } from '../src/db/db.ts';
import { ROLE_PERMS, ROUTES, routeRule } from '../src/core/yetki.ts';
import type { Role } from '../src/core/yetki.ts';
import { authenticate, createUser, createInvite, createCustomerLogin, login } from '../src/services/auth.ts';
import { resetPasswordLocally } from '../src/services/mfa.ts';
import { accessOf, addUser, authorize, lanPanel, listUsers, resetUserPassword, setLanPanel, setUserDisabled, updateUser } from '../src/services/users.ts';
import { assertNetwork, isLocalOffice, isPrivate } from '../src/net.ts';
import type { NetPolicy } from '../src/net.ts';
import { createCompany } from '../src/services/companies.ts';
import { mkCompany, mkSession, setup } from './helpers.ts';
import type { Ctx } from './helpers.ts';

const PW = 'parola-123456'; const NEW = 'yeni-parola-2026'; const closers: Array<() => void> = []; after(() => closers.forEach((f) => f()));
interface R { status: number; body: any }
type Call = (m: string, p: string, b?: unknown, tk?: string) => Promise<R>;
async function serve(c: Ctx, net?: NetPolicy): Promise<Call> {
  const app = createApp(c.db, { dataDir: c.dir, secret: c.secret, net: { ratePerMinute: 100_000, ...net } }); const srv = createServer((q, r) => void app(q, r)); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', () => r())); closers.push(() => { srv.closeAllConnections(); srv.close(); });
  const base = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  return async (m, p, b, tk) => { const r = await fetch(base + p, { method: m, headers: { ...(tk ? { authorization: `Bearer ${tk}` } : {}), ...(b === undefined ? {} : { 'content-type': 'application/json' }) }, body: b === undefined ? undefined : JSON.stringify(b) }); const t = await r.text(); return { status: r.status, body: r.headers.get('content-type')?.includes('json') ? JSON.parse(t) : t }; };
}
/** Hazır kullanıcı: geçici parolası değiştirilmiş, oturumu açık. */
function member(c: Ctx, role: Role, companyIds: number[] | 'all', email = `${role}@test.example`): { id: number; tk: string } {
  const u = addUser(c.db, c.userId, PW, email, { name: `Ad ${role}`, role, all: companyIds === 'all', companyIds: companyIds === 'all' ? [] : companyIds });
  const tk = login(c.db, email, u.password, '127.0.0.1').token; c.db.prepare('UPDATE users SET must_change_pw = 0 WHERE id = ?').run(u.id); return { id: u.id, tk };
}
const code = (r: R): string => r.body?.error?.code ?? '';
const throws = (f: () => unknown, want: string): void => { assert.throws(f, (e: any) => { assert.equal(e.code, want); return true; }); };

test('her uç listede: yetkisi yazılmamış büro ucu yok, listede fazladan uç yok, kapsamı belirsiz uç yok', () => {
  const c = setup(); const all = buildRoutes(c.db, { dataDir: c.dir, secret: c.secret }).filter((r) => r.auth === 'user').map((r) => `${r.method} ${r.path}`);
  assert.deepEqual(all.filter((k) => !Object.hasOwn(ROUTES, k)), [], 'core/yetki.ts ROUTES listesine ekleyin');
  assert.deepEqual(Object.keys(ROUTES).filter((k) => !all.includes(k)), []);
  assert.deepEqual(all.filter((k) => { const [m, p] = k.split(' ') as [string, string]; return routeRule(m, p) === null; }), []);
  assert.equal(routeRule('GET', '/api/yeni-uc'), null); assert.equal(routeRule('GET', 'constructor'), null);
});

const url = (path: string, co: number, id2 = 999): string => path.replace(':id2', String(id2)).replace(':id', String(co));
/** Beklenen tablo elle yazılıdır: ROLE_PERMS sessizce genişlerse düşer. */
const EXPECT: Record<Role, string> = { owner: 'self view entry accounting payroll filing clients companies office', accountant: 'self view entry accounting payroll filing clients companies', assistant: 'self view entry', viewer: 'self view' };

test('rol × uç: her rol yalnız tablodaki uçlara girer, reddedilen istek hiçbir şey yazmaz', async () => {
  const c = setup(); const A = mkCompany(c, 'A'), B = mkCompany(c, 'B'); const call = await serve(c);
  for (const [r, s] of Object.entries(EXPECT)) assert.deepEqual([...ROLE_PERMS[r as Role]].sort(), s.split(' ').sort());
  for (const role of ['accountant', 'assistant', 'viewer'] as Role[]) {
    const m = member(c, role, [A]); const before = (c.db.prepare('SELECT total_changes() AS n').get() as { n: number }).n; let denied = 0;
    for (const key of Object.keys(ROUTES)) {
      const [method, path] = key.split(' ') as [string, string]; const { perm, scope } = routeRule(method, path)!;
      const ok = EXPECT[role].split(' ').includes(perm);
      if (!ok || scope === 'all') { const r = await call(method, url(path, A), method === 'POST' ? {} : undefined, m.tk); assert.equal(r.status, 403, `${role} ${key}`); assert.equal(code(r), 'NO_PERMISSION'); denied++; }
      else if (scope === 'path') { const r = await call(method, url(path, B), method === 'POST' ? {} : undefined, m.tk); assert.equal(r.status, 404, `${role} başka firma ${key}`); denied++; }
      else if (['invite', 'device', 'login'].includes(scope)) { const r = await call(method, url(path, 999), {}, m.tk); assert.equal(r.status, 404, key); denied++; }
    }
    assert.ok(denied > 50); assert.equal((c.db.prepare('SELECT total_changes() AS n').get() as { n: number }).n, before, `${role}: reddedilen istek yazdı`);
    for (const p of ['/api/companies', `/api/companies/${A}/entries`, '/api/me']) assert.equal((await call('GET', p, undefined, m.tk)).status, 200, `${role} ${p}`);
  }
  const own = login(c.db, 'a@test.example', PW, '127.0.0.1').token; assert.equal((await call('GET', '/api/users', undefined, own)).status, 200);
  assert.equal((await call('GET', '/api/users')).status, 401);
});

test('geçiş: eski veritabanı; tek kullanıcı yönetici olur, parola, iki adım, oturum ve kayıtlar aynen durur; ikinci açılış yetkiyi değiştirmez', () => {
  const dir = mkdtempSync(join(tmpdir(), 'muh-eski-')), p = join(dir, 'muhasebe.db');
  { const db = openDb(p); const uid = createUser(db, 'eski@test.example', 'Eski Kullanıcı', PW); createCompany(db, uid, { name: 'Eski Firma', taxId: '', vat: true, address: '', email: '', phone: '' }); login(db, 'eski@test.example', PW, '127.0.0.1'); db.close(); }
  const raw = new DatabaseSync(p); raw.exec("DROP TABLE user_companies; ALTER TABLE users DROP COLUMN role; ALTER TABLE users DROP COLUMN all_companies; ALTER TABLE users DROP COLUMN disabled_at; ALTER TABLE users DROP COLUMN must_change_pw; UPDATE users SET mfa_secret = 'saklı', mfa_enabled = 0;");
  const tables = (raw.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name").all() as Array<{ name: string }>).map((x) => x.name);
  const snap = (d: DB): string => JSON.stringify(tables.map((t) => [t, t === 'users' ? d.prepare('SELECT id, email, name, pw_salt, pw_hash, created_at, mfa_secret, mfa_enabled, mfa_last_step FROM users').all() : d.prepare(`SELECT * FROM ${t}`).all()]));
  const was = snap(raw); raw.close();
  let db = openDb(p); assert.equal(snap(db), was); const a = accessOf(db, 1); assert.deepEqual([a.role, a.companies, a.mustChange], ['owner', null, false]); assert.ok(login(db, 'eski@test.example', PW, '127.0.0.1').token);
  const u = addUser(db, 1, PW, 'yeni@test.example', { name: 'Yeni', role: 'viewer', all: false, companyIds: [1] }); db.close();
  db = openDb(p); assert.equal(accessOf(db, u.id).role, 'viewer'); assert.deepEqual([...accessOf(db, u.id).companies!], [1]); db.close();
});

test('geçiş: yarıda kalırsa tamamı geri alınır ve sonraki açılışta yeniden yapılır', () => {
  const p = join(mkdtempSync(join(tmpdir(), 'muh-yarim-')), 'muhasebe.db'); { const db = openDb(p); createUser(db, 'e@test.example', 'Eski', PW); db.close(); }
  const cols = (): string[] => { const d = new DatabaseSync(p); const r = (d.prepare("SELECT name FROM pragma_table_info('users')").all() as Array<{ name: string }>).map((x) => x.name); d.close(); return r; };
  let raw = new DatabaseSync(p); raw.exec("ALTER TABLE users DROP COLUMN role; ALTER TABLE users DROP COLUMN all_companies; ALTER TABLE users DROP COLUMN disabled_at; ALTER TABLE users DROP COLUMN must_change_pw; CREATE TRIGGER boz BEFORE UPDATE ON users BEGIN SELECT RAISE(ABORT, 'disk'); END;"); raw.close();
  assert.throws(() => openDb(p), /disk/); assert.ok(!cols().includes('role'), 'sütun geri alınmalı');
  raw = new DatabaseSync(p); raw.exec('DROP TRIGGER boz'); raw.close(); const db = openDb(p); assert.equal(accessOf(db, 1).role, 'owner'); db.close();
});

test('başka firmanın kaydı: izinli firmanın yolunda başka firmanın kayıt numarası bulunamaz ve değişmez', async () => {
  const c = setup(); const A = mkCompany(c, 'A'), B = mkCompany(c, 'B'); const call = await serve(c); const m = member(c, 'accountant', [A]);
  // Her tabloya B firmasının bir satırı; içerik önemsiz, yalnız sahiplik denenir. Numara başka tablolarda da yok ki yanlış nedenle 404 dönmesin diye satır varlığı ayrıca doğrulanır.
  c.db.exec('PRAGMA foreign_keys = OFF; PRAGMA ignore_check_constraints = ON;'); const ID = 7777;
  const row = (t: string, extra: Record<string, unknown> = {}): void => { const v: Record<string, unknown> = {}; for (const k of c.db.prepare(`SELECT name, type, "notnull" AS nn, dflt_value AS d FROM pragma_table_info('${t}')`).all() as Array<{ name: string; type: string; nn: number; d: string | null }>) if (k.name === 'id') v.id = ID; else if (k.name === 'company_id') v.company_id = B; else if (k.nn && k.d === null) v[k.name] = k.type === 'INTEGER' ? 1 : k.type === 'BLOB' ? Buffer.from('x') : '2026-01-01'; Object.assign(v, extra); c.db.prepare(`INSERT INTO ${t} (${Object.keys(v).join(',')}) VALUES (${Object.keys(v).map(() => '?').join(',')})`).run(...(Object.values(v) as never[])); };
  const T: Record<string, string> = { accounts: 'accounts', documents: 'documents', invoices: 'invoices', 'sales/batches': 'sale_batches', entries: 'journal_entries', requests: 'doc_requests', 'bank/batches': 'bank_batches', 'bank/lines': 'bank_lines', assets: 'assets', 'transfer/batches': 'transfer_batches', employees: 'employees', payroll: 'payrolls', asks: 'client_asks', filings: 'filings', issued: 'issued_docs', quotes: 'quotes', items: 'items', stock: 'items', 'stock/moves': 'stock_moves', 'stock/from-invoice': 'invoices', 'kasa/files': 'sale_inbox', 'tax/filings': 'tax_filings', 'tax/leases': 'leases', 'tax/staff': 'employees' };
  for (const t of new Set(Object.values(T))) row(t);
  const body = { type: 'expense', reason: 'deneme', rule: 'none', kind: 'net', date: '2026-02-01', accountCode: '1020', reply: 'yanıt', receiptNo: '1', filedOn: '2026-02-01', code: '1020', note: '', firstName: 'Ad', lastName: 'Soyad', personalNo: '1234567890', birthDate: '1990-01-01', startDate: '2026-01-01', gross: '600', weeklyHours: 40, primary: true, pension: true, position: 'x', iban: '', name: 'Ad', vatPercent: 18, education: 'high', profession: 'x', to: '2026-02-01', status: 'rejected', validUntil: '2026-03-01', customer: { kind: 'person', name: 'M' }, mode: 'daily', mapping: {}, moneyFormat: 'auto', expectedNew: 1, expectedTotal: 100, rev: 1, lines: [{ lineId: 1, itemId: 1, description: 'x', unit: 'copë', qty: '1', price: '1', cost: '1', vatPercent: 18 }] };
  const dump = (): string => JSON.stringify(Object.values(T).map((t) => c.db.prepare(`SELECT * FROM ${t} WHERE id = ${ID}`).all())); const was = dump(); let n = 0; const seen: string[] = [];
  for (const key of Object.keys(ROUTES).filter((k) => k.includes(':id2'))) {
    const [method, path] = key.split(' ') as [string, string]; const seg = path.replace('/api/companies/:id/', '').split('/:id2')[0]!; assert.ok(T[seg], `yeni uç ${key}: tabloyu bu teste ekleyin`);
    const ask = (id: number): Promise<R> => call(method, url(path, A, id) + (path.endsWith('/statement') ? '?from=2026-01-01&to=2026-02-01' : ''), method === 'POST' ? body : undefined, m.tk);
    const r = await ask(ID); seen.push(`${key} ${r.status} ${code(r)}`); n++;
    // Hiç var olmayan numarayla aynı yanıt: başka firmada kayıt olduğu da anlaşılmaz
    assert.deepEqual(r, await ask(ID + 1), key); if (path.endsWith('/previous')) assert.deepEqual(r.body, { previous: null, previousDaily: null }); else assert.ok([404, 409, 422].includes(r.status), seen.at(-1));
  }
  assert.ok(n >= 20); assert.equal(dump(), was);
});

test('sızıntı: liste, arama, Bugün ve toplu talep yalnız izinli firmaları gösterir; çalışan adı bordro yetkisi ister', async () => {
  const c = setup(); const A = mkCompany(c, 'Drita Açık', '811111111'), B = mkCompany(c, 'Drita Gizli', '822222222'); const call = await serve(c);
  for (const [co, no] of [[A, '1000000001'], [B, '1000000002']] as const) c.db.prepare("INSERT INTO employees (company_id, first_name, last_name, personal_no, birth_date, start_date, gross_cents, weekly_hours, primary_job, pension, taxable, created_by, created_at) VALUES (?,'Arben','Calisan',?,'1990-01-01','2026-01-01',60000,40,1,1,1,1,'2026-01-01')").run(co, no);
  const as = member(c, 'assistant', [A]), ac = member(c, 'accountant', [A]), none = member(c, 'viewer', [A], 'hic@test.example'); c.db.prepare('UPDATE user_companies SET active = 0 WHERE user_id = ?').run(none.id);
  for (const p of ['/api/companies', '/api/overview', '/api/search?q=Drita', '/api/search?q=822222222', '/api/search?q=Arben']) for (const tk of [as.tk, ac.tk, none.tk]) { const r = await call('GET', p, undefined, tk); assert.equal(r.status, 200, p); assert.ok(!JSON.stringify(r.body).includes('Gizli'), p); if (tk === none.tk) assert.ok(!JSON.stringify(r.body).includes('Açık'), `${p} izinsiz`); }
  assert.ok(JSON.stringify((await call('GET', '/api/search?q=Drita', undefined, as.tk)).body).includes('Açık'));
  assert.ok(!JSON.stringify((await call('GET', '/api/search?q=Arben', undefined, as.tk)).body).includes('Calisan')); assert.ok(JSON.stringify((await call('GET', '/api/search?q=Arben', undefined, ac.tk)).body).includes('Calisan'));
  const reqs = (): number => (c.db.prepare('SELECT COUNT(*) AS n FROM doc_requests').get() as { n: number }).n;
  assert.equal((await call('POST', '/api/requests/bulk', { companyIds: [A, B], title: 'Belge' }, as.tk)).status, 404); assert.equal(reqs(), 0);
  assert.equal((await call('POST', '/api/requests/bulk', { companyIds: [A], title: 'Belge' }, as.tk)).status, 201); assert.equal(reqs(), 1);
  // Başka firmanın müşteri hesabı, daveti ve cihazı numarayla da değiştirilemez
  createCustomerLogin(c.db, c.userId, B, 'gizli'); createInvite(c.db, c.secret, c.userId, B, 'x'); const dev = mkSession(c, B); const lid = (c.db.prepare('SELECT id FROM customer_logins').get() as { id: number }).id, iid = (c.db.prepare('SELECT id FROM invites').get() as { id: number }).id;
  for (const p of [`/api/customer-logins/${lid}/reset`, `/api/customer-logins/${lid}/disable`, `/api/customer-logins/${lid}/finance`, `/api/invites/${iid}/revoke`, `/api/devices/${dev}/revoke`]) assert.equal((await call('POST', p, { on: true, disabled: true }, ac.tk)).status, 404, p);
  const full = member(c, 'accountant', 'all', 'tum@test.example'); assert.equal((await call('POST', `/api/devices/${dev}/revoke`, {}, full.tk)).status, 200);
});

test('kullanıcı ekleme: geçersiz her girişte hiçbir şey yazılmaz; e-posta bir kez kullanılır', async () => {
  const c = setup(); const A = mkCompany(c, 'A'); const call = await serve(c); const tk = login(c.db, 'a@test.example', PW, '127.0.0.1').token;
  const ok = { password: PW, email: 'Yeni@Test.example', name: 'Yeni Kişi', role: 'assistant', all: false, companyIds: [A, A] };
  const n = (): number => (c.db.prepare('SELECT COUNT(*) AS n FROM users').get() as { n: number }).n;
  for (const [patch, want] of [[{ role: 'root' }, 'BAD_ROLE'], [{ role: 'constructor' }, 'BAD_ROLE'], [{ name: ' x ' }, 'BAD_NAME'], [{ email: 'yok' }, 'BAD_EMAIL'], [{ companyIds: [] }, 'NO_COMPANY'], [{ companyIds: ['1'] }, 'BAD_COMPANIES'], [{ companyIds: [-1] }, 'BAD_COMPANIES'], [{ companyIds: [1.5] }, 'BAD_COMPANIES'], [{ companyIds: 'x' }, 'BAD_COMPANIES'], [{ companyIds: [999] }, 'NOT_FOUND'], [{ password: 'yanlis-parola' }, 'BAD_PASSWORD'], [{ email: 'a@test.example' }, 'EMAIL_TAKEN']] as const) { const r = await call('POST', '/api/users', { ...ok, ...patch }, tk); assert.equal(code(r), want); assert.equal(n(), 1); }
  const r = await call('POST', '/api/users', ok, tk); assert.equal(r.status, 201); assert.equal(r.body.email, 'yeni@test.example'); assert.ok(r.body.password.length >= 12);
  assert.equal(code(await call('POST', '/api/users', ok, tk)), 'EMAIL_TAKEN');
  const l = (await call('GET', '/api/users', undefined, tk)).body; assert.equal(l.users.length, 2); assert.deepEqual(l.users[1].companyIds, [A]); assert.equal(l.lan, null); assert.ok(!/pw_|secret|hash/.test(JSON.stringify(l)));
  // Yanıt kaybolduysa: parolası yenilenir, eskisi geçmez
  const again = await call('POST', `/api/users/${r.body.id}/reset`, { password: PW }, tk); assert.equal(again.status, 200); throws(() => login(c.db, 'yeni@test.example', r.body.password, '127.0.0.1'), 'BAD_CREDENTIALS'); assert.ok(login(c.db, 'yeni@test.example', again.body.password, '127.0.0.1').token);
});

test('ilk giriş: geçici parolayla yalnız kendi hesabı açılır, yeni parola belirlenince rolü çalışır', async () => {
  const c = setup(); const A = mkCompany(c, 'A'); const call = await serve(c); const u = addUser(c.db, c.userId, PW, 'ilk@test.example', { name: 'İlk Giriş', role: 'accountant', all: true, companyIds: [] });
  const tk = (await call('POST', '/api/login', { email: 'ilk@test.example', password: u.password })).body.token as string; const me = (await call('GET', '/api/me', undefined, tk)).body; assert.equal(me.mustChangePassword, true); assert.deepEqual(me.perms, ['self']);
  for (const p of ['/api/companies', '/api/overview', `/api/companies/${A}/entries`]) assert.equal(code(await call('GET', p, undefined, tk)), 'PASSWORD_CHANGE_REQUIRED');
  assert.notEqual((await call('POST', '/api/security/password', { current: u.password, next: u.password }, tk)).status, 200, 'geçici parola yeniden seçilemez'); assert.equal(accessOf(c.db, u.id).mustChange, true);
  assert.equal((await call('POST', '/api/security/password', { current: u.password, next: NEW }, tk)).status, 200); assert.equal((await call('GET', '/api/companies', undefined, tk)).status, 200);
});

test('parola yenileme: kilit kalkar, oturumlar kapanır, iki adım kapanır; başkasının kilidi etkilenmez', () => {
  const c = setup(); mkCompany(c, 'A'); const m = member(c, 'viewer', 'all'), o = member(c, 'assistant', 'all'); c.db.prepare("UPDATE users SET mfa_enabled = 1, mfa_secret = 'x' WHERE id = ?").run(m.id);
  for (let i = 0; i < 12; i++) for (const e of ['viewer@test.example', 'assistant@test.example']) try { login(c.db, e, 'yanlis-yanlis', '10.0.0.5'); } catch { /* beklenen */ }
  throws(() => login(c.db, 'viewer@test.example', 'yanlis-yanlis', '10.0.0.5'), 'LOCKED');
  const p = resetUserPassword(c.db, c.userId, PW, m.id).password; assert.ok(login(c.db, 'viewer@test.example', p, '10.0.0.5').token); throws(() => login(c.db, 'assistant@test.example', 'yanlis-yanlis', '10.0.0.5'), 'LOCKED');
  assert.throws(() => authenticate(c.db, m.tk)); assert.ok(authenticate(c.db, o.tk)); assert.equal(accessOf(c.db, m.id).mustChange, true); assert.equal(listUsers(c.db).find((u) => u.id === m.id)!.mfa, false);
});

test('yönetici parolası: açık oturumdan deneme 5 yanlışta kilitlenir', () => {
  const c = setup(); const m = member(c, 'viewer', 'all'); const i = { name: 'Yeni Ad', role: 'owner', all: true, companyIds: [] }; const rev = listUsers(c.db).find((u) => u.id === m.id)!.rev;
  for (let k = 0; k < 5; k++) throws(() => updateUser(c.db, c.userId, 'yanlis-parola', m.id, i, rev), 'BAD_PASSWORD'); throws(() => updateUser(c.db, c.userId, PW, m.id, i, rev), 'LOCKED'); assert.equal(accessOf(c.db, m.id).role, 'viewer');
});

test('kapatma: açık oturum hemen biter, giriş açılmaz, kayıtlar ve ad durur; yeniden açmak parola ister', async () => {
  const c = setup(); mkCompany(c, 'A'); const call = await serve(c); const m = member(c, 'viewer', 'all'); assert.equal((await call('GET', '/api/companies', undefined, m.tk)).status, 200);
  c.db.prepare('UPDATE users SET disabled_at = ? WHERE id = ?').run('2026-01-01', m.id); assert.equal((await call('GET', '/api/companies', undefined, m.tk)).status, 401, 'oturum açık kalsa da hesap durumu okunur'); c.db.prepare('UPDATE users SET disabled_at = NULL WHERE id = ?').run(m.id);
  c.db.prepare('UPDATE users SET must_change_pw = 0 WHERE id = ?').run(m.id); const p = resetUserPassword(c.db, c.userId, PW, m.id).password; const tk = login(c.db, 'viewer@test.example', p, '127.0.0.1').token;
  setUserDisabled(c.db, c.userId, m.id, true, ''); assert.equal((await call('GET', '/api/me', undefined, tk)).status, 401); throws(() => login(c.db, 'viewer@test.example', p, '127.0.0.1'), 'ACCOUNT_DISABLED'); throws(() => login(c.db, 'viewer@test.example', 'yanlis-yanlis', '127.0.0.1'), 'BAD_CREDENTIALS');
  assert.equal(listUsers(c.db).find((u) => u.id === m.id)!.name, 'Ad viewer'); throws(() => setUserDisabled(c.db, c.userId, m.id, false, 'yanlis-parola'), 'BAD_PASSWORD'); setUserDisabled(c.db, c.userId, m.id, false, PW);
  assert.equal((await call('GET', '/api/me', undefined, tk)).status, 401, 'eski oturum geri gelmez'); assert.ok(login(c.db, 'viewer@test.example', p, '127.0.0.1').token);
});

test('yetki değişikliği açık oturumda hemen geçerli; bilinmeyen rol hiçbir şey yapamaz', async () => {
  const c = setup(); const A = mkCompany(c, 'A'), B = mkCompany(c, 'B'); const call = await serve(c); const m = member(c, 'assistant', [A]);
  const post = (co: number): Promise<R> => call('POST', `/api/companies/${co}/requests`, { title: 'Belge' }, m.tk); assert.equal((await post(A)).status, 201);
  updateUser(c.db, c.userId, PW, m.id, { name: 'Ad', role: 'viewer', all: false, companyIds: [B] }, listUsers(c.db).find((u) => u.id === m.id)!.rev);
  assert.equal(code(await post(B)), 'NO_PERMISSION'); assert.equal((await call('GET', `/api/companies/${A}/entries`, undefined, m.tk)).status, 404); assert.equal((await call('GET', `/api/companies/${B}/entries`, undefined, m.tk)).status, 200);
  c.db.prepare("UPDATE users SET role = 'Owner', all_companies = 1 WHERE id = ?").run(m.id); for (const p of ['/api/me', '/api/companies', '/api/users']) assert.equal((await call('GET', p, undefined, m.tk)).status, 403, p);
});

test('eşzamanlı değişiklik: eski sürümle kaydetmek üzerine yazmaz', () => {
  const c = setup(); const A = mkCompany(c, 'A'); const m = member(c, 'viewer', [A]); const rev = listUsers(c.db).find((u) => u.id === m.id)!.rev; const i = { name: 'Bir', role: 'assistant', all: false, companyIds: [A] };
  updateUser(c.db, c.userId, PW, m.id, i, rev); throws(() => updateUser(c.db, c.userId, PW, m.id, { ...i, name: 'İki', role: 'accountant' }, rev), 'CHANGED'); assert.equal(accessOf(c.db, m.id).name, 'Bir');
});

test('son yönetici: kimse kendi yetkisini değiştiremez ya da kendini kapatamaz; kapatılan yönetici başkasını kapatamaz', () => {
  const c = setup(); const m = member(c, 'owner', 'all'); const rev = (id: number): string => listUsers(c.db).find((u) => u.id === id)!.rev; const i = { name: 'Ad', role: 'viewer', all: true, companyIds: [] };
  throws(() => updateUser(c.db, c.userId, PW, c.userId, i, rev(c.userId)), 'OWN_ACCOUNT'); throws(() => setUserDisabled(c.db, c.userId, c.userId, true, ''), 'OWN_ACCOUNT'); throws(() => resetUserPassword(c.db, c.userId, PW, c.userId), 'OWN_ACCOUNT');
  setUserDisabled(c.db, m.id, c.userId, true, ''); assert.throws(() => setUserDisabled(c.db, c.userId, m.id, true, '')); assert.equal(accessOf(c.db, m.id).role, 'owner');
  // Unutulan parola: kapatılmış yönetici değil, açık olan yenilenir; açık yönetici yoksa hiçbir şey değişmez
  assert.equal(resetPasswordLocally(c.db, NEW), 'owner@test.example'); c.db.prepare("UPDATE users SET disabled_at = '2026-01-01'").run(); const was = JSON.stringify(c.db.prepare('SELECT * FROM users').all()); assert.throws(() => resetPasswordLocally(c.db, 'baska-parola-2026')); assert.equal(JSON.stringify(c.db.prepare('SELECT * FROM users').all()), was);
});

test('ağ izni: varsayılan kapalı, yalnız "1" açar; özel ağdan doğrudan gelen girer, tünel ve vekil giremez, yönetici uçları yalnız kurulu bilgisayarda', () => {
  const c = setup(); const req = (ip: string, headers: Record<string, string> = {}): any => ({ socket: { remoteAddress: ip }, headers }); const net: NetPolicy = { lanPhoneOnly: true, lanPanel: () => lanPanel(c.db) };
  const open = (ip: string, h = {}, n = net): boolean => { try { assertNetwork(req(ip, h), '/api/companies', n); return true; } catch { return false; } };
  assert.equal(lanPanel(c.db), false); assert.equal(open('192.168.1.20'), false); assert.equal(open('127.0.0.1'), true);
  for (const bad of ['0', 'true', '', ' 1', 'evet']) { c.db.prepare("INSERT INTO settings (key, value) VALUES ('lan_panel', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value").run(bad); assert.equal(open('192.168.1.20'), false, bad); }
  throws(() => setLanPanel(c.db, c.userId, true, 'yanlis-parola'), 'BAD_PASSWORD'); setLanPanel(c.db, c.userId, true, PW);
  for (const ip of ['192.168.1.20', '10.0.0.3', '172.16.0.9', '::ffff:192.168.1.20', 'fe80::1']) assert.equal(open(ip), true, ip);
  for (const ip of ['8.8.8.8', '172.32.0.1', '192.169.1.1', '2001:db8::1', 'unknown', '']) assert.equal(open(ip), false, ip);
  for (const h of ['cf-connecting-ip', 'cf-ray', 'x-forwarded-for', 'forwarded']) { assert.equal(open('192.168.1.20', { [h]: 'x' }), false, h); assert.equal(isLocalOffice(req('127.0.0.1', { [h]: 'x' }), net), false); }
  assert.equal(open('192.168.1.20', {}, { ...net, tunnel: true }), false); assert.equal(isPrivate('10.example.com'), false); assert.equal(isLocalOffice(req('127.0.0.1'), net), true); assert.equal(isLocalOffice(req('192.168.1.20'), net), false); assert.equal(isLocalOffice(req('8.8.8.8'), {}), true);
  mkCompany(c, 'A'); assert.throws(() => authorize(c.db, c.userId, 'GET', '/api/users', [], false), (e: any) => e.code === 'OFFICE_LOCAL_ONLY'); assert.ok(authorize(c.db, c.userId, 'GET', '/api/companies', [], false));
  setLanPanel(c.db, c.userId, false, ''); assert.equal(open('192.168.1.20'), false);
});

test('sır taraması: geçici parola ne veritabanında ne günlükte ne de dosyada durur; her değişiklik denetim kaydında', () => {
  const c = setup(); mkCompany(c, 'A'); const logs: string[] = []; const o = console.log, e = console.error; console.log = console.error = (...a: unknown[]) => { logs.push(a.join(' ')); }; let p1 = '', p2 = '', id = 0;
  try { const u = addUser(c.db, c.userId, PW, 'sir@test.example', { name: 'Sır', role: 'viewer', all: true, companyIds: [] }); p1 = u.password; id = u.id; p2 = resetUserPassword(c.db, c.userId, PW, id).password; setUserDisabled(c.db, c.userId, id, true, ''); } finally { console.log = o; console.error = e; }
  const all = (c.db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all() as Array<{ name: string }>).map((t) => JSON.stringify(c.db.prepare(`SELECT * FROM ${t.name}`).all())).join('') + logs.join('') + readdirSync(c.dir).map((f) => readFileSync(join(c.dir, f), 'latin1')).join('');
  for (const p of [p1, p2, PW]) for (const v of [p, p.replaceAll('-', '')]) assert.ok(v.length > 8 && !all.includes(v)); assert.ok(!JSON.stringify(c.db.prepare('SELECT * FROM audit_events').all()).includes('sir@test.example'));
  for (const k of ['USER_ADDED', 'USER_PASSWORD_RESET', 'USER_DISABLED']) assert.ok(JSON.stringify(c.db.prepare('SELECT * FROM audit_events').all()).includes(k), k);
});
