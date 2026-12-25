import copy, json, re, unittest
from build import DANISMANLIK, HERE, YASAK, paragraflar, dosya, hepsi, oku, saniye, tarot_egitimi, tl, yonlendirmeler

D = oku("kurs.json")
T = (HERE / "sablon.html").read_text(encoding="utf-8")
S = hepsi()
Y = hepsi(yayin=True)

def sayfa(**k):
    d = copy.deepcopy(D); d.update(k); return tarot_egitimi(d, T)

class Testler(unittest.TestCase):
    def test_fiyat_bozuksa_satis_kapali(self):
        for f in (None, 0, -1, "5500", 55.0):
            s = sayfa(fiyat_kurus=f)
            self.assertNotIn("Eğitime katıl", s); self.assertIn("Bizi arayın", s)
    def test_yabanci_baglanti_satisi_kapatir(self):
        self.assertNotIn("Eğitime katıl", sayfa(satin_al_url="http://test.local/x"))
    def test_onaysiz_eski_fiyat_gizli(self):
        self.assertNotIn("7.500", sayfa())
        self.assertIn("%26 indirim", sayfa(eski_fiyat_onayli=True))
    def test_sayi_ve_sure(self):
        self.assertEqual(tl(123456705), "1.234.567,05 ₺")
        with self.assertRaises(ValueError): saniye("1:99:00")
        with self.assertRaises(ValueError): sayfa(ders_kartlari=[])
    def test_html_kacisi(self):
        self.assertNotIn("<script>x", sayfa(altbaslik="<script>x"))
    def test_menudeki_sayfalar_var(self):
        for ad in ("index", "tarot-egitimi", "astroloji-egitimi", "tarot", "blog", "hakkimizda", "iletisim"):
            self.assertIn(ad, S)
    def test_yerel_baglanti_ve_dosyalar(self):
        for ad, s in S.items():
            for y in re.findall(r'(?:href|src)="([^"#:]+)(?:#[^"]*)?"', s):
                if y.endswith(".html"): self.assertIn(y[:-5], S, ad)
                else: self.assertTrue((HERE / y).is_file(), f"{ad}: {y}")
            self.assertNotRegex(s, r'src="(https?:)?//', ad)
    def test_capalar_var(self):
        for ad, s in S.items():
            for hedef, capa in re.findall(r'href="([a-z-]*)(?:\.html)?#([^"]+)"', s):
                self.assertIn(f'id="{capa}"', S[hedef or ad], ad)
    def test_betik_ve_form_yok(self):
        izinli = (r'<script src="js/(gsap\.min|cekilis|menu)\.js"></script>|<script type="application/json" id="kartlar">.*?</script>'
                  r'|<script type="application/ld\+json">.*?</script>')
        for ad, s in S.items():
            s = re.sub(izinli, "", s, flags=re.S)
            self.assertNotRegex(s, r"(?i)<(script|form|iframe)\b|javascript:|<[^>]+\son\w+=", ad)
    def test_cekilis_kartlari(self):
        v = json.loads(re.search(r'id="kartlar">(.*?)</script>', S["index"], re.S)[1])
        self.assertEqual(len({k["ad"] for k in v}), 22)
        for k in v:
            self.assertTrue((HERE / k["img"]).is_file()); self.assertTrue(k["soru"].endswith("?"))
        self.assertIn("kehanet değil", S["index"])
    def test_iddialar_yok(self):
        for ad, s in S.items():
            if not ad.startswith("yazi-") and ad not in ("kvkk", "gizlilik-politikasi"): self.assertIsNone(YASAK.search(s), ad)
    def test_dosyalar_guncel_ve_noindex(self):
        for ad, s in S.items():
            self.assertEqual((HERE / f"{ad}.html").read_text(encoding="utf-8"), s, ad)
            self.assertIn('content="noindex"', s)
            self.assertEqual(s.count("<h1"), 1, ad)

    def test_tum_yazilar_ve_yonlendirme(self):
        yazilar = oku("icerik/blog.json")
        self.assertEqual(len({dosya(y["slug"]) for y in yazilar}), len(yazilar))
        r = yonlendirmeler(yazilar)
        for y in yazilar:
            self.assertIn(dosya(y["slug"]), S); self.assertIn(y["yol"] + " ", r)

    def test_bekletilen_yazilar_yayinda_yok(self):
        beklet = oku("icerik/beklet.json")
        r = yonlendirmeler(oku("icerik/blog.json"))
        for y in oku("icerik/blog.json"):
            if y["slug"] in beklet:
                self.assertNotIn(dosya(y["slug"]), Y); self.assertIn(y["yol"] + " /blog.html 302", r)
        for ad, s in Y.items():
            self.assertNotIn("/urun/", s, ad)
            for b in beklet: self.assertNotIn(f'href="{dosya(b)}.html"', s, ad)

    def test_uyari_ve_olmayan_vaat(self):
        for ad, s in S.items():
            if ad.startswith("yazi-") or ad in dict(DANISMANLIK):
                self.assertIn("finansal tavsiye değildir", s, ad)
            if ad in dict(DANISMANLIK):
                self.assertNotRegex(s, r"talep formu|not kısmına|yıl kartı hesaplama|satın alabilir", ad)

    def test_ayri_aciklama(self):
        ana = [s for a, s in S.items() if not a.startswith("yazi-") and a != "404"]
        aciklama = [re.search(r'name="description" content="([^"]*)', s)[1] for s in ana]
        self.assertEqual(len(set(aciklama)), len(aciklama))

    def test_paragraf_tekrari(self):
        a = "Bu uzun bir paragraf cümlesidir ve en az yetmiş karakter olması için biraz daha uzatılmıştır."
        self.assertEqual(paragraflar([a, a + " Devamı da burada yer alır.", a]), [a + " Devamı da burada yer alır."])

    def test_baslik_seviyesi_atlamaz(self):
        for ad, s in S.items():
            if ad.startswith("yazi-"):
                sev = [int(x) for x in re.findall(r"<h([1-6])\b", s)]
                self.assertTrue(all(b <= a + 1 for a, b in zip(sev, sev[1:])), (ad, sev))

    def test_yayin_modu(self):
        for ad, s in Y.items():
            self.assertNotRegex(s, r"wp-login|astrologyturk\.com/(courses|kvkk|blog)/", ad)
            if ad != "404":
                self.assertNotIn("noindex", s, ad); self.assertIn('rel="canonical"', s, ad)
        self.assertIn("Kayıt için arayın", Y["tarot-egitimi"])

if __name__ == "__main__":
    unittest.main()
