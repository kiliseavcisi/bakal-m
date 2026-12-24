import copy, json, unittest
from build import HERE, render, saniye, tl

D = json.loads((HERE / "kurs.json").read_text(encoding="utf-8"))
T = (HERE / "sablon.html").read_text(encoding="utf-8")

def sayfa(**k):
    d = copy.deepcopy(D); d.update(k); return render(d, T)

class Testler(unittest.TestCase):
    def test_fiyat_bozuksa_satis_kapali(self):
        for f in (None, 0, -1, "5500", 55.0):
            s = sayfa(fiyat_kurus=f)
            self.assertNotIn("Kursa kaydol", s); self.assertIn("Bizi arayın", s)
    def test_yabanci_baglanti_satisi_kapatir(self):
        self.assertNotIn("Kursa kaydol", sayfa(satin_al_url="http://test.local/x"))
    def test_onaysiz_eski_fiyat_gizli(self):
        self.assertNotIn("7.500", sayfa())
        self.assertIn("%26 indirim", sayfa(eski_fiyat_onayli=True))
    def test_tl_bicimi(self):
        self.assertEqual(tl(550000), "5.500 ₺")
        self.assertEqual(tl(123456705), "1.234.567,05 ₺")
    def test_sure_bicimi(self):
        with self.assertRaises(ValueError): saniye("1:99:00")
    def test_html_kacisi(self):
        self.assertNotIn("<script>x", sayfa(baslik="<script>x"))
    def test_garanti_iddiasi_yok(self):
        for x in ("garanti", "dünyada", "uluslararası geçerli"):
            self.assertNotIn(x, sayfa().lower())
    def test_yayindaki_dosya_guncel(self):
        self.assertEqual((HERE / "index.html").read_text(encoding="utf-8"), sayfa())
    def test_onizleme_arama_motoruna_kapali(self):
        self.assertIn('content="noindex"', sayfa())

if __name__ == "__main__":
    unittest.main()
