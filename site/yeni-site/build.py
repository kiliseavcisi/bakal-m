"""icerik/*.json + kurs.json -> HTML sayfaları. Emin olunamayan veride satış kapanır."""
import json, re, shutil, sys
from html import escape as h
from pathlib import Path

HERE = Path(__file__).parent
CANLI = "https://astrologyturk.com"
YASAK = re.compile(r"garanti|dünyada bir ilk|dünyada ilk|uluslar\s*aras[ıi] geçerli|ISO 9001", re.I)
EGITIM = [("tarot-egitimi", "Tarot Eğitimi"), ("astroloji-egitimi", "Astroloji Eğitimi")]
DANISMANLIK = [("tarot", "Tarot Danışmanlığı"), ("dogum-haritasi-danismanligi", "Doğum Haritası Danışmanlığı"),
               ("horary-soru-astrolojisi", "Horary: Soru Astrolojisi"), ("rektefikasyon-danismanligi", "Rektifikasyon Danışmanlığı"),
               ("dogum-haritasi-ongoru-analizi", "Yıllık Öngörü Analizi"), ("vaka-analizi-danismanligi", "Vaka Analizi Danışmanlığı")]
ADRES = "https://astrologyturk.com"
SAYFA_BASI = 12
# Eğitmen metinlerinde yalnız açık yazım yanlışları düzeltilir; liste onaya açıktır.
YAZIM = [("Şuan", "Şu an"), ("şuan", "şu an"), ("Taratolog", "Tarolog"), ("taktir", "takdir"), ("farkettim", "fark ettim"),
         ("yolcuğunuz", "yolculuğunuz"), ("yükletebileceğini", "yükseltebileceğini"), ("Yada ", "Ya da "), ("görk yüzü", "gökyüzü"),
         ("surunun", "sorunun"), ("bir bir bilgidir", "bir bilgidir"), ("Rektefikasyon", "Rektifikasyon")]

def duzelt(t):
    for a, b in YAZIM:
        t = t.replace(a, b)
    return t

def dosya(slug):
    """Yazı adresinden güvenli dosya adı."""
    ad = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")
    if not ad:
        raise ValueError(f"yazı adresi: {slug}")
    return f"yazi-{ad[:90]}"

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

def menu(aktif, yayin):
    def a(slug, ad):
        cur = ' aria-current="page"' if slug == aktif else ""
        return f'<a href="{slug}.html"{cur}>{h(ad)}</a>'
    def grup(ad, ogeler):
        return f'<details name="menu"><summary>{ad}</summary><div>{"".join(a(*o) for o in ogeler)}</div></details>'
    giris = "" if yayin else f'<a href="{CANLI}/wp-login.php">Giriş</a>'
    son = a("blog", "Blog") + a("hakkimizda", "Hakkımızda") + a("iletisim", "İletişim") + giris
    masa = a("index", "Anasayfa") + grup("Eğitimler", EGITIM) + grup("Danışmanlık", DANISMANLIK) + son
    mob = (a("index", "Anasayfa") + "<b>Eğitimler</b>" + "".join(a(*o) for o in EGITIM)
           + "<b>Danışmanlık</b>" + "".join(a(*o) for o in DANISMANLIK) + "<b>Diğer</b>" + son)
    return f'<nav class="masa" aria-label="Ana menü">{masa}</nav><details class="mob"><summary>Menü</summary><nav aria-label="Mobil menü">{mob}</nav></details>'

def iskelet(aktif, baslik, govde, tel, yayin=False, ozet="", ad="", ust="", alt="", ek=""):
    ad = ad or aktif
    ozet = kisalt(ozet or "Tarot ve astroloji eğitimleri, kişiye özel danışmanlık ve gökyüzü günlüğü. Gizem Yılmaz ile Astrologyturk Akademi.", 155)
    tam = "Tarot ve Astroloji Eğitimi, Danışmanlık – Astrologyturk" if ad == "index" else f"{h(baslik)} – Astrologyturk Akademi"
    yol = "" if ad == "index" else f"{ad}.html"
    bas_ek = f'<link rel="canonical" href="{ADRES}/{yol}">' if yayin else '<meta name="robots" content="noindex">'
    if ad == "404":
        bas_ek = '<meta name="robots" content="noindex"><base href="/">' if yayin else '<meta name="robots" content="noindex">'
    return f'''<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{bas_ek}
<meta name="theme-color" content="#100b22">
<title>{tam}</title>
<meta name="description" content="{h(ozet)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="tr_TR">
<meta property="og:title" content="{tam}">
<meta property="og:description" content="{h(ozet)}">
<meta property="og:image" content="{ADRES}/img/kartlar.jpg">
<link rel="icon" href="img/logo.png">
<link rel="stylesheet" href="stil.css">
</head>
<body{"" if alt else ' style="padding-bottom:0"'}>
<a class="atla" href="#icerik">İçeriğe geç</a>
<header><div class="w"><a href="index.html"><img src="img/logo.png" alt="Astrologyturk Akademi" width="100" height="100"></a>{menu(aktif, yayin)}{ust}</div></header>
<main id="icerik">
{govde}
</main>
<footer><div class="w"><a href="tel:{h(tel)}">0552 878 03 35</a><a href="mailto:info@astrologyturk.com">info@astrologyturk.com</a><a href="kvkk.html">KVKK</a><a href="gizlilik-politikasi.html">Gizlilik Politikası</a><a href="https://www.instagram.com/astrologyturk/">Instagram</a><a href="https://www.youtube.com/@Astrologyturk">YouTube</a></div></footer>
{alt}<script src="js/menu.js"></script>
{ek}</body>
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
        deste = "".join(f'<figure><img src="img/kart/k/{h(k)}.webp" alt="" loading="lazy" width="180" height="310"><figcaption>{h(n)}</figcaption></figure>' for k, n in kartlar)
        cikti.append(f'<li class="ders" id="ders-{i}"><span class="no" aria-hidden="true">{i}</span><div><h3>Ders {i}: {h(ad)}</h3>'
                     f'<p class="sure">{len(vs)} video · {sure(sum(map(saniye, vs)))}</p>'
                     + (f'<div class="deste">{deste}</div>' if deste else "") + f'<ul>{li(konu)}</ul></div></li>')
    return "".join(cikti)

def tarot_egitimi(d, sablon, yayin=False):
    if len(d["dersler"]) != len(d["ders_kartlari"]):
        raise ValueError("her ders için bir kart listesi gerekli")
    satis = satilabilir(d)
    wpsiz = yayin and d.get("satin_al_url", "").startswith(CANLI + "/courses/")
    url = h("tel:" + d["telefon"] if wpsiz or not satis else d["satin_al_url"])
    cagri = "Kayıt için arayın" if wpsiz else "Eğitime katıl"
    dugme = f'<a class="btn" href="{url}">' + (f'{cagri} · {tl(d["fiyat_kurus"])}' if satis else "Kayıt için arayın") + "</a>"
    if satis:
        f, e = d["fiyat_kurus"], d.get("eski_fiyat_kurus")
        eski = ""
        if d.get("eski_fiyat_onayli") is True and type(e) is int and e > f:
            eski = f' <s>{tl(e)}</s> <span class="ind">%{(e - f) * 100 // e} indirim</span>'
        fiyat = f'<p class="fiyat"><b>{tl(f)}</b>{eski}</p><a class="btn" href="{url}">{cagri}</a>'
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
    if yayin:  # eski mağaza kapanacağı için kitap bağlantısı yayınlanmaz
        govde = re.sub(r'<p><a href="https://astrologyturk\.com/urun/[^"]*">Kitabı inceleyin</a></p>', "<p>Kitap için bizi arayın.</p>", govde)
    ders = {"@context": "https://schema.org", "@type": "Course", "name": d["baslik"], "description": d["altbaslik"],
            "provider": {"@type": "Organization", "name": "Astrologyturk Akademi"}, "inLanguage": "tr"}
    govde += '<script type="application/ld+json">' + json.dumps(ders, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    return iskelet("tarot-egitimi", "Tarot Eğitimi", govde, d["telefon"], yayin, d["altbaslik"], ust=dugme, alt=f'<aside class="bar" aria-label="Kayıt">{dugme}</aside>')

# ---------- diğer sayfalar ----------
# Yeni sitede karşılığı olmayan şeyi vaat eden cümleler çıkarılır (form, hesaplayıcı, not alanı).
OLMAYAN = re.compile(r"yıl kartı hesaplama|talep formu|not kısmına|satın alabilir|Daha sonra size en yakın hissettiğiniz")

def temiz_metin(t):
    cumleler = re.split(r"(?<=[.!?…])\s+", t)
    t = " ".join(c for c in cumleler if not OLMAYAN.search(c)).strip()
    return t.replace("duurmu", "durumu").replace("pek işse", "pek işe").replace("İngilizce de ", "İngilizcede ")

def paragraflar(bloklar, en_az=70):
    ham = [temiz_metin(b) for b in bloklar if len(b) >= en_az and not YASAK.search(b)]
    sonuc = []
    for p in ham:
        # aynı ya da daha uzun bir paragrafın içinde geçen metin tekrar basılmaz
        anahtar = p.rstrip(" .!…😊😉")
        if anahtar and not any(anahtar in q for q in sonuc):
            sonuc = [q for q in sonuc if q.rstrip(" .!…😊😉") not in p] + [p]
    return sonuc

def sorular(bloklar):
    return list(dict.fromkeys(b for b in bloklar if b.endswith("?") and 12 < len(b) < 70 and "Nasıl Verilir" not in b and "Nedir" not in b and not b.startswith("Nasıl")))[:8]

def bas(baslik, alt=""):
    return f'<div class="bas"><div class="w"><h1>{h(baslik)}</h1>' + (f"<p>{alt}</p>" if alt else "") + "</div></div>"

def iletisim_dugmeleri(tel, ad="Danışmanlık için arayın"):
    return (f'<div class="dugmeler"><a class="btn" href="tel:{h(tel)}">{ad}</a>'
            f'<a class="btn bos" href="mailto:info@astrologyturk.com">E-posta gönderin</a></div>')

def kutu(href, baslik, metin, gorsel="", ust=""):
    img = f'<img src="{h(gorsel)}" alt="" loading="lazy" width="720" height="480">' if gorsel else ""
    return f'<li><a class="kutu" href="{href}">{img}<div>{ust}<h3>{h(baslik)}</h3><p>{h(metin)}</p></div></a></li>'

def kisalt(t, n=130):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

UYARI = '<p class="uyari">Astroloji ve tarot içerikleri farkındalık amaçlıdır; kesin öngörü ya da tıbbi, hukuki, finansal tavsiye değildir.</p>'
ACIKLAMA = {
    "tarot": "Gizem Yılmaz ile çevrim içi tarot danışmanlığı: kartlarını sen seçersin, sorunu birlikte okuruz.",
    "dogum-haritasi-danismanligi": "Doğum haritası danışmanlığı: kişilik, yetenek, kariyer ve ilişkilerine haritan üzerinden birlikte bakalım.",
    "rektefikasyon-danismanligi": "Doğum saatini bilmiyorsan: yaşadığın olaylardan yola çıkan rektifikasyon danışmanlığı.",
    "vaka-analizi-danismanligi": "Tekrar eden döngüler ve çıkmazlar için astroloji ve tarotla vaka analizi.",
    "dogum-haritasi-ongoru-analizi": "Yıllık doğum haritası analizi: tutulmalar ve geçişlerin haritana etkisi.",
    "horary-soru-astrolojisi": "Horary soru astrolojisi: aklına takılan tek bir soru için o anın haritası.",
}
SURE = {"tarot": "Çevrim içi, yaklaşık 45 dakika", "vaka-analizi-danismanligi": "Canlı seans, yaklaşık 60 dakika",
        "dogum-haritasi-danismanligi": "Çevrim içi, kaydı size gönderilir", "dogum-haritasi-ongoru-analizi": "Canlı çevrim içi, kaydı size gönderilir",
        "rektefikasyon-danismanligi": "Sonuç PDF olarak gönderilir", "horary-soru-astrolojisi": "Sorunun aklına geldiği tarih, saat ve il gerekir"}

def bolumler(paragraf):
    """Uzun metin: ilk dördü görünür, kalanı açılır."""
    ilk = "".join(f"<p>{h(p)}</p>" for p in paragraf[:4])
    kalan = "".join(f"<p>{h(p)}</p>" for p in paragraf[4:])
    return ilk + (f'<details class="devam"><summary>Devamını oku</summary>{kalan}</details>' if kalan else "")

def danismanlik(slug, ad, v, tel, yayin):
    bloklar = [duzelt(b) for b in v["bloklar"]]
    paragraf = paragraflar(bloklar)
    if not paragraf:
        raise ValueError(f"boş sayfa: {slug}")
    soru = sorular(bloklar)
    gorseller = "".join(f'<img src="{h(g)}" alt="" loading="lazy" width="600" height="400">' for g in v["gorseller"][:2])
    ozet = (f'<div class="ozet"><p><b>{h(SURE[slug])}</b><br>Ücret ve randevu günü için arayın ya da e-posta gönderin.</p>'
            + iletisim_dugmeleri(tel) + "</div>")
    govde = (bas(ad) + '<section><div class="w yan"><div class="metin">' + ozet
             + (f'<h2>Bu sorular tanıdık mı?</h2><ul class="sorular">{li(soru)}</ul>' if soru else "")
             + "<h2>Nasıl çalışıyoruz?</h2>" + bolumler(paragraf) + UYARI
             + f"</div><aside>{gorseller}</aside></div></section>")
    return iskelet(slug, ad, govde, tel, yayin, ACIKLAMA[slug])

def moduller(bloklar):
    """Ana sayfadaki 'Modül N - Ad' satırı ve ardından gelen konu satırı."""
    return [(b, bloklar[i + 1]) for i, b in enumerate(bloklar[:-1]) if re.match(r"Modül \d - ", b)]

def astroloji(s, tel, yayin):
    mods = moduller(s["anasayfa"]["bloklar"])
    if not mods:
        raise ValueError("astroloji modülleri bulunamadı")
    liste = "".join(f'<li class="ders"><span class="no" aria-hidden="true">{i}</span><div><h3>{h(a)}</h3><p>{h(k)}</p></div></li>' for i, (a, k) in enumerate(mods, 1))
    metin = "".join(f"<p>{h(p)}</p>" for p in paragraflar([duzelt(b) for b in s["astroloji-egitimi"]["bloklar"]], 120))
    govde = (bas("Pratik Bilgiler Astrolojisi", "Temel seviye, 6 modül. Modülleri tek tek ya da tamamını alabilirsiniz.")
             + f'<section><div class="w"><h2 class="gizli">Modüller</h2><ol class="yol">{liste}</ol><div class="metin">{metin}'
             + '<div class="dugmeler">' + (f'<a class="btn" href="tel:{h(tel)}">Fiyat ve kayıt için arayın</a>' if yayin else f'<a class="btn" href="{CANLI}/courses/">Modülleri ve fiyatları görün</a>') + "</div></div></div></section>")
    return iskelet("astroloji-egitimi", "Astroloji Eğitimi", govde, tel, yayin, "Pratik Bilgiler Astrolojisi: temel seviye 6 modül.")

def biyografi(s):
    b = s["anasayfa"]["bloklar"]
    i, j = b.index("Gizem Yılmaz Hakkında"), next(n for n, x in enumerate(b) if x.startswith("Ve benim yolculuğum"))
    return [x if x.rstrip().endswith((".", "!", "?", "…", ":", "😊", "😉")) else x.rstrip() + "." for x in (duzelt(y) for y in b[i + 1:j + 1] if not YASAK.search(y))]

def basliklar(html):
    """Yazı içi başlıklar h1'den sonra seviye atlamaz."""
    onceki, acik = 1, []
    def yeni(m):
        nonlocal onceki
        if m[1]:
            return f"</h{acik.pop() if acik else m[2]}>"
        onceki = max(2, min(int(m[2]), onceki + 1))
        acik.append(onceki)
        return f"<h{onceki}{m[3]}>"
    return re.sub(r"<(/?)h([1-6])([^>]*)>", yeni, html)

def yazi_kutulari(yazilar):
    return "".join(kutu(f'{dosya(y["slug"])}.html', y["baslik"], kisalt(y["ozet"]), y["gorsel"], tarih(y["tarih"])) for y in yazilar)

MERAKLAR = [("Cüzdanım nerede?", "horary-soru-astrolojisi", "Soru astrolojisi"),
            ("Doğum saatimi tam bilmiyorum.", "rektefikasyon-danismanligi", "Rektifikasyon"),
            ("Bu yıl beni ne sınayacak?", "dogum-haritasi-ongoru-analizi", "Yıllık öngörü"),
            ("İlişkimde neden hep aynı şey oluyor?", "tarot", "Tarot danışmanlığı"),
            ("Yeteneğim gerçekte ne?", "dogum-haritasi-danismanligi", "Doğum haritası"),
            ("Bu döngüden neden çıkamıyorum?", "vaka-analizi-danismanligi", "Vaka analizi")]

def cekilis(kartlar):
    veri = json.dumps([{"ad": k["ad"], "soru": k["soru"], "img": f'img/kart/{k["no"]}.jpg', "ders": 2 if k["no"] <= 10 else 3} for k in kartlar], ensure_ascii=False).replace("<", "\\u003c")
    deste = "".join(f'<button type="button" class="kapali" style="--i:{i}" aria-label="Kapalı kart {i + 1}, çek">{ARKA}</button>' for i in range(7))
    yuvalar = "".join(f'<li class="yuva"><span>{ad}</span><div class="yer"></div><p class="kad"></p><p class="ksoru"></p></li>' for ad in ("Geride kalan", "Şu an", "Önündeki"))
    return f'''<div class="masa-kart"><div class="w">
<h1>Aklından bir soru geçir. <span>Sonra üç kart çek.</span></h1>
<p class="kimlik">Gizem Yılmaz ile <a href="tarot-egitimi.html">tarot</a> ve <a href="astroloji-egitimi.html">astroloji eğitimi</a>, <a href="#sorular">kişiye özel danışmanlık</a>.</p>
<p class="alt" id="yonerge" aria-live="polite">Sorunu tut. Hazır olduğunda desteden ilk kartını seç.</p>
<noscript><p class="alt">Kart çekmek için tarayıcında JavaScript açık olmalı.</p></noscript>
<div id="deste">{deste}</div>
<ol id="acilim">{yuvalar}</ol>
<div id="sonuc" hidden><p class="buyuk">Üç kartı tek tek bilmek kolay. <span>Birbirine ne söylediklerini duymak ayrı bir iş.</span></p>
<div class="dugmeler"><a class="btn" href="tarot-egitimi.html">Kartları okumayı öğren</a><a class="btn bos" href="tarot.html">Soruna birlikte bakalım</a><button type="button" class="btn bos" id="karistir">Yeniden karıştır</button></div></div>
<p class="not">Bu bir kehanet değil; kartlar sana düşünecek bir soru verir.</p>
</div></div>
<script type="application/json" id="kartlar">{veri}</script>'''

def anasayfa(d, s, yazilar, kartlar, yayin=False):
    meraklar = "".join(f'<li><a href="{k}.html"><q>{h(soru)}</q><span>{h(ad)} →</span></a></li>' for soru, k, ad in MERAKLAR)
    egitim = (kutu("tarot-egitimi.html", "Tarot Eğitimi", "78 kartı ezberlemeden, hikâyeleriyle okumayı öğren.", "img/kartlar.jpg")
              + kutu("astroloji-egitimi.html", "Astroloji Eğitimi", "Kendi haritanı okumaya 6 modülde başla.", (s["astroloji-egitimi"]["gorseller"] or [""])[0]))
    govde = f'''{cekilis(kartlar)}
<section id="sorular"><div class="w"><h2>Seni buraya hangi soru getirdi?</h2><ul class="meraklar">{meraklar}</ul></div></section>
<section class="koyu"><div class="w"><h2>Cevabı kendin okumak istersen</h2><ul class="izgara">{egitim}</ul></div></section>
<section><div class="w iki"><div><h2>"Tarot benim önceleri tesadüf gibi gördüğüm…"</h2><p>Gizem Yılmaz yaklaşık 20 yıl önce kartların üzerindeki sembolleri kendi kendine çözmeye çalışarak başladı.</p><div class="dugmeler"><a class="btn bos" href="hakkimizda.html">Hikâyenin devamı</a></div></div><img class="belge" src="img/ders.jpg" alt="Tarot açılımı" loading="lazy"></div></section>
<section class="koyu"><div class="w"><h2>Gökyüzü yazıları</h2><ul class="izgara">{yazi_kutulari(yazilar[:3])}</ul><div class="dugmeler"><a class="btn bos" href="blog.html">Tüm yazılar</a></div></div></section>'''
    return iskelet("index", "Anasayfa", govde, d["telefon"], yayin, ek='<script src="js/gsap.min.js"></script>\n<script src="js/cekilis.js"></script>\n')

def yayinlanacak(yazilar, beklet):
    eksik = set(beklet) - {y["slug"] for y in yazilar}
    if eksik:
        raise ValueError(f"beklet.json'da olmayan yazı: {sorted(eksik)}")
    return [y for y in yazilar if y["slug"] not in beklet]

def sayfalar(d, s, yazilar, sablon, kartlar, yayin=False):
    tel = d["telefon"]
    if yayin:
        yazilar = yayinlanacak(yazilar, oku("icerik/beklet.json"))
    cikti = {"index": anasayfa(d, s, yazilar, kartlar, yayin), "tarot-egitimi": tarot_egitimi(d, sablon, yayin),
             "astroloji-egitimi": astroloji(s, tel, yayin)}
    for slug, ad in DANISMANLIK:
        cikti[slug] = danismanlik(slug, ad, s[slug], tel, yayin)

    adet = max(1, -(-len(yazilar) // SAYFA_BASI))
    ad_no = lambda n: "blog" if n == 1 else f"blog-{n}"
    for n in range(1, adet + 1):
        gezinti = ((f'<a class="btn bos" href="{ad_no(n - 1)}.html">← Daha yeni</a>' if n > 1 else "")
                   + f"<span>Sayfa {n} / {adet}</span>"
                   + (f'<a class="btn bos" href="{ad_no(n + 1)}.html">Daha eski →</a>' if n < adet else ""))
        govde = (bas("Blog", "Gökyüzü günlüğü ve haftalık yorumlar.")
                 + f'<section><div class="w"><h2 class="gizli">Yazılar, sayfa {n}</h2><ul class="izgara">{yazi_kutulari(yazilar[(n - 1) * SAYFA_BASI:n * SAYFA_BASI])}</ul>'
                 + f'<nav class="sayfalama" aria-label="Blog sayfaları">{gezinti}</nav></div></section>')
        cikti[ad_no(n)] = iskelet("blog", "Blog" if n == 1 else f"Blog, sayfa {n}", govde, tel, yayin, f"Haftalık gökyüzü yorumları, yeni ay, dolunay ve tutulma yazıları. Sayfa {n} / {adet}.", ad=ad_no(n))

    for y in yazilar:
        ad = dosya(y["slug"])
        if ad in cikti:
            raise ValueError(f"aynı dosya adı: {ad}")
        kapak = f'<img class="kapak" src="{h(y["gorsel"])}" alt="" width="720" height="420">' if y["gorsel"] else ""
        govde = (f'<div class="bas"><div class="w"><h1>{h(y["baslik"])}</h1><p>{tarih(y["tarih"])}</p></div></div>'
                 f'<section><article class="w metin">{kapak}{basliklar(y["govde"])}{UYARI}<div class="dugmeler"><a class="btn bos" href="blog.html">Tüm yazılar</a></div></article></section>')
        cikti[ad] = iskelet("blog", y["baslik"], govde, tel, yayin, y["ozet"], ad=ad)

    bio = "".join(f"<p>{h(x)}</p>" for x in biyografi(s))
    cikti["hakkimizda"] = iskelet("hakkimizda", "Hakkımızda",
        bas("Gizem Yılmaz", "Astrolog ve tarolog, Astrologyturk Akademi kurucusu.")
        + f'<section><div class="w yan"><div class="metin">{bio}<h2>Astrologyturk</h2><p>Eğitimli ve sertifikalı, etik değerleri olan bir ekip olarak kişilerin farkındalık geliştirmesine ve kendileri için faydalı seçimler yapmasına destek oluyoruz.</p>'
        + iletisim_dugmeleri(tel, "Bizi arayın") + '</div><aside><img src="img/ders.jpg" alt="Tarot açılımı yapan eğitmen" width="600" height="400"></aside></div></section>', tel, yayin,
        "Gizem Yılmaz: astrolog, tarolog ve Astrologyturk Akademi kurucusu.")
    cikti["iletisim"] = iskelet("iletisim", "İletişim", bas("İletişim", "Eğitim, kayıt ve danışmanlık soruları için telefon ya da e-posta.")
        + f'<section><div class="w metin"><h2>0552 878 03 35</h2><p>info@astrologyturk.com</p>{iletisim_dugmeleri(tel, "Arayın")}</div></section>', tel, yayin,
        "Eğitim, kayıt ve danışmanlık için telefon: 0552 878 03 35, e-posta: info@astrologyturk.com.")
    for slug, ad in (("kvkk", "KVKK Aydınlatma Metni"), ("gizlilik-politikasi", "Gizlilik Politikası")):
        cikti[slug] = iskelet(slug, ad, bas(ad) + f'<section><div class="w metin">{s[slug]["html"]}</div></section>', tel, yayin, f"Astrologyturk Akademi {ad}.")
    cikti["404"] = iskelet("404", "Sayfa bulunamadı",
        bas("Bu kart destede yok.", "Aradığınız sayfa taşınmış ya da kaldırılmış.")
        + '<section><div class="w"><div class="dugmeler"><a class="btn" href="index.html">Anasayfaya dön</a><a class="btn bos" href="blog.html">Blog</a></div></div></section>', tel, yayin)
    return cikti

def veriler():
    return (oku("kurs.json"), oku("icerik/sayfalar.json"), oku("icerik/blog.json"),
            (HERE / "sablon.html").read_text(encoding="utf-8"), oku("icerik/kartlar.json"))

def hepsi(yayin=False):
    return sayfalar(*veriler(), yayin=yayin)

def yonlendirmeler(yazilar):
    """Eski WordPress adresleri -> yeni dosyalar (301)."""
    sayfa = ["tarot-egitimi", "astroloji-egitimi", "blog", "iletisim", "kvkk", "gizlilik-politikasi"] + [k for k, _ in DANISMANLIK]
    satirlar = [f"/{s}/ /{s}.html 301" for s in sayfa]
    satirlar += ["/anasayfa/ / 301", "/akademi/ /tarot-egitimi.html 302", "/courses/* /tarot-egitimi.html 302", "/urun/* /iletisim.html 302"]
    beklet = oku("icerik/beklet.json")
    satirlar += [f'{y["yol"]} /blog.html 302' if y["slug"] in beklet else f'{y["yol"]} /{dosya(y["slug"])}.html 301' for y in yazilar]
    return "\n".join(satirlar) + "\n"

def yayin_yaz(hedef):
    cikti = hepsi(yayin=True)
    yazilar = oku("icerik/blog.json")
    if hedef.exists():
        shutil.rmtree(hedef)
    hedef.mkdir()
    for klasor in ("img", "fonts", "js"):
        shutil.copytree(HERE / klasor, hedef / klasor)
    shutil.copy(HERE / "stil.css", hedef / "stil.css")
    for ad, html in cikti.items():
        (hedef / f"{ad}.html").write_text(html, encoding="utf-8")
    url = "".join(f"<url><loc>{ADRES}/{'' if ad == 'index' else ad + '.html'}</loc></url>" for ad in cikti if ad != "404")
    (hedef / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{url}</urlset>', encoding="utf-8")
    (hedef / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {ADRES}/sitemap.xml\n", encoding="utf-8")
    (hedef / "_redirects").write_text(yonlendirmeler(yazilar), encoding="utf-8")
    (hedef / "_headers").write_text("/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'\n", encoding="utf-8")
    return len(cikti)

if __name__ == "__main__":
    if "--yayin" in sys.argv:
        print(yayin_yaz(HERE / "dist"), "sayfa dist/ içine yazıldı")
        raise SystemExit
    cikti = hepsi()  # önce hepsi üretilir; hata varsa hiçbir dosya yazılmaz
    for eski in HERE.glob("*.html"):
        if eski.name != "sablon.html" and eski.stem not in cikti:
            eski.unlink()
    for ad, html in cikti.items():
        (HERE / f"{ad}.html").write_text(html, encoding="utf-8")
    print(len(cikti), "sayfa yazıldı")
