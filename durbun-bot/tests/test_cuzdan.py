"""cuzdan.py: imza (Binance dokümanındaki örnek) ve sahte borsa ile emir akışı."""
import os
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cuzdan  # noqa: E402


def test_imza_binance_ornegi():
    b = cuzdan.Borsa("demo", "k", "NhqPtmdSJYdKjVHjA7PZj4Mge3R5YNiP1e3UZjInClVN65XAbvqqM6A7H5fATj0j")
    q = ("symbol=LTCBTC&side=BUY&type=LIMIT&timeInForce=GTC&quantity=1&price=0.1&recvWindow=5000"
         "&timestamp=1499827319559")
    assert b.imza(q) == "c8db56825ae71d6d79447849e617115f4a920fa2acdcab2b053c4b2838bd6b71"


class SahteBorsa(cuzdan.Borsa):
    """Hafızada çalışan borsa: limit emir, algo stop, pozisyon."""

    def __init__(self, bakiye=1000.0):
        super().__init__("demo", "k", "s")
        self.bak = bakiye
        self.emirler, self.algolar, self.poz, self.n = {}, {}, {}, 0
        self._bilgi = {"ETHUSDT": {"tick": Decimal("0.01"), "step": Decimal("0.001"), "min_adet": Decimal("0.001"),
                                   "min_tutar": 5.0, "durum": "TRADING"}}

    def saat_esitle(self):
        pass

    def cift_yon(self):
        return False

    def bakiye(self):
        return {"toplam": self.bak, "kullanilabilir": self.bak}

    def pozisyon(self, sym):
        return self.poz.get(sym, 0.0)

    def hazirla_sembol(self, sym, k):
        pass

    def limit(self, sym, side, adet, fiyat, cid, reduce=False):
        self.n += 1
        self.emirler[self.n] = dict(sym=sym, side=side, adet=Decimal(adet), fiyat=float(fiyat), reduce=reduce,
                                    status="NEW", executedQty="0")
        return {"orderId": self.n}

    def stop(self, sym, side, tetik, cid):
        self.n += 1
        self.algolar[self.n] = dict(sym=sym, side=side, tetik=float(tetik), durum="NEW")
        return {"algoId": self.n}

    def emir(self, sym, oid):
        return self.emirler[oid]

    def iptal(self, sym, oid):
        if self.emirler[oid]["status"] == "NEW":
            self.emirler[oid]["status"] = "CANCELED"

    def algo_iptal(self, aid):
        self.algolar[aid]["durum"] = "CANCELED"

    def hepsini_iptal(self, sym):
        for e in self.emirler.values():
            if e["sym"] == sym and e["status"] == "NEW":
                e["status"] = "CANCELED"
        for a in self.algolar.values():
            if a["sym"] == sym and a["durum"] == "NEW":
                a["durum"] = "CANCELED"

    def piyasa_kapat(self, sym, side, adet):
        self.poz[sym] = 0.0

    # test yardımcıları
    def doldur(self, oid):
        e = self.emirler[oid]
        e["status"], e["executedQty"] = "FILLED", str(e["adet"])
        sgn = 1 if e["side"] == "BUY" else -1
        self.poz[e["sym"]] = self.poz.get(e["sym"], 0.0) + sgn * float(e["adet"])


class TG:
    def __init__(self):
        self.herkes, self.sahip = [], []

    def send(self, m):
        self.herkes.append(m)

    def send_sahip(self, m):
        self.sahip.append(m)


def kur(mod="demo", **env):
    for k in ("CUZDAN_MOD", "CUZDAN_ONAY", "CUZDAN_RISK", "CUZDAN_MAX_POZ", "CUZDAN_GUNLUK_ZARAR", "MUSTAFA_CIKIS"):
        os.environ.pop(k, None)
    os.environ["CUZDAN_MOD"] = mod
    os.environ.update(env)
    b, tg, st = SahteBorsa(), TG(), {}
    return cuzdan.Uygulayici(tg, st, borsa=b), b, tg, st


def setup(H=2000.0, stop=2020.0, yon="DOWN"):
    return SimpleNamespace(direction=yon, H=H, stop=stop, extra={})


def test_akis_emir_dolum_tp1_kapanis():
    u, b, tg, st = kur(CUZDAN_RISK="1", MUSTAFA_CIKIS="mustafa")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    giris = b.emirler[1]
    assert giris["side"] == "SELL" and giris["fiyat"] == 2000.0
    assert giris["adet"] == Decimal("0.5")  # 1000 * %1 = 10 USDT / 20 stop mesafesi
    assert all(m for m in tg.sahip) and not tg.herkes  # hesap bilgisi sadece sahibe
    setups = {"k1": {"setup": {"stage": "pozisyonda"}}}
    u.tick(setups)
    assert st["borsa"]["k1"]["faz"] == "emir"
    b.doldur(1)
    u.tick(setups)
    k = st["borsa"]["k1"]
    assert k["faz"] == "pozisyon"
    stoplar = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(stoplar) == 1 and stoplar[0]["tetik"] == 2020.0 and stoplar[0]["side"] == "BUY"
    tps = sorted((e["fiyat"], e["adet"]) for e in b.emirler.values() if e["reduce"])
    assert [t[0] for t in tps] == [1940.0, 1960.0, 1980.0] and sum(t[1] for t in tps) == Decimal("0.5")
    # TP1 dolar -> stop girişe
    tp1 = next(i for i, e in b.emirler.items() if e["reduce"] and e["fiyat"] == 1980.0)
    b.doldur(tp1)
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2000.0 and k["be"]
    # pozisyon kapanır -> kalan emirler iptal, kayıt silinir
    b.poz["ETHUSDT"] = 0.0
    u.tick(setups)
    assert "k1" not in st["borsa"]
    assert all(e["status"] != "NEW" for e in b.emirler.values())


def test_iz_suren_stop_borsada_tasinir():
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    b.doldur(1)
    u.tick(setups)
    assert not [e for e in b.emirler.values() if e["reduce"]]   # TP emri yok
    setups["k1"]["setup"]["extra"]["trail"] = 0.0   # 1R görüldü: stop girişe
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2000.0
    setups["k1"]["setup"]["extra"]["trail"] = 2.0   # 3R: stop +2R (short: 2000 - 2*20)
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 1960.0
    u.tick({})   # kâğıt işlem kapandı, borsada pozisyon kaldıysa kapatılır
    assert b.poz["ETHUSDT"] == 0.0 and "k1" not in st["borsa"]


def test_kagit_iptal_borsa_emri_de_iptal():
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    u.iptal("k1")
    assert b.emirler[1]["status"] == "CANCELED" and "k1" not in st["borsa"]


def test_kagit_kurulum_bitti_bekleyen_emir_iptal():
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    u.tick({})  # kâğıt tarafta kurulum yok
    assert b.emirler[1]["status"] == "CANCELED"


def test_ayni_coin_ikinci_emir_yok_ve_gunluk_zarar():
    u, b, tg, st = kur(CUZDAN_GUNLUK_ZARAR="3")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    u.emir_ver("k2", {"symbol": "ETHUSDT"}, setup())
    assert len(b.emirler) == 1
    u.iptal("k1")
    b.bak = 960.0  # gün başı 1000 -> %4 zarar
    u.emir_ver("k3", {"symbol": "ETHUSDT"}, setup())
    assert len(b.emirler) == 1 and any("Günlük zarar" in m for m in tg.sahip)


def test_gercek_mod_onaysiz_kapali():
    u, b, tg, st = kur("gercek")
    assert not u.acik
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert not b.emirler
    u2, *_ = kur("gercek", CUZDAN_ONAY="1")
    assert u2.acik


def test_kucuk_bakiye_atlanir():
    u, b, tg, st = kur(CUZDAN_RISK="0.002")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert not b.emirler and any("çok küçük" in m for m in tg.sahip)


def test_anahtar_kaydet_oku(tmp_path, monkeypatch):
    monkeypatch.setattr(cuzdan, "ANAHTAR_DOSYA", tmp_path / "a.dat")
    cuzdan.anahtar_kaydet("demo", "ABCDEFGH1234", "gizli")
    assert cuzdan.anahtar_oku("demo") == ("ABCDEFGH1234", "gizli")
    assert "gizli" not in (tmp_path / "a.dat").read_text() or os.name != "nt"
    assert cuzdan.anahtar_maske("demo") == "ABCD…1234"
    cuzdan.anahtar_sil("demo")
    assert cuzdan.anahtar_oku("demo") is None


def test_kismi_dolumda_stop_konur():
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    b.emirler[1].update(status="PARTIALLY_FILLED", executedQty="0.2")
    b.poz["ETHUSDT"] = -0.2
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2020.0
    b.emirler[1]["status"] = "NEW"; b.doldur(1); b.poz["ETHUSDT"] = -0.5
    u.tick(setups)   # tam doldu: ikinci stop konmaz
    assert len([a for a in b.algolar.values() if a["durum"] == "NEW"]) == 1
    assert st["borsa"]["k1"]["faz"] == "pozisyon"


def test_kapatma_hatasinda_stop_kalir_ve_uyari():
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    u.tick({"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}})

    def bozuk(*a, **k):
        raise cuzdan.BorsaHata(-1001, "bağlantı")
    b.piyasa_kapat = bozuk
    u.tick({})   # kâğıt işlem kapandı -> kapatma denenir, başarısız
    assert [a for a in b.algolar.values() if a["durum"] == "NEW"]   # stop silinmedi
    assert "k1" in st["borsa"] and any("kapatılamadı" in m for m in tg.sahip)


def test_iz_stop_konamazsa_uyari_ve_tekrar():
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    b.doldur(1)
    u.tick(setups)
    gercek = b.stop

    def bozuk(*a, **k):
        raise cuzdan.BorsaHata(-1001, "bağlantı")
    b.stop = bozuk
    setups["k1"]["setup"]["extra"]["trail"] = 0.0
    u.tick(setups)
    assert any("STOP KONULAMADI" in m for m in tg.sahip)
    b.stop = gercek
    u.tick(setups)   # sonraki turda tekrar konur
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and any("yeniden kondu" in m for m in tg.sahip)
