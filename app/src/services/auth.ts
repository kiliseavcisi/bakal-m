import { createHash, createHmac, randomBytes, randomInt, scryptSync, timingSafeEqual } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { appendAudit } from './audit.ts';

export type Actor =
  | { kind: 'user'; userId: number; sessionId: number }
  | { kind: 'device'; companyId: number; sessionId: number };

const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'; // Crockford base32
export const INVITE_LEN = 10;
export const MAX_FAILS = 5;
export const IP_MAX_FAILS = 30;
export const ACCOUNT_MAX_FAILS = 20;
export const CODE_MAX_FAILS = 10;
export const FAIL_WINDOW_MS = 15 * 60 * 1000;
export const GLOBAL_MAX_FAILS = 50;
const GLOBAL_WINDOW_MS = 60 * 60 * 1000;
const INVITE_TTL_MS = 7 * 24 * 3600 * 1000;
const SESSION_TTL_MS = 30 * 24 * 3600 * 1000;
const USER_SESSION_TTL_MS = 12 * 3600 * 1000;

const sha256 = (s: string): string => createHash('sha256').update(s).digest('hex');
const iso = (ms: number): string => new Date(ms).toISOString();

export function hashPassword(password: string, salt = randomBytes(16).toString('hex')): { salt: string; hash: string } {
  return { salt, hash: scryptSync(password, salt, 64, { N: 16384, r: 8, p: 1 }).toString('hex') };
}

export function createUser(db: DB, email: string, name: string, password: string): number {
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new AppError(400, 'BAD_EMAIL', 'Geçersiz e-posta');
  if (password.length < 10) throw new AppError(400, 'WEAK_PASSWORD', 'Parola en az 10 karakter olmalı');
  const { salt, hash } = hashPassword(password);
  // İlk hesap yöneticidir; sonrakiler en dar yetkiyle açılır (panelden ekleme: services/users.ts)
  const first = db.prepare('SELECT 1 FROM users LIMIT 1').get() === undefined;
  const r = db.prepare('INSERT INTO users (email, name, pw_salt, pw_hash, created_at, role, all_companies) VALUES (?,?,?,?,?,?,?)').run(email.toLowerCase(), name, salt, hash, nowIso(), first ? 'owner' : 'viewer', first ? 1 : 0);
  return Number(r.lastInsertRowid);
}

function recordFail(db: DB, bucket: string): void {
  db.prepare('INSERT INTO login_attempts (bucket, at) VALUES (?,?)').run(bucket, nowIso());
}
/** Sayaç sıfırlama: satır silinmez, sayım dışı bırakılır. */
const clearFails = (db: DB, bucket: string): void => { db.prepare("UPDATE login_attempts SET bucket = 'eski:' || bucket WHERE bucket = ?").run(bucket); };
/** IPv6'da bir abone 2^64 adres kullanabilir: ilk 64 bit sayılır. */
export function ipKey(ip: string): string {
  const v4 = /^::ffff:(\d+\.\d+\.\d+\.\d+)$/i.exec(ip); if (v4) return v4[1] as string; if (!ip.includes(':')) return ip;
  const [a = '', b] = ip.toLowerCase().split('%')[0]!.split('::'); const head = a ? a.split(':') : []; const tail = b ? b.split(':') : [];
  const full = b === undefined ? head : [...head, ...Array<string>(Math.max(0, 8 - head.length - tail.length)).fill('0'), ...tail];
  return `${full.slice(0, 4).map((x) => x.replace(/^0+(?=.)/, '')).join(':')}::/64`;
}
/** Sınır dolduysa en eski sayılan denemenin düşmesine kalan süreyle reddeder (docs/GIRIS_VE_PROVA_V7.md §2B). */
function assertFree(db: DB, limits: Array<[bucket: string, max: number]>): void {
  let wait = 0;
  for (const [b, max] of limits) {
    const r = db.prepare('SELECT at FROM login_attempts WHERE bucket = ? AND at > ? ORDER BY at DESC, id DESC LIMIT 1 OFFSET ?').get(b, iso(Date.now() - FAIL_WINDOW_MS), max - 1) as { at: string } | undefined;
    if (r) wait = Math.max(wait, Math.min(15, Math.max(1, Math.ceil((Date.parse(r.at) + FAIL_WINDOW_MS - Date.now()) / 60_000))));
  }
  if (wait) throw new AppError(429, 'LOCKED', `Çok fazla yanlış deneme. ${wait} dakika sonra yeniden deneyin.`);
}
function countFails(db: DB, bucket: string, windowMs: number): number {
  const since = iso(Date.now() - windowMs);
  return (db.prepare('SELECT COUNT(*) c FROM login_attempts WHERE bucket = ? AND at > ?').get(bucket, since) as { c: number }).c;
}
function assertNotLocked(db: DB, buckets: string[]): void {
  for (const b of buckets) {
    if (countFails(db, b, FAIL_WINDOW_MS) >= MAX_FAILS) throw new AppError(429, 'LOCKED', 'Çok fazla başarısız deneme; sonra tekrar deneyin');
  }
  if (countFails(db, 'global:redeem', GLOBAL_WINDOW_MS) >= GLOBAL_MAX_FAILS) throw new AppError(429, 'LOCKED', 'Sistem geçici olarak kilitli');
}

/** Oturum açıkken hassas işlemlerde parola tekrarı. Yanlış denemeler girişle aynı sınıra tabidir. */
export function checkUserPassword(db: DB, userId: number, password: string): void {
  const bucket = `reauth:${userId}`;
  if (countFails(db, bucket, FAIL_WINDOW_MS) >= MAX_FAILS) throw new AppError(429, 'LOCKED', 'Çok fazla başarısız deneme; sonra tekrar deneyin');
  const u = db.prepare('SELECT pw_salt, pw_hash FROM users WHERE id = ?').get(userId) as { pw_salt: string; pw_hash: string } | undefined;
  if (!u || !timingSafeEqual(Buffer.from(hashPassword(password, u.pw_salt).hash, 'hex'), Buffer.from(u.pw_hash, 'hex'))) {
    recordFail(db, bucket);
    throw new AppError(422, 'BAD_PASSWORD', 'Parola yanlış');
  }
}

function newToken(): string {
  return randomBytes(32).toString('base64url');
}

/** verifyCode: iki adım açıksa kodu doğrular (services/mfa.ts); iki adım açık olup verilmemişse giriş reddedilir. */
export function login(db: DB, email: string, password: string, ip: string, code = '', verifyCode?: (userId: number, code: string) => boolean): { token: string; expiresAt: string } {
  const who = email.trim().toLowerCase(); const from = ipKey(ip); const own = `login:u:${who}|${from}`; const buckets = [own, `login:ip:${from}`, `login:acct:${who}`];
  const u = db.prepare('SELECT id, pw_salt, pw_hash, mfa_enabled, disabled_at FROM users WHERE email = ?').get(who) as { id: number; pw_salt: string; pw_hash: string; mfa_enabled: number; disabled_at: string | null } | undefined;
  assertFree(db, [[own, MAX_FAILS], [`login:ip:${from}`, IP_MAX_FAILS], ...(u?.mfa_enabled ? [] : [[`login:acct:${who}`, ACCOUNT_MAX_FAILS] as [string, number]])]);
  // Kullanıcı yoksa da aynı maliyetle hash hesapla (zamanlama farkı azaltma)
  const calc = hashPassword(password, u?.pw_salt ?? '00'.repeat(16)).hash;
  const good = u !== undefined && timingSafeEqual(Buffer.from(calc, 'hex'), Buffer.from(u.pw_hash, 'hex'));
  if (!good) {
    for (const b of buckets) recordFail(db, b);
    throw new AppError(401, 'BAD_CREDENTIALS', 'E-posta veya parola hatalı');
  }
  if (u.disabled_at !== null) throw new AppError(403, 'ACCOUNT_DISABLED', 'Hesabınız kapatılmış. Büro yöneticinize başvurun.'); // yalnız parolayı bilen görür
  if (u.mfa_enabled) {
    if (code.trim() === '') throw new AppError(401, 'MFA_REQUIRED', 'Doğrulama uygulamasındaki 6 haneli kodu girin');
    assertFree(db, [[`mfa:${u.id}`, CODE_MAX_FAILS]]);
    if (!verifyCode || !verifyCode(u.id, code)) {
      recordFail(db, `mfa:${u.id}`);
      for (const b of buckets) recordFail(db, b);
      throw new AppError(401, 'BAD_CODE', 'Doğrulama kodu yanlış veya kullanılmış');
    }
  }
  clearFails(db, own); if (u.mfa_enabled) clearFails(db, `mfa:${u.id}`);
  const token = newToken();
  const expiresAt = iso(Date.now() + USER_SESSION_TTL_MS);
  db.prepare('INSERT INTO sessions (token_hash, kind, user_id, created_at, expires_at) VALUES (?,?,?,?,?)').run(sha256(token), 'user', u.id, nowIso(), expiresAt);
  return { token, expiresAt };
}

export function authenticate(db: DB, token: string | undefined): Actor {
  if (!token || token.length < 20) throw new AppError(401, 'UNAUTHENTICATED', 'Oturum gerekli');
  const s = db.prepare('SELECT id, kind, user_id, company_id, expires_at, revoked_at FROM sessions WHERE token_hash = ?').get(sha256(token)) as
    | { id: number; kind: 'user' | 'device'; user_id: number | null; company_id: number | null; expires_at: string; revoked_at: string | null }
    | undefined;
  if (!s || s.revoked_at || s.expires_at <= nowIso()) throw new AppError(401, 'UNAUTHENTICATED', 'Oturum geçersiz veya süresi dolmuş');
  if (s.kind === 'user' && s.user_id !== null) return { kind: 'user', userId: s.user_id, sessionId: s.id };
  if (s.kind === 'device' && s.company_id !== null) {
    const c = db.prepare('SELECT deleted_at FROM companies WHERE id = ?').get(s.company_id) as { deleted_at: string | null } | undefined;
    if (!c || c.deleted_at) throw new AppError(401, 'UNAUTHENTICATED', 'Firma etkin değil');
    return { kind: 'device', companyId: s.company_id, sessionId: s.id };
  }
  throw new AppError(401, 'UNAUTHENTICATED', 'Oturum geçersiz');
}

export function requireUser(a: Actor): { userId: number } {
  if (a.kind !== 'user') throw new AppError(403, 'FORBIDDEN', 'Bu işlem büro kullanıcısı gerektirir');
  return { userId: a.userId };
}
export function requireDevice(a: Actor): { companyId: number; sessionId: number } {
  if (a.kind !== 'device') throw new AppError(403, 'FORBIDDEN', 'Bu işlem müşteri cihazı gerektirir');
  return { companyId: a.companyId, sessionId: a.sessionId };
}

export function logout(db: DB, actor: Actor): void {
  db.prepare('UPDATE sessions SET revoked_at = ? WHERE id = ?').run(nowIso(), actor.sessionId);
}

// ---- Davet kodu ----
function codeHash(secret: Buffer, code: string): string {
  return createHmac('sha256', secret).update(code).digest('hex');
}
export function normalizeInviteCode(input: string): string {
  return input.toUpperCase().replace(/[\s-]/g, '').replace(/O/g, '0').replace(/[IL]/g, '1');
}
export function formatInviteCode(code: string): string {
  return `${code.slice(0, 5)}-${code.slice(5)}`;
}

export function createInvite(db: DB, secret: Buffer, userId: number, companyId: number, label: string): { code: string; expiresAt: string } {
  const c = db.prepare('SELECT id FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId);
  if (!c) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  const bytes = randomBytes(INVITE_LEN);
  let code = '';
  for (let i = 0; i < INVITE_LEN; i++) code += ALPHABET[(bytes[i] as number) % 32];
  const expiresAt = iso(Date.now() + INVITE_TTL_MS);
  tx(db, () => {
    db.prepare('INSERT INTO invites (company_id, code_hash, label, created_by, created_at, expires_at) VALUES (?,?,?,?,?,?)').run(
      companyId, codeHash(secret, code), label.slice(0, 80), userId, nowIso(), expiresAt,
    );
    appendAudit(db, companyId, 'INVITE_CREATED', { by: userId, label: label.slice(0, 80) });
  });
  return { code: formatInviteCode(code), expiresAt };
}

export function revokeInvite(db: DB, userId: number, inviteId: number): void {
  tx(db, () => {
    const inv = db.prepare('SELECT company_id, used_at, revoked_at FROM invites WHERE id = ?').get(inviteId) as { company_id: number; used_at: string | null; revoked_at: string | null } | undefined;
    if (!inv) throw new AppError(404, 'NOT_FOUND', 'Davet bulunamadı');
    db.prepare('UPDATE invites SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL').run(nowIso(), inviteId);
    appendAudit(db, inv.company_id, 'INVITE_REVOKED', { by: userId, inviteId });
  });
}

export function redeemInvite(db: DB, secret: Buffer, rawCode: string, label: string, ip: string): { token: string; companyId: number } {
  const buckets = [`redeem:ip:${ip}`];
  assertNotLocked(db, buckets);
  const code = normalizeInviteCode(rawCode);
  const fail = (): never => {
    for (const b of buckets) recordFail(db, b);
    recordFail(db, 'global:redeem');
    throw new AppError(401, 'BAD_INVITE', 'Kod geçersiz, kullanılmış veya süresi dolmuş');
  };
  if (!new RegExp(`^[${ALPHABET}]{${INVITE_LEN}}$`).test(code)) return fail();
  const token = newToken();
  let companyId = 0;
  try {
    tx(db, () => {
      const inv = db.prepare('SELECT id, company_id, expires_at, used_at, revoked_at FROM invites WHERE code_hash = ?').get(codeHash(secret, code)) as
        | { id: number; company_id: number; expires_at: string; used_at: string | null; revoked_at: string | null }
        | undefined;
      if (!inv || inv.used_at || inv.revoked_at || inv.expires_at <= nowIso()) throw new AppError(401, 'BAD_INVITE', 'x');
      const co = db.prepare('SELECT id FROM companies WHERE id = ? AND deleted_at IS NULL').get(inv.company_id);
      if (!co) throw new AppError(401, 'BAD_INVITE', 'x');
      // Atomik tek kullanım
      const upd = db.prepare('UPDATE invites SET used_at = ? WHERE id = ? AND used_at IS NULL AND revoked_at IS NULL').run(nowIso(), inv.id);
      if (Number(upd.changes) !== 1) throw new AppError(401, 'BAD_INVITE', 'x');
      db.prepare('INSERT INTO sessions (token_hash, kind, company_id, label, created_at, expires_at) VALUES (?,?,?,?,?,?)').run(
        sha256(token), 'device', inv.company_id, label.slice(0, 80), nowIso(), iso(Date.now() + SESSION_TTL_MS),
      );
      appendAudit(db, inv.company_id, 'DEVICE_BOUND', { inviteId: inv.id, label: label.slice(0, 80) });
      companyId = inv.company_id;
    });
  } catch (e) {
    if (e instanceof AppError && e.code === 'BAD_INVITE') return fail();
    throw e;
  }
  return { token, companyId };
}

export function revokeDevice(db: DB, userId: number, sessionId: number): void {
  tx(db, () => {
    const s = db.prepare("SELECT company_id FROM sessions WHERE id = ? AND kind = 'device'").get(sessionId) as { company_id: number } | undefined;
    if (!s) throw new AppError(404, 'NOT_FOUND', 'Cihaz bulunamadı');
    db.prepare('UPDATE sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL').run(nowIso(), sessionId);
    appendAudit(db, s.company_id, 'DEVICE_REVOKED', { by: userId, sessionId });
  });
}

// ---- Müşteri hesabı: kullanıcı adı + parola ----
const USERNAME_RE = /^[a-z0-9._-]{3,30}$/;
export const PASSWORD_LEN = 12;

export function generatePassword(): string {
  let p = '';
  for (let i = 0; i < PASSWORD_LEN; i++) p += ALPHABET[randomInt(ALPHABET.length)];
  return p;
}
/** Giriş toleransı: büyük/küçük, tire/boşluk, O→0 I/L→1 (sunucu ve telefon aynı kuralı uygular). */
const normPassword = (s: string): string => normalizeInviteCode(s);
export const formatPassword = (p: string): string => `${p.slice(0, 4)}-${p.slice(4, 8)}-${p.slice(8)}`;

export function createCustomerLogin(db: DB, userId: number, companyId: number, rawUsername: string): { id: number; username: string; password: string } {
  const username = rawUsername.trim().toLowerCase();
  if (!USERNAME_RE.test(username)) throw new AppError(400, 'BAD_USERNAME', 'Kullanıcı adı 3–30 karakter olmalı (a-z, 0-9, nokta, alt çizgi, tire)');
  const password = generatePassword();
  const { salt, hash } = hashPassword(password);
  let id = 0;
  tx(db, () => {
    const co = db.prepare('SELECT id FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId);
    if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    if (db.prepare('SELECT 1 FROM customer_logins WHERE username = ?').get(username)) throw new AppError(409, 'USERNAME_TAKEN', 'Bu kullanıcı adı kullanılıyor');
    id = Number(db.prepare('INSERT INTO customer_logins (company_id, username, pw_salt, pw_hash, created_by, created_at) VALUES (?,?,?,?,?,?)').run(companyId, username, salt, hash, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'CUSTOMER_LOGIN_CREATED', { loginId: id, username, by: userId });
  });
  return { id, username, password: formatPassword(password) };
}

function loginRow(db: DB, id: number): { id: number; company_id: number; username: string } {
  const r = db.prepare('SELECT id, company_id, username FROM customer_logins WHERE id = ?').get(id) as { id: number; company_id: number; username: string } | undefined;
  if (!r) throw new AppError(404, 'NOT_FOUND', 'Hesap bulunamadı');
  return r;
}
function revokeLoginSessions(db: DB, loginId: number): void {
  db.prepare('UPDATE sessions SET revoked_at = ? WHERE login_id = ? AND revoked_at IS NULL').run(nowIso(), loginId);
}

export function resetCustomerPassword(db: DB, userId: number, loginId: number): { password: string } {
  const password = generatePassword();
  const { salt, hash } = hashPassword(password);
  tx(db, () => {
    const r = loginRow(db, loginId);
    db.prepare('UPDATE customer_logins SET pw_salt = ?, pw_hash = ? WHERE id = ?').run(salt, hash, loginId);
    revokeLoginSessions(db, loginId);
    db.prepare('UPDATE login_attempts SET bucket = \'eski:\' || bucket WHERE bucket >= ? AND bucket < ?').run(`dlogin:u:${r.username}|`, `dlogin:u:${r.username}}`); // yeni parola beklemeden denenebilsin
    appendAudit(db, r.company_id, 'CUSTOMER_PASSWORD_RESET', { loginId, by: userId });
  });
  return { password: formatPassword(password) };
}

export function setCustomerLoginDisabled(db: DB, userId: number, loginId: number, disabled: boolean): void {
  tx(db, () => {
    const r = loginRow(db, loginId);
    db.prepare('UPDATE customer_logins SET disabled_at = ? WHERE id = ?').run(disabled ? nowIso() : null, loginId);
    if (disabled) revokeLoginSessions(db, loginId);
    appendAudit(db, r.company_id, disabled ? 'CUSTOMER_LOGIN_DISABLED' : 'CUSTOMER_LOGIN_ENABLED', { loginId, by: userId });
  });
}

export function listCustomerLogins(db: DB, companyId: number): unknown[] {
  return db.prepare('SELECT id, username, created_at AS createdAt, disabled_at AS disabledAt, can_finance AS finance FROM customer_logins WHERE company_id = ? ORDER BY id DESC LIMIT 100').all(companyId);
}

export function deviceLogin(db: DB, rawUsername: string, rawPassword: string, label: string, ip: string): { token: string; companyId: number } {
  const username = rawUsername.trim().toLowerCase().slice(0, 60);
  const from = ipKey(ip); const own = `dlogin:u:${username}|${from}`; const buckets = [own, `dlogin:ip:${from}`];
  assertFree(db, [[own, MAX_FAILS], [`dlogin:ip:${from}`, IP_MAX_FAILS]]); // hesap geneli sınır yok: parola 60 bit rastgele, sınır yalnız müşteriyi dışarıda bırakırdı
  const u = db.prepare('SELECT l.id, l.company_id, l.pw_salt, l.pw_hash, l.disabled_at, c.deleted_at AS cdel FROM customer_logins l JOIN companies c ON c.id = l.company_id WHERE l.username = ?').get(username) as
    | { id: number; company_id: number; pw_salt: string; pw_hash: string; disabled_at: string | null; cdel: string | null }
    | undefined;
  const calc = hashPassword(normPassword(rawPassword), u?.pw_salt ?? '00'.repeat(16)).hash;
  const good = u !== undefined && timingSafeEqual(Buffer.from(calc, 'hex'), Buffer.from(u.pw_hash, 'hex')) && !u.disabled_at && !u.cdel;
  if (!good || !u) {
    for (const b of buckets) recordFail(db, b);
    throw new AppError(401, 'BAD_CREDENTIALS', 'Kullanıcı adı veya parola hatalı');
  }
  clearFails(db, own);
  const token = newToken();
  tx(db, () => {
    db.prepare('INSERT INTO sessions (token_hash, kind, company_id, login_id, label, created_at, expires_at) VALUES (?,?,?,?,?,?,?)').run(
      sha256(token), 'device', u.company_id, u.id, label.slice(0, 80), nowIso(), iso(Date.now() + SESSION_TTL_MS),
    );
    appendAudit(db, u.company_id, 'DEVICE_BOUND', { loginId: u.id, label: label.slice(0, 80) });
  });
  return { token, companyId: u.company_id };
}
