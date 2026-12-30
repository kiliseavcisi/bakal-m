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
import { createUser, createInvite, createCustomerLogin, login } from '../src/services/auth.ts';
import { resetPasswordLocally } from '../src/services/mfa.ts';
import { accessOf, addUser, lanPanel, listUsers, setUserDisabled, updateUser } from '../src/services/users.ts';
import { assertNetwork, isLocalOffice, isPrivate } from '../src/net.ts';
import type { NetPolicy } from '../src/net.ts';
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
