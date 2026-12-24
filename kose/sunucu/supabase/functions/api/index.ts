// Tuana's API: WhatsApp / Viber doğrulama kodu, sipariş kaydı, durum bildirimi, katalog yayını.
// Supabase Edge Function (Deno). Kurulum: kose/sunucu/KURULUM.md
import { createClient } from "npm:@supabase/supabase-js@2";
import { type Catalog, cpHash, priceOrder, publicCoupons } from "./price.ts";
import { orderList } from "./mail.ts";
import { can, checkPw, cleanImport, lastOwner, makeToken, newPass, okName, okPass, pub, readToken, ROLES, type User } from "./users.ts";

const env = (k: string, d = "") => Deno.env.get(k) ?? d;
const db = createClient(env("SUPABASE_URL"), env("SUPABASE_SERVICE_ROLE_KEY"), { auth: { persistSession: false } });

const ADMIN_KEY = env("ADMIN_KEY");
const ORIGINS = env("ALLOWED_ORIGINS", "*").split(",").map((s) => s.trim()).filter(Boolean);
const WA = { token: env("WA_TOKEN"), phoneId: env("WA_PHONE_ID"), tplOtp: env("WA_TPL_OTP", "otp_code"), tplStatus: env("WA_TPL_STATUS", "order_update"), ver: env("WA_API_VERSION", "v21.0") };
const VB = { base: env("INFOBIP_BASE"), key: env("INFOBIP_KEY"), sender: env("VIBER_SENDER") };
// E-posta (Resend). Anahtar girilince durum mesajları e-postayla gider; kod, settings tablosunda mail_otp = true olunca zorunlu olur.
const EM = { key: env("RESEND_API_KEY"), from: env("MAIL_FROM", "Tuana's <porosi@tuanasks.com>"), reply: env("MAIL_REPLY") };
const SALT = env("OTP_SALT", ADMIN_KEY || "tuanas");
const OTP_DAILY_MAX = Number(env("OTP_DAILY_MAX", "300")) || 300; // tüm numaralar için 24 saatte en çok kod (mesaj faturasını korur)
const TS_SECRET = env("TURNSTILE_SECRET"); // doluysa kod istemek için Cloudflare Turnstile doğrulaması zorunlu
const adminKeyOk = ADMIN_KEY.length >= 24;
const LANGS = ["sq", "en", "tr", "sr"];
const STATUSES = ["pending", "change", "confirmed", "preparing", "shipped", "delivered", "refused", "cancelled"];

const waOn = () => !!(WA.token && WA.phoneId);
const vbOn = () => !!(VB.base && VB.key && VB.sender);
const emOn = () => !!EM.key;
// Kod zorunlu değilken sipariş kodsuz alınır ve "numara doğrulanmadı" diye işaretlenir.
// WhatsApp bağlanınca önce yalnız durum mesajları gider; kod şablonu onaylanıp denenince WA_OTP=1 ile kod da zorunlu olur.
const phoneOtp = () => (waOn() && env("WA_OTP") === "1") || vbOn() || env("OTP_REQUIRED") === "1";
// E-posta servisi aksarsa (son 30 dakikadaki son iki kod gönderilemediyse) satış durmasın diye sipariş kodsuz alınır.
async function mailOtp() {
  if (!emOn()) return false;
  const [flag, last] = await Promise.all([
    db.from("settings").select("value").eq("key", "mail_otp").limit(1),
    db.from("messages").select("ok").eq("ch", "em").eq("kind", "otp").gte("at", since(30 * 60_000)).order("at", { ascending: false }).limit(2),
  ]);
  if (flag.data?.[0]?.value !== true) return false;
  const m = last.data ?? [];
  return !(m.length === 2 && m.every((x: any) => !x.ok));
}
const otpOn = async () => phoneOtp() || await mailOtp();
const okEmail = (v: unknown) => { const e = String(v ?? "").trim().toLowerCase(); return e.length <= 120 && /^[^\s@<>,;:"'()\\]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/.test(e) ? e : ""; };
const digits = (p: unknown) => String(p ?? "").replace(/\D/g, "");
const now = () => Date.now();

function cors(req: Request) {
  const o = req.headers.get("origin") ?? "";
  const allow = ORIGINS.includes("*") ? "*" : ORIGINS.includes(o) ? o : ORIGINS[0] ?? "";
  return { "access-control-allow-origin": allow, "access-control-allow-headers": "content-type, x-admin-key, x-admin-token, authorization, apikey", "access-control-allow-methods": "GET, POST, OPTIONS", vary: "origin" };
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
  sq: { otpSub: "Kodi yt Tuana's: {c}", otpMail: "Ky është kodi yt për Tuana's. Vlen 10 minuta. Nëse nuk e kërkove ti, mos e merr parasysh këtë mesazh.", otp: "Kodi yt i verifikimit për Tuana's: {c}. Mos ia jep askujt.", edited: "Porosia {no} u ndryshua. Më poshtë është lista e re.", received: "Porosia {no} u mor. Do të të shkruajmë sapo ta konfirmojmë.", confirmed: "Porosia {no} u konfirmua. Faleminderit që zgjodhe Tuana's!", preparing: "Po e përgatisim porosinë {no}.", shipped: "Porosia {no} është nisur dhe po vjen te ti.", delivered: "Porosia {no} u dorëzua. Shpresojmë të të pëlqejë!", cancelled: "Porosia {no} u anulua. Na shkruaj nëse ke pyetje.", change: "Për porosinë {no} do të të telefonojmë shpejt.", refused: "Porosia {no} nuk u pranua në dorëzim.", hi: "Përshëndetje {n}," },
  en: { otpSub: "Your Tuana's code: {c}", otpMail: "This is your Tuana's code. It works for 10 minutes. If you didn't ask for it, you can ignore this message.", otp: "Your Tuana's verification code: {c}. Don't share it with anyone.", edited: "Your order {no} was changed. The new list is below.", received: "Order {no} received. We'll message you as soon as it's confirmed.", confirmed: "Order {no} is confirmed. Thank you for choosing Tuana's!", preparing: "We're preparing order {no}.", shipped: "Order {no} is on its way to you.", delivered: "Order {no} was delivered. We hope you love it!", cancelled: "Order {no} was cancelled. Write to us if you have questions.", change: "We'll call you shortly about order {no}.", refused: "Order {no} was not accepted on delivery.", hi: "Hi {n}," },
  tr: { otpSub: "Tuana's kodun: {c}", otpMail: "Tuana's kodun aşağıda. 10 dakika geçerli. Bu kodu sen istemediysen mesajı dikkate alma.", otp: "Tuana's doğrulama kodun: {c}. Kimseyle paylaşma.", edited: "{no} numaralı siparişin değiştirildi. Yeni hali aşağıda.", received: "{no} numaralı siparişin alındı. Onaylar onaylamaz sana yazacağız.", confirmed: "{no} numaralı siparişin onaylandı. Tuana's'ı seçtiğin için teşekkürler!", preparing: "{no} numaralı siparişini hazırlıyoruz.", shipped: "{no} numaralı siparişin yola çıktı.", delivered: "{no} numaralı siparişin teslim edildi. Beğenmeni umuyoruz!", cancelled: "{no} numaralı siparişin iptal edildi. Sorun olursa bize yaz.", change: "{no} numaralı siparişin için seni birazdan arayacağız.", refused: "{no} numaralı sipariş teslimde kabul edilmedi.", hi: "Merhaba {n}," },
  sr: { otpSub: "Tvoj Tuana's kod: {c}", otpMail: "Ovo je tvoj kod za Tuana's. Važi 10 minuta. Ako ga nisi tražio, zanemari ovu poruku.", otp: "Tvoj Tuana's kod za potvrdu: {c}. Ne deli ga ni sa kim.", edited: "Porudžbina {no} je izmenjena. Nova lista je ispod.", received: "Porudžbina {no} je primljena. Javićemo ti čim je potvrdimo.", confirmed: "Porudžbina {no} je potvrđena. Hvala što si izabrao Tuana's!", preparing: "Pripremamo porudžbinu {no}.", shipped: "Porudžbina {no} je krenula ka tebi.", delivered: "Porudžbina {no} je isporučena. Nadamo se da ti se dopada!", cancelled: "Porudžbina {no} je otkazana. Piši nam ako imaš pitanja.", change: "Uskoro ćemo te pozvati u vezi porudžbine {no}.", refused: "Porudžbina {no} nije preuzeta.", hi: "Zdravo {n}," },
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
const escH = (x: string) => x.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));
async function sendEM(to: string, subject: string, text: string, big = "", more = { html: "", text: "" }) {
  const html = `<div style="background:#f7f1ea;padding:28px 12px;font-family:Arial,Helvetica,sans-serif;color:#3a2a26"><div style="max-width:460px;margin:0 auto;background:#ffffff;border-radius:14px;padding:28px"><div style="font-family:Georgia,serif;font-size:26px;color:#5e1424;margin-bottom:16px">Tuana's</div><p style="font-size:16px;line-height:1.5;margin:0">${escH(text)}</p>${big ? `<p style="font-size:34px;letter-spacing:8px;font-weight:bold;color:#5e1424;margin:22px 0 0">${escH(big)}</p>` : ""}${more.html}<p style="font-size:13px;margin:26px 0 0"><a href="https://tuanasks.com" style="color:#5e1424">tuanasks.com</a></p></div></div>`;
  try {
    const r = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { authorization: `Bearer ${EM.key}`, "content-type": "application/json" },
      body: JSON.stringify({ from: EM.from, to: [to], subject, text: text + (big ? "\n\n" + big : "") + more.text + "\n\nhttps://tuanasks.com", html, ...(EM.reply ? { reply_to: EM.reply } : {}) }),
      signal: AbortSignal.timeout(10_000),
    });
    const t = await r.text();
    return { ok: r.ok, info: t.slice(0, 300) };
  } catch (e) { return { ok: false, info: String(e).slice(0, 300) }; }
}
async function logMsg(phone: string, ch: string, kind: string, res: { ok: boolean; info: string }) {
  await db.from("messages").insert({ phone: phone.includes("@") ? phone : digits(phone), ch, kind, ok: res.ok, info: res.info });
}
async function sendStatus(o: { phone: string; ch: string; lang: string; first?: string; no: string; email?: string; data?: any }, status: string) {
  const lang = LANGS.includes(o.lang) ? o.lang : "sq";
  const line = tr(lang, status, { no: o.no });
  const name = o.first || "";
  let res;
  if (o.ch === "em") {
    if (status === "preparing") return false; // günlük e-posta hakkını korur
    if (!emOn() || !okEmail(o.email)) return false;
    res = await sendEM(okEmail(o.email), `Tuana's · ${o.no}`, tr(lang, "hi", { n: name }) + " " + line, "",
      o.data && ["received", "edited", "confirmed", "cancelled"].includes(status) ? orderList(o.data, lang, status === "received" || status === "edited", status === "cancelled") : undefined);
  } else if (o.ch === "vb" && vbOn()) res = await sendVB(o.phone, tr(lang, "hi", { n: name }) + " " + line);
  else if (waOn()) res = await sendWA(o.phone, WA.tplStatus, lang, [name || "-", o.no, line]);
  else res = { ok: false, info: "no channel configured" };
  await logMsg(o.phone, o.ch, "status:" + status, res);
  return res.ok;
}

/* ---------- yardımcılar ---------- */
function same(a: string, b: string) {
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  let d = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return d === 0;
}
const isAdmin = (req: Request) => adminKeyOk && same(req.headers.get("x-admin-key") ?? "", ADMIN_KEY);
const ip = (req: Request) =>
  (req.headers.get("cf-connecting-ip") ?? req.headers.get("x-real-ip") ?? (req.headers.get("x-forwarded-for") ?? "").split(",")[0]).trim() || "?";
const str = (v: unknown, max: number) => String(v ?? "").replace(/[\u0000-\u001f]/g, " ").trim().slice(0, max);
async function turnstileOk(req: Request, token: unknown) {
  if (!TS_SECRET) return true;
  if (typeof token !== "string" || !token || token.length > 2048) return false;
  const f = new FormData();
  f.append("secret", TS_SECRET); f.append("response", token); f.append("remoteip", ip(req));
  try {
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body: f });
    return !!(await r.json())?.success;
  } catch { return false; }
}
async function catalog(): Promise<Catalog | null> {
  const { data } = await db.from("settings").select("value").eq("key", "catalog").limit(1);
  const c = data?.[0]?.value;
  return c && typeof c === "object" && c.trays && c.prod ? c as Catalog : null;
}
async function body(req: Request) {
  try {
    const t = await req.text();
    if (t.length > 400_000) return null;
    return JSON.parse(t || "{}");
  } catch { return null; }
}
const since = (ms: number) => new Date(now() - ms).toISOString();

/* ---------- panel hesapları ---------- */
async function loadUsers(): Promise<User[]> {
  const { data, error } = await db.from("settings").select("value").eq("key", "users").limit(1);
  if (error) throw error;
  return Array.isArray(data?.[0]?.value) ? data![0].value as User[] : [];
}
async function saveUsers(U: User[]) {
  const { error } = await db.from("settings").upsert([{ key: "users", value: U, updated_at: new Date().toISOString() }]);
  if (error) throw error;
}
async function fails(req: Request, kind: string) {
  const { count } = await db.from("auth_fail").select("id", { count: "exact", head: true }).eq("ip", ip(req)).eq("kind", kind).gte("at", since(15 * 60_000));
  return count ?? 0;
}
async function login(req: Request, b: any) {
  if (!adminKeyOk) return fail(req, "weak_key", 503);
  if (await fails(req, "login") >= 8) return fail(req, "rate", 429);
  const U = await loadUsers();
  if (!U.length) return fail(req, "no_users", 409);
  const u = String(b?.u ?? "").trim().toLowerCase(), x = U.find((z) => z.u === u);
  if (!okPass(b?.p) || !await checkPw(x, b.p)) { await db.from("auth_fail").insert({ ip: ip(req), kind: "login" }); return fail(req, "auth", 401); }
  x!.last = now();
  await saveUsers(U);
  return json(req, await makeToken(ADMIN_KEY, x!, !!b.rem));
}
/* İlk hesap ve "şifremi unuttum": ikisi de ADMIN_KEY ister. */
async function setup(req: Request, b: any) {
  if (!adminKeyOk) return fail(req, "weak_key", 503);
  if (await fails(req, "admin") >= 10) return fail(req, "rate", 429);
  if (!isAdmin(req)) { await db.from("auth_fail").insert({ ip: ip(req), kind: "admin" }); return fail(req, "auth", 401); }
  const U = await loadUsers();
  if (b?.users) {
    if (U.length) return fail(req, "exists", 409);
    const L = cleanImport(b.users);
    if (!L.length) return fail(req, "users");
    await saveUsers(L);
    const x = L.find((z) => z.u === b.u && z.active);
    return json(req, x ? await makeToken(ADMIN_KEY, x, false) : { ok: true });
  }
  const u = String(b?.u ?? "").trim().toLowerCase();
  if (!okName(u)) return fail(req, "name");
  if (!okPass(b?.p)) return fail(req, "pass");
  let x = U.find((z) => z.u === u);
  // Var olan bir kurulumda yanlış yazılan ad yeni bir sahip açmasın.
  if (!x && U.length) return fail(req, "no_user", 404);
  const pw = await newPass(b.p);
  if (x) Object.assign(x, pw, { active: true, mustChange: false, last: now() });
  else { x = { u, name: u, role: "owner", ...pw, active: true, at: now(), last: now() }; U.push(x); }
  await saveUsers(U);
  return json(req, await makeToken(ADMIN_KEY, x, false));
}
async function usersPost(req: Request, b: any, meU: User | null) {
  const U = await loadUsers(), u = String(b?.u ?? "").trim().toLowerCase(), x = U.find((z) => z.u === u);
  if (b?.op === "add") {
    if (!okName(u)) return fail(req, "name");
    if (x) return fail(req, "exists", 409);
    if (!okPass(b.p)) return fail(req, "pass");
    if (!ROLES.includes(b.role) || U.length >= 30) return fail(req, "role");
    U.push({ u, name: str(b.name, 60) || u, role: b.role, ...await newPass(b.p), active: true, mustChange: true, at: now() });
  } else if (!x) return fail(req, "no_user", 404);
  else if (b.op === "edit") {
    if (!ROLES.includes(b.role)) return fail(req, "role");
    if (b.role !== "owner" && lastOwner(U, x)) return fail(req, "last_owner", 409);
    x.name = str(b.name, 60) || u; x.role = b.role;
  } else if (b.op === "pw") {
    if (!okPass(b.p)) return fail(req, "pass");
    if (meU?.u === u) return fail(req, "self", 409);
    Object.assign(x, await newPass(b.p), { mustChange: true });
  } else if (b.op === "toggle") {
    if (lastOwner(U, x)) return fail(req, "last_owner", 409);
    x.active = x.active === false;
  } else if (b.op === "del") {
    if (lastOwner(U, x)) return fail(req, "last_owner", 409);
    U.splice(U.indexOf(x), 1);
  } else return fail(req, "op");
  await saveUsers(U);
  return json(req, { users: U.map(pub) });
}

/* ---------- uç noktalar ---------- */
async function otpSend(req: Request, b: any) {
  const ch = b?.ch === "em" ? "em" : b?.ch === "vb" ? "vb" : "wa", lang = LANGS.includes(b?.lang) ? b.lang : "sq";
  // E-posta kanalında "phone" sütununda e-posta adresi durur: doğrulanan şey odur.
  const phone = ch === "em" ? okEmail(b?.email) : digits(b?.phone);
  if (ch === "em" ? !phone : phone.length < 8 || phone.length > 15) return fail(req, ch === "em" ? "email" : "phone");
  if (!(await otpOn())) return json(req, { error: "channel_off", noOtp: true }, 503);
  if (ch === "em" && !emOn()) return fail(req, "channel_off", 503);
  if (ch !== "em" && !phoneOtp()) return json(req, { error: "channel_off", mail: true }, 503);
  if (ch === "wa" && !waOn()) return fail(req, "channel_off", 503);
  if (ch === "vb" && !vbOn()) return fail(req, "channel_off", 503);
  const { count: perPhone } = await db.from("otp").select("id", { count: "exact", head: true }).eq("phone", phone).gte("created_at", since(10 * 60_000));
  const { count: perIp } = await db.from("otp").select("id", { count: "exact", head: true }).eq("ip", ip(req)).gte("created_at", since(60 * 60_000));
  if ((perPhone ?? 0) >= 3 || (perIp ?? 0) >= 12) return fail(req, "rate", 429);
  const { count: perDay } = await db.from("otp").select("id", { count: "exact", head: true }).gte("created_at", since(24 * 3600_000));
  if ((perDay ?? 0) >= OTP_DAILY_MAX) return fail(req, "rate", 429);
  if (!(await turnstileOk(req, b?.ts))) return fail(req, "bot", 403);
  const { data: last } = await db.from("otp").select("created_at").eq("phone", phone).order("created_at", { ascending: false }).limit(1);
  if (last?.[0] && now() - Date.parse(last[0].created_at) < 55_000) return fail(req, "wait", 429);
  const code = randCode();
  const res = ch === "em" ? await sendEM(phone, tr(lang, "otpSub", { c: code }), tr(lang, "otpMail", {}), code) : ch === "wa" ? await sendWA(phone, WA.tplOtp, lang, [code], code) : await sendVB(phone, tr(lang, "otp", { c: code }));
  await logMsg(phone, ch, "otp", res);
  if (!res.ok) return json(req, { error: "send_failed", noOtp: !(await otpOn()) }, 502);
  await db.from("otp").insert({ phone, ch, code_hash: await sha(SALT + phone + code), ip: ip(req) });
  return json(req, { ok: true, resendIn: 60 });
}
async function otpVerify(req: Request, b: any) {
  const phone = b?.email ? okEmail(b.email) : digits(b?.phone), code = digits(b?.code);
  if (!phone || code.length !== 6) return fail(req, "code");
  const { data: res, error } = await db.rpc("otp_check", { p_phone: phone, p_hash: await sha(SALT + phone + code) });
  if (error) { console.error("otp_check", error); return fail(req, "db", 500); }
  if (!String(res).startsWith("ok:")) return fail(req, String(res), res === "tries" ? 429 : 400);
  const ch = String(res).slice(3);
  const token = randToken(), exp = new Date(now() + 90 * 864e5).toISOString();
  await db.from("verified").insert({ token, phone, ch, expires_at: exp });
  return json(req, { ok: true, token, ch, exp });
}
async function tokenPhone(token: string) {
  if (!token) return null;
  const { data } = await db.from("verified").select("*").eq("token", token).gte("expires_at", new Date().toISOString()).limit(1);
  return data?.[0] ?? null;
}
async function orderCreate(req: Request, b: any) {
  const known = await tokenPhone(String(b?.token ?? ""));
  const o = b?.order;
  if (!known && await otpOn()) return json(req, { error: "unverified", mail: !phoneOtp() }, 401);
  const byMail = known?.ch === "em", v = { phone: known && !byMail ? known.phone : digits(o?.phone) };
  if (!o || typeof o !== "object" || !/^KS-[\w-]{4,24}$/.test(o.no ?? "") || !Array.isArray(o.items) || !o.items.length || o.items.length > 40) return fail(req, "order");
  if (JSON.stringify(o).length > 60_000) return fail(req, "order");
  if (digits(o.phone) !== v.phone) return fail(req, "phone_mismatch", 403);
  if (byMail && (v.phone.length < 8 || v.phone.length > 15)) return fail(req, "phone");
  if (byMail) {
    const { count } = await db.from("orders").select("no", { count: "exact", head: true }).eq("data->>email", known.phone).eq("status", "pending").gte("created_at", since(24 * 3600_000));
    if ((count ?? 0) >= 5) return fail(req, "rate", 429);
  }
  const ch = byMail ? "em" : o.ch === "vb" ? "vb" : "wa", lang = LANGS.includes(o.lang) ? o.lang : "sq";
  const coupon = str(o.coupon, 40).toUpperCase();
  const cat = await catalog();
  if (!known) {
    // Kodsuz sipariş: fiyat kataloğu şart, numara ve IP başına sınır var.
    if (v.phone.length < 8 || v.phone.length > 15) return fail(req, "phone");
    if (!cat) return fail(req, "setup", 503);
    const n = async (q: any) => (await q).count ?? 0;
    const head = { count: "exact" as const, head: true };
    const [perPhone, perIp, all] = await Promise.all([
      n(db.from("orders").select("no", head).eq("phone", v.phone).eq("status", "pending").gte("created_at", since(24 * 3600_000))),
      n(db.from("auth_fail").select("id", head).eq("ip", ip(req)).eq("kind", "order").gte("at", since(60 * 60_000))),
      n(db.from("auth_fail").select("id", head).eq("kind", "order").gte("at", since(60 * 60_000))),
    ]);
    if (perPhone >= 3 || perIp >= 10 || all >= 120) return fail(req, "rate", 429);
    if (!(await turnstileOk(req, b?.ts))) return fail(req, "bot", 403);
    await db.from("auth_fail").insert({ ip: ip(req), kind: "order" });
  }
  let total = Number(o.total), take: unknown = null, priced: Record<string, unknown> = {};
  if (cat) {
    const live = ["pending", "change", "confirmed", "preparing", "shipped", "delivered"];
    const cnt = async (f: (q: any) => any) => (await f(db.from("orders").select("no", { count: "exact", head: true }).in("status", live))).count ?? 0;
    const ctx = {
      now: now(),
      couponUses: coupon ? await cnt((q) => q.eq("coupon", coupon)) : 0,
      phoneCouponUses: coupon ? Math.max(await cnt((q) => q.eq("coupon", coupon).eq("phone", v.phone)), byMail ? await cnt((q) => q.eq("coupon", coupon).eq("data->>email", known.phone)) : 0) : 0,
      phoneOrders: Math.max(await cnt((q) => q.eq("phone", v.phone)), byMail ? await cnt((q) => q.eq("data->>email", known.phone)) : 0),
    };
    const p = priceOrder(o, cat, ctx);
    if (!p.ok) return json(req, { error: p.err, info: p.info ?? "" }, 409);
    // Sitenin gösterdiği tutar sunucunun hesabından farklıysa (eski fiyat ya da oynanmış istek) sipariş alınmaz.
    if (Math.abs(p.total - Number(o.total)) > 0.011) return json(req, { error: "price", total: p.total }, 409);
    total = p.total; take = p.take;
    priced = { sub: p.sub, disc: p.disc, ship: p.ship, total: p.total, items: o.items.map((i: any, k: number) => ({ ...i, price: p.lines[k] })) };
  } else if (!(total > 0 && total < 5000)) return fail(req, "total");
  const data = { ...o, ...priced, coupon, ch, lang, status: "pending", at: now(), verified: !!known, email: byMail ? known.phone : undefined };
  const { data: res, error } = await db.rpc("place_order", { p_no: o.no, p_phone: v.phone, p_ch: ch, p_lang: lang, p_total: total, p_coupon: coupon || null, p_data: data, p_take: take });
  if (error) { console.error("place_order", error); return fail(req, "db", 500); }
  if (res === "duplicate") {
    // Aynı müşterinin tekrar denemesi mi, yoksa numara başka bir siparişe mi denk geldi? İkincisinde site yeni numara alır.
    const { data: d } = await db.from("orders").select("phone,data").eq("no", o.no).limit(1);
    const mine = d?.[0] && (byMail ? d[0].data?.email === known.phone : digits(d[0].phone) === v.phone);
    return fail(req, mine ? "duplicate" : "no_taken", 409);
  }
  if (typeof res === "string" && res.startsWith("stock:")) return json(req, { error: "stock", info: res.slice(6) }, 409);
  if (known) await sendStatus({ phone: o.phone, ch, lang, first: str(o.first, 40), no: o.no, email: byMail ? known.phone : "", data }, "received");
  return json(req, { ok: true, no: o.no, total });
}
async function myOrders(req: Request, b: any) {
  const v = await tokenPhone(String(b?.token ?? ""));
  if (!v) return fail(req, "unverified", 401);
  const byMail = v.ch === "em";
  const { data } = await db.from("orders").select("no,status,updated_at,data").eq(byMail ? "data->>email" : "phone", v.phone).order("created_at", { ascending: false }).limit(50);
  return json(req, { orders: (data ?? []).filter((r) => byMail ? r.data?.email === v.phone && r.data?.verified === true : digits(r.data?.phone) === v.phone).map((r) => ({ ...r.data, status: r.status })) });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: cors(req) });
  const path = new URL(req.url).pathname.replace(/^.*\/api/, "") || "/";
  try {
    if (req.method === "GET" && path === "/health") return json(req, { ok: true, wa: waOn(), vb: vbOn(), em: emOn(), emOtp: await mailOtp(), admin: adminKeyOk, bot: !!TS_SECRET, users: (await loadUsers()).length > 0 });
    if (req.method === "GET" && path === "/cfg") {
      const { data } = await db.from("settings").select("key,value,updated_at").in("key", ["cfg", "stock"]);
      const m = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
      const at = Math.max(0, ...(data ?? []).map((r) => Date.parse(r.updated_at)));
      const cfg = m.cfg && typeof m.cfg === "object" ? { ...m.cfg, coupons: publicCoupons(m.cfg.coupons) } : null;
      const mail = !phoneOtp() && await mailOtp();
      return json(req, { cfg, stock: m.stock ?? null, at, noOtp: !phoneOtp() && !mail, mail });
    }
    const b = req.method === "POST" ? await body(req) : {};
    if (b === null) return fail(req, "body");
    if (req.method === "POST" && path === "/otp/send") return await otpSend(req, b);
    if (req.method === "POST" && path === "/otp/verify") return await otpVerify(req, b);
    if (req.method === "POST" && path === "/login") return await login(req, b);
    if (req.method === "POST" && path === "/setup") return await setup(req, b);
    if (req.method === "POST" && path === "/order") return await orderCreate(req, b);
    if (req.method === "POST" && path === "/my-orders") return await myOrders(req, b);
    if (req.method === "POST" && path === "/track") {
      // Sipariş takibi: numara + telefonun son 4 hanesi. Kişisel bilgi dönmez, yalnızca durum.
      const no = str(b?.no, 30).toUpperCase(), l4 = digits(b?.last4);
      if (!/^KS-[\w-]{4,24}$/.test(no) || l4.length !== 4) return fail(req, "track");
      const { count } = await db.from("auth_fail").select("id", { count: "exact", head: true }).eq("ip", ip(req)).eq("kind", "track").gte("at", since(15 * 60_000));
      if ((count ?? 0) >= 15) return fail(req, "rate", 429);
      const { data } = await db.from("orders").select("no,status,updated_at,phone,data").eq("no", no).limit(1);
      const r = data?.[0];
      if (!r || !String(r.phone).endsWith(l4)) { await db.from("auth_fail").insert({ ip: ip(req), kind: "track" }); return fail(req, "track", 404); }
      return json(req, { no: r.no, status: r.status, updated: Date.parse(r.updated_at), at: r.data?.at, method: r.data?.method, total: r.data?.total });
    }
    if (req.method === "POST" && path === "/suggest") {
      const s = b?.s;
      if (!s || typeof s.text !== "string" || s.text.trim().length < 3 || s.text.length > 800) return fail(req, "suggest");
      const { count: all } = await db.from("suggestions").select("id", { count: "exact", head: true }).gte("created_at", since(60 * 60_000));
      const { count: mine } = await db.from("suggestions").select("id", { count: "exact", head: true }).eq("ip", ip(req)).gte("created_at", since(60 * 60_000));
      if ((all ?? 0) > 200 || (mine ?? 0) >= 5) return fail(req, "rate", 429);
      const id = str(s.id, 40).replace(/[^\w-]/g, "") || randToken();
      const clean = { id, at: now(), type: str(s.type, 20), text: str(s.text, 800), name: str(s.name, 80), phone: digits(s.phone).slice(0, 15), lang: LANGS.includes(s.lang) ? s.lang : "sq", status: "new" };
      await db.from("suggestions").insert({ id, data: clean, status: "new", ip: ip(req) });
      return json(req, { ok: true });
    }

    /* ---- panel (x-admin-token ya da x-admin-key) ---- */
    if (path.startsWith("/admin/")) {
      if (!adminKeyOk) return fail(req, "weak_key", 503);
      let meU: User | null = null;
      if (req.headers.get("x-admin-key")) {
        if (await fails(req, "admin") >= 10) return fail(req, "rate", 429);
        if (!isAdmin(req)) { await db.from("auth_fail").insert({ ip: ip(req), kind: "admin" }); return fail(req, "auth", 401); }
      } else {
        meU = await readToken(ADMIN_KEY, await loadUsers(), req.headers.get("x-admin-token") ?? "");
        if (!meU) return fail(req, "session", 401);
        if (meU.mustChange && path !== "/admin/me" && path !== "/admin/password") return fail(req, "must_change", 403);
        if (!can(meU.role, req.method, path)) return fail(req, "role", 403);
      }
      const role = meU?.role ?? "owner";
      if (req.method === "GET" && path === "/admin/me") return json(req, meU ? pub(meU) : { role });
      if (req.method === "POST" && path === "/admin/password") {
        if (!meU) return fail(req, "session", 401);
        if (await fails(req, "login") >= 8) return fail(req, "rate", 429);
        if (!okPass(b?.p)) return fail(req, "pass");
        if (!await checkPw(meU, String(b?.cur ?? ""))) { await db.from("auth_fail").insert({ ip: ip(req), kind: "login" }); return fail(req, "cur"); }
        const U = await loadUsers(), x = U.find((z) => z.u === meU!.u)!;
        Object.assign(x, await newPass(b.p), { mustChange: false });
        await saveUsers(U);
        return json(req, await makeToken(ADMIN_KEY, x, !!b.rem));
      }
      if (path === "/admin/users") return req.method === "GET" ? json(req, { users: (await loadUsers()).map(pub) }) : await usersPost(req, b, meU);
      if (req.method === "GET" && path === "/admin/cfg") {
        const { data } = await db.from("settings").select("key,value,updated_at").in("key", ["cfg", "stock"]);
        const m = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
        const at = Math.max(0, ...(data ?? []).map((r) => Date.parse(r.updated_at)));
        return json(req, { cfg: m.cfg ?? null, stock: m.stock ?? null, at });
      }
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
        if (b.notify !== false && ["confirmed", "preparing", "shipped", "delivered", "cancelled", "change"].includes(b.status)) sent = await sendStatus({ phone: row.phone, ch: row.ch, lang: row.lang, first: d.first, no: row.no, email: d.email, data: d }, b.status);
        return json(req, { ok: true, sent });
      }
      if (req.method === "POST" && path === "/admin/order") {
        const o = b?.order;
        if (!o?.no) return fail(req, "order");
        const { data: old } = await db.from("orders").select("*").eq("no", o.no).limit(1);
        const row = old?.[0];
        if (!row) return fail(req, "not_found", 404);
        // Durumu yalnız /admin/status değiştirir; e-posta ve dil siparişte ne ise öyle kalır.
        const nd = { ...o, status: row.status, email: row.data?.email, verified: row.data?.verified };
        await db.from("orders").update({ data: nd, total: Number(o.total) || 0, phone: digits(o.phone), updated_at: new Date().toISOString() }).eq("no", o.no);
        const sent = b.notify === true && row.ch === "em" && !["cancelled", "refused"].includes(row.status)
          ? await sendStatus({ phone: o.phone, ch: row.ch, lang: row.lang, first: str(o.first, 40), no: row.no, email: row.data?.email, data: nd }, "edited") : false;
        return json(req, { ok: true, sent });
      }
      if (req.method === "POST" && path === "/admin/cfg") {
        const rows: { key: string; value: unknown; updated_at: string }[] = [];
        const at = new Date().toISOString();
        if (role === "orders" || role === "catalog") {
          // Sipariş sorumlusu yalnız kuponları ve stoğu, katalog sorumlusu kuponlar dışında kalanı değiştirir.
          const { data } = await db.from("settings").select("key,value").in("key", ["cfg", "catalog"]);
          const m = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
          if (role === "orders") {
            const cp = Array.isArray(b?.cfg?.coupons) ? b.cfg.coupons : m.cfg?.coupons ?? [];
            b.cfg = { ...(m.cfg ?? {}), coupons: cp };
            b.catalog = m.catalog;
          } else if (b?.cfg && typeof b.cfg === "object") b.cfg.coupons = m.cfg?.coupons ?? [];
        }
        if (b?.cfg && typeof b.cfg === "object") {
          // Bir tarayıcı yanlışlıkla sitedeki (kodu gizlenmiş) kupon listesini gönderirse eski kodları koru.
          if (Array.isArray(b.cfg.coupons) && b.cfg.coupons.some((c: any) => c && !c.code && c.h)) {
            const { data } = await db.from("settings").select("value").eq("key", "cfg").limit(1);
            const old: any[] = data?.[0]?.value?.coupons ?? [];
            b.cfg.coupons = b.cfg.coupons.map((c: any) => c?.code ? c : old.find((x) => x?.code && cpHash(x.code) === c?.h) ?? null).filter(Boolean);
          }
          rows.push({ key: "cfg", value: b.cfg, updated_at: at });
        }
        if (b?.catalog && typeof b.catalog === "object") {
          b.catalog.coupons = Array.isArray(b.cfg?.coupons) ? b.cfg.coupons : (b.catalog.coupons ?? []);
          rows.push({ key: "catalog", value: b.catalog, updated_at: at });
        }
        if (b?.stock && typeof b.stock === "object") rows.push({ key: "stock", value: b.stock, updated_at: at });
        if (!rows.length) return fail(req, "cfg");
        const { error } = await db.from("settings").upsert(rows);
        if (error) return fail(req, "db", 500);
        return json(req, { ok: true, at: Date.parse(at) });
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
