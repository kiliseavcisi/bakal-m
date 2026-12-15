import { createHash, createHmac, randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { appendAudit } from './audit.ts';

export type Actor =
  | { kind: 'user'; userId: number; sessionId: number }
  | { kind: 'device'; companyId: number; sessionId: number };

const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'; // Crockford base32
export const INVITE_LEN = 10;
export const MAX_FAILS = 5;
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
  const r = db.prepare('INSERT INTO users (email, name, pw_salt, pw_hash, created_at) VALUES (?,?,?,?,?)').run(email.toLowerCase(), name, salt, hash, nowIso());
  return Number(r.lastInsertRowid);
}

function recordFail(db: DB, bucket: string): void {
  db.prepare('INSERT INTO login_attempts (bucket, at) VALUES (?,?)').run(bucket, nowIso());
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

function newToken(): string {
  return randomBytes(32).toString('base64url');
}

export function login(db: DB, email: string, password: string, ip: string): { token: string; expiresAt: string } {
  const buckets = [`login:ip:${ip}`, `login:email:${email.toLowerCase()}`];
  for (const b of buckets) if (countFails(db, b, FAIL_WINDOW_MS) >= MAX_FAILS) throw new AppError(429, 'LOCKED', 'Çok fazla başarısız deneme');
  const u = db.prepare('SELECT id, pw_salt, pw_hash FROM users WHERE email = ?').get(email.toLowerCase()) as { id: number; pw_salt: string; pw_hash: string } | undefined;
  // Kullanıcı yoksa da aynı maliyetle hash hesapla (zamanlama farkı azaltma)
  const calc = hashPassword(password, u?.pw_salt ?? '00'.repeat(16)).hash;
  const good = u !== undefined && timingSafeEqual(Buffer.from(calc, 'hex'), Buffer.from(u.pw_hash, 'hex'));
  if (!good) {
    for (const b of buckets) recordFail(db, b);
    throw new AppError(401, 'BAD_CREDENTIALS', 'E-posta veya parola hatalı');
  }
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
