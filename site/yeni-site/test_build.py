import copy, json, re, unittest
from build import HERE, YASAK, hepsi, oku, saniye, tarot_egitimi, tl

D = oku("kurs.json")
T = (HERE / "sablon.html").read_text(encoding="utf-8")
S = hepsi()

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
        izinli = r'<script src="js/(gsap\.min|cekilis)\.js"></script>|<script type="application/json" id="kartlar">.*?</script>'
        for ad, s in S.items():
            if ad == "index": s = re.sub(izinli, "", s, flags=re.S)
            self.assertNotRegex(s, r"(?i)<(script|form|iframe)\b|javascript:|<[^>]+\son\w+=", ad)
    def test_cekilis_kartlari(self):
        v = json.loads(re.search(r'id="kartlar">(.*?)</script>', S["index"], re.S)[1])
        self.assertEqual(len({k["ad"] for k in v}), 22)
        for k in v:
            self.assertTrue((HERE / k["img"]).is_file()); self.assertTrue(k["soru"].endswith("?"))
        self.assertIn("kehanet değil", S["index"])
    def test_iddialar_yok(self):
        for ad, s in S.items():
            if not ad.startswith("yazi-"): self.assertIsNone(YASAK.search(s), ad)
    def test_dosyalar_guncel_ve_noindex(self):
        for ad, s in S.items():
            self.assertEqual((HERE / f"{ad}.html").read_text(encoding="utf-8"), s, ad)
            self.assertIn('content="noindex"', s)

if __name__ == "__main__":
    unittest.main()
