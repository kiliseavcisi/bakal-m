"""cuzdan.py: imza (Binance dokümanındaki örnek) ve sahte borsa ile emir akışı."""
import json
import os
import sys
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

import cuzdan  # noqa: E402
import data  # noqa: E402


@pytest.fixture(autouse=True)
def beklemesiz(monkeypatch, tmp_path):
    """Bir testin istek sınırı ötekine taşmasın; dolum dosyası test klasörüne yazılsın."""
    monkeypatch.setattr(cuzdan, "DOLUM_DOSYA", tmp_path / "canli_dolum_sade.csv")
    for ad in ("_FREN", "_YASAK"):
        monkeypatch.setattr(data, ad, [0.0])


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
        self.islem, self.fon = [], 0.0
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

    def alis_satis(self, sym, bas, son):
        return [x for x in self.islem if bas <= x["time"] <= son]

    def fonlama(self, sym, bas, son):
        return self.fon

    def limit(self, sym, side, adet, fiyat, cid, reduce=False):
        self.n += 1
        self.emirler[self.n] = dict(sym=sym, side=side, adet=Decimal(adet), fiyat=float(fiyat), reduce=reduce,
                                    status="NEW", executedQty="0", cid=cid)
        return {"orderId": self.n}

    def stop(self, sym, side, tetik, cid):
        self.n += 1
        self.algolar[self.n] = dict(sym=sym, side=side, tetik=float(tetik), durum="NEW", cid=cid)
        return {"algoId": self.n}

    def emir(self, sym, oid):
        return self.emirler[oid]

    def iptal(self, sym, oid):
        if self.emirler[oid]["status"] in ("NEW", "PARTIALLY_FILLED"):
            self.emirler[oid]["status"] = "CANCELED"

    def algo_iptal(self, aid):
        self.algolar[aid]["durum"] = "CANCELED"

    def acik_emirler(self):
        return [{"orderId": i, "symbol": e["sym"], "clientOrderId": e["cid"]} for i, e in self.emirler.items() if e["status"] == "NEW"]

    def hepsini_iptal(self, sym):
        for e in self.emirler.values():
            if e["sym"] == sym and e["status"] in ("NEW", "PARTIALLY_FILLED"):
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
        return [{"algoId": i, "side": a["side"], "orderType": "STOP_MARKET", "clientAlgoId": a["cid"]} for i, a in self.algolar.items()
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
    for k in ("CUZDAN_MOD", "CUZDAN_ONAY", "CUZDAN_RISK", "CUZDAN_TOPLAM", "CUZDAN_ACIK", "CUZDAN_YER", "CUZDAN_EN_COK", "CUZDAN_MAX_POZ", "CUZDAN_GUNLUK_ZARAR", "KASA"):
        os.environ.pop(k, None)
    os.environ["CUZDAN_MOD"] = mod
    os.environ.update(env)
    b, tg, st = SahteBorsa(), TG(), {}
    return cuzdan.Uygulayici(tg, st, borsa=b), b, tg, st


def setup(H=2000.0, stop=2020.0, yon="DOWN"):
    return SimpleNamespace(direction=yon, H=H, stop=stop, extra={})


def test_akis_emir_dolum_tp1_kapanis():
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    u.iptal("k1")
    assert b.emirler[1]["status"] == "CANCELED" and "k1" not in st["borsa"]


def test_kagit_kurulum_bitti_bekleyen_emir_iptal():
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    u.tick({})  # kâğıt tarafta kurulum yok
    assert b.emirler[1]["status"] == "CANCELED"


def test_ayni_coin_ikinci_emir_yok_ve_gunluk_zarar():
    u, b, tg, st = kur(CUZDAN_GUNLUK_ZARAR="3")
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    u.emir_ver("k2", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert len(b.emirler) == 1
    u.iptal("k1")
    b.bak = 960.0  # gün başı 1000 -> %4 zarar
    u.emir_ver("k3", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert len(b.emirler) == 1 and any("Günlük zarar" in m for m in tg.sahip)


def test_gercek_mod_onaysiz_kapali():
    u, b, tg, st = kur("gercek")
    assert not u.acik
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert not b.emirler
    u2, *_ = kur("gercek", CUZDAN_ONAY=cuzdan.KURAL)
    assert u2.acik


def test_kucuk_bakiye_atlanir():
    u, b, tg, st = kur(CUZDAN_RISK="0.002")
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert st["borsa"]["k1"]["oid"] == 1 and len(b.emirler) == 1   # çift emir yok, takipte


def test_emir_zaman_asimi_borsada_yok_kayit_yok(monkeypatch):
    u, b, tg, st = kur()
    monkeypatch.setattr(b, "limit", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("koptu")))
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert "k1" not in st.get("borsa", {}) and any("belli değil" in m for m in tg.sahip)


def test_kaldirac_cok_yuksekse_dusurulur(monkeypatch):
    u, b, tg, st = kur(CUZDAN_KALDIRAC="20")
    denenen = []

    def hazirla(sym, k):
        denenen.append(k)
        if k > 5:
            raise cuzdan.BorsaHata(-4028, "Leverage is not valid")
    monkeypatch.setattr(b, "hazirla_sembol", hazirla)
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert denenen == [20, 10, 5] and "k1" in st["borsa"]


def test_stop_zaman_asimi_ama_konmus_cift_stop_yok(monkeypatch):
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert any("SOLUSDT" in m and "dokunmaz" in m for m in tg.sahip)


POZ = {"k1": {"setup": {"stage": "pozisyonda", "extra": {}}}}


def test_stop_konamazsa_uyari_ve_tekrar(monkeypatch):
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    b.doldur(1)
    b.algolar.clear()                    # önden konan stop borsadan silinmiş
    st["borsa"]["k1"]["stop_id"] = None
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    st["borsa"].clear()
    monkeypatch.setattr(b, "limit", lambda *a, **k: (_ for _ in ()).throw(cuzdan.BorsaHata(-4116, "duplicated")))
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    assert st["borsa"]["k1"]["oid"] == 1 and len(b.emirler) == 1


def test_cuzdan_sahipsiz_emir():
    """Katalog 30: kaydı olmayan "mh" emri silinir, kurulumu duran takibe alınır, elle verilen emre dokunulmaz."""
    u, b, tg, st = kur()
    ex = {"tps": [1980.0, 1960.0, 1940.0]}
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    b.limit("SOLUSDT", "BUY", 1, 10, "elle_123")
    b.algolar.pop(2)                                  # k1: stop konmadan kapanmış
    rec = {"symbol": "ETHUSDT", "setup": {"direction": "DOWN", "H": 2000.0, "stop": 2020.0, "stage": "geri_test_bekleniyor", "extra": ex}}
    yeni = {"setups": {"k1": rec}}
    u.st, u.belirsiz = yeni, yeni.setdefault("borsa_belirsiz", {})
    u.niyet("k1", rec)                                # diske yazılan tek şey niyet kaydı
    u2 = cuzdan.Uygulayici(tg, json.loads(json.dumps(yeni)), borsa=b)
    yeni = u2.st
    u2.tick(yeni["setups"])
    assert yeni["borsa"]["k1"]["oid"] == 1 and yeni["borsa"]["k1"]["tps"] == ex["tps"]
    assert [e["status"] for e in b.emirler.values()] == ["NEW", "CANCELED", "NEW"]
    assert [a["sym"] for a in acik_stop(b)] == ["ETHUSDT"]            # silinen emrin stopu da gitti
    b.doldur(1)
    u2.tick(yeni["setups"])
    assert [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"] == [2020.0]


def test_kagit_kapaninca_borsa_kapanir():
    """Katalog 32."""
    u, b, tg, st = kur(CUZDAN_RISK="1")
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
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
    u, b, tg, st = kur(CUZDAN_TOPLAM="1")
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup())
    u.emir_ver("k2", {"symbol": "BTCUSDT"}, setup())
    assert len(b.emirler) == 1 and any("BTCUSDT borsaya gönderilmedi" in m for m in tg.sahip)


# ---------------------------------------------------------------- katalog 33-43: kopma, kapanma, iptal anları
EX = {"tps": [1980.0, 1960.0, 1940.0], "tp_n": 0}


def rec_(stage="geri_test_bekleniyor", **ex):
    return {"symbol": "ETHUSDT", "pay": 1.0, "setup": {"direction": "DOWN", "H": 2000.0, "stop": 2020.0, "stage": stage, "extra": {**EX, **ex}}}


def ver(u, key="k1", rec=None):
    rec = rec or rec_()
    u.niyet(key, rec)
    s_ = rec["setup"]
    u.emir_ver(key, rec, SimpleNamespace(direction=s_["direction"], H=s_["H"], stop=s_["stop"], extra=s_["extra"]))


def hata(kod=-1001, m="bağlantı"):
    def f(*a, **k):
        raise cuzdan.BorsaHata(kod, m)
    return f


def acik_stop(b):
    return [a for a in b.algolar.values() if a["durum"] == "NEW"]


def test_stop_emirle_birlikte():
    """Katalog 33: emir dolmadan stop borsada; bot kapansa da pozisyon korunur."""
    u, b, tg, st = kur(CUZDAN_RISK="1")
    ver(u)
    assert b.emirler[1]["status"] == "NEW" and [a["tetik"] for a in acik_stop(b)] == [2020.0] and not st["borsa_belirsiz"]
    u.iptal("k1")                         # emir silinince stop da gider (yoksa elle açılan pozisyonu kapatırdı)
    assert not acik_stop(b) and not st["borsa"]


def test_stop_kabul_edilmezse_emir_yok():
    """Katalog 33: borsa emir dolmadan stop kabul etmezse emir geri çekilir, iptal de olmazsa her tur denenir."""
    u, b, tg, st = kur()
    b.stop = hata(-4509, "GTE")
    asil, b.iptal = b.iptal, hata()
    ver(u)
    assert b.emirler[1]["status"] == "NEW" and "k1" in st["borsa"] and any("kapatılamadı" in m for m in tg.sahip)
    b.iptal = asil
    u.tick({"k1": rec_()})
    assert b.emirler[1]["status"] == "CANCELED" and not st["borsa"] and any("stop konamadı" in m for m in tg.sahip)


def test_bot_kapaliyken_dolup_stop_oldu():
    """Katalog 33: açılışta emir dolmuş ve stop olmuş görünüyorsa yeni stop/TP konmaz, kayıt kapanır."""
    u, b, tg, st = kur()
    ver(u)
    b.doldur(1)
    b.poz["ETHUSDT"] = 0.0
    for a in b.algolar.values():
        a["durum"] = "TRIGGERED"
    u2 = cuzdan.Uygulayici(tg, st, borsa=b)
    u2.tick({"k1": rec_("pozisyonda")})
    u2.tick({"k1": rec_("pozisyonda")})
    assert not st["borsa"] and not acik_stop(b) and len(b.emirler) == 1


def test_belirsiz_emir_bulunur(monkeypatch):
    """Katalog 34: yanıt da sorgu da gelmedi, emir aslında borsada."""
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u, b, tg, st = kur()
    b._bilgi["BTCUSDT"] = dict(b._bilgi["ETHUSDT"])
    asil, sor = b.limit, b.emir_cid

    def yolda(*a, **k):
        asil(*a, **k)
        raise requests.ConnectionError("koptu")
    b.limit, b.emir_cid = yolda, lambda *a: (_ for _ in ()).throw(requests.ConnectionError("koptu"))
    ver(u)
    assert "k1" in st["borsa_belirsiz"] and "k1" not in st["borsa"]
    u.max_poz = 1
    b.limit = asil
    ver(u, "k2", {**rec_(), "symbol": "BTCUSDT"})            # belirsiz emir yer tutar
    assert len(b.emirler) == 1
    b.emir_cid = sor
    b.doldur(1)
    u.tick({"k1": rec_("pozisyonda")})
    assert st["borsa"]["k1"]["faz"] == "pozisyon" and [a["tetik"] for a in acik_stop(b)] == [2020.0] and not st["borsa_belirsiz"]


def test_belirsiz_emir_yoksa_birakilir(monkeypatch):
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    u, b, tg, st = kur()
    b.limit = lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("koptu"))
    ver(u)
    u.tick({})
    assert "k1" in st["borsa_belirsiz"]                      # 30 sn dolmadan bırakılmaz
    st["borsa_belirsiz"]["k1"]["t"] -= 60
    u.tick({})
    assert not st["borsa_belirsiz"] and not st["borsa"]


def test_acil_iptal_hatasi(tmp_path, monkeypatch):
    """Katalog 35: iptal başarısızsa "kapatıldı" denmez, sonraki tur yeniden denenir."""
    monkeypatch.setattr(cuzdan, "ACIL_DOSYA", tmp_path / "acil.json")
    u, b, tg, st = kur()
    ver(u)
    asil, b.iptal = b.iptal, hata(503, "Service Unavailable")
    u.acil_ayarla(True)
    u.tick({"k1": rec_()})
    assert "k1" in st["borsa"] and any("KAPATILAMAYAN: ETHUSDT" in m for m in tg.sahip) and not any("🏁" in m for m in tg.sahip)
    b.iptal = asil
    u.tick({"k1": rec_()})
    assert not st["borsa"] and b.emirler[1]["status"] == "CANCELED" and not acik_stop(b) and u.acil_durum()["yapildi"]


def test_kismi_dolumda_kapatma_sirasi():
    """Katalog 35: kapatma sırasında kalan kısım dolamaz, çünkü önce emir iptal edilir."""
    u, b, tg, st = kur()
    ver(u)
    b.emirler[1].update(status="PARTIALLY_FILLED", executedQty="0.1")
    b.poz["ETHUSDT"] = -0.1

    def kapat(sym, side, adet):
        assert b.emirler[1]["status"] == "CANCELED" and adet == Decimal("0.1")
        b.poz[sym] = 0.0
    b.piyasa_kapat = kapat
    u.sure_doldu("k1")
    assert not st["borsa"] and not acik_stop(b) and b.poz["ETHUSDT"] == 0


def test_acil_panel():
    """Katalog 35: paneldeki düğme de aynı yolu kullanır."""
    u, b, tg, st = kur()
    ver(u)
    b.doldur(1)
    u.tick({"k1": rec_("pozisyonda")})
    asil, b.piyasa_kapat = b.piyasa_kapat, hata()
    kapanan, kalan, _ = cuzdan.acil_kapat(b, st)
    assert (kapanan, kalan) == ([], "ETHUSDT") and acik_stop(b)      # kapanmadıysa stop yerinde
    b.piyasa_kapat = asil
    kapanan, kalan, _ = cuzdan.acil_kapat(b, st)
    assert (kapanan, kalan) == (["ETHUSDT"], "") and b.poz["ETHUSDT"] == 0 and not acik_stop(b)


def test_iptal_hatasi_yutulmaz():
    """Katalog 35: borsa hata verir ve emir gerçekten duruyorsa hata yukarı çıkar; emir yoksa sorun değildir."""
    b = cuzdan.Borsa("demo", "k", "s")
    kalan = [[{"orderId": 1}]]

    def istek(metod, yol, **p):
        if metod == "DELETE" and yol.endswith("allOpenOrders"):
            raise cuzdan.BorsaHata(503, "x")
        return kalan[0] if yol.endswith("openOrders") else {}
    b.istek = istek
    try:
        b.hepsini_iptal("ETHUSDT")
        assert False
    except cuzdan.BorsaHata:
        pass
    kalan[0] = []
    b.hepsini_iptal("ETHUSDT")


def test_koruma_veri_beklemesini_dinlemez(monkeypatch):
    """Katalog 36."""
    b = cuzdan.Borsa("demo", "k", "s")
    giden = []

    class Y:
        status_code, headers, text = 200, {}, ""

        def json(self):
            return {}
    b.http = SimpleNamespace(request=lambda *a, **k: giden.append(a) or Y())
    monkeypatch.setattr(cuzdan, "_ip_kalan", lambda: 1800.0)
    try:
        b.istek("GET", "/x")
        assert False
    except cuzdan.BorsaHata:
        assert not giden
    b.koruma = True
    b.istek("POST", "/x")
    assert len(giden) == 1
    u, sb, tg, st = kur()                  # tick: stopsuz kayıtta koruma açık, sonra kapanır
    monkeypatch.setattr(cuzdan, "_ip_kalan", lambda: 0.0)
    ver(u)
    monkeypatch.setattr(cuzdan, "_ip_kalan", lambda: 1800.0)
    sb.doldur(1)
    st["borsa"]["k1"]["stop_id"], gorulen, asil = None, [], sb.stop
    sb.stop = lambda *a: gorulen.append(sb.koruma) or asil(*a)
    u.tick({"k1": rec_("pozisyonda")})
    assert gorulen == [True] and sb.koruma is False


def test_kayit_varken_hemen_baglanir():
    """Katalog 37."""
    u, b, tg, st = kur()
    ver(u)
    b.doldur(1)
    b.algolar.clear()
    st["borsa"]["k1"]["stop_id"] = None
    u2 = cuzdan.Uygulayici(tg, st, borsa=b)
    asil, b.bakiye = b.bakiye, hata()
    u2.tick({"k1": rec_("pozisyonda")})
    assert not acik_stop(b)
    b.bakiye, u2.son_deneme = asil, time.time() - 60       # bir tur sonra
    u2.tick({"k1": rec_("pozisyonda")})
    assert len(acik_stop(b)) == 1


def test_kaldirac_stopa_gore():
    """Katalog 40: tasfiye (yaklaşık 1/kaldıraç) her zaman stopun ötesinde."""
    for oran in (0.01, 0.02, 0.05, 0.08, 0.12):
        for ist in (1, 5, 10, 20):
            k = cuzdan.guvenli_kaldirac(ist, oran)
            assert 1 <= k <= ist and 1 / k - 0.02 > oran
    assert cuzdan.guvenli_kaldirac(5, 0.12) == 5           # varsayılan hiç kısılmaz
    u, b, tg, st = kur(CUZDAN_KALDIRAC="20")
    os.environ.pop("CUZDAN_KALDIRAC")
    gelen = []
    b.hazirla_sembol = lambda sym, k: gelen.append(k)
    u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 1.0}, setup(stop=2240.0))
    assert gelen == [6] and any("kaldıraç 6x" in m for m in tg.sahip)


def test_kagit_ilerledi_borsa_emri_silinir():
    """Katalog 41."""
    for ex in ({"tp_n": 1}, {"biter": 1000}):
        u, b, tg, st = kur()
        ver(u)
        u.tick({"k1": rec_("pozisyonda", biter=time.time() * 1000 + 9e6)})
        assert b.emirler[1]["status"] == "NEW"             # kâğıtta doldu, borsada bekliyor: beklemeye devam
        u.tick({"k1": rec_("pozisyonda", **ex)})
        assert b.emirler[1]["status"] == "CANCELED" and not st["borsa"] and not acik_stop(b)


def test_emir_borsada_yok():
    """Katalog 42."""
    u, b, tg, st = kur()
    ver(u)
    b.emir = hata(-2013, "Order does not exist")
    u.tick({"k1": rec_()})
    assert "k1" in st["borsa"]                              # yeni emir sorguda geç görünebilir
    st["borsa"]["k1"]["t"] -= 120
    u.tick({"k1": rec_()})
    assert not st["borsa"] and not acik_stop(b)
    u, b, tg, st = kur()
    ver(u)
    b.emir, b.poz["ETHUSDT"] = hata(-2013), -0.25
    st["borsa"]["k1"]["t"] -= 120
    u.tick({"k1": rec_("pozisyonda")})
    assert st["borsa"]["k1"]["faz"] == "pozisyon" and sum(e["reduce"] for e in b.emirler.values()) == 3


def test_gun_basi_ilk_turda():
    """Katalog 43: sabahki zarar da sayılır."""
    u, b, tg, st = kur(CUZDAN_GUNLUK_ZARAR="3")
    u.tick({})
    b.bak = 900.0
    ver(u)
    assert not b.emirler and any("Günlük zarar" in m for m in tg.sahip)


def test_tp_coin_bilgisi_sonra_gelir():
    """Katalog 31: dolum anında coin bilgisi alınamazsa TP'ler sonraki turda konur."""
    u, b, tg, st = kur()
    ver(u)
    b.doldur(1)
    asil, b.bilgi = b.bilgi, hata()
    u.tick({"k1": rec_("pozisyonda")})
    assert st["borsa"]["k1"]["faz"] == "pozisyon" and len(acik_stop(b)) == 1 and len(b.emirler) == 1
    b.bilgi = asil
    u.tick({"k1": rec_("pozisyonda")})
    assert sorted(e["fiyat"] for e in b.emirler.values() if e["reduce"]) == [1940.0, 1960.0, 1980.0]


def test_stopun_otesinde_dolarsa_kapanir():
    u, b, tg, st = kur()
    ver(u)
    b.doldur(1)
    b.algolar.clear()
    st["borsa"]["k1"]["stop_id"] = None
    b.stop = hata(-2021, "would immediately trigger")
    u.tick({"k1": rec_("pozisyonda")})
    assert b.poz["ETHUSDT"] == 0 and not st["borsa"]


def test_marj_yetmezse_kuculur():
    u, b, tg, st = kur(CUZDAN_RISK="3")
    b.bakiye = lambda: {"toplam": 1000.0, "kullanilabilir": 20.0}
    ver(u)
    assert b.emirler[1]["adet"] == Decimal("0.045")          # 20 × 0.9 × 5x / 2000


def test_cekim_izni_reddedilir():
    u, b, tg, st = kur("gercek", CUZDAN_ONAY=cuzdan.KURAL)
    b.izinler = lambda: {"enableWithdrawals": True}
    ver(u)
    assert not b.emirler and any("ÇEKİM" in m for m in tg.sahip)


def test_borsa_sonucu_bilinmiyor_derse_takip_edilir(monkeypatch):
    """Katalog 34: borsa -1007 ya da 5xx döndü, emir aslında gitti ve doldu: kayıt düşmez, sonraki turda stop konur."""
    monkeypatch.setattr(cuzdan.time, "sleep", lambda s: None)
    for kod in (-1007, 503):
        u, b, tg, st = kur()
        asil, sor = b.limit, b.emir_cid

        def limit(*a, **k):
            asil(*a, **k)
            raise cuzdan.BorsaHata(kod, "sonuç bilinmiyor")
        b.limit, b.emir_cid = limit, lambda *a: None                          # sorguda daha görünmüyor
        ver(u)
        assert "k1" in st["borsa_belirsiz"] and "k1" not in st["borsa"]
        b.emir_cid = sor
        b.doldur(1)
        u.tick({"k1": rec_("pozisyonda")})
        u.tick({"k1": rec_("pozisyonda")})
        assert [a["durum"] for a in b.algolar.values()] == ["NEW"] and st["borsa"]["k1"]["faz"] == "pozisyon"
    u, b, tg, st = kur()
    b.limit = lambda *a, **k: (_ for _ in ()).throw(cuzdan.BorsaHata(-2019, "marj yetersiz"))      # kesin ret: kayıt kalmaz
    ver(u)
    assert st["borsa_belirsiz"] == {} == st["borsa"]


def test_hesap_degisince_acik_islem_dusmez():
    """Katalog 65: gerçek hesapta pozisyon varken Demo seçildi: kayıt silinmez, gerçek hesapta izlenir, Demo'ya emir gitmez."""
    os.environ["CUZDAN_MOD"] = "demo"
    st = {"borsa": {"k1": {"sym": "ETHUSDT", "mod": "gercek", "faz": "pozisyon", "up": True, "stop": 1980.0, "stop_id": 9, "tp_bekleyen": [],
                           "stop_bakildi": time.time()}}}
    tg, b = TG(), SahteBorsa()
    b.izinler = dict
    b.poz["ETHUSDT"] = 0.5
    u = cuzdan.Uygulayici(tg, st, borsa=b)
    assert u.mod == "gercek" and "GERÇEK HESAP hesabında açık işlem var" in u.durum()
    u.niyet("k2", {"symbol": "SOLUSDT"})
    ver(u, "k2")
    u.tick({"k1": rec_("pozisyonda")})
    assert list(st["borsa"]) == ["k1"] and not b.emirler and not st["borsa_belirsiz"]
    b.poz["ETHUSDT"] = 0
    u.tick({"k1": rec_("pozisyonda")})
    assert st["borsa"] == {} and any("Durdur → Başlat" in m for m in tg.sahip)
    assert cuzdan.Uygulayici(tg, st, borsa=b).mod == "demo"


def test_yasakta_acilis(monkeypatch):
    """Katalog 36, 66: yasak sürerken açılan bot sahibine her dakika yazmaz; stopsuz kayıt varsa beklemeden bağlanır."""
    saat = [1e9]
    monkeypatch.setattr(cuzdan.time, "time", lambda: saat[0])
    kalan = [7200.0]
    monkeypatch.setattr(cuzdan, "_ip_kalan", lambda: kalan[0])
    for stop_id, bagli in ((9, False), (None, True)):
        u, b, tg, st = kur()
        st["borsa"]["k1"] = {"sym": "ETHUSDT", "faz": "pozisyon", "up": False, "stop": 2020.0, "stop_id": stop_id, "tp_bekleyen": [], "adet": "0.5",
                             "stop_bakildi": saat[0]}
        b.poz["ETHUSDT"] = -0.5
        gorulen = []
        b.saat_esitle = lambda b=b, g=gorulen: g.append(b.koruma)
        for _ in range(5):
            saat[0] += 60
            kalan[0] -= 60
            u.tick({"k1": rec_("pozisyonda")})
        assert u.hazir == bagli and gorulen == ([True] if bagli else []) and not any("bağlanamadı" in m for m in tg.sahip)
        assert bool(b.algolar) == bagli and b.koruma is False


def test_onbes_dakika_binance_saatiyle(monkeypatch):
    """Katalog 63: bilgisayarın saati bir saat ileri: yeni emir hemen silinmez."""
    monkeypatch.setattr(data, "_SAAT", [-3_600_000])
    u, b, tg, st = kur()
    ver(u)
    r = rec_("pozisyonda")
    r["setup"].setdefault("extra", {})["biter"] = time.time() * 1000 - 3_600_000 + 900_000
    u.tick({"k1": r})
    assert b.emirler[1]["status"] == "NEW"
    monkeypatch.setattr(data, "_SAAT", [0])
    u.tick({"k1": r})
    assert b.emirler[1]["status"] == "CANCELED"


# ---------------------------------------------------------------- risk sınırı ve açık zarar (70-72)
def test_risk_siniri():
    """70: varsayılan %1; gerçek hesapta en çok %0,5; Demo'da %1'in üstü uyarılır."""
    assert kur()[0].risk == 1 and "önerilen" not in kur()[0].durum()
    u = kur(CUZDAN_RISK="2")[0]
    assert u.risk == 2 and "önerilen %1" in u.durum()
    assert kur("gercek", CUZDAN_ONAY=cuzdan.KURAL, CUZDAN_RISK="2")[0].risk == 0.5
    assert kur("gercek", CUZDAN_ONAY=cuzdan.KURAL, CUZDAN_RISK="0.25")[0].risk == 0.25


def test_panel_risk_siniri():
    assert cuzdan.risk_hatasi("demo", 1, 5) == "" == cuzdan.risk_hatasi("gercek", 0.5, 5)
    assert "%0.5" in cuzdan.risk_hatasi("gercek", 1, 5) and cuzdan.risk_hatasi("demo", 4, 5) and cuzdan.risk_hatasi("demo", 0, 5)
    assert "Kaldıraç" in cuzdan.risk_hatasi("demo", 1, 50)


def _hesap(pozlar, bakiye="1000"):
    """Gerçek Borsa.bakiye'yi sahte yanıtla çalıştırır."""
    b = cuzdan.Borsa("demo", "k", "s")

    def istek(metod, yol, **p):
        if "balance" in yol:
            return [{"asset": "USDT", "balance": bakiye, "crossUnPnl": "0", "availableBalance": "900"}]
        if isinstance(pozlar, Exception):
            raise pozlar
        return pozlar
    b.istek = istek
    return b


def test_acik_zarar_sayilir():
    """71: izole pozisyonun açık zararı günlük sınıra girer; kapanan zarar olmasa da."""
    poz = [{"symbol": "ETHUSDT", "positionAmt": "1", "unRealizedProfit": "-70"}, {"symbol": "BTCUSDC", "positionAmt": "1", "unRealizedProfit": "5"},
           {"symbol": "XRPUSDT", "positionAmt": "-2", "unRealizedProfit": "10"}]
    bk = _hesap(poz).bakiye()
    assert (bk["cuzdan"], bk["acik"], bk["toplam"]) == (1000, -60, 940)
    u, b, tg, st = kur(CUZDAN_GUNLUK_ZARAR="5")
    u.tick({})
    b.bakiye = lambda: {**bk, "kullanilabilir": 900.0}
    ver(u)
    assert not b.emirler and any("Günlük zarar" in m and "açık işlemler dahil" in m for m in tg.sahip)
    st["borsa_gun"].update(bas=950.0, uyarildi=False)
    ver(u)
    assert b.emirler[1]["adet"] == Decimal("0.5")                              # adet cüzdan bakiyesinden: 1000 × %1 / 20


def test_acik_zarar_okunamazsa_emir_yok():
    """72: sınır hesaplanamıyorsa yeni emir yok; bağlantı ve takip sürer."""
    for sorun in (cuzdan.BorsaHata(-1001, "x"), [{"symbol": "ETHUSDT", "positionAmt": "1"}]):
        bk = _hesap(sorun).bakiye()
        assert bk["acik"] is None and bk["toplam"] == 1000
    u, b, tg, st = kur()
    asil, b.bakiye = b.bakiye, lambda: bk
    u.tick({})
    assert u.hazir and not st.get("borsa_gun")
    ver(u)
    assert not b.emirler and any("açık işlemlerin zararı okunamadı" in m for m in tg.sahip)
    b.bakiye = asil
    ver(u)
    assert len(b.emirler) == 1


# ---------------------------------------------------------------- B9 gerçek dolum (73-76)
DK = 60_000


def _islem(i, t, side, qty, price, com="0.1", asset="USDT"):
    return {"id": i, "time": t, "side": side, "qty": str(qty), "price": str(price), "commission": com, "commissionAsset": asset}


def _kapanmis(monkeypatch):
    """0.25 ETH short, giriş 2000, stop 2020; doldu, sonra borsada kapandı. Döner: (u, b, tg, st, saat, t0)."""
    u, b, tg, st = kur(CUZDAN_RISK="0.5")
    saat = [1_800_000_000_000]
    monkeypatch.setattr(cuzdan, "_simdi_ms", lambda: saat[0])
    ver(u)
    t0 = saat[0]
    b.doldur(1)
    u.tick({"k1": rec_("pozisyonda")})
    saat[0] += 60 * DK
    b.poz["ETHUSDT"] = 0.0
    u.tick({"k1": rec_("pozisyonda")})
    assert not st["borsa"] and len(st["borsa_dolum"]) == 1
    return u, b, tg, st, saat, t0


def test_dolum_kaydi(monkeypatch):
    """73, 75: gerçek giriş/çıkış ve net R bir kez yazılır; sonradan elle yapılan işlem karışmaz."""
    u, b, tg, st, saat, t0 = _kapanmis(monkeypatch)
    b.fon = -0.05
    b.islem = [_islem(1, t0, "SELL", 0.1, 1998), _islem(2, t0 + 5, "SELL", 0.15, 1998, "0.00001", "BNB"), _islem(3, t0 + 30 * DK, "BUY", 0.25, 1950),
               _islem(4, t0 + 40 * DK, "SELL", 5, 1900), _islem(5, t0 + 50 * DK, "BUY", 5, 1800)]
    u.tick({})
    assert cuzdan.dolumlar() == []                                            # 1 dakika beklenir
    bekleyen = [dict(x) for x in st["borsa_dolum"]]
    saat[0] += 2 * DK
    u.tick({})
    (d,) = cuzdan.dolumlar()
    net = 0.25 * 48 - 0.1 - 0.15 * 1998 * 0.0005 - 0.1 - 0.05
    assert float(d["borsa_giris"]) == 1998 and float(d["borsa_cikis"]) == 1950 and d["tam"] == "1" and d["kurgu"] == cuzdan.KURAL
    assert float(d["net_usdt"]) == pytest.approx(net, abs=1e-3) and float(d["borsa_r"]) == pytest.approx(net / 5, abs=1e-3)
    assert float(d["giris_farki_r"]) == pytest.approx(0.1) and st["borsa_dolum"] == []      # 2000 yerine 1998'den short: kötü
    assert any("borsa sonucu" in m and "kötü" in m for m in tg.sahip)
    st["borsa_dolum"] = bekleyen                                              # yazıldıktan sonra, durum kaydedilmeden kapandı
    u.tick({})
    assert len(cuzdan.dolumlar()) == 1 and st["borsa_dolum"] == []


def test_dolum_gec_gelir(monkeypatch):
    """74: çıkış listede yokken yazılmaz; 24 saat sonra eksik diye yazılır."""
    u, b, tg, st, saat, t0 = _kapanmis(monkeypatch)
    b.islem = [_islem(1, t0, "SELL", 0.25, 2001)]
    for _ in range(5):
        saat[0] += 60 * DK
        u.tick({})
    assert cuzdan.dolumlar() == [] and len(st["borsa_dolum"]) == 1
    asil, b.alis_satis = b.alis_satis, hata()
    saat[0] += 60 * DK
    u.tick({})
    assert len(st["borsa_dolum"]) == 1                                        # ağ hatası da bekletir
    b.alis_satis = asil
    saat[0] += 24 * 60 * DK
    u.tick({})
    (d,) = cuzdan.dolumlar()
    assert d["tam"] == "0" and d["borsa_r"] == "" and float(d["borsa_giris"]) == 2001 and any("eksik yazıldı" in m for m in tg.sahip)


def test_dolum_yedi_gunluk_parca():
    """76: 14 günlük işlem 7'şer günlük parçalarla istenir, aynı kayıt iki kez sayılmaz."""
    b, istekler, gun = cuzdan.Borsa("demo", "k", "s"), [], 86_400_000

    def istek(metod, yol, **p):
        istekler.append((p["startTime"], p["endTime"]))
        return [_islem(len(istekler), p["startTime"], "BUY", 1, 1), _islem(99, 0, "BUY", 1, 1)]
    b.istek = istek
    assert len(b.alis_satis("ETHUSDT", 0, 14 * gun + 5)) == 4
    assert all(s - a < 7 * gun for a, s in istekler) and istekler[0][0] == 0 and istekler[-1][1] == 14 * gun + 5
    assert all(y[0] == x[1] + 1 for x, y in zip(istekler, istekler[1:]))


def test_sabit_risk():
    """86: risk yazılan kasadan hesaplanır, hesap büyüyünce büyümez; hesapta daha az para varsa o sayılır. Risk payıyla çarpılır."""
    for bakiye, kasa, pay, usdt in ((5000.0, None, 0.5, 5.0), (5000.0, "2000", 0.25, 5.0), (400.0, None, 0.8, 3.2), (1000.0, "bozuk", 0.8, 8.0)):
        u, b, tg, st = kur(CUZDAN_RISK="1", **({"KASA": kasa} if kasa else {}))
        b.bak = bakiye
        u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": pay}, setup())
        assert float(b.emirler[1]["adet"]) * 20 == pytest.approx(usdt, abs=0.021)
    u, b, tg, st = kur()
    u.emir_ver("k1", {"symbol": "ETHUSDT"}, setup())                  # payı yazmayan kayıt: en küçük risk
    assert float(b.emirler[1]["adet"]) * 20 == pytest.approx(2.5, abs=0.021)
    os.environ.pop("KASA", None)


def test_eski_pozisyon_siniri_okunmaz():
    """87: önceki sürümlerin panelden yazdığı varsayılan sınır emirleri kesmez, kullanıcının kendi yazdığı sınır kalır."""
    for env, n in (({}, 30), ({"CUZDAN_MAX_POZ": "5"}, 30), ({"CUZDAN_EN_COK": "10"}, 30), ({"CUZDAN_EN_COK": "3"}, 3), ({"CUZDAN_EN_COK": "10", "CUZDAN_YER": "15"}, 30), ({"CUZDAN_ACIK": "25"}, 30),
                   ({"CUZDAN_EN_COK": "10", "CUZDAN_YER": "10"}, 10), ({"CUZDAN_EN_COK": "3", "CUZDAN_YER": "15"}, 30), ({"CUZDAN_YER": "8", "CUZDAN_ACIK": "15"}, 15), ({"CUZDAN_ACIK": "15", "CUZDAN_TOPLAM": "25"}, 25)):
        u, *_ = kur(**env)
        assert u.max_poz == n, env


def test_gunluk_sinir_kasaya_gore():
    """94: 5000 USDT'lik demo hesabında sınır kasanın (1000) %5'i: 50 USDT."""
    for simdi, izin in ((4951.0, 1), (4949.0, 0)):
        u, b, tg, st = kur()
        b.bak = 5000.0
        assert u._hazirla()
        u._gun_basi()
        b.bak = simdi
        u.emir_ver("k1", {"symbol": "ETHUSDT", "pay": 0.5}, setup())
        assert len(b.emirler) == izin and any("Günlük zarar" in m for m in tg.sahip) != bool(izin)
