// Tuana's API: WhatsApp / Viber doğrulama kodu, sipariş kaydı, durum bildirimi, katalog yayını.
// Supabase Edge Function (Deno). Kurulum: kose/sunucu/KURULUM.md
import { createClient } from "npm:@supabase/supabase-js@2";

const env = (k: string, d = "") => Deno.env.get(k) ?? d;
const db = createClient(env("SUPABASE_URL"), env("SUPABASE_SERVICE_ROLE_KEY"), { auth: { persistSession: false } });

const ADMIN_KEY = env("ADMIN_KEY");
const ORIGINS = env("ALLOWED_ORIGINS", "*").split(",").map((s) => s.trim()).filter(Boolean);
const WA = { token: env("WA_TOKEN"), phoneId: env("WA_PHONE_ID"), tplOtp: env("WA_TPL_OTP", "otp_code"), tplStatus: env("WA_TPL_STATUS", "order_update"), ver: env("WA_API_VERSION", "v21.0") };
const VB = { base: env("INFOBIP_BASE"), key: env("INFOBIP_KEY"), sender: env("VIBER_SENDER") };
const SALT = env("OTP_SALT", ADMIN_KEY || "tuanas");
const LANGS = ["sq", "en", "tr", "sr"];
const STATUSES = ["pending", "change", "confirmed", "preparing", "shipped", "delivered", "refused", "cancelled"];

const waOn = () => !!(WA.token && WA.phoneId);
const vbOn = () => !!(VB.base && VB.key && VB.sender);
const digits = (p: unknown) => String(p ?? "").replace(/\D/g, "");
const now = () => Date.now();

function cors(req: Request) {
  const o = req.headers.get("origin") ?? "";
  const allow = ORIGINS.includes("*") ? "*" : ORIGINS.includes(o) ? o : ORIGINS[0] ?? "";
  return { "access-control-allow-origin": allow, "access-control-allow-headers": "content-type, x-admin-key, authorization, apikey", "access-control-allow-methods": "GET, POST, OPTIONS", vary: "origin" };
}
const json = (req: Request, body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors(req), "content-type": "application/json; charset=utf-8" } });
const fail = (req: Request, code: string, status = 400) => json(req, { error: code }, status);

async function sha(s: string) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}
const randCode = () => String(crypto.getRandomValues(new Uint32Array(1))[0] % 1000000).padStart(6, "0");
const randToken = () => [...crypto.getRandomValues(new Uint8Array(24))].map((x) => x.toString(16).padStart(2, "0")).join("");

/* ---------- mesaj metinleri ---------- */
const T: Record<string, Record<string, string>> = {
  sq: { otp: "Kodi yt i verifikimit për Tuana's: {c}. Mos ia jep askujt.", received: "Porosia {no} u mor. Do të të shkruajmë sapo ta konfirmojmë.", confirmed: "Porosia {no} u konfirmua. Faleminderit që zgjodhe Tuana's!", preparing: "Po e përgatisim porosinë {no}.", shipped: "Porosia {no} është nisur dhe po vjen te ti.", delivered: "Porosia {no} u dorëzua. Shpresojmë të të pëlqejë!", cancelled: "Porosia {no} u anulua. Na shkruaj nëse ke pyetje.", change: "Për porosinë {no} do të të telefonojmë shpejt.", refused: "Porosia {no} nuk u pranua në dorëzim.", hi: "Përshëndetje {n}," },
  en: { otp: "Your Tuana's verification code: {c}. Don't share it with anyone.", received: "Order {no} received. We'll message you as soon as it's confirmed.", confirmed: "Order {no} is confirmed. Thank you for choosing Tuana's!", preparing: "We're preparing order {no}.", shipped: "Order {no} is on its way to you.", delivered: "Order {no} was delivered. We hope you love it!", cancelled: "Order {no} was cancelled. Write to us if you have questions.", change: "We'll call you shortly about order {no}.", refused: "Order {no} was not accepted on delivery.", hi: "Hi {n}," },
  tr: { otp: "Tuana's doğrulama kodun: {c}. Kimseyle paylaşma.", received: "{no} numaralı siparişin alındı. Onaylar onaylamaz sana yazacağız.", confirmed: "{no} numaralı siparişin onaylandı. Tuana's'ı seçtiğin için teşekkürler!", preparing: "{no} numaralı siparişini hazırlıyoruz.", shipped: "{no} numaralı siparişin yola çıktı.", delivered: "{no} numaralı siparişin teslim edildi. Beğenmeni umuyoruz!", cancelled: "{no} numaralı siparişin iptal edildi. Sorun olursa bize yaz.", change: "{no} numaralı siparişin için seni birazdan arayacağız.", refused: "{no} numaralı sipariş teslimde kabul edilmedi.", hi: "Merhaba {n}," },
  sr: { otp: "Tvoj Tuana's kod za potvrdu: {c}. Ne deli ga ni sa kim.", received: "Porudžbina {no} je primljena. Javićemo ti čim je potvrdimo.", confirmed: "Porudžbina {no} je potvrđena. Hvala što si izabrao Tuana's!", preparing: "Pripremamo porudžbinu {no}.", shipped: "Porudžbina {no} je krenula ka tebi.", delivered: "Porudžbina {no} je isporučena. Nadamo se da ti se dopada!", cancelled: "Porudžbina {no} je otkazana. Piši nam ako imaš pitanja.", change: "Uskoro ćemo te pozvati u vezi porudžbine {no}.", refused: "Porudžbina {no} nije preuzeta.", hi: "Zdravo {n}," },
};
const tr = (lang: string, k: string, v: Record<string, string>) => {
  let s = (T[lang] ?? T.sq)[k] ?? T.sq[k] ?? k;
  for (const x in v) s = s.split("{" + x + "}").join(v[x]);
  return s;
};

/* ---------- gönderim ---------- */
async function sendWA(to: string, template: string, lang: string, params: string[], otp?: string) {
  const components: unknown[] = [{ type: "body", parameters: params.map((text) => ({ type: "text", text })) }];
  // Kimlik doğrulama (authentication) şablonlarında "kodu kopyala" düğmesi de kodu ister.
  if (otp) components.push({ type: "button", sub_type: "url", index: "0", parameters: [{ type: "text", text: otp }] });
  const r = await fetch(`https://graph.facebook.com/${WA.ver}/${WA.phoneId}/messages`, {
    method: "POST",
    headers: { authorization: `Bearer ${WA.token}`, "content-type": "application/json" },
    body: JSON.stringify({ messaging_product: "whatsapp", to: digits(to), type: "template", template: { name: template, language: { code: lang }, components } }),
  });
  const t = await r.text();
  return { ok: r.ok, info: t.slice(0, 300) };
}
async function sendVB(to: string, text: string) {
  const r = await fetch(`https://${VB.base.replace(/^https?:\/\//, "")}/viber/2/messages`, {
    method: "POST",
    headers: { authorization: `App ${VB.key}`, "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({ messages: [{ sender: VB.sender, destinations: [{ to: digits(to) }], content: { type: "TEXT", text } }] }),
  });
  const t = await r.text();
  return { ok: r.ok, info: t.slice(0, 300) };
}
async function logMsg(phone: string, ch: string, kind: string, res: { ok: boolean; info: string }) {
  await db.from("messages").insert({ phone: digits(phone), ch, kind, ok: res.ok, info: res.info });
}
async function sendStatus(o: { phone: string; ch: string; lang: string; first?: string; no: string }, status: string) {
  const lang = LANGS.includes(o.lang) ? o.lang : "sq";
  const line = tr(lang, status, { no: o.no });
  const name = o.first || "";
  let res;
  if (o.ch === "vb" && vbOn()) res = await sendVB(o.phone, tr(lang, "hi", { n: name }) + " " + line);
  else if (waOn()) res = await sendWA(o.phone, WA.tplStatus, lang, [name || "-", o.no, line]);
  else res = { ok: false, info: "no channel configured" };
  await logMsg(o.phone, o.ch, "status:" + status, res);
  return res.ok;
}

/* ---------- yardımcılar ---------- */
const isAdmin = (req: Request) => !!ADMIN_KEY && req.headers.get("x-admin-key") === ADMIN_KEY;
const ip = (req: Request) => (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim() || "?";
async function body(req: Request) {
  try {
    const t = await req.text();
    if (t.length > 400_000) return null;
    return JSON.parse(t || "{}");
  } catch { return null; }
}
const since = (ms: number) => new Date(now() - ms).toISOString();

/* ---------- uç noktalar ---------- */
async function otpSend(req: Request, b: any) {
  const phone = digits(b?.phone), ch = b?.ch === "vb" ? "vb" : "wa", lang = LANGS.includes(b?.lang) ? b.lang : "sq";
  if (phone.length < 8 || phone.length > 15) return fail(req, "phone");
  if (ch === "wa" && !waOn()) return fail(req, "channel_off", 503);
  if (ch === "vb" && !vbOn()) return fail(req, "channel_off", 503);
  const { count: perPhone } = await db.from("otp").select("id", { count: "exact", head: true }).eq("phone", phone).gte("created_at", since(10 * 60_000));
  const { count: perIp } = await db.from("otp").select("id", { count: "exact", head: true }).eq("ip", ip(req)).gte("created_at", since(60 * 60_000));
  if ((perPhone ?? 0) >= 3 || (perIp ?? 0) >= 12) return fail(req, "rate", 429);
  const { data: last } = await db.from("otp").select("created_at").eq("phone", phone).order("created_at", { ascending: false }).limit(1);
  if (last?.[0] && now() - Date.parse(last[0].created_at) < 55_000) return fail(req, "wait", 429);
  const code = randCode();
  const res = ch === "wa" ? await sendWA(phone, WA.tplOtp, lang, [code], code) : await sendVB(phone, tr(lang, "otp", { c: code }));
  await logMsg(phone, ch, "otp", res);
  if (!res.ok) return fail(req, "send_failed", 502);
  await db.from("otp").insert({ phone, ch, code_hash: await sha(SALT + phone + code), ip: ip(req) });
  return json(req, { ok: true, resendIn: 60 });
}
async function otpVerify(req: Request, b: any) {
  const phone = digits(b?.phone), code = digits(b?.code);
  if (!phone || code.length !== 6) return fail(req, "code");
  const { data } = await db.from("otp").select("*").eq("phone", phone).eq("used", false).gte("created_at", since(10 * 60_000)).order("created_at", { ascending: false }).limit(1);
  const row = data?.[0];
  if (!row) return fail(req, "expired");
  if (row.tries >= 5) return fail(req, "tries", 429);
  if (row.code_hash !== (await sha(SALT + phone + code))) {
    await db.from("otp").update({ tries: row.tries + 1 }).eq("id", row.id);
    return fail(req, "code");
  }
  await db.from("otp").update({ used: true }).eq("id", row.id);
  const token = randToken(), exp = new Date(now() + 90 * 864e5).toISOString();
  await db.from("verified").insert({ token, phone, ch: row.ch, expires_at: exp });
  return json(req, { ok: true, token, ch: row.ch, exp });
}
async function tokenPhone(token: string) {
  if (!token) return null;
  const { data } = await db.from("verified").select("*").eq("token", token).gte("expires_at", new Date().toISOString()).limit(1);
  return data?.[0] ?? null;
}
async function orderCreate(req: Request, b: any) {
  const v = await tokenPhone(String(b?.token ?? ""));
  const o = b?.order;
  if (!v) return fail(req, "unverified", 401);
  if (!o || typeof o !== "object" || !/^KS-[\w-]{4,24}$/.test(o.no ?? "") || !Array.isArray(o.items) || !o.items.length || o.items.length > 40) return fail(req, "order");
  if (digits(o.phone) !== v.phone) return fail(req, "phone_mismatch", 403);
  const total = Number(o.total);
  if (!(total > 0 && total < 5000)) return fail(req, "total");
  const ch = o.ch === "vb" ? "vb" : "wa", lang = LANGS.includes(o.lang) ? o.lang : "sq";
  const data = { ...o, ch, lang, status: "pending", at: Date.parse(o.at) ? o.at : now(), verified: true };
  const { error } = await db.from("orders").insert({ no: o.no, phone: v.phone, ch, lang, status: "pending", total, data });
  if (error) return fail(req, error.code === "23505" ? "duplicate" : "db", error.code === "23505" ? 409 : 500);
  await takeStock(o.items).catch((e) => console.error("stock", e));
  await sendStatus({ phone: o.phone, ch, lang, first: o.first, no: o.no }, "received");
  return json(req, { ok: true, no: o.no });
}
/* siparişteki ürünleri sunucudaki stoktan düş (panelin yayınladığı "stock" ayarı) */
async function takeStock(items: any[]) {
  const { data } = await db.from("settings").select("value").eq("key", "stock").limit(1);
  const st = data?.[0]?.value;
  if (!st || typeof st !== "object") return;
  for (const k of ["tray", "item", "prod"]) st[k] = st[k] ?? {};
  const dec = (k: string, id: string, n: number) => { if (id && id in st[k]) st[k][id] = Math.max(0, (Number(st[k][id]) || 0) - n); };
  for (const i of items) {
    const q = Math.max(1, Math.min(20, Number(i?.qty) || 1));
    if (i?.bag && Array.isArray(i.bag.items)) i.bag.items.forEach((id: string) => dec("prod", id, q));
    else if (i?.prod) dec("prod", i.prod, q);
    else if (i?.cfg) { dec("tray", i.cfg.tray, q); (i.cfg.slots ?? []).forEach((id: string) => dec("item", id, q)); }
  }
  await db.from("settings").upsert({ key: "stock", value: st, updated_at: new Date().toISOString() });
}
async function myOrders(req: Request, b: any) {
  const v = await tokenPhone(String(b?.token ?? ""));
  if (!v) return fail(req, "unverified", 401);
  const { data } = await db.from("orders").select("no,status,updated_at,data").eq("phone", v.phone).order("created_at", { ascending: false }).limit(50);
  return json(req, { orders: (data ?? []).filter((r) => digits(r.data?.phone) === v.phone).map((r) => ({ ...r.data, status: r.status })) });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: cors(req) });
  const path = new URL(req.url).pathname.replace(/^.*\/api/, "") || "/";
  try {
    if (req.method === "GET" && path === "/health") return json(req, { ok: true, wa: waOn(), vb: vbOn() });
    if (req.method === "GET" && path === "/cfg") {
      const { data } = await db.from("settings").select("key,value,updated_at").in("key", ["cfg", "stock"]);
      const m = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
      const at = Math.max(0, ...(data ?? []).map((r) => Date.parse(r.updated_at)));
      return json(req, { cfg: m.cfg ?? null, stock: m.stock ?? null, at });
    }
    const b = req.method === "POST" ? await body(req) : {};
    if (b === null) return fail(req, "body");
    if (req.method === "POST" && path === "/otp/send") return await otpSend(req, b);
    if (req.method === "POST" && path === "/otp/verify") return await otpVerify(req, b);
    if (req.method === "POST" && path === "/order") return await orderCreate(req, b);
    if (req.method === "POST" && path === "/my-orders") return await myOrders(req, b);
    if (req.method === "POST" && path === "/suggest") {
      const s = b?.s;
      if (!s || typeof s.text !== "string" || s.text.length < 3 || s.text.length > 800) return fail(req, "suggest");
      const { count } = await db.from("suggestions").select("id", { count: "exact", head: true }).gte("created_at", since(60 * 60_000));
      if ((count ?? 0) > 200) return fail(req, "rate", 429);
      const id = String(s.id ?? randToken()).slice(0, 40);
      await db.from("suggestions").insert({ id, data: { ...s, id, at: now() }, status: "new" });
      return json(req, { ok: true });
    }

    /* ---- panel (x-admin-key) ---- */
    if (path.startsWith("/admin/")) {
      if (!isAdmin(req)) return fail(req, "auth", 401);
      if (req.method === "GET" && path === "/admin/orders") {
        const s = new URL(req.url).searchParams.get("since");
        let q = db.from("orders").select("no,status,updated_at,data").order("updated_at", { ascending: false }).limit(500);
        if (s && Date.parse(s)) q = q.gt("updated_at", new Date(Date.parse(s)).toISOString());
        const { data, error } = await q;
        if (error) return fail(req, "db", 500);
        return json(req, { orders: (data ?? []).map((r) => ({ ...r.data, status: r.status, updated: Date.parse(r.updated_at) })), at: now() });
      }
      if (req.method === "POST" && path === "/admin/status") {
        if (!STATUSES.includes(b?.status)) return fail(req, "status");
        const { data } = await db.from("orders").select("*").eq("no", b?.no).limit(1);
        const row = data?.[0];
        if (!row) return fail(req, "not_found", 404);
        const d = { ...row.data, status: b.status };
        await db.from("orders").update({ status: b.status, data: d, updated_at: new Date().toISOString() }).eq("no", b.no);
        let sent = false;
        if (b.notify !== false && ["confirmed", "preparing", "shipped", "delivered", "cancelled", "change"].includes(b.status)) sent = await sendStatus({ phone: row.phone, ch: row.ch, lang: row.lang, first: d.first, no: row.no }, b.status);
        return json(req, { ok: true, sent });
      }
      if (req.method === "POST" && path === "/admin/order") {
        const o = b?.order;
        if (!o?.no) return fail(req, "order");
        await db.from("orders").update({ data: o, total: Number(o.total) || 0, phone: digits(o.phone), updated_at: new Date().toISOString() }).eq("no", o.no);
        return json(req, { ok: true });
      }
      if (req.method === "POST" && path === "/admin/cfg") {
        const rows = [];
        if (b?.cfg && typeof b.cfg === "object") rows.push({ key: "cfg", value: b.cfg, updated_at: new Date().toISOString() });
        if (b?.stock && typeof b.stock === "object") rows.push({ key: "stock", value: b.stock, updated_at: new Date().toISOString() });
        if (!rows.length) return fail(req, "cfg");
        const { error } = await db.from("settings").upsert(rows);
        if (error) return fail(req, "db", 500);
        return json(req, { ok: true });
      }
      if (req.method === "GET" && path === "/admin/suggest") {
        const { data } = await db.from("suggestions").select("*").order("created_at", { ascending: false }).limit(300);
        return json(req, { suggest: (data ?? []).map((r) => ({ ...r.data, status: r.status })) });
      }
      if (req.method === "POST" && path === "/admin/suggest") {
        if (b?.delete) await db.from("suggestions").delete().eq("id", b.id);
        else await db.from("suggestions").update({ status: b?.status ?? "read" }).eq("id", b?.id);
        return json(req, { ok: true });
      }
      if (req.method === "GET" && path === "/admin/messages") {
        const { data } = await db.from("messages").select("*").order("at", { ascending: false }).limit(200);
        return json(req, { messages: data ?? [] });
      }
    }
    return fail(req, "not_found", 404);
  } catch (e) {
    console.error(e);
    return fail(req, "server", 500);
  }
});
