"""kurs.json -> index.html. Emin olunamayan veride satış kapanır (güvenli taraf)."""
import json, re, sys
from html import escape as h
from pathlib import Path

HERE = Path(__file__).parent

def tl(kurus):
    lira, k = divmod(kurus, 100)
    s = f"{lira:,}".replace(",", ".")
    return f"{s},{k:02d} ₺" if k else f"{s} ₺"

def saniye(t):
    if not re.fullmatch(r"\d{2}:[0-5]\d:[0-5]\d", t):
        raise ValueError(f"süre biçimi: {t}")
    a, b, c = map(int, t.split(":"))
    return a * 3600 + b * 60 + c

def sure(sn):
    s, d = divmod(round(sn / 60), 60)
    return f"{s} sa {d} dk"

def satilabilir(d):
    f, u = d.get("fiyat_kurus"), d.get("satin_al_url", "")
    return type(f) is int and f > 0 and u.startswith("https://astrologyturk.com/")

def fiyat_blogu(d):
    if not satilabilir(d):
        return f'<p class="fiyat-yok">Fiyat ve kayıt için bize ulaşın.</p><a class="btn" href="tel:{h(d["telefon"])}">Bizi arayın</a>'
    f, e = d["fiyat_kurus"], d.get("eski_fiyat_kurus")
    eski = ""
    if d.get("eski_fiyat_onayli") is True and type(e) is int and e > f:
        eski = f' <s>{tl(e)}</s> <span class="ind">%{(e - f) * 100 // e} indirim</span>'
    return f'<p class="fiyat"><b>{tl(f)}</b>{eski}</p><a class="btn" href="{h(d["satin_al_url"])}">Eğitime katıl</a>'

def li(xs):
    return "".join(f"<li>{h(x)}</li>" for x in xs)

ARKA = ('<svg viewBox="0 0 100 170" aria-hidden="true"><g fill="none" stroke="#d9b25f"><rect x="4" y="4" width="92" height="162" rx="6"/>'
        '<rect x="9" y="9" width="82" height="152" rx="4" stroke-width=".4"/><circle cx="50" cy="85" r="22"/>'
        + "".join(f'<path d="M50 49v9" transform="rotate({a} 50 85)"/>' for a in range(0, 360, 30))
        + '</g><path fill="#d9b25f" d="M58 70a17 17 0 1 0 0 30a21 21 0 0 1 0-30z"/></svg>')

def kart_adlari(d):
    return {k: ad for ds in d["ders_kartlari"] for k, ad in ds}

def vitrin(d):
    ad = kart_adlari(d)
    return "".join(
        f'<a class="c c{i}" style="--d:{i * 260 + 300}ms" href="#ders-{ders}"><span class="in"><span class="back">{ARKA}</span>'
        f'<img src="img/kart/{h(k)}.jpg" alt="{h(ad[k])} kartı" width="360" height="620"></span><em>{h(ad[k])}<small>Ders {ders}</small></em></a>'
        for i, (k, ders) in enumerate(d["vitrin"]))

def yolculuk(d):
    cikti = []
    for i, ((ad, konu, vs), kartlar) in enumerate(zip(d["dersler"], d["ders_kartlari"]), 1):
        deste = "".join(
            f'<figure><img src="img/kart/{h(k)}.jpg" alt="" loading="lazy" width="360" height="620"><figcaption>{h(n)}</figcaption></figure>'
            for k, n in kartlar)
        cikti.append(
            f'<li class="ders" id="ders-{i}"><span class="no" aria-hidden="true">{i}</span><div><h3>Ders {i}: {h(ad)}</h3>'
            f'<p class="sure">{len(vs)} video · {sure(sum(map(saniye, vs)))}</p>'
            + (f'<div class="deste">{deste}</div>' if deste else "")
            + f'<ul>{li(konu)}</ul></div></li>')
    return "".join(cikti)

def render(d, sablon):
    if len(d["dersler"]) != len(d["ders_kartlari"]):
        raise ValueError("her ders için bir kart listesi gerekli")
    toplam = sum(saniye(v) for _, _, vs in d["dersler"] for v in vs)
    videolar = sum(len(vs) for _, _, vs in d["dersler"])
    sss = "".join(f"<details><summary>{h(s)}</summary><p>{h(c)}</p></details>" for s, c in d["sss"])
    satis = satilabilir(d)
    url = h(d["satin_al_url"] if satis else "tel:" + d["telefon"])
    fiyat = tl(d["fiyat_kurus"]) if satis else ""
    dugme = f'<a class="btn" href="{url}">' + (f"Eğitime katıl · {fiyat}" if satis else "Kayıt için arayın") + "</a>"
    alanlar = {
        "ALTBASLIK": h(d["altbaslik"]), "EGITMEN": h(d["egitmen"]), "UNVAN": h(d["unvan"]), "TEL": h(d["telefon"]),
        "DERSSAYISI": str(len(d["dersler"])), "VIDEO": str(videolar), "SURE": sure(toplam), "OGREN": li(d["ogreneceksin"]),
        "GEREK": li(d["gereklilikler"]), "SSS": sss, "VITRIN": vitrin(d), "YOLCULUK": yolculuk(d),
        "DUGME": dugme, "FIYAT": fiyat_blogu(d),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: alanlar[m.group(1)], sablon)

if __name__ == "__main__":
    d = json.loads((HERE / "kurs.json").read_text(encoding="utf-8"))
    html = render(d, (HERE / "sablon.html").read_text(encoding="utf-8"))
    (HERE / "index.html").write_text(html, encoding="utf-8")
    print("index.html yazıldı; satış", "açık" if satilabilir(d) else "KAPALI")
