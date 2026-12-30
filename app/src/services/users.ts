// Büro kullanıcıları, yetki kapısı ve ağ izni (docs/KULLANICILAR_V8.md §2). Belirsizlikte kapalı.
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { ROLE_PERMS, isRole, routeRule } from '../core/yetki.ts';
import type { Perm, Role } from '../core/yetki.ts';
import { appendAudit } from './audit.ts';
import { checkUserPassword, formatPassword, generatePassword, hashPassword } from './auth.ts';
import { OFFICE_CHAIN } from './mfa.ts';

/** Bir isteğin yetkisi; her istekte veritabanından yeniden okunur. companies: null = bütün firmalar. */
export interface Access { userId: number; name: string; role: Role | null; perms: ReadonlySet<Perm>; companies: ReadonlySet<number> | null; mustChange: boolean }
interface Row { id: number; name: string; role: string; all_companies: number; disabled_at: string | null; must_change_pw: number }

export function accessOf(db: DB, userId: number): Access {
  const u = db.prepare('SELECT id, name, role, all_companies, disabled_at, must_change_pw FROM users WHERE id = ?').get(userId) as unknown as Row | undefined;
  if (!u || u.disabled_at !== null) throw new AppError(401, 'UNAUTHENTICATED', 'Oturum geçersiz veya süresi dolmuş');
  const role = isRole(u.role) ? u.role : null;
  const all = role === 'owner' || (role !== null && u.all_companies === 1);
  const companies = all ? null : new Set((db.prepare('SELECT company_id AS id FROM user_companies WHERE user_id = ? AND active = 1').all(userId) as Array<{ id: number }>).map((x) => x.id));
  return { userId, name: u.name, role, perms: new Set(role ? ROLE_PERMS[role] : []), companies, mustChange: u.must_change_pw === 1 };
}
export const canSee = (a: Access, companyId: number): boolean => a.companies === null || a.companies.has(companyId);
const hidden = (): AppError => new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
export function assertCompany(a: Access, companyId: number): void { if (!canSee(a, companyId)) throw hidden(); }
/** Sorguya eklenecek firma süzgeci. Yalnız veritabanından gelen tam sayılar yazılır. */
export const companyFilter = (a: Access | undefined, column: string): string => (!a || a.companies === null ? '1=1' : `${column} IN (${[...a.companies].filter((x) => Number.isSafeInteger(x)).join(',') || 'NULL'})`);

const OWNER_OF = { invite: 'SELECT company_id AS c FROM invites WHERE id = ?', device: "SELECT company_id AS c FROM sessions WHERE id = ? AND kind = 'device'", login: 'SELECT company_id AS c FROM customer_logins WHERE id = ?' } as const;

/** Yönlendiricideki tek yetki kapısı; gövde okunmadan önce çağrılır. local: istek programın kurulu olduğu bilgisayardan (ya da HTTPS sunucuda). */
export function authorize(db: DB, userId: number, method: string, path: string, params: string[], local: boolean): Access {
  const a = accessOf(db, userId), rule = routeRule(method, path);
  if (!rule) { console.error(`[yetki] listede olmayan uç kapalı: ${method} ${path}`); throw new AppError(403, 'ROUTE_CLOSED', 'Bu işlem için yetki tanımlı değil'); }
  if (a.mustChange && rule.perm !== 'self') throw new AppError(403, 'PASSWORD_CHANGE_REQUIRED', 'Önce yeni parolanızı belirleyin');
  if (!a.perms.has(rule.perm)) throw new AppError(403, 'NO_PERMISSION', 'Bu işlem için yetkiniz yok. Büro yöneticinize başvurun.');
  if (rule.perm === 'office' && !local) throw new AppError(403, 'OFFICE_LOCAL_ONLY', 'Bu işlem yalnız programın kurulu olduğu bilgisayardan yapılır');
  if (rule.scope === 'all' && a.companies !== null) throw new AppError(403, 'NO_PERMISSION', 'Bu işlem bütün firmalara yetkili kullanıcı gerektirir');
  if (rule.scope === 'path') assertCompany(a, Number(params[0]));
  if ((rule.scope === 'invite' || rule.scope === 'device' || rule.scope === 'login') && a.companies !== null) {
    const r = db.prepare(OWNER_OF[rule.scope]).get(Number(params[0])) as { c: number } | undefined;
    if (!r || !a.companies.has(r.c)) throw new AppError(404, 'NOT_FOUND', 'Kayıt bulunamadı');
  }
  return a;
}

// ---- Kullanıcı yönetimi ----
export const MAX_USERS = 100;
export interface UserInput { name: string; role: string; all: boolean; companyIds: unknown }
export interface UserView { id: number; email: string; name: string; role: string; all: boolean; companyIds: number[]; disabled: boolean; mfa: boolean; mustChange: boolean; lastLogin: string | null; rev: string }

const revOf = (u: { name: string; role: string; all: boolean; companyIds: number[]; disabled: boolean }): string => JSON.stringify([u.name, u.role, u.all, u.companyIds, u.disabled]);
export function listUsers(db: DB): UserView[] {
  const co = db.prepare('SELECT x.company_id AS id FROM user_companies x JOIN companies c ON c.id = x.company_id AND c.deleted_at IS NULL WHERE x.user_id = ? AND x.active = 1 ORDER BY x.company_id');
  return (db.prepare("SELECT id, email, name, role, all_companies, disabled_at, mfa_enabled, must_change_pw, (SELECT MAX(created_at) FROM sessions s WHERE s.kind = 'user' AND s.user_id = users.id) AS last FROM users ORDER BY disabled_at IS NOT NULL, id").all() as unknown as Array<Row & { email: string; mfa_enabled: number; last: string | null }>).map((u) => {
    const v = { id: u.id, email: u.email, name: u.name, role: u.role, all: u.role === 'owner' || u.all_companies === 1, companyIds: (co.all(u.id) as Array<{ id: number }>).map((x) => x.id), disabled: u.disabled_at !== null, mfa: u.mfa_enabled === 1, mustChange: u.must_change_pw === 1, lastLogin: u.last };
    return { ...v, rev: revOf(v) };
  });
}
/** İstek gövdesi beklenirken yetki değişmiş olabilir: yapan hâlâ açık yönetici mi? İşlem içinde çağrılır. */
function assertOwner(db: DB, by: number): void { if (accessOf(db, by).role !== 'owner') throw new AppError(403, 'NO_PERMISSION', 'Bu işlem için yetkiniz yok. Büro yöneticinize başvurun.'); }
function target(db: DB, by: number, id: number): UserView {
  assertOwner(db, by); const u = listUsers(db).find((x) => x.id === id); if (!u) throw new AppError(404, 'NOT_FOUND', 'Kullanıcı bulunamadı');
  if (id === by) throw new AppError(409, 'OWN_ACCOUNT', 'Kendi hesabınızın yetkisini değiştiremez, kapatamaz ya da parolasını buradan yenileyemezsiniz');
  return u;
}
function clean(db: DB, i: UserInput): { name: string; role: Role; all: boolean; ids: number[] } {
  const name = i.name.trim(); if (name.length < 2 || name.length > 80 || /[\p{Cc}]/u.test(name)) throw new AppError(422, 'BAD_NAME', 'Ad 2-80 karakter olmalı');
  if (!isRole(i.role)) throw new AppError(422, 'BAD_ROLE', 'Yetki türü geçersiz');
  const all = i.role === 'owner' || i.all; if (all) return { name, role: i.role, all, ids: [] };
  if (!Array.isArray(i.companyIds) || i.companyIds.length > 5000 || !i.companyIds.every((x) => Number.isSafeInteger(x) && x > 0)) throw new AppError(422, 'BAD_COMPANIES', 'Firma listesi geçersiz');
  const ids = [...new Set(i.companyIds as number[])].sort((a, b) => a - b); if (!ids.length) throw new AppError(422, 'NO_COMPANY', 'En az bir firma seçin');
  const q = db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL'); if (!ids.every((x) => q.get(x))) throw hidden();
  return { name, role: i.role, all, ids };
}
function putCompanies(db: DB, by: number, id: number, ids: number[]): void {
  db.prepare('UPDATE user_companies SET active = 0, updated_by = ?, updated_at = ? WHERE user_id = ? AND active = 1').run(by, nowIso(), id); // satır silinmez
  const ins = db.prepare('INSERT INTO user_companies (user_id, company_id, active, updated_by, updated_at) VALUES (?,?,1,?,?) ON CONFLICT(user_id, company_id) DO UPDATE SET active = 1, updated_by = excluded.updated_by, updated_at = excluded.updated_at'); for (const c of ids) ins.run(id, c, by, nowIso());
}
const endSessions = (db: DB, id: number): void => { db.prepare("UPDATE sessions SET revoked_at = ? WHERE kind = 'user' AND user_id = ? AND revoked_at IS NULL").run(nowIso(), id); };

export function addUser(db: DB, by: number, password: string, rawEmail: string, i: UserInput): { id: number; email: string; password: string } {
  const email = rawEmail.trim().toLowerCase(); if (email.length > 200 || !/^[^@\s|]+@[^@\s|]+\.[^@\s|]+$/.test(email)) throw new AppError(400, 'BAD_EMAIL', 'Geçersiz e-posta');
  checkUserPassword(db, by, password); const temp = formatPassword(generatePassword()); const { salt, hash } = hashPassword(temp);
  return tx(db, () => {
    assertOwner(db, by); const c = clean(db, i);
    if (db.prepare('SELECT 1 FROM users WHERE email = ?').get(email)) throw new AppError(409, 'EMAIL_TAKEN', 'Bu e-posta kullanılıyor');
    if ((db.prepare('SELECT COUNT(*) AS n FROM users').get() as { n: number }).n >= MAX_USERS) throw new AppError(409, 'TOO_MANY_USERS', `En fazla ${MAX_USERS} kullanıcı eklenebilir`);
    const id = Number(db.prepare('INSERT INTO users (email, name, pw_salt, pw_hash, created_at, role, all_companies, must_change_pw) VALUES (?,?,?,?,?,?,?,1)').run(email, c.name, salt, hash, nowIso(), c.role, c.all ? 1 : 0).lastInsertRowid);
    putCompanies(db, by, id, c.ids); appendAudit(db, OFFICE_CHAIN, 'USER_ADDED', { by, userId: id, role: c.role, all: c.all, companyIds: c.ids });
    return { id, email, password: temp };
  });
}
export function updateUser(db: DB, by: number, password: string, id: number, i: UserInput, rev: string): void {
  checkUserPassword(db, by, password);
  tx(db, () => {
    const u = target(db, by, id); if (u.rev !== rev) throw new AppError(409, 'CHANGED', 'Bu kullanıcı arada değiştirilmiş. Sayfayı yenileyip yeniden deneyin.');
    const c = clean(db, i); db.prepare('UPDATE users SET name = ?, role = ?, all_companies = ? WHERE id = ?').run(c.name, c.role, c.all ? 1 : 0, id);
    putCompanies(db, by, id, c.ids); appendAudit(db, OFFICE_CHAIN, 'USER_CHANGED', { by, userId: id, role: c.role, all: c.all, companyIds: c.ids, was: { role: u.role, all: u.all, companyIds: u.companyIds } });
  });
}
/** Kapatmak parola istemez (güvenli yön); yeniden açmak ister. */
export function setUserDisabled(db: DB, by: number, id: number, disabled: boolean, password: string): void {
  if (!disabled) checkUserPassword(db, by, password);
  tx(db, () => {
    const u = target(db, by, id); if (u.disabled === disabled) return;
    db.prepare('UPDATE users SET disabled_at = ? WHERE id = ?').run(disabled ? nowIso() : null, id); if (disabled) endSessions(db, id);
    appendAudit(db, OFFICE_CHAIN, disabled ? 'USER_DISABLED' : 'USER_ENABLED', { by, userId: id });
  });
}
export function resetUserPassword(db: DB, by: number, password: string, id: number): { email: string; password: string } {
  checkUserPassword(db, by, password); const temp = formatPassword(generatePassword()); const { salt, hash } = hashPassword(temp);
  return tx(db, () => {
    const u = target(db, by, id);
    db.prepare('UPDATE users SET pw_salt = ?, pw_hash = ?, must_change_pw = 1, mfa_enabled = 0, mfa_secret = NULL, mfa_last_step = 0 WHERE id = ?').run(salt, hash, id); endSessions(db, id);
    db.prepare("UPDATE login_attempts SET bucket = 'eski:' || bucket WHERE (bucket >= ? AND bucket < ?) OR bucket IN (?,?,?)").run(`login:u:${u.email}|`, `login:u:${u.email}}`, `login:acct:${u.email}`, `reauth:${id}`, `mfa:${id}`);
    appendAudit(db, OFFICE_CHAIN, 'USER_PASSWORD_RESET', { by, userId: id }); return { email: u.email, password: temp };
  });
}

// ---- Bürodaki diğer bilgisayarlar ----
export function lanPanel(db: DB): boolean { try { return (db.prepare("SELECT value FROM settings WHERE key = 'lan_panel'").get() as { value: string } | undefined)?.value === '1'; } catch { return false; } }
export function setLanPanel(db: DB, by: number, on: boolean, password: string): void {
  if (on) checkUserPassword(db, by, password);
  tx(db, () => { assertOwner(db, by); db.prepare("INSERT INTO settings (key, value) VALUES ('lan_panel', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value").run(on ? '1' : '0'); appendAudit(db, OFFICE_CHAIN, 'LAN_PANEL', { by, on }); });
}
