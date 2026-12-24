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
    return f'<p class="fiyat"><b>{tl(f)}</b>{eski}</p><a class="btn" href="{h(d["satin_al_url"])}">Kursa kaydol</a>'

def li(xs):
    return "".join(f"<li>{h(x)}</li>" for x in xs)

def render(d, sablon):
    toplam = sum(saniye(v) for _, _, vs in d["dersler"] for v in vs)
    videolar = sum(len(vs) for _, _, vs in d["dersler"])
    dersler = "".join(
        f'<details{" open" if i == 0 else ""}><summary><span>Ders {i+1}: {h(ad)}</span><small>{len(vs)} video · {sure(sum(map(saniye, vs)))}</small></summary><ul>{li(konu)}</ul></details>'
        for i, (ad, konu, vs) in enumerate(d["dersler"]))
    sss = "".join(f"<details><summary><span>{h(s)}</span></summary><p>{h(c)}</p></details>" for s, c in d["sss"])
    alanlar = {
        "BASLIK": h(d["baslik"]), "ALTBASLIK": h(d["altbaslik"]), "EGITMEN": h(d["egitmen"]),
        "UNVAN": h(d["unvan"]), "TEL": h(d["telefon"]), "DERSSAYISI": str(len(d["dersler"])),
        "VIDEO": str(videolar), "SURE": sure(toplam), "OGREN": li(d["ogreneceksin"]),
        "DERSLER": dersler, "GEREK": li(d["gereklilikler"]), "SSS": sss, "FIYAT": fiyat_blogu(d),
        "BAR": (f'<b>{tl(d["fiyat_kurus"])}</b><a class="btn" href="{h(d["satin_al_url"])}">Kursa kaydol</a>'
                if satilabilir(d) else f'<b>Kayıt için</b><a class="btn" href="tel:{h(d["telefon"])}">Bizi arayın</a>'),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: alanlar[m.group(1)], sablon)

if __name__ == "__main__":
    d = json.loads((HERE / "kurs.json").read_text(encoding="utf-8"))
    html = render(d, (HERE / "sablon.html").read_text(encoding="utf-8"))
    (HERE / "index.html").write_text(html, encoding="utf-8")
    print("index.html yazıldı; satış", "açık" if satilabilir(d) else "KAPALI")
