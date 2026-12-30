// Büro hesabı güvenliği: iki adımlı doğrulama, parola değiştirme/sıfırlama, oturumlar (docs/GUVENLIK_YEDEK_KDV_V1.md §2D).
import { AD } from '../core/ad.ts';
import { createHash, randomBytes, randomInt } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { base32, matchTotp } from '../core/totp.ts';
import { deriveKey, open, seal } from '../core/seal.ts';
import { appendAudit } from './audit.ts';
import { checkUserPassword, hashPassword } from './auth.ts';

/** Büro düzeyi olayların denetim zinciri (firma kimlikleri 1'den başlar). */
export const OFFICE_CHAIN = 0;
const RECOVERY_ALPHABET = '23456789ABCDEFGHJKMNPQRSTVWXYZ';
const MIN_PASSWORD = 12;

interface MfaRow { mfa_secret: string | null; mfa_enabled: number; mfa_last_step: number; email: string }
const row = (db: DB, userId: number): MfaRow => {
  const r = db.prepare('SELECT mfa_secret, mfa_enabled, mfa_last_step, email FROM users WHERE id = ?').get(userId) as MfaRow | undefined;
  if (!r) throw new AppError(404, 'NOT_FOUND', 'Kullanıcı bulunamadı');
  return r;
};
const aad = (userId: number): string => `mfa:${userId}`;
const recHash = (userId: number, code: string): string => createHash('sha256').update(`${userId}:${code.toUpperCase().replace(/[^0-9A-Z]/g, '')}`).digest('hex');

function readSecret(secret: Buffer, userId: number, r: MfaRow): Buffer {
  try {
    return open(deriveKey(secret, 'mfa'), Buffer.from(r.mfa_secret ?? '', 'base64'), aad(userId));
  } catch {
    throw new AppError(500, 'MFA_KEY', 'İki adımlı giriş anahtarı okunamadı; parola sıfırlama gerekir'); // güvenli taraf: giriş yok
  }
}

export function mfaEnabled(db: DB, userId: number): boolean {
  return row(db, userId).mfa_enabled === 1;
}

/** Kodu doğrular ve TÜKETİR (TOTP adımı veya kurtarma kodu bir daha geçmez). */
export function consumeCode(db: DB, secret: Buffer, userId: number, raw: string, now = Date.now()): boolean {
  const r = row(db, userId);
  const code = raw.replace(/\s/g, '');
  if (/^\d{6}$/.test(code)) {
    const step = matchTotp(readSecret(secret, userId, r), code, now, r.mfa_last_step);
    if (step === null) return false;
    return Number(db.prepare('UPDATE users SET mfa_last_step = ? WHERE id = ? AND mfa_last_step < ?').run(step, userId, step).changes) === 1;
  }
  const u = db.prepare('UPDATE mfa_recovery SET used_at = ? WHERE user_id = ? AND code_hash = ? AND used_at IS NULL').run(nowIso(), userId, recHash(userId, code));
  return Number(u.changes) === 1;
}

export function startMfa(db: DB, secret: Buffer, userId: number, password: string): { secret: string; uri: string } {
  checkUserPassword(db, userId, password);
  const r = row(db, userId);
  if (r.mfa_enabled) throw new AppError(409, 'MFA_ON', 'İki adımlı giriş zaten açık');
  const s = randomBytes(20);
  db.prepare('UPDATE users SET mfa_secret = ?, mfa_last_step = 0 WHERE id = ? AND mfa_enabled = 0').run(seal(deriveKey(secret, 'mfa'), s, aad(userId)).toString('base64'), userId);
  const b = base32(s);
  return { secret: b, uri: `otpauth://totp/${encodeURIComponent(AD)}:${encodeURIComponent(r.email)}?secret=${b}&issuer=${encodeURIComponent(AD)}` };
}

export function confirmMfa(db: DB, secret: Buffer, userId: number, code: string, now = Date.now()): { recoveryCodes: string[] } {
  return tx(db, () => {
    const r = row(db, userId);
    if (r.mfa_enabled) throw new AppError(409, 'MFA_ON', 'İki adımlı giriş zaten açık');
    if (!r.mfa_secret) throw new AppError(409, 'MFA_NOT_STARTED', 'Önce kurulumu başlatın');
    if (!/^\s*\d{3}\s?\d{3}\s*$/.test(code) || !consumeCode(db, secret, userId, code, now)) throw new AppError(422, 'BAD_CODE', 'Kod yanlış; telefonun saatini kontrol edip yeni kodu girin');
    db.prepare('UPDATE users SET mfa_enabled = 1 WHERE id = ?').run(userId);
    db.prepare('UPDATE mfa_recovery SET used_at = ? WHERE user_id = ? AND used_at IS NULL').run(nowIso(), userId);
    const codes = Array.from({ length: 8 }, () => Array.from({ length: 10 }, () => RECOVERY_ALPHABET[randomInt(RECOVERY_ALPHABET.length)]).join(''));
    const ins = db.prepare('INSERT INTO mfa_recovery (user_id, code_hash, created_at) VALUES (?,?,?)');
    for (const c of codes) ins.run(userId, recHash(userId, c), nowIso());
    appendAudit(db, OFFICE_CHAIN, 'MFA_ENABLED', { userId });
    return { recoveryCodes: codes.map((c) => `${c.slice(0, 5)}-${c.slice(5)}`) };
  });
}

export function disableMfa(db: DB, secret: Buffer, userId: number, password: string, code: string): void {
  checkUserPassword(db, userId, password);
  if (!mfaEnabled(db, userId)) throw new AppError(409, 'MFA_OFF', 'İki adımlı giriş zaten kapalı');
  if (!consumeCode(db, secret, userId, code)) throw new AppError(422, 'BAD_CODE', 'Kod yanlış');
  tx(db, () => {
    db.prepare('UPDATE users SET mfa_enabled = 0, mfa_secret = NULL, mfa_last_step = 0 WHERE id = ?').run(userId);
    appendAudit(db, OFFICE_CHAIN, 'MFA_DISABLED', { userId });
  });
}

function setPassword(db: DB, userId: number, password: string): void {
  if (password.length < MIN_PASSWORD || password.length > 200) throw new AppError(400, 'WEAK_PASSWORD', `Parola en az ${MIN_PASSWORD} karakter olmalı`);
  const { salt, hash } = hashPassword(password);
  db.prepare('UPDATE users SET pw_salt = ?, pw_hash = ?, must_change_pw = 0 WHERE id = ?').run(salt, hash, userId);
}

export function changePassword(db: DB, userId: number, sessionId: number, current: string, next: string): void {
  checkUserPassword(db, userId, current);
  if (current === next) throw new AppError(400, 'SAME_PASSWORD', 'Yeni parola eskisinden farklı olmalı');
  tx(db, () => {
    setPassword(db, userId, next);
    db.prepare("UPDATE sessions SET revoked_at = ? WHERE kind = 'user' AND user_id = ? AND id <> ? AND revoked_at IS NULL").run(nowIso(), userId, sessionId);
    appendAudit(db, OFFICE_CHAIN, 'PASSWORD_CHANGED', { userId });
  });
}

/** Giriş e-postası. Oturumlar sürer; yeni e-posta hemen geçerlidir. */
export function changeEmail(db: DB, userId: number, password: string, raw: string): string {
  const email = raw.trim().toLowerCase();
  if (email.length > 200 || !/^[^@\s|]+@[^@\s|]+\.[^@\s|]+$/.test(email)) throw new AppError(400, 'BAD_EMAIL', 'Geçersiz e-posta');
  checkUserPassword(db, userId, password);
  return tx(db, () => {
    if (db.prepare('SELECT 1 FROM users WHERE email = ? AND id <> ?').get(email, userId)) throw new AppError(409, 'EMAIL_TAKEN', 'Bu e-posta kullanılıyor');
    db.prepare('UPDATE users SET email = ? WHERE id = ?').run(email, userId);
    appendAudit(db, OFFICE_CHAIN, 'EMAIL_CHANGED', { userId });
    return email;
  });
}
export const userEmail = (db: DB, userId: number): string => row(db, userId).email;

/** Yalnız bilgisayar başında (scripts/parola-sifirla.mjs). İki adımı kapatır, bütün büro oturumlarını iptal eder. */
export function resetPasswordLocally(db: DB, password: string): string {
  return tx(db, () => {
    const u = db.prepare("SELECT id, email FROM users WHERE role = 'owner' AND disabled_at IS NULL ORDER BY id LIMIT 1").get() as { id: number; email: string } | undefined;
    if (!u) throw new AppError(404, 'NOT_FOUND', 'Açık yönetici hesabı yok');
    setPassword(db, u.id, password);
    db.prepare('UPDATE users SET mfa_enabled = 0, mfa_secret = NULL, mfa_last_step = 0 WHERE id = ?').run(u.id);
    db.prepare("UPDATE sessions SET revoked_at = ? WHERE kind = 'user' AND user_id = ? AND revoked_at IS NULL").run(nowIso(), u.id);
    appendAudit(db, OFFICE_CHAIN, 'PASSWORD_RESET_LOCAL', { userId: u.id });
    return u.email;
  });
}

export function listUserSessions(db: DB, userId: number, currentId: number): unknown[] {
  const rows = db.prepare("SELECT id, created_at AS createdAt, expires_at AS expiresAt FROM sessions WHERE kind = 'user' AND user_id = ? AND revoked_at IS NULL AND expires_at > ? ORDER BY id DESC LIMIT 50").all(userId, nowIso()) as Array<{ id: number }>;
  return rows.map((r) => ({ ...r, current: r.id === currentId }));
}
export function revokeOtherSessions(db: DB, userId: number, currentId: number): number {
  return tx(db, () => {
    const n = Number(db.prepare("UPDATE sessions SET revoked_at = ? WHERE kind = 'user' AND user_id = ? AND id <> ? AND revoked_at IS NULL").run(nowIso(), userId, currentId).changes);
    if (n > 0) appendAudit(db, OFFICE_CHAIN, 'SESSIONS_REVOKED', { userId, count: n });
    return n;
  });
}
