"""icerik/*.json + kurs.json -> HTML sayfaları. Emin olunamayan veride satış kapanır."""
import json, re
from html import escape as h
from pathlib import Path

HERE = Path(__file__).parent
CANLI = "https://astrologyturk.com"
YASAK = re.compile(r"garanti|dünyada bir ilk|dünyada ilk|uluslar\s*aras[ıi] geçerli|ISO 9001", re.I)
EGITIM = [("tarot-egitimi", "Tarot Eğitimi"), ("astroloji-egitimi", "Astroloji Eğitimi")]
DANISMANLIK = [("tarot", "Tarot Danışmanlığı"), ("dogum-haritasi-danismanligi", "Doğum Haritası Danışmanlığı"),
               ("horary-soru-astrolojisi", "Horary: Soru Astrolojisi"), ("rektefikasyon-danismanligi", "Rektifikasyon Danışmanlığı"),
               ("dogum-haritasi-ongoru-analizi", "Yıllık Öngörü Analizi"), ("vaka-analizi-danismanligi", "Vaka Analizi Danışmanlığı")]
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()

def oku(ad):
    return json.loads((HERE / ad).read_text(encoding="utf-8"))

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

def tarih(iso):
    y, a, g = map(int, iso.split("-"))
    return f'<time datetime="{h(iso)}">{g} {AYLAR[a - 1]} {y}</time>'

def satilabilir(d):
    f, u = d.get("fiyat_kurus"), d.get("satin_al_url", "")
    return type(f) is int and f > 0 and u.startswith(CANLI + "/")

def li(xs):
    return "".join(f"<li>{h(x)}</li>" for x in xs)

def menu(aktif, tel):
    def a(slug, ad):
        cur = ' aria-current="page"' if slug == aktif else ""
        return f'<a href="{slug}.html"{cur}>{h(ad)}</a>'
    def grup(ad, ogeler):
        return f'<details name="menu"><summary>{ad}</summary><div>{"".join(a(*o) for o in ogeler)}</div></details>'
    giris = f'<a href="{CANLI}/wp-login.php">Giriş</a>'
    son = a("blog", "Blog") + a("hakkimizda", "Hakkımızda") + a("iletisim", "İletişim") + giris
    masa = a("index", "Anasayfa") + grup("Eğitimler", EGITIM) + grup("Danışmanlık", DANISMANLIK) + son
    mob = (a("index", "Anasayfa") + "<b>Eğitimler</b>" + "".join(a(*o) for o in EGITIM)
           + "<b>Danışmanlık</b>" + "".join(a(*o) for o in DANISMANLIK) + "<b>Diğer</b>" + son)
    return f'<nav class="masa" aria-label="Ana menü">{masa}</nav><details class="mob"><summary>Menü</summary><div>{mob}</div></details>'

def iskelet(aktif, baslik, govde, tel, ust="", alt=""):
    return f'''<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta name="theme-color" content="#100b22">
<title>{h(baslik)} – Astrologyturk Akademi</title>
<link rel="stylesheet" href="stil.css">
</head>
<body{"" if alt else ' style="padding-bottom:0"'}>
<header><div class="w"><a href="index.html"><img src="img/logo.png" alt="Astrologyturk Akademi" width="100" height="100"></a>{menu(aktif, tel)}{ust}</div></header>
<main>
{govde}
</main>
<footer><div class="w"><a href="tel:{h(tel)}">0552 878 03 35</a><a href="mailto:info@astrologyturk.com">info@astrologyturk.com</a><a href="{CANLI}/kvkk/">KVKK</a><a href="{CANLI}/gizlilik-politikasi/">Gizlilik Politikası</a><a href="https://www.instagram.com/astrologyturk/">Instagram</a><a href="https://www.youtube.com/@Astrologyturk">YouTube</a></div></footer>
{alt}</body>
</html>
'''

# ---------- tarot eğitimi ----------
ARKA = ('<svg viewBox="0 0 100 170" aria-hidden="true"><g fill="none" stroke="#d9b25f"><rect x="4" y="4" width="92" height="162" rx="6"/>'
        '<rect x="9" y="9" width="82" height="152" rx="4" stroke-width=".4"/><circle cx="50" cy="85" r="22"/>'
        + "".join(f'<path d="M50 49v9" transform="rotate({a} 50 85)"/>' for a in range(0, 360, 30))
        + '</g><path fill="#d9b25f" d="M58 70a17 17 0 1 0 0 30a21 21 0 0 1 0-30z"/></svg>')

def vitrin(d, hedef=""):
    ad = {k: n for ds in d["ders_kartlari"] for k, n in ds}
    return "".join(
        f'<a class="c c{i}" style="--d:{i * 260 + 300}ms" href="{hedef}#ders-{ders}"><span class="in"><span class="back">{ARKA}</span>'
        f'<img src="img/kart/{h(k)}.jpg" alt="{h(ad[k])} kartı" width="360" height="620"></span><em>{h(ad[k])}<small>Ders {ders}</small></em></a>'
        for i, (k, ders) in enumerate(d["vitrin"]))

def yolculuk(d):
    cikti = []
    for i, ((ad, konu, vs), kartlar) in enumerate(zip(d["dersler"], d["ders_kartlari"]), 1):
        deste = "".join(f'<figure><img src="img/kart/{h(k)}.jpg" alt="" loading="lazy" width="360" height="620"><figcaption>{h(n)}</figcaption></figure>' for k, n in kartlar)
        cikti.append(f'<li class="ders" id="ders-{i}"><span class="no" aria-hidden="true">{i}</span><div><h3>Ders {i}: {h(ad)}</h3>'
                     f'<p class="sure">{len(vs)} video · {sure(sum(map(saniye, vs)))}</p>'
                     + (f'<div class="deste">{deste}</div>' if deste else "") + f'<ul>{li(konu)}</ul></div></li>')
    return "".join(cikti)

def tarot_egitimi(d, sablon):
    if len(d["dersler"]) != len(d["ders_kartlari"]):
        raise ValueError("her ders için bir kart listesi gerekli")
    satis = satilabilir(d)
    url = h(d["satin_al_url"] if satis else "tel:" + d["telefon"])
    dugme = f'<a class="btn" href="{url}">' + (f'Eğitime katıl · {tl(d["fiyat_kurus"])}' if satis else "Kayıt için arayın") + "</a>"
    if satis:
        f, e = d["fiyat_kurus"], d.get("eski_fiyat_kurus")
        eski = ""
        if d.get("eski_fiyat_onayli") is True and type(e) is int and e > f:
            eski = f' <s>{tl(e)}</s> <span class="ind">%{(e - f) * 100 // e} indirim</span>'
        fiyat = f'<p class="fiyat"><b>{tl(f)}</b>{eski}</p><a class="btn" href="{url}">Eğitime katıl</a>'
    else:
        fiyat = f'<p>Fiyat ve kayıt için bize ulaşın.</p><a class="btn" href="{url}">Bizi arayın</a>'
    alanlar = {
        "ALTBASLIK": h(d["altbaslik"]), "EGITMEN": h(d["egitmen"]), "UNVAN": h(d["unvan"]),
        "DERSSAYISI": str(len(d["dersler"])), "VIDEO": str(sum(len(v) for _, _, v in d["dersler"])),
        "SURE": sure(sum(saniye(v) for _, _, vs in d["dersler"] for v in vs)), "OGREN": li(d["ogreneceksin"]),
        "GEREK": li(d["gereklilikler"]), "VITRIN": vitrin(d), "YOLCULUK": yolculuk(d), "DUGME": dugme, "FIYAT": fiyat,
        "SSS": "".join(f"<details><summary>{h(s)}</summary><p>{h(c)}</p></details>" for s, c in d["sss"]),
    }
    govde = re.sub(r"\{\{(\w+)\}\}", lambda m: alanlar[m.group(1)], sablon)
    return iskelet("tarot-egitimi", "Tarot Eğitimi", govde, d["telefon"], ust=dugme, alt=f'<div class="bar">{dugme}</div>')

# ---------- diğer sayfalar ----------
def paragraflar(bloklar, en_az=70):
    return list(dict.fromkeys(b for b in bloklar if len(b) >= en_az and not YASAK.search(b)))

def sorular(bloklar):
    return list(dict.fromkeys(b for b in bloklar if b.endswith("?") and 12 < len(b) < 70 and "Nasıl Verilir" not in b and "Nedir" not in b and not b.startswith("Nasıl")))[:8]

def bas(baslik, alt=""):
    return f'<div class="bas"><div class="w"><h1>{h(baslik)}</h1>' + (f"<p>{alt}</p>" if alt else "") + "</div></div>"

def iletisim_dugmeleri(tel, ad="Danışmanlık için arayın"):
    return (f'<div class="dugmeler"><a class="btn" href="tel:{h(tel)}">{ad}</a>'
            f'<a class="btn bos" href="mailto:info@astrologyturk.com">E-posta gönderin</a></div>')

def kutu(href, baslik, metin, gorsel="", ust=""):
    img = f'<img src="{h(gorsel)}" alt="" loading="lazy">' if gorsel else ""
    return f'<li><a class="kutu" href="{href}">{img}<div>{ust}<h3>{h(baslik)}</h3><p>{h(metin)}</p></div></a></li>'

def kisalt(t, n=130):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def danismanlik(slug, ad, v, tel):
    metin = "".join(f"<p>{h(p)}</p>" for p in paragraflar(v["bloklar"]))
    if not metin:
        raise ValueError(f"boş sayfa: {slug}")
    soru = sorular(v["bloklar"])
    gorseller = "".join(f'<img src="{h(g)}" alt="" loading="lazy">' for g in v["gorseller"][:2])
    govde = (bas(ad) + '<section><div class="w yan"><div class="metin">'
             + (f'<ul class="sorular">{li(soru)}</ul>' if soru else "") + metin + iletisim_dugmeleri(tel)
             + f"</div><aside>{gorseller}</aside></div></section>")
    return iskelet(slug, ad, govde, tel)

def moduller(bloklar):
    """Ana sayfadaki 'Modül N - Ad' satırı ve ardından gelen konu satırı."""
    return [(b, bloklar[i + 1]) for i, b in enumerate(bloklar[:-1]) if re.match(r"Modül \d - ", b)]

def astroloji(s, tel):
    mods = moduller(s["anasayfa"]["bloklar"])
    if not mods:
        raise ValueError("astroloji modülleri bulunamadı")
    liste = "".join(f'<li class="ders"><span class="no" aria-hidden="true">{i}</span><div><h3>{h(a)}</h3><p>{h(k)}</p></div></li>' for i, (a, k) in enumerate(mods, 1))
    metin = "".join(f"<p>{h(p)}</p>" for p in paragraflar(s["astroloji-egitimi"]["bloklar"], 120))
    govde = (bas("Pratik Bilgiler Astrolojisi", "Temel seviye, 6 modül. Modülleri tek tek ya da tamamını alabilirsiniz.")
             + f'<section><div class="w"><ol class="yol">{liste}</ol><div class="metin">{metin}'
             + f'<div class="dugmeler"><a class="btn" href="{CANLI}/courses/">Modülleri ve fiyatları görün</a></div></div></div></section>')
    return iskelet("astroloji-egitimi", "Astroloji Eğitimi", govde, tel)

def biyografi(s):
    b = s["anasayfa"]["bloklar"]
    i, j = b.index("Gizem Yılmaz Hakkında"), next(n for n, x in enumerate(b) if x.startswith("Ve benim yolculuğum"))
    return [x for x in b[i + 1:j + 1] if not YASAK.search(x)]

def yazi_kutulari(yazilar):
    return "".join(kutu(f'yazi-{y["slug"]}.html', y["baslik"], kisalt(y["ozet"]), y["gorsel"], tarih(y["tarih"])) for y in yazilar)

MERAKLAR = [("Cüzdanım nerede?", "horary-soru-astrolojisi", "Soru astrolojisi"),
            ("Doğum saatimi tam bilmiyorum.", "rektefikasyon-danismanligi", "Rektifikasyon"),
            ("Bu yıl beni ne sınayacak?", "dogum-haritasi-ongoru-analizi", "Yıllık öngörü"),
            ("İlişkimde neden hep aynı şey oluyor?", "tarot", "Tarot danışmanlığı"),
            ("Yeteneğim gerçekte ne?", "dogum-haritasi-danismanligi", "Doğum haritası"),
            ("Bu döngüden neden çıkamıyorum?", "vaka-analizi-danismanligi", "Vaka analizi")]

def cekilis(kartlar):
    veri = json.dumps([{"ad": k["ad"], "soru": k["soru"], "img": f'img/kart/{k["no"]}.jpg', "ders": 2 if k["no"] <= 10 else 3} for k in kartlar], ensure_ascii=False).replace("<", "\\u003c")
    deste = "".join(f'<button type="button" class="kapali" style="--i:{i}" aria-label="Kapalı kart {i + 1}, çek">{ARKA}</button>' for i in range(7))
    yuvalar = "".join(f'<li class="yuva"><span>{ad}</span><div class="yer"></div><h3></h3><p></p></li>' for ad in ("Geride kalan", "Şu an", "Önündeki"))
    return f'''<div class="masa-kart"><div class="w">
<h1>Aklından bir soru geçir. <span>Sonra üç kart çek.</span></h1>
<p class="alt" id="yonerge" aria-live="polite">Sorunu tut. Hazır olduğunda desteden ilk kartını seç.</p>
<noscript><p class="alt">Kart çekmek için tarayıcında JavaScript açık olmalı.</p></noscript>
<div id="deste">{deste}</div>
<ol id="acilim">{yuvalar}</ol>
<div id="sonuc" hidden><p class="buyuk">Üç kartı tek tek bilmek kolay. <span>Birbirine ne söylediklerini duymak ayrı bir iş.</span></p>
<div class="dugmeler"><a class="btn" href="tarot-egitimi.html">Kartları okumayı öğren</a><a class="btn bos" href="tarot.html">Soruna birlikte bakalım</a><button type="button" class="btn bos" id="karistir">Yeniden karıştır</button></div></div>
<p class="not">Bu bir kehanet değil; kartlar sana düşünecek bir soru verir.</p>
</div></div>
<script type="application/json" id="kartlar">{veri}</script>'''

def anasayfa(d, s, yazilar, kartlar):
    meraklar = "".join(f'<li><a href="{k}.html"><q>{h(soru)}</q><span>{h(ad)} →</span></a></li>' for soru, k, ad in MERAKLAR)
    egitim = (kutu("tarot-egitimi.html", "Tarot Eğitimi", "78 kartı ezberlemeden, hikâyeleriyle okumayı öğren.", "img/kartlar.jpg")
              + kutu("astroloji-egitimi.html", "Astroloji Eğitimi", "Kendi haritanı okumaya 6 modülde başla.", (s["astroloji-egitimi"]["gorseller"] or [""])[0]))
    govde = f'''{cekilis(kartlar)}
<section><div class="w"><h2>Seni buraya hangi soru getirdi?</h2><ul class="meraklar">{meraklar}</ul></div></section>
<section class="koyu"><div class="w"><h2>Cevabı kendin okumak istersen</h2><ul class="izgara">{egitim}</ul></div></section>
<section><div class="w iki"><div><h2>"Tarot benim önceleri tesadüf gibi gördüğüm…"</h2><p>Gizem Yılmaz yaklaşık 20 yıl önce kartların üzerindeki sembolleri kendi kendine çözmeye çalışarak başladı.</p><div class="dugmeler"><a class="btn bos" href="hakkimizda.html">Hikâyenin devamı</a></div></div><img class="belge" src="img/ders.jpg" alt="Tarot açılımı" loading="lazy"></div></section>
<section class="koyu"><div class="w"><h2>Gökyüzü günlüğü</h2><ul class="izgara">{yazi_kutulari(yazilar[:3])}</ul><div class="dugmeler"><a class="btn bos" href="blog.html">Tüm yazılar</a></div></div></section>'''
    sayfa = iskelet("index", "Anasayfa", govde, d["telefon"])
    return sayfa.replace("</body>", '<script src="js/gsap.min.js"></script>\n<script src="js/cekilis.js"></script>\n</body>')

def sayfalar(d, s, yazilar, sablon, kartlar):
    tel = d["telefon"]
    cikti = {"index": anasayfa(d, s, yazilar, kartlar), "tarot-egitimi": tarot_egitimi(d, sablon), "astroloji-egitimi": astroloji(s, tel)}
    for slug, ad in DANISMANLIK:
        cikti[slug] = danismanlik(slug, ad, s[slug], tel)
    cikti["blog"] = iskelet("blog", "Blog", bas("Blog", "Gökyüzü günlüğü ve haftalık yorumlar.")
        + f'<section><div class="w"><ul class="izgara">{yazi_kutulari(yazilar)}</ul><div class="dugmeler"><a class="btn bos" href="{CANLI}/blog/">Daha eski yazılar</a></div></div></section>', tel)
    for y in yazilar:
        if not re.fullmatch(r"[a-z0-9%_-]+", y["slug"]):
            raise ValueError(f"yazı adresi: {y['slug']}")
        kapak = f'<img class="kapak" src="{h(y["gorsel"])}" alt="">' if y["gorsel"] else ""
        govde = (f'<div class="bas"><div class="w"><h1>{h(y["baslik"])}</h1><p>{tarih(y["tarih"])}</p></div></div>'
                 f'<section><article class="w metin">{kapak}{y["govde"]}<div class="dugmeler"><a class="btn bos" href="blog.html">Tüm yazılar</a></div></article></section>')
        cikti[f'yazi-{y["slug"]}'] = iskelet("blog", y["baslik"], govde, tel)
    bio = "".join(f"<p>{h(x)}</p>" for x in biyografi(s))
    cikti["hakkimizda"] = iskelet("hakkimizda", "Hakkımızda",
        bas("Gizem Yılmaz", "Astrolog ve tarolog, Astrologyturk Akademi kurucusu.")
        + f'<section><div class="w yan"><div class="metin">{bio}<h2>Astrologyturk</h2><p>Eğitimli ve sertifikalı, etik değerleri olan bir ekip olarak kişilerin farkındalık geliştirmesine ve kendileri için faydalı seçimler yapmasına destek oluyoruz.</p>'
        + iletisim_dugmeleri(tel, "Bizi arayın") + '</div><aside><img src="img/ders.jpg" alt="Tarot açılımı yapan eğitmen"></aside></div></section>', tel)
    cikti["iletisim"] = iskelet("iletisim", "İletişim", bas("İletişim", "Eğitim, kayıt ve danışmanlık soruları için telefon ya da e-posta.")
        + f'<section><div class="w metin"><h2>0552 878 03 35</h2><p>info@astrologyturk.com</p>{iletisim_dugmeleri(tel, "Arayın")}</div></section>', tel)
    return cikti

def hepsi():
    return sayfalar(oku("kurs.json"), oku("icerik/sayfalar.json"), oku("icerik/blog.json"), (HERE / "sablon.html").read_text(encoding="utf-8"), oku("icerik/kartlar.json"))

if __name__ == "__main__":
    cikti = hepsi()  # önce hepsi üretilir; hata varsa hiçbir dosya yazılmaz
    for eski in HERE.glob("*.html"):
        if eski.name != "sablon.html" and eski.stem not in cikti:
            eski.unlink()
    for ad, html in cikti.items():
        (HERE / f"{ad}.html").write_text(html, encoding="utf-8")
    print(len(cikti), "sayfa yazıldı")
