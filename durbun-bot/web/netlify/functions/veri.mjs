// Bot -> POST (X-Bot-Anahtar), tarayıcı -> GET (X-Sifre). Veri Netlify Blobs'ta tek kayıt olarak durur.
// Netlify > Site configuration > Environment variables: BOT_ANAHTAR ve SITE_SIFRE tanımlanmalı.
import { createHash, timingSafeEqual } from "node:crypto";
import { getStore } from "@netlify/blobs";

const esit = (a, b) => {
  const h = (x) => createHash("sha256").update(String(x)).digest();
  return Boolean(b) && timingSafeEqual(h(a), h(b));
};

export default async (req) => {
  const store = getStore("durbun");
  if (req.method === "POST") {
    if (!esit(req.headers.get("x-bot-anahtar") || "", process.env.BOT_ANAHTAR)) {
      return new Response("yetkisiz", { status: 401 });
    }
    const govde = await req.text();
    if (govde.length > 3_000_000) return new Response("çok büyük", { status: 413 });
    try {
      JSON.parse(govde);
    } catch {
      return new Response("geçersiz json", { status: 400 });
    }
    await store.set("son", govde);
    return new Response("ok");
  }
  if (req.method === "GET") {
    if (!esit(req.headers.get("x-sifre") || "", process.env.SITE_SIFRE)) {
      await new Promise((r) => setTimeout(r, 800)); // şifre denemesini yavaşlat
      return Response.json({ hata: "şifre" }, { status: 401 });
    }
    const v = await store.get("son");
    return new Response(v || "{}", {
      headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }
  return new Response("", { status: 405 });
};

export const config = { path: "/api/veri" };
