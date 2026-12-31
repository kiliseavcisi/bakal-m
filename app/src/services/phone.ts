// Müşterinin telefonuna yazılacak adres (docs/GIRIS_VE_PROVA_V7.md §2C).
import { networkInterfaces } from 'node:os';
import type { DB } from '../db/db.ts';
import { AppError, tx } from '../db/db.ts';
import { appendAudit } from './audit.ts';
import { OFFICE_CHAIN } from './mfa.ts';

const PRIVATE = /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/;
/** İnternette yalnız https; http yalnız özel ağ adresinde. Yol olarak yalnız /m kabul edilir ve atılır. */
export function cleanPhoneAddress(raw: string): string {
  const bad = (): never => { throw new AppError(422, 'BAD_ADDRESS', 'Adres geçersiz. Örnek: https://defteri.ornek.com ya da 192.168.1.20:3000'); };
  const s = raw.trim(); if (!s || s.length > 200 || /[\s\\]/.test(s)) return bad();
  const hasScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(s); let u: URL;
  try { u = new URL(hasScheme ? s : `http://${s}`); } catch { return bad(); }
  if (!['http:', 'https:'].includes(u.protocol) || u.username || u.password || u.search || u.hash || !/^\/(m\/?)?$/.test(u.pathname)) return bad();
  const v4 = /^\d+(\.\d+){3}$/.test(u.hostname); if (!v4 && !/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(u.hostname)) return bad();
  if (v4 && PRIVATE.test(u.hostname)) return `${u.protocol}//${u.host}`;
  if (u.protocol === 'http:' && hasScheme) throw new AppError(422, 'BAD_ADDRESS', 'İnternetteki adres https ile başlamalı, yoksa parola açık gider');
  return `https://${u.host}`;
}
export function phoneAddress(db: DB): string { return (db.prepare("SELECT value FROM settings WHERE key = 'phone_address'").get() as { value: string } | undefined)?.value ?? ''; }
export function setPhoneAddress(db: DB, userId: number, raw: string): string {
  const v = raw.trim() === '' ? '' : cleanPhoneAddress(raw);
  tx(db, () => { db.prepare("INSERT INTO settings (key, value) VALUES ('phone_address', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value").run(v); appendAudit(db, OFFICE_CHAIN, 'PHONE_ADDRESS', { userId, address: v }); });
  return v;
}
/** Büro içi Wi-Fi adresleri; yalnız masaüstü programında (ağdan telefon kabul ederken) anlamlıdır. */
export function lanAddresses(port: number): string[] {
  return Object.values(networkInterfaces()).flatMap((l) => l ?? []).filter((a) => a.family === 'IPv4' && !a.internal && PRIVATE.test(a.address)).map((a) => `http://${a.address}:${port}`);
}
