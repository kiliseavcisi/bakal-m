"""Canlı siteden içeriği çeker: icerik/*.json ve img/icerik/. Gereken: Pillow."""
import hashlib, io, json, re, time, urllib.request, urllib.error
from urllib.parse import urlparse, quote
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image

HERE = Path(__file__).parent
KOK = "https://astrologyturk.com"
SAYFALAR = ["anasayfa", "astroloji-egitimi", "tarot", "dogum-haritasi-danismanligi", "horary-soru-astrolojisi",
            "rektefikasyon-danismanligi", "dogum-haritasi-ongoru-analizi", "vaka-analizi-danismanligi"]
YASAK = re.compile(r"garanti|dünyada bir ilk|dünyada ilk|uluslar\s*aras[ıi] geçerli|ISO 9001", re.I)
IZINLI = {"p", "h2", "h3", "h4", "ul", "ol", "li", "strong", "em", "b", "i", "blockquote", "br"}

def al(url, baslik=False):
    for deneme in range(4):
        try:
            istek = urllib.request.Request(quote(url, safe=":/?&=%_-.,~+#"), headers={"User-Agent": "GenericFetcher/1.0"})
            with urllib.request.urlopen(istek, timeout=40) as r:
                return (r.read(), r.headers) if baslik else r.read()
        except urllib.error.URLError:
            if deneme == 3:
                raise
            time.sleep(10 * (deneme + 1))

def gorsel(url, en=900):
    ad = hashlib.sha1(url.encode()).hexdigest()[:10] + ".jpg"
    hedef = HERE / "img/icerik" / ad
    if not hedef.exists():
        im = Image.open(io.BytesIO(al(url))).convert("RGB")
        im.thumbnail((en, en * 2))
        im.save(hedef, quality=80)
    return "img/icerik/" + ad

class Sayfa(HTMLParser):
    """Elementor gövdesindeki metin bloklarını ve görselleri sırayla toplar."""
    BLOK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "section"}
    def __init__(s):
        super().__init__(); s.derin = 0; s.atla = 0; s.tampon = ""; s.blok = []; s.gorseller = []
    def bosalt(s):
        t = " ".join(s.tampon.split()); s.tampon = ""
        if t: s.blok.append(t)
    def handle_starttag(s, t, a):
        a = dict(a)
        if t in ("script", "style"): s.atla += 1
        if t == "div" and a.get("data-elementor-type") == "wp-page": s.derin = 1; return
        if not s.derin: return
        if t in s.BLOK: s.bosalt()
        if t == "div": s.derin += 1
        if t == "img":
            u = a.get("data-src") or a.get("src") or ""
            if u.startswith(KOK + "/wp-content/uploads/") and "layerslider" not in u: s.gorseller.append(u)
    def handle_endtag(s, t):
        if t in ("script", "style"): s.atla -= 1
        if not s.derin: return
        if t in s.BLOK: s.bosalt()
        if t == "div": s.derin -= 1
    def handle_data(s, d):
        if s.derin and not s.atla: s.tampon += d

class Temiz(HTMLParser):
    """Blog HTML'i: yalnız izinli etiketler kalır, hiçbir öznitelik taşınmaz."""
    def __init__(s):
        super().__init__(); s.o = []; s.atla = 0; s.acik = []
    def handle_starttag(s, t, a):
        if t in ("script", "style", "iframe", "form"): s.atla += 1
        elif t in IZINLI and not s.atla:
            s.o.append(f"<{t}>")
            if t != "br": s.acik.append(t)
    def handle_endtag(s, t):
        if t in ("script", "style", "iframe", "form"): s.atla -= 1
        elif t in s.acik and not s.atla:
            while s.acik:
                x = s.acik.pop(); s.o.append(f"</{x}>")
                if x == t: break
    def handle_data(s, d):
        if not s.atla: s.o.append(escape(d, quote=False))

def temizle(ham):
    p = Temiz(); p.feed(ham); p.close()
    html = "".join(p.o) + "".join(f"</{x}>" for x in reversed(p.acik))
    html = re.sub(r"<(p|h2|h3|h4)>(?:(?!</\1>).)*?(?:%s)(?:(?!</\1>).)*?</\1>" % YASAK.pattern, "", html, flags=re.I | re.S)
    return re.sub(r"<(p|h2|h3|h4|li)>\s*</\1>", "", html).strip()

def main():
    sayfalar = {}
    for slug in SAYFALAR:
        p = Sayfa(); p.feed(al(f"{KOK}/{slug}/").decode("utf-8", "replace")); p.bosalt()
        if not p.blok: raise SystemExit(f"boş sayfa: {slug}")
        gorseller = []
        for u in dict.fromkeys(p.gorseller):
            if u.endswith(".png"): continue  # süsleme görselleri
            gorseller.append(gorsel(u))
        sayfalar[slug] = {"bloklar": p.blok, "gorseller": gorseller}
        time.sleep(1)
    yazilar, ham, no, toplam = [], [], 1, None
    while toplam is None or no <= toplam:
        veri, basliklar = al(f"{KOK}/wp-json/wp/v2/posts?per_page=50&page={no}&_embed=wp:featuredmedia", baslik=True)
        ham += json.loads(veri); toplam = int(basliklar["X-WP-TotalPages"]); adet = int(basliklar["X-WP-Total"]); no += 1
        time.sleep(2)
    if len(ham) != adet:
        raise SystemExit(f"yazı sayısı tutmuyor: {len(ham)}/{adet}")
    for y in ham:
        medya = (y.get("_embedded", {}).get("wp:featuredmedia") or [{}])[0].get("source_url")
        resim = ""
        if medya:
            try:
                resim = gorsel(medya, 720)
                time.sleep(0.4)
            except Exception as h:  # görsel inmezse yazı görselsiz yayınlanır
                print("görsel atlandı:", medya, h)
        yazilar.append({"slug": y["slug"], "yol": urlparse(y["link"]).path, "tarih": y["date"][:10],
                        "baslik": unescape(y["title"]["rendered"]),
                        "ozet": " ".join(unescape(re.sub("<[^>]+>", " ", y["excerpt"]["rendered"])).split()),
                        "govde": temizle(y["content"]["rendered"]), "gorsel": resim})
    for slug in ("kvkk", "gizlilik-politikasi"):
        veri = json.loads(al(f"{KOK}/wp-json/wp/v2/pages?slug={slug}&_fields=content"))
        html = temizle(veri[0]["content"]["rendered"]) if veri else ""
        if len(re.sub("<[^>]+>", "", html)) < 300: raise SystemExit(f"yasal sayfa boş: {slug}")
        sayfalar[slug] = {"html": html}
    for ad, veri in (("sayfalar", sayfalar), ("blog", yazilar)):
        (HERE / f"icerik/{ad}.json").write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(sayfalar), "sayfa,", len(yazilar), "yazı")

if __name__ == "__main__":
    main()
