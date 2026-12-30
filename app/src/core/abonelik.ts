// Abonelik kodu: biçim, imza, müşteri numarası, gün hesabı. Saf işlevler (docs/ABONELIK_V7.md §2).
import { createHash, createPublicKey, randomBytes, sign, verify } from 'node:crypto';
import type { KeyObject } from 'node:crypto';
import { isValidDate } from './dates.ts';

export interface Licence { v: 1; id: string; office: string; from: string; until: string; issued: string }
const PREFIX = 'DFT1';
const ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'; // I, L, O, U yok: okurken karışmasın
const DAY = 86_400_000;
export const MAX_DAYS = 3 * 366 + 31;

const check = (body: string): string => ABC[(createHash('sha256').update(`dft:${body}`).digest()[0] as number) % 32] as string;
const group = (s: string): string => `DFT-${s.slice(0, 4)}-${s.slice(4, 8)}-${s.slice(8)}`;
export function newOfficeNo(): string {
  const body = [...randomBytes(11)].map((b) => ABC[b % 32]).join('');
  return group(body + check(body));
}
/** Elle yazılan numarayı düzeltir (küçük harf, boşluk, O→0, I/L→1); sağlaması tutmuyorsa null. */
export function parseOfficeNo(s: string): string | null {
  const t = s.toUpperCase().replace(/[\s-]/g, '');
  if (!t.startsWith('DFT')) return null;
  const b = t.slice(3).replace(/O/g, '0').replace(/[IL]/g, '1');
  return b.length === 12 && [...b].every((c) => ABC.includes(c)) && check(b.slice(0, 11)) === b[11] ? group(b) : null;
}

const ms = (d: string): number => Date.parse(`${d}T00:00:00Z`);
export const addDays = (d: string, n: number): string => new Date(ms(d) + n * DAY).toISOString().slice(0, 10);
export const dayDiff = (a: string, b: string): number => Math.round((ms(b) - ms(a)) / DAY);
/** Başlangıç + n yıl, son gün dahil: 2027-01-10 → 2028-01-09 */
export function lastDayOf(from: string, years: number): string {
  const [y, m, d] = from.split('-').map(Number) as [number, number, number];
  return new Date(Date.UTC(y + years, m - 1, d) - DAY).toISOString().slice(0, 10);
}

/** Açık anahtar metni bozuksa hata verir (çağıran salt okunura düşer). */
export function publicKey(b64: string): KeyObject {
  if (!/^[A-Za-z0-9_-]{43}$/.test(b64)) throw new Error('abonelik açık anahtarı bozuk');
  return createPublicKey({ key: { kty: 'OKP', crv: 'Ed25519', x: b64 }, format: 'jwk' });
}
export function licenceProblem(l: Licence): string | null {
  if (l.v !== 1 || !/^[0-9a-f]{16}$/.test(l.id) || parseOfficeNo(String(l.office)) !== l.office) return 'Abonelik kodunun içeriği geçersiz';
  if (![l.from, l.until, l.issued].every((d) => typeof d === 'string' && isValidDate(d))) return 'Abonelik kodunun tarihi geçersiz';
  const n = dayDiff(l.from, l.until);
  return n < 0 || n > MAX_DAYS ? 'Abonelik kodunun süresi geçersiz' : null;
}
export function signLicence(priv: KeyObject, l: Licence): string {
  const p = licenceProblem(l);
  if (p) throw new Error(p);
  const head = `${PREFIX}.${Buffer.from(JSON.stringify(l)).toString('base64url')}`;
  return `${head}.${sign(null, Buffer.from(head), priv).toString('base64url')}`;
}
/** Kod → içerik. İmza açık anahtarlardan birine uymazsa null. */
export function readLicence(keys: KeyObject[], code: string): Licence | null {
  const t = code.replace(/\s+/g, '');
  const m = /^(DFT1\.([A-Za-z0-9_-]{20,600}))\.([A-Za-z0-9_-]{86})$/.exec(t);
  if (!m) return null;
  const sig = Buffer.from(m[3] as string, 'base64url');
  if (!keys.some((k) => verify(null, Buffer.from(m[1] as string), k, sig))) return null;
  try {
    const l = JSON.parse(Buffer.from(m[2] as string, 'base64url').toString('utf8')) as Licence;
    return licenceProblem(l) ? null : l;
  } catch { return null; }
}
/** `day` gününü kapsayan, bitişik ve çakışan dönemlerle uzatılmış son gün; kapsam yoksa null. */
export function coveredUntil(ls: ReadonlyArray<Pick<Licence, 'from' | 'until'>>, day: string): string | null {
  let end: string | null = null;
  for (const l of [...ls].sort((a, b) => a.from.localeCompare(b.from))) {
    if (end === null) { if (l.from <= day && l.until >= day) end = l.until; }
    else if (l.from <= addDays(end, 1) && l.until > end) end = l.until;
  }
  return end;
}
