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
                                    status="NEW", executedQty="0", cid=cid)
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

    def acik_emirler(self):
        return [{"orderId": i, "symbol": e["sym"], "clientOrderId": e["cid"]} for i, e in self.emirler.items() if e["status"] == "NEW"]

    def hepsini_iptal(self, sym):
        for e in self.emirler.values():
            if e["sym"] == sym and e["status"] == "NEW":
                e["status"] = "CANCELED"
        for a in self.algolar.values():
            if a["sym"] == sym and a["durum"] == "NEW":
                a["durum"] = "CANCELED"

    def piyasa_kapat(self, sym, side, adet):
        self.poz[sym] = 0.0

    def istek(self, *a, **k):   # testler asla ağa çıkmasın
        raise AssertionError(f"sahte borsada gerçek istek: {a}")

    def pozisyonlar(self, sym=None):
        return [{"symbol": s_, "positionAmt": str(v)} for s_, v in self.poz.items() if v and (sym in (None, s_))]

    def emir_cid(self, sym, cid):
        return next(({"orderId": i, **e} for i, e in self.emirler.items() if e.get("cid") == cid), None)

    def acik_stoplar(self, sym):
        return [{"algoId": i, "side": a["side"], "orderType": "STOP_MARKET"} for i, a in self.algolar.items()
                if a["sym"] == sym and a["durum"] == "NEW"]

    def algo_hepsini_iptal(self, sym):
        for a in self.algolar.values():
            if a["sym"] == sym and a["durum"] == "NEW":
                a["durum"] = "CANCELED"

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
    for k in ("CUZDAN_MOD", "CUZDAN_ONAY", "CUZDAN_RISK", "CUZDAN_MAX_POZ", "CUZDAN_GUNLUK_ZARAR"):
        os.environ.pop(k, None)
    os.environ["CUZDAN_MOD"] = mod
    os.environ.update(env)
    b, tg, st = SahteBorsa(), TG(), {}
    return cuzdan.Uygulayici(tg, st, borsa=b), b, tg, st


def setup(H=2000.0, stop=2020.0, yon="DOWN"):
    return SimpleNamespace(direction=yon, H=H, stop=stop, extra={})


def test_akis_emir_dolum_tp1_kapanis():
    u, b, tg, st = kur(CUZDAN_RISK="1")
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
    # TP1 dolar -> stop yerinde kalır
    tp1 = next(i for i, e in b.emirler.items() if e["reduce"] and e["fiyat"] == 1980.0)
    b.doldur(tp1)
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2020.0
    # pozisyon kapanır -> kalan emirler iptal, kayıt silinir
    b.poz["ETHUSDT"] = 0.0
    u.tick(setups)
    assert "k1" not in st["borsa"]
    assert all(e["status"] != "NEW" for e in b.emirler.values())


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


# ---------------------------------------------------------------- hata senaryoları
import requests  # noqa: E402


def test_emir_zaman_asimi_ama_borsada_var_takibe_alinir(monkeypatch):
    u, b, tg, st = kur()
    gercek_limit = b.limit

    def yavas(*a, **k):
        gercek_limit(*a, **k)          # emir borsaya ulaştı ama yanıt gelmedi
        raise requests.Timeout("okuma zaman aşımı")
    monkeypatch.setattr(b, "limit", yavas)
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert st["borsa"]["k1"]["oid"] == 1 and len(b.emirler) == 1   # çift emir yok, takipte


def test_emir_zaman_asimi_borsada_yok_kayit_yok(monkeypatch):
    u, b, tg, st = kur()
    monkeypatch.setattr(b, "limit", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("koptu")))
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert "k1" not in st.get("borsa", {}) and any("verilemedi" in m for m in tg.sahip)


def test_kaldirac_cok_yuksekse_dusurulur(monkeypatch):
    u, b, tg, st = kur(CUZDAN_KALDIRAC="20")
    denenen = []

    def hazirla(sym, k):
        denenen.append(k)
        if k > 5:
            raise cuzdan.BorsaHata(-4028, "Leverage is not valid")
    monkeypatch.setattr(b, "hazirla_sembol", hazirla)
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert denenen == [20, 10, 5] and "k1" in st["borsa"]


def test_stop_zaman_asimi_ama_konmus_cift_stop_yok(monkeypatch):
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    gercek_stop = b.stop

    def yavas_stop(*a, **k):
        gercek_stop(*a, **k)
        raise requests.Timeout("yanıt yok")
    monkeypatch.setattr(b, "stop", yavas_stop)
    b.doldur(1)
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    u.tick(setups)
    u.tick(setups)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and st["borsa"]["k1"]["stop_id"]


def test_elle_silinen_stop_yeniden_konur():
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    u.tick(setups)
    for a in b.algolar.values():
        a["durum"] = "CANCELED"          # kullanıcı borsadan stopu sildi
    st["borsa"]["k1"]["stop_bakildi"] = 0
    u.tick(setups)   # kontrol: stop yok -> uyarı
    u.tick(setups)   # yeniden konur
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2020.0
    assert any("bulunamadı" in m for m in tg.sahip)


def test_istek_siniri_bekletir():
    b = cuzdan.Borsa("demo", "k", "s")

    class Y:
        status_code, headers, text = 429, {"Retry-After": "30"}, ""

        def json(self):
            return {}
    b.http = type("H", (), {"request": lambda *a, **k: Y()})()
    try:
        b.istek("GET", "/fapi/v1/x", imzali=False)
        assert False
    except cuzdan.BorsaHata as e:
        assert e.code == -1003
    try:   # bekleme süresince hiç istek gitmez
        b.istek("GET", "/fapi/v1/x", imzali=False)
        assert False
    except cuzdan.BorsaHata as e:
        assert "bekleniyor" in e.msg


def test_acil_durdurma_kapatir_ve_yeni_emri_engeller(tmp_path, monkeypatch):
    monkeypatch.setattr(cuzdan, "ACIL_DOSYA", tmp_path / "acil.json")
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    setups = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}
    u.tick(setups)
    cuzdan.Uygulayici.acil_ayarla(True)
    u.tick(setups)
    assert b.poz["ETHUSDT"] == 0.0 and "k1" not in st["borsa"]
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    assert "k2" not in st["borsa"] and any("ACİL" in m for m in tg.sahip)
    cuzdan.Uygulayici.acil_ayarla(False)
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    assert "k2" in st["borsa"]


def test_acilista_yabanci_pozisyon_bildirilir():
    u, b, tg, st = kur()
    b.poz["SOLUSDT"] = 3.0
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert any("SOLUSDT" in m and "dokunmaz" in m for m in tg.sahip)


POZ = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}


def test_stop_konamazsa_uyari_ve_tekrar(monkeypatch):
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    asil = b.stop
    monkeypatch.setattr(b, "stop", lambda *a: (_ for _ in ()).throw(cuzdan.BorsaHata(-1001, "bağlantı")))
    u.tick(POZ)
    u.tick(POZ)
    assert sum("STOP KONULAMADI" in m for m in tg.sahip) == 1
    monkeypatch.setattr(b, "stop", asil)
    u.tick(POZ)
    acik = [a for a in b.algolar.values() if a["durum"] == "NEW"]
    assert len(acik) == 1 and acik[0]["tetik"] == 2020.0 and any("yeniden kondu" in m for m in tg.sahip)


def test_cuzdan_tp_tekrar_dener(monkeypatch):
    """Katalog 31."""
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    asil = b.limit

    def ikinci_bozuk(sym, side, adet, fiyat, cid, reduce=False):
        if cid.startswith("mt1"):
            raise cuzdan.BorsaHata(-1001, "bağlantı")
        if cid.startswith("mt2"):                    # kondu ama yanıtı gelmedi
            asil(sym, side, adet, fiyat, cid, reduce)
            raise requests.Timeout("yanıt yok")
        return asil(sym, side, adet, fiyat, cid, reduce)
    monkeypatch.setattr(b, "limit", ikinci_bozuk)
    u.tick(POZ)
    u.tick(POZ)
    assert [x[0] for x in st["borsa"]["k1"]["tp_bekleyen"]] == [1] and sum("TP emri konamadı" in m for m in tg.sahip) == 1
    monkeypatch.setattr(b, "limit", asil)
    u.tick(POZ)
    assert sorted(e["fiyat"] for e in b.emirler.values() if e["reduce"]) == [1940.0, 1960.0, 1980.0]


def test_cuzdan_cift_kimlik(monkeypatch):
    """Katalog 30: borsa "bu kimlik kullanılmış" derse var olan emir takibe alınır."""
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    st["borsa"].clear()
    monkeypatch.setattr(b, "limit", lambda *a, **k: (_ for _ in ()).throw(cuzdan.BorsaHata(-4116, "duplicated")))
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    assert st["borsa"]["k1"]["oid"] == 1 and len(b.emirler) == 1


def test_cuzdan_sahipsiz_emir():
    """Katalog 30: kaydı olmayan "mh" emri silinir, kurulumu duran takibe alınır, elle verilen emre dokunulmaz."""
    u, b, tg, st = kur()
    ex = {"tps": [1980.0, 1960.0, 1940.0]}
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    b.limit("SOLUSDT", "BUY", 1, 10, "elle_123")
    yeni = {"setups": {"k1": {"symbol": "ETHUSDT", "borsa_istek": 1,
                              "setup": {"direction": "DOWN", "H": 2000.0, "stop": 2020.0, "stage": "geri_test_bekleniyor", "extra": ex}}}}
    u2 = cuzdan.Uygulayici(tg, yeni, borsa=b)         # bot yeniden açıldı, borsa kaydı yazılamamıştı
    u2.tick(yeni["setups"])
    assert yeni["borsa"]["k1"]["oid"] == 1 and yeni["borsa"]["k1"]["tps"] == ex["tps"]
    assert [b.emirler[i]["status"] for i in (1, 2, 3)] == ["NEW", "CANCELED", "NEW"]
    b.doldur(1)
    u2.tick(yeni["setups"])
    assert [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"] == [2020.0]


def test_kagit_kapaninca_borsa_kapanir():
    """Katalog 32."""
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    b.doldur(1)
    u.tick(POZ)
    u.tick({})
    assert b.poz["ETHUSDT"] == 0.0 and st["borsa"] == {} and all(a["durum"] != "NEW" for a in b.algolar.values())


def test_baglanti_hatasi_bir_kez_soylenir():
    u, b, tg, st = kur()
    b.bakiye = lambda: (_ for _ in ()).throw(cuzdan.BorsaHata(-2015, "anahtar geçersiz"))
    for _ in range(3):
        u.son_deneme = 0
        u.tick({})
    assert sum("bağlanamadı" in m for m in tg.sahip) == 1


def test_max_poz_soylenir():
    u, b, tg, st = kur(CUZDAN_MAX_POZ="1")
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    assert len(b.emirler) == 1 and any("BTCUSDT borsaya gönderilmedi" in m for m in tg.sahip)
