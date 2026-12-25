// Sipariş mailine eklenen ürün listesi, tutar ve adres. Adlar tarayıcıdan gelir: kısaltılır ve HTML'e kaçışlı yazılır.
const M: Record<string, Record<string, string>> = {
  sq: { items: "Çfarë porosite", cItems: "Porosia e anuluar", cNote: "Nuk ke asgjë për të paguar për këtë porosi.", disc: "Zbritja", ship: "Dërgesa", free: "Falas", total: "Totali", cod: "Paguan me para në dorë kur ta marrësh porosinë.", to: "Dërgohet te", fix: "Diçka nuk është në rregull? Përgjigju këtij email-i ose na shkruaj në WhatsApp (+383 49 822 618) çfarë duhet ndryshuar. E rregullojmë para se ta përgatisim porosinë." },
  en: { items: "What you ordered", cItems: "Cancelled order", cNote: "You have nothing to pay for this order.", disc: "Discount", ship: "Delivery", free: "Free", total: "Total", cod: "You pay in cash when the order arrives.", to: "Delivering to", fix: "Something not right? Reply to this email or message us on WhatsApp (+383 49 822 618) and tell us what to change. We'll fix it before we prepare your order." },
  tr: { items: "Aldığın ürünler", cItems: "İptal edilen sipariş", cNote: "Bu sipariş için ödeme yapmayacaksın.", disc: "İndirim", ship: "Teslimat", free: "Ücretsiz", total: "Toplam", cod: "Ödemeyi sipariş gelince nakit yaparsın.", to: "Teslimat adresi", fix: "Bir yanlışlık mı var? Bu maili yanıtla ya da WhatsApp'tan (+383 49 822 618) neyin değişeceğini yaz. Siparişini hazırlamadan önce düzeltiriz." },
  sr: { items: "Šta si poručio", cItems: "Otkazana porudžbina", cNote: "Za ovu porudžbinu ne plaćaš ništa.", disc: "Popust", ship: "Dostava", free: "Besplatno", total: "Ukupno", cod: "Plaćaš gotovinom kad porudžbina stigne.", to: "Adresa dostave", fix: "Nešto nije u redu? Odgovori na ovaj imejl ili nam piši na WhatsApp (+383 49 822 618) šta treba promeniti. Ispravićemo pre nego što pripremimo porudžbinu." },
};
const esc = (x: string) => x.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));
const cut = (v: unknown, n: number) => { const s = String(v ?? "").replace(/[\u0000-\u001f]/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "…" : s; };

export function orderList(o: any, lang: string, canFix: boolean, off = false): { html: string; text: string } {
  const l = M[lang] ?? M.sq, L = off ? { ...l, items: l.cItems, cod: l.cNote } : l; // off: iptal maili, adres ve ödeme notu yok
  const eur = (n: unknown) => { const s = (Number(n) || 0).toFixed(2); return lang === "en" ? "€" + s : s.replace(".", ",") + " €"; };
  const items = (Array.isArray(o?.items) ? o.items : []).slice(0, 40).map((i: any) => {
    const qty = Math.max(1, Number(i?.qty) || 1);
    return { n: `${qty} × ${cut(i?.name, 90) || "-"}`, d: cut(i?.d, 400), p: eur((Number(i?.price) || 0) * qty) };
  });
  const sums: [string, string][] = [];
  if (Number(o?.disc) > 0) sums.push([L.disc, "−" + eur(o.disc)]);
  sums.push([L.ship, Number(o?.ship) > 0 ? eur(o.ship) : L.free]);
  const to = off ? "" : [cut(o?.gift ? o?.rName : o?.name, 80), cut(o?.addr, 160), cut(o?.city, 60)].filter(Boolean).join(", ");
  const td = "padding:9px 0;border-bottom:1px solid #eadfd6;font-size:15px;line-height:1.4;vertical-align:top";
  const row = (a: string, b: string, st = td) => `<tr><td style="${st}">${a}</td><td style="${st};text-align:right;white-space:nowrap;padding-left:12px">${b}</td></tr>`;
  const html = `<h2 style="font-family:Georgia,serif;font-size:18px;color:#5e1424;margin:26px 0 4px">${L.items}</h2><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;color:#3a2a26">`
    + items.map((i: any) => row(`<b>${esc(i.n)}</b>${i.d ? `<br><span style="font-size:13px;color:#6d5a54">${esc(i.d)}</span>` : ""}`, i.p)).join("")
    + sums.map(([a, b]) => row(a, b)).join("")
    + row(`<b>${L.total}</b>`, `<b>${eur(o?.total)}</b>`, "padding:12px 0 0;font-size:17px;color:#5e1424") + "</table>"
    + `<p style="font-size:14px;line-height:1.5;margin:8px 0 0">${L.cod}</p>`
    + (to ? `<p style="font-size:14px;line-height:1.5;margin:16px 0 0"><b>${L.to}:</b> ${esc(to)}</p>` : "")
    + (canFix ? `<p style="font-size:14px;line-height:1.5;margin:20px 0 0;padding:14px 16px;background:#f7f1ea;border-radius:10px">${L.fix}</p>` : "");
  const text = `\n\n${L.items}:\n` + items.map((i: any) => `- ${i.n}: ${i.p}${i.d ? "\n  " + i.d : ""}`).join("\n") + "\n\n"
    + sums.map(([a, b]) => `${a}: ${b}`).join("\n") + `\n${L.total}: ${eur(o?.total)}\n${L.cod}` + (to ? `\n\n${L.to}: ${to}` : "") + (canFix ? `\n\n${L.fix}` : "");
  return { html, text };
}
