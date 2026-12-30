// Sipariş tutarını sunucuda yeniden hesaplar. Tarayıcıdan gelen fiyatlara güvenilmez.
// Katalog, yönetim panelinin her kayıtta yayınladığı "catalog" ayarıdır (herkese açık değildir).
// Bu dosyadaki kurallar sitedeki fiyat hesabıyla (index.html: cfgPrice, bagPrice, cpCheck, shipCost) aynı olmalıdır.

export type Coupon = {
  code: string; on?: boolean; type: "pct" | "fix" | "ship"; val?: number; min?: number;
  from?: string; until?: string; limit?: number; first?: boolean; once?: boolean;
};
export type Catalog = {
  trays: Record<string, { base: number; slots: number; on?: boolean }>;
  items: Record<string, { price: number; on?: boolean }>;
  flower: number;
  prod: Record<string, { price: number; on?: boolean; bag?: boolean }>;
  bags: Record<string, { base: number; slots: number }>;
  bagDisc: { n: number; p: number }[];
  fee: Record<string, number>;
  free: number;
  wolt: string[];
  coupons: Coupon[];
};
export type Ctx = { now: number; couponUses: number; phoneCouponUses: number; phoneOrders: number };
export type Priced = { ok: true; sub: number; disc: number; ship: number; total: number; lines: number[]; take: Take }
  | { ok: false; err: string; info?: string };
export type Take = { tray: Record<string, number>; item: Record<string, number>; prod: Record<string, number> };

const r2 = (x: number) => Math.round(x * 100) / 100;
const num = (x: unknown) => (typeof x === "number" && isFinite(x) ? x : Number(x) || 0);
// Yalnız kataloğun kendi kayıtları: "constructor" gibi yerleşik adlar ürün sayılmaz.
const own = <T>(m: Record<string, T> | undefined, k: unknown): T | undefined => (m && Object.hasOwn(m, String(k)) ? m[String(k)] : undefined);
const add = (m: Record<string, number>, k: string, n: number) => { m[k] = (m[k] ?? 0) + n; };

export function bagUnit(cat: Catalog, bag: any): number | string {
  const b = own(cat.bags, bag?.size);
  if (!b) return "bag_size";
  const ids: unknown[] = Array.isArray(bag.items) ? bag.items : [];
  if (!ids.length || ids.length > b.slots) return "bag_items";
  let sub = 0;
  for (const id of ids) {
    const p = own(cat.prod, id);
    if (!p || p.on === false) return "gone:" + String(id);
    sub += num(p.price);
  }
  const tiers = (cat.bagDisc ?? []).filter((x) => x.n > 0 && x.p > 0).sort((a, b) => a.n - b.n);
  const tier = tiers.filter((x) => ids.length >= x.n).pop();
  const disc = tier ? Math.round(sub * tier.p) / 100 : 0;
  return r2(b.base + sub - disc);
}

export function trayUnit(cat: Catalog, cfg: any): number | string {
  const t = own(cat.trays, cfg?.tray);
  if (!t || t.on === false) return "gone:" + String(cfg?.tray);
  const slots: unknown[] = Array.isArray(cfg.slots) ? cfg.slots : [];
  if (slots.length !== t.slots) return "tray_slots";
  let sum = t.base;
  for (const k of slots) {
    if (!k) continue;
    const it = own(cat.items, k);
    if (!it || it.on === false) return "gone:" + String(k);
    sum += num(it.price);
  }
  if (cfg.fl) sum += num(cat.flower);
  return r2(sum);
}

const day = (s: string, end: boolean) => new Date(s + (end ? "T23:59:59" : "T00:00:00")).getTime();

export function couponDisc(cat: Catalog, code: string, s: number, ctx: Ctx): { d: number; ship: boolean } | string {
  const c = (cat.coupons ?? []).find((x) => x && x.on !== false && String(x.code || "").toUpperCase() === code.trim().toUpperCase());
  if (!c) return "coupon";
  if (c.until && day(c.until, true) < ctx.now) return "coupon";
  if (c.from && day(c.from, false) > ctx.now) return "coupon";
  if (num(c.min) && s < num(c.min)) return "coupon";
  if (num(c.limit) && ctx.couponUses >= num(c.limit)) return "coupon";
  if (c.first && ctx.phoneOrders > 0) return "coupon";
  if (c.once && ctx.phoneCouponUses > 0) return "coupon";
  const d = c.type === "pct" ? Math.round(s * Math.min(100, num(c.val))) / 100 : c.type === "fix" ? Math.min(num(c.val), s) : 0;
  return { d: r2(d), ship: c.type === "ship" };
}

export function shipMethod(cat: Catalog, o: any): string {
  if (o.country !== "XK") return "balkan";
  return (cat.wolt ?? []).includes(o.city) ? (o.method === "courier" ? "courier" : "wolt") : "courier";
}

export function priceOrder(o: any, cat: Catalog, ctx: Ctx): Priced {
  const take: Take = { tray: {}, item: {}, prod: {} };
  const lines: number[] = [];
  let s = 0;
  if (!/^[A-Z]{2}$/.test(String(o.country))) return { ok: false, err: "order", info: "country" };
  for (const i of o.items as any[]) {
    const q = i?.qty;
    if (!(Number.isInteger(q) && q >= 1 && q <= 20)) return { ok: false, err: "order", info: "qty" };
    let u: number | string;
    if (i?.bag) {
      u = bagUnit(cat, i.bag);
      if (typeof u === "number") for (const id of i.bag.items) add(take.prod, String(id), q);
    } else if (i?.cfg) {
      u = trayUnit(cat, i.cfg);
      if (typeof u === "number") { add(take.tray, String(i.cfg.tray), q); for (const k of i.cfg.slots) if (k) add(take.item, String(k), q); }
    } else if (i?.prod) {
      const p = own(cat.prod, i.prod);
      u = !p || p.on === false ? "gone:" + String(i.prod) : r2(num(p.price));
      if (typeof u === "number") add(take.prod, String(i.prod), q);
    } else u = "order";
    if (typeof u === "string") return { ok: false, err: u.startsWith("gone:") ? "gone" : "order", info: u };
    lines.push(u);
    s += u * q;
  }
  s = r2(s);
  let d = 0, freeShip = false;
  if (o.coupon) {
    const c = couponDisc(cat, String(o.coupon), s, ctx);
    if (typeof c === "string") return { ok: false, err: c };
    d = c.d; freeShip = c.ship;
  }
  const m = shipMethod(cat, o);
  if (o.method && o.method !== m) return { ok: false, err: "order", info: "method" };
  const fee = cat.fee?.[m];
  if (fee == null) return { ok: false, err: "order", info: "fee" };
  const ship = freeShip ? 0 : m === "courier" && s >= num(cat.free) ? 0 : r2(num(fee));
  const total = r2(Math.max(0, s - d) + ship);
  if (!Number.isFinite(total)) return { ok: false, err: "order", info: "total" };
  return { ok: true, sub: s, disc: d, ship, total, lines, take };
}

// Siparişin stoktan düşürdükleri (iade ve sipariş düzenleme için; fiyat hesabı gerekmez).
export function takeOf(items: unknown): Take {
  const t: Take = { tray: {}, item: {}, prod: {} };
  for (const i of Array.isArray(items) ? items as any[] : []) {
    const q = Math.max(0, Math.min(20, Math.round(Number(i?.qty) || 0)));
    if (i?.bag) { for (const id of Array.isArray(i.bag.items) ? i.bag.items : []) add(t.prod, String(id), q); }
    else if (i?.cfg) { add(t.tray, String(i.cfg.tray), q); for (const k of Array.isArray(i.cfg.slots) ? i.cfg.slots : []) if (k) add(t.item, String(k), q); }
    else if (i?.prod) add(t.prod, String(i.prod), q);
  }
  return t;
}
export function takeDiff(a: Take, b: Take): Take {
  const o: Take = { tray: {}, item: {}, prod: {} };
  for (const k of ["tray", "item", "prod"] as const) for (const id of new Set([...Object.keys(a[k]), ...Object.keys(b[k])])) o[k][id] = (b[k][id] ?? 0) - (a[k][id] ?? 0);
  return o;
}

// Siparişin bilinen alanları, düz yazı ve sayı olarak. Tarayıcıdan gelen başka hiçbir şey kaydedilmez.
const txt = (v: unknown, n: number) => (typeof v === "string" || typeof v === "number" ? String(v) : "").replace(/[\u0000-\u001f]/g, " ").trim().slice(0, n);
function plain(v: unknown, depth = 0): unknown {
  if (typeof v === "string") return txt(v, 400);
  if (typeof v === "number") return isFinite(v) ? v : 0;
  if (typeof v === "boolean" || v === null) return v;
  if (depth > 2) return null;
  if (Array.isArray(v)) return v.slice(0, 40).map((x) => plain(x, depth + 1));
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).slice(0, 30).filter(([k]) => /^\w{1,24}$/.test(k) && k !== "__proto__").map(([k, x]) => [k, plain(x, depth + 1)]));
  return null;
}
export function cleanItems(items: unknown[]): any[] {
  return items.slice(0, 40).map((i: any) => {
    const o: Record<string, unknown> = { qty: Number(i?.qty) || 0, name: txt(i?.name, 160), d: txt(i?.d, 600), price: Number(i?.price) || 0 };
    if (i?.prod) o.prod = txt(i.prod, 60);
    if (i?.tpl) o.tpl = txt(i.tpl, 60);
    if (i?.id) o.id = txt(i.id, 60);
    if (i?.bag && typeof i.bag === "object") o.bag = plain(i.bag);
    if (i?.cfg && typeof i.cfg === "object") o.cfg = plain(i.cfg);
    return o;
  });
}
export function cleanOrder(o: any): Record<string, any> {
  return {
    no: txt(o.no, 30), first: txt(o.first, 60), name: txt(o.name, 100), phone: txt(o.phone, 30), gift: !!o.gift, rName: txt(o.rName, 100), rPhone: txt(o.rPhone, 30), hide: !!o.hide,
    country: txt(o.country, 2), city: txt(o.city, 80), addr: txt(o.addr, 240), note: txt(o.note, 600), method: txt(o.method, 20), when: txt(o.when, 20),
    day: typeof o.day === "number" && isFinite(o.day) ? o.day : txt(o.day, 20), slot: txt(o.slot, 30), items: cleanItems(o.items),
    sub: Number(o.sub) || 0, coupon: txt(o.coupon, 40), disc: Number(o.disc) || 0, ship: Number(o.ship) || 0, total: Number(o.total) || 0,
  };
}

// Herkese açık ayarda kupon kodu düz yazı olarak durmaz; site bu özetle karşılaştırır (index.html: cpHash).
export function cpHash(code: string): string {
  const str = "tuanas:" + String(code || "").trim().toUpperCase();
  let h1 = 0xdeadbeef ^ 7, h2 = 0x41c6ce57 ^ 7;
  for (let i = 0; i < str.length; i++) {
    const ch = str.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (h2 >>> 0).toString(16).padStart(8, "0") + (h1 >>> 0).toString(16).padStart(8, "0");
}
export function publicCoupons(list: unknown): unknown[] {
  if (!Array.isArray(list)) return [];
  return list.filter((c: any) => c && typeof c === "object").map((c: any) => {
    const { code, note, ...rest } = c;
    return { ...rest, h: c.h || cpHash(String(code ?? "")) };
  });
}
