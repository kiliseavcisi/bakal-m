// Panel hesapları: sunucuda durur (settings tablosu, "users" satırı). Şifre PBKDF2 ile özetlenir, oturum imzalı anahtarla taşınır.
export type Role = "owner" | "manager" | "orders" | "catalog" | "viewer";
export type User = { u: string; name: string; role: Role; salt: string; h: string; active: boolean; mustChange?: boolean; at: number; last?: number };
export const ROLES: Role[] = ["owner", "manager", "orders", "catalog", "viewer"];

const enc = new TextEncoder();
const hex = (b: ArrayBuffer | Uint8Array) => [...new Uint8Array(b as ArrayBuffer)].map((x) => x.toString(16).padStart(2, "0")).join("");
export const okName = (u: unknown): u is string => typeof u === "string" && /^[a-z0-9._-]{3,30}$/.test(u);
export const okPass = (p: unknown): p is string => typeof p === "string" && p.length >= 8 && p.length <= 200;

export async function hashPw(pw: string, salt: string) {
  const key = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", salt: enc.encode(salt), iterations: 150000, hash: "SHA-256" }, key, 256));
}
export async function newPass(pw: string) {
  const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
  return { salt, h: await hashPw(pw, salt) };
}
export async function checkPw(x: User | undefined, pw: string) {
  // Kullanıcı yoksa da aynı süre harcanır; hangi adların var olduğu anlaşılmaz.
  const h = await hashPw(pw, x?.salt ?? "0".repeat(32));
  if (!x || x.active === false) return false;
  let d = h.length ^ x.h.length;
  for (let i = 0; i < h.length; i++) d |= h.charCodeAt(i) ^ (x.h.charCodeAt(i) || 0);
  return d === 0;
}
/* Tarayıcıda daha önce açılmış hesaplar bir kez içe alınır (aynı özet yöntemi). */
export function cleanImport(list: unknown): User[] {
  if (!Array.isArray(list)) return [];
  const out: User[] = [];
  for (const x of list.slice(0, 30)) {
    const u = String(x?.u ?? "").toLowerCase();
    if (!okName(u) || out.some((z) => z.u === u) || !ROLES.includes(x.role) || !/^[0-9a-f]{64}$/.test(x.h ?? "") || !/^[0-9a-f]{16,64}$/.test(x.salt ?? "")) continue;
    out.push({ u, name: String(x.name || u).slice(0, 60), role: x.role, salt: x.salt, h: x.h, active: x.active !== false, mustChange: !!x.mustChange, at: Number(x.at) || Date.now() });
  }
  return out.some((x) => x.role === "owner" && x.active) ? out : [];
}
export const pub = (x: User) => ({ u: x.u, name: x.name, role: x.role, active: x.active !== false, mustChange: !!x.mustChange, at: x.at, last: x.last ?? 0 });
export const lastOwner = (U: User[], x: User) => x.role === "owner" && x.active !== false && U.filter((z) => z.role === "owner" && z.active !== false).length < 2;

/* ---- oturum: <kullanıcı>.<bitiş>.<imza>; şifre değişince eski oturumlar düşer ---- */
async function mac(secret: string, s: string) {
  const key = await crypto.subtle.importKey("raw", enc.encode("tuanas-panel:" + secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, enc.encode(s)));
}
export async function makeToken(secret: string, x: User, remember: boolean) {
  const exp = Date.now() + (remember ? 7 * 864e5 : 12 * 36e5);
  return { token: `${x.u}~${exp}~${await mac(secret, `${x.u}~${exp}~${x.h}`)}`, exp, ...pub(x) };
}
export async function readToken(secret: string, U: User[], t: string): Promise<User | null> {
  const [u, exp, sig] = t.split("~");
  const x = U.find((z) => z.u === u);
  if (!x || x.active === false || !sig || !(Number(exp) > Date.now())) return null;
  const want = await mac(secret, `${u}~${exp}~${x.h}`);
  let d = want.length ^ sig.length;
  for (let i = 0; i < want.length; i++) d |= want.charCodeAt(i) ^ (sig.charCodeAt(i) || 0);
  return d === 0 ? x : null;
}
/* Rol yetkisi sunucuda da denetlenir. */
export function can(role: Role, method: string, path: string) {
  if (path === "/admin/me" || path === "/admin/password") return true;
  if (role === "owner") return true;
  if (path === "/admin/users") return false;
  if (role === "manager") return true;
  if (path === "/admin/messages" || path === "/admin/audit" || path === "/admin/history") return false;
  if (method === "GET") return path === "/admin/cfg" || role !== "catalog";
  if (role === "viewer") return false;
  if (path === "/admin/cfg" || path === "/admin/stock") return true;
  return path === "/admin/img" ? role === "catalog" : role === "orders";
}
/* Katalog sorumlusunun değiştirebildiği ayarlar (panelde açık olan sayfaların karşılığı). */
export const CATALOG_KEYS = ["catV", "trays", "items", "trayNames", "ribbons", "tags", "flower", "occ", "tpl", "products", "lowStock", "bagDisc"];
