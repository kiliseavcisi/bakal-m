"""Sade kurgu motoru: SADE_ALGORITMA.md adımları (A1-A10) ve hata kataloğu. Ağ kullanılmaz."""
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cuzdan  # noqa: E402
import data  # noqa: E402
import panel  # noqa: E402
import sade  # noqa: E402
import web_yayin  # noqa: E402
from pattern import Candle  # noqa: E402
from test_cuzdan import SahteBorsa  # noqa: E402

H, M15 = 3_600_000, 900_000
T0 = 1_766_016_000_000 // (24 * H) * (24 * H)


def mum(t, o, h, l, c, v=100.0):
    return Candle(int(t), o, h, l, c, v, -1.0)


def duz(n, bas, adim, fiyat=100.0):
    """Formasyon üretmeyen tekdüze mumlar (hep yeşil, gövdeli)."""
    return [mum(bas + i * adim, fiyat, fiyat + 0.3, fiyat - 0.1, fiyat + 0.2) for i in range(n)]


# (açılış, tepe, dip, kapanış): 98-101 kutusunun üstünde kapanışla biten 1h mumlar
KIR = [(100, 100.5, 99.8, 100.2), (100.2, 101.6, 100.1, 101.5)]


def ters_mum(x):
    return mum(x.time, 199 - x.open, 199 - x.low, 199 - x.high, 199 - x.close, x.volume)


def doji_kurulumu(yon=1, kir=KIR):
    """6h doji (kutu 98-101), sonra 1h kırılım (son mum)."""
    c = duz(30, T0, 6 * H)
    t = T0 + 30 * 6 * H
    ta = t + 6 * H
    d = mum(t, 100, 101, 98, 100.1, 300)
    alt = duz(40, ta - 40 * H, H) + [mum(ta + i * H, *x, v=300 if i == len(kir) - 1 else 100) for i, x in enumerate(kir)]
    if yon < 0:
        d, alt = ters_mum(d), [ters_mum(x) for x in alt]
    return c + [d], alt, ta + len(kir) * H


def onay_kurulumu(yon=1, igne=100.5, kapanis=101.8):
    """Kırılımdan sonraki 6h mumu kutuya iğne atıp kutunun dışında kapanır."""
    c, alt, simdi = doji_kurulumu(1)
    ta = c[-1].time + 6 * H
    ek = [mum(ta, 100, 101.9, 99.8, 101.7), mum(ta + 6 * H, 101.7, 102, igne, kapanis)]
    son = [mum(simdi + i * H, 101.6, 101.9, 101.4, 101.7) for i in range((ta + 12 * H - simdi) // H)]
    if yon < 0:
        c, alt, ek, son = (c[:-1] + [ters_mum(c[-1])], [ters_mum(x) for x in alt], [ters_mum(x) for x in ek], [ters_mum(x) for x in son])
    return c + ek, alt + son, ta + 12 * H


class Tg:
    def __init__(self, resim=False):
        self.m, self.s, self.resim = [], [], resim

    def send(self, t):
        self.m.append(t)

    def send_sahip(self, t):
        self.s.append(t)

    def send_photo(self, png, yazi=""):
        self.m.append(yazi)
        return int(self.resim)

    def dinle(self, sifre=""):
        pass

    def sahip_kuyrugu(self):
        pass


@pytest.fixture
def bot(tmp_path, monkeypatch):
    for k in ("SADE_TP", "SADE_DILIM", "TOP_N", "KASA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GRAFIK", "0")
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    b = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])
    b.semboller, b.sembol_t = ["AAAUSDT"], time.time()
    b.ele = lambda s, k: ""
    return b


def saat(monkeypatch, t):
    monkeypatch.setattr(sade, "now_ms", lambda: int(t))


def kaynak(monkeypatch, c, alt, tf="6h"):
    def f(sym, interval, limit):
        if interval == tf:
            return c[-limit:]
        if interval == sade.ALT[tf]:
            return alt[-limit:]
        return []
    monkeypatch.setattr(data, "fetch_artimli", f)


# ---------------------------------------------------------------- A2 formasyonlar
def test_formasyonlar():
    d = [mum(0, 10, 10.2, 8.8, 9), mum(1, 9, 9.2, 7.8, 8), mum(2, 8, 9.2, 7.5, 9), mum(3, 9, 10.7, 8.9, 10.5)]
    assert sade.formasyonlar(d) == [(3, "durbun", 1, 7.5, 10)]
    n = [mum(0, 10, 10.2, 8.8, 9), mum(1, 9, 10.2, 8.8, 10), mum(2, 10, 10.1, 8.5, 9.2), mum(3, 9.1, 10.8, 9, 10.6)]
    assert sade.formasyonlar(n) == [(3, "nal", 1, 8.5, 10)]
    ters = [mum(x.time, 20 - x.open, 20 - x.low, 20 - x.high, 20 - x.close) for x in d]
    (i, ad, yon, lo, hi), = sade.formasyonlar(ters)
    assert (i, ad, yon) == (3, "durbun", -1) and lo == 10 and hi == 12.5


def test_giris1_kutuya_degince():
    """A3, A6a."""
    c, alt, simdi = doji_kurulumu()
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + 3000)
    assert (s["tip"], s["ad"], s["yon"], s["alt"], s["ust"], s["giris"]) == ("kenar", "doji", 1, 98, 101, 101)
    assert s["stop"] == pytest.approx(98 - 0.005 * 101)
    assert s["kutu_hacim"] == pytest.approx(3) and s["kir_hacim"] == pytest.approx(3)
    c, alt, simdi = doji_kurulumu(-1)
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + 3000)
    assert (s["yon"], s["giris"]) == (-1, 98) and s["stop"] == pytest.approx(101 + 0.005 * 98)


@pytest.mark.parametrize("yon", [1, -1])
def test_giris2_mum_kapanisi(yon):
    """A6b: iğne kutuda, kapanış dışarıda → kapanıştan giriş, stop iğnenin ötesi."""
    c, alt, simdi = onay_kurulumu(yon)
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + 3000)
    cevir = (lambda x: x) if yon > 0 else (lambda x: 199 - x)
    assert (s["tip"], s["yon"]) == ("kapanis", yon) and s["giris"] == pytest.approx(cevir(101.8))
    assert s["stop"] == pytest.approx(cevir(100.5) - yon * 0.5 * sade.atr(alt, len(alt) - 1))
    for igne, kap in ((101.2, 101.8), (100.5, 100.9)):          # kutuya değmedi / kutunun içinde kapandı
        c, alt, simdi = onay_kurulumu(yon, igne, kap)
        assert sade.sinyaller(c, alt, 6 * H, H, simdi + 3000) == []


def test_kapanis_uzak_kenarda_iptal():
    c, alt, simdi = onay_kurulumu(igne=97, kapanis=97.5)
    ta = c[-1].time + 6 * H
    c.append(mum(ta, 97.5, 102, 97.5, 101.5))
    assert sade.kapanis((30, "doji", 0, 98, 101), c, 1, simdi - 10 * H, 6 * H) is None


def test_kirilim_kurallari():
    c, alt, _ = doji_kurulumu()
    y, j, an = sade.kirilim((30, "doji", 0, 98, 101), c, alt, 6 * H, H)
    assert (y, j, an) == (1, len(alt) - 1, alt[-1].time + H)
    assert sade.kirilim((30, "nal", -1, 98, 101), c, alt, 6 * H, H) is None              # ters taraftan kapandı: kutu bitti
    c, alt, _ = doji_kurulumu(kir=[(100, 100.4, 99.8, 100)] * 40 + KIR)
    assert sade.kirilim((30, "doji", 0, 98, 101), c, alt, 6 * H, H) is None              # 6 üst mum içinde kırılmadı


# ---------------------------------------------------------------- hata kataloğu
def test_kapanmamis_mum():
    c, alt, simdi = doji_kurulumu()
    assert sade.sinyaller(c, alt, 6 * H, H, simdi - 1000) == []            # 1: kırılım mumu henüz kapanmadı


def test_gec_sinyal():
    c, alt, simdi = doji_kurulumu()
    assert sade.sinyaller(c, alt, 6 * H, H, simdi + 16 * 60_000) == []     # 6


def test_stop_sinirlari():
    assert sade.stop_yeri(100, 99.8, 0.1, 0.01, 1) == pytest.approx(99)      # 14: dar stop genişler
    assert sade.stop_yeri(100, 100.2, 0.1, 0.02, -1) == pytest.approx(102)
    assert sade.stop_yeri(100, 87, 1, 0.01, 1) is None                       # %12'den uzak
    assert sade.stop_yeri(0.0, 0.0, 0.0, 0.01, 1) is None


def test_eski_kural_kaydi_sayilmaz(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    (key, rec), = bot.st["setups"].items()
    rec["kurgu"] = "eski"
    rec["setup"].update(sonuc="STOP", r=-1.0, stage="bitti")
    bot._olay(key, rec, ("bitti",))
    assert sade.islemler() == [] and "sayılmadı" in bot.tg.m[-1]                        # 24


def test_eski_emirler_silinir(bot, monkeypatch):
    """24: eski kuralın dolmamış emri silinir (borsada da), dolmuş işlemi kalır."""
    saat(monkeypatch, T0 + 3000)
    iptal = []
    ac(bot, "AAAUSDT")
    ac(bot, "BBBUSDT")
    ac(bot, "CCCUSDT")
    bot.cuzdan = SimpleNamespace(iptal=iptal.append, sure_doldu=lambda k: 1 / 0)
    a, b, _ = bot.st["setups"].values()
    a["kurgu"] = b["kurgu"] = "eski"
    b["setup"]["stage"] = sade.ACIK
    assert bot.eski_emirleri_sil() == 1 and [r["symbol"] for r in bot.st["setups"].values()] == ["BBBUSDT", "CCCUSDT"]
    assert len(iptal) == 1 and iptal[0].startswith("AAAUSDT")


def test_eski_sonuclar_arsivlenir(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "ISLEM", tmp_path / "canli_islemler_sade.csv")
    assert sade.sonuc_arsivle() == ""
    sade.ISLEM.write_text("sembol,yon\nA,UP\n", encoding="utf-8")
    assert "sıfırdan" in sade.sonuc_arsivle() and not sade.ISLEM.exists()    # 24
    assert len(list(tmp_path.glob("*_eski_*.csv"))) == 1
    sade.ISLEM.write_text(",".join(sade.ALANLAR) + "\n", encoding="utf-8")
    assert sade.sonuc_arsivle() == "" and sade.ISLEM.exists()
    with open(sade.ISLEM, "a", encoding="utf-8") as f:
        f.write("A,UP,,1,1,1,1,STOP,-1,,6h,doji,1,k,kutu_ici\n")
    assert "sıfırdan" in sade.sonuc_arsivle()


def _kayit(yon=1, giris=100.0, stop=98.0):
    return {"direction": "UP" if yon > 0 else "DOWN", "stage": sade.EMIR, "H": giris, "stop": stop, "entry": None, "entry_time": 0,
            "son": 0, "extra": {"biter": 10 ** 9, "tps_r": [1.0, 2.0, 3.0], "tps": [102, 104, 106], "tp_n": 0}}


def test_ayni_mumda_once_stop():
    s = _kayit()
    o = sade.ilerlet(s, [mum(0, 101, 101, 99.9, 100.5), mum(60_000, 100, 107, 97, 100)], 60_000)
    assert o == [("doldu",), ("bitti",)] and s["sonuc"] == "STOP"           # 15
    assert s["r"] == pytest.approx(-1 - 0.001 / 0.02)


def test_tp_ve_sonuclar():
    s = _kayit()
    o = sade.ilerlet(s, [mum(0, 101, 103, 99.9, 100.5), mum(60_000, 101, 104.5, 100, 104), mum(120_000, 104, 104, 97, 98)], 60_000)
    assert o == [("doldu",), ("tp", 1), ("tp", 2), ("bitti",)]              # dolum mumunda TP sayılmaz
    assert s["sonuc"] == "TP2+STOP" and s["r"] == pytest.approx((1 + 2 - 1) / 3 - 0.05, abs=1e-3)
    s = _kayit(-1, 100, 102)
    sade.ilerlet(s, [mum(0, 99, 100.1, 99, 99.5), mum(60_000, 99, 99, 93, 93)], 60_000)
    assert s["sonuc"] == "HEDEF" and s["r"] == pytest.approx(2 - 0.05)
    s = _kayit()
    assert sade.ilerlet(s, [mum(0, 101, 101, 99.96, 100.5)], 60_000) == []  # %0.05 geçmeden dolmuş sayılmaz
    assert sade.ilerlet(s, [mum(10 ** 9, 101, 101, 99, 100)], 60_000) == [("sil",)]
    s = _kayit()
    sade.ilerlet(s, [mum(0, 101, 101, 99.9, 100.5), mum(20 * 24 * H, 100, 101, 100, 101)], 60_000)
    assert s["sonuc"] == "SÜRE" and s["r"] == pytest.approx(0.5 - 0.05)


def test_emir_ve_ayni_sinyal_bir_kez(bot, monkeypatch):
    c, alt, simdi = doji_kurulumu()
    kaynak(monkeypatch, c, alt)
    saat(monkeypatch, simdi + 3000)
    bot.tara()
    (key, rec), = bot.st["setups"].items()
    assert rec["setup"]["extra"]["tps"] == pytest.approx([101 + k * 3.505 for k in (1, 2, 3)])
    assert "AAAUSDT" in bot.tg.m[0] and "doji" in bot.tg.m[0]
    bot.kaydet()
    b2 = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])                    # 10: yeniden başlatma
    b2.semboller, b2.sembol_t = bot.semboller, bot.sembol_t
    b2.st["setups"].clear()
    b2.tara()
    assert b2.st["setups"] == {} and b2.tg.m == []


def test_veri_yok_coin_atlanir(bot, monkeypatch):
    c, alt, simdi = doji_kurulumu()

    def f(sym, tf, limit):
        if sym != "AAAUSDT":
            raise RuntimeError("bağlantı koptu")
        return c if tf == "6h" else alt if tf == "1h" else []
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, simdi + 3000)
    bot.semboller = ["BOZUK1", "BOZUK2", "AAAUSDT"]
    bot.tara()
    assert len(bot.st["setups"]) == 1 and len(bot.tg.s) == 1 and "2/3" in bot.tg.s[0]     # 2, 4


def test_buyuk_yon(monkeypatch):
    c, alt, simdi = doji_kurulumu()
    yon = lambda a, t, p=99.75: sade.buyuk_yon(c, a, 6 * H, H, t, p)           # noqa: E731
    assert yon(alt[:-1], simdi - H) == 0                                       # 26: kutu daha kırılmadı
    assert yon(alt, simdi) == 1
    assert yon(alt, simdi, 105) is None                                        # fiyat kutunun dışında
    assert yon(alt, simdi + 6 * 6 * H) is None                                 # kutu eskidi
    c, alt, simdi = doji_kurulumu(-1)
    assert yon(alt, simdi, 99.25) == -1
    c, alt, simdi = doji_kurulumu(kir=[(99.6, 99.8, 97, 97.5)] + KIR)
    monkeypatch.setattr(sade, "formasyonlar", lambda c: [(30, "nal", 1, 98, 101)])
    assert yon(alt, simdi) is None                                             # bozulmuş kutu baz alınmaz


@pytest.mark.parametrize("ust,adet", [(102, 0), (101.2, 1)])
def test_buyuk_kutu_baz(bot, monkeypatch, ust, adet):
    """26: 6h long; girişi kapsayan günlük kutu kırılmadıysa işlem yok, yukarı kırıldıysa var."""
    c, alt, simdi = doji_kurulumu()
    ta = simdi - len(KIR) * H
    g = duz(30, ta - 31 * 24 * H, 24 * H) + [mum(ta - 24 * H, 99.8, ust, 98, 99.9)]
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n: {"6h": c, "1h": alt, "1d": g}.get(tf, [])[-n:])
    monkeypatch.setattr(bot.a, "tfs", ["6h", "1d"])
    monkeypatch.setattr(sade, "sinyaller", lambda c_, a, u, *z, asil=sade.sinyaller: asil(c_, a, u, *z) if u == 6 * H else [])
    saat(monkeypatch, simdi + 3000)
    bot.tara()
    assert len(bot.st["setups"]) == adet and len(bot.st["elenen"]) == 1 - adet
    assert adet or bot.st["elenen"][0][6] == "1d kutusu daha yön vermedi"


def test_buyuk_kutu_verisi_yoksa_islem_yok(bot, monkeypatch):
    c, alt, simdi = doji_kurulumu()

    def f(s, tf, n):
        if tf == "1w":
            raise RuntimeError("koptu")
        return {"6h": c, "1h": alt}.get(tf, [])[-n:]
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, simdi + 3000)
    monkeypatch.setattr(sade.Bot, "_mumlar", staticmethod(lambda s, d, asil=sade.Bot._mumlar: asil(s, d) if d == ["1w"] else asil(s, ["6h"])))
    bot.tara()
    assert bot.st["setups"] == {} and "1/1" in bot.tg.s[0]                     # 27


def test_dolar_coinleri_yok(bot, monkeypatch):
    monkeypatch.setattr(data, "binance_universe", lambda q, n: ["BTCUSDT", "RWUSDUSDT"])
    monkeypatch.setattr(data, "binance_ticks", dict)
    bot.sembol_t = 0
    assert bot.coinler() == ["BTCUSDT"]


def test_anlik_kopma_tekrar_denenir(bot, monkeypatch):
    c, alt, simdi = doji_kurulumu()
    kaynak(monkeypatch, c, alt)
    asil, ilk = data.fetch_artimli, [True]

    def f(*a):
        if ilk.pop() if ilk else False:
            raise RuntimeError("koptu")
        return asil(*a)
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, simdi + 3000)
    bot.tara()
    assert len(bot.st["setups"]) == 1 and bot.tg.s == []


def test_ban_taramayi_keser(bot, monkeypatch):
    def f(*a):
        raise data.HizSiniri("bekle")
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, T0 + 3000)
    bot.tara()
    assert bot.tarama_kova == 0 and bot.st["gorulen"] == {}                 # 5: sonra yeniden denenir


def _eleme_veri(monkeypatch, bot, simdi, son=100.0):
    """4h EMA50'den ~%7, günlük EMA50'den %20'den az uzakta yükselen seri."""
    def f(sym, tf, limit):
        a = data.INTERVAL_MS[tf]
        n = min(limit, 300 if tf == "1d" else 600)
        g = {"4h": 0.003, "1d": 0.004}[tf]
        bas = simdi // a * a - n * a
        return [mum(bas + i * a, x := son * (1 - g) ** (n - i), x, x, x) for i in range(n)]
    monkeypatch.setattr(data, "fetch_artimli", f)
    bot.isi = lambda y: 0.1


def test_eleme(bot, monkeypatch):
    """A5: her şartın kendi nedeni yazılır."""
    del bot.ele
    simdi = T0 + 3000
    saat(monkeypatch, simdi)
    _eleme_veri(monkeypatch, bot, simdi)
    k = {"yon": 1, "kutu_hacim": 1.6, "kir_hacim": 1.6}
    assert bot.ele("AAAUSDT", k) == ""
    assert "trendi ters" in bot.ele("AAAUSDT", {**k, "yon": -1})
    assert "kırılım hacmi" in bot.ele("AAAUSDT", {**k, "kir_hacim": 1.4}) and "kutu hacmi" in bot.ele("AAAUSDT", {**k, "kutu_hacim": float("nan")})
    bot.isi = lambda y: 0.3
    assert "ısınmış" in bot.ele("AAAUSDT", k)
    bot.isi = lambda y: 0.1
    monkeypatch.setattr(sade, "UZAK_4H", 0.5)
    assert "hareket zayıf" in bot.ele("AAAUSDT", k)
    monkeypatch.setattr(sade, "UZAK_4H", 0.04)
    monkeypatch.setattr(sade, "UZAK_1D", 0.01)
    assert "hareket kaçmış" in bot.ele("AAAUSDT", k)


def test_eleme_veri_yoksa_islem_yok(bot, monkeypatch):
    del bot.ele
    simdi = T0 + 3000
    saat(monkeypatch, simdi)
    k = {"yon": 1, "kutu_hacim": 2, "kir_hacim": 2}
    _eleme_veri(monkeypatch, bot, simdi - 30 * 24 * H)                       # 3: bayat
    assert "veri yetersiz" in bot.ele("AAAUSDT", k)
    _eleme_veri(monkeypatch, bot, simdi)
    bot.isi = lambda y: None
    assert "hesaplanamadı" in bot.ele("AAAUSDT", k)

    def yok(*a):
        raise RuntimeError("yok")
    monkeypatch.setattr(data, "fetch_artimli", yok)
    assert "veri yetersiz" in bot.ele("AAAUSDT", k)


def test_isi_hesabi():
    """Yükselen piyasada long ısısı yüksek, short ısısı düşük; az işlemde sonuç yok."""
    q = T0 + 400 * H
    m = [mum(T0 + i * H, 100 * 1.004 ** i, 100 * 1.004 ** (i + 1), 100 * 1.004 ** i * 0.999, 100 * 1.004 ** (i + 1)) for i in range(400)]
    assert sade.piyasa_isisi({"A": m}, q, True, 10) == pytest.approx(0.35) and sade.piyasa_isisi({"A": m}, q, False, 10) == -1
    assert sade.piyasa_isisi({"A": m}, q, True) is None


SINYAL = {"tip": "kenar", "ad": "doji", "yon": 1, "giris": 101.0, "stop": 98.0, "alt": 98.5, "ust": 101.0, "t": T0,
          "form_t": T0 - 6 * H, "kutu_hacim": 2.0, "kir_hacim": 2.0, "neden": ""}


def ac(bot, sym="AAAUSDT", **ek):
    bot._emir(f"{sym}|{ek}", sym, "6h", {**SINYAL, **ek})


def tara_sinyal(bot, monkeypatch, *sinyal):
    """Verilen sinyalleri tarama bulmuş gibi işler; açılan kayıt sayısı."""
    monkeypatch.setattr(sade, "sinyaller", lambda *a: [dict(k) for k in sinyal])
    monkeypatch.setattr(bot.a, "tfs", ["6h"])
    return lambda sym: bot._coin_tara(sym, {"6h": ([], [])})


def test_yer_siniri(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    tara = tara_sinyal(bot, monkeypatch, SINYAL)
    assert sum(tara(f"C{i}USDT") for i in range(sade.MAX_KAYIT + 2)) == sade.MAX_KAYIT
    assert [e[6] for e in bot.st["elenen"]] == ["yer yok (20 kayıt dolu)"] * 2
    monkeypatch.setattr(data, "son_fiyat", lambda s: 101.0)
    tara = tara_sinyal(bot, monkeypatch, {**SINYAL, "tip": "kapanis"}, {**SINYAL, "tip": "kapanis", "form_t": 5})
    assert tara("C0USDT") == 1                                               # öbür girişin yeri ayrı, coinde bir kez
    assert bot.st["elenen"][-1][6] == "bu coinde zaten kayıt var"


def test_elenen_nedeni(bot, monkeypatch):
    """29: neden saklanır, aynı kurulum ikinci kez yazılmaz, liste büyümez, panelde coin adıyla bulunur."""
    saat(monkeypatch, T0 + 3000)
    bot.ele = lambda s, k: "kutu hacmi zayıf (1.0x, en az 1.5x)"
    tara = tara_sinyal(bot, monkeypatch, SINYAL)
    assert tara("AAAUSDT") == 0 and tara("AAAUSDT") == 0 and tara("BBBUSDT") == 0
    assert len(bot.st["elenen"]) == 2 and bot.tg.m == []
    r, = panel.elenenler(bot.st, "aaa")
    assert r[:5] == ("AAAUSDT", "LONG", "6h doji", "Kutuya değince", "kutu hacmi zayıf (1.0x, en az 1.5x)")
    assert web_yayin.anlik(bot.st)["elenen"][0]["sembol"] == "BBBUSDT"
    assert bot._elenen(sade.datetime.fromtimestamp(T0 / 1000, bot.a.tz).date().isoformat()) == "2 (en çok: kutu hacmi zayıf)"
    monkeypatch.setattr(bot, "takip", lambda: None)
    monkeypatch.setattr(bot, "tara", lambda: None)
    for gun, kalan in ((6, 2), (8, 0)):                                       # 7 gün tutulur
        saat(monkeypatch, T0 + gun * 24 * H)
        bot.tur()
        assert len(bot.st["elenen"]) == kalan


def test_giris_olmayan_nedeni(bot, monkeypatch):
    """29: kırılım var ama giriş çıkmadı: sessizce kaybolmaz."""
    c, alt, simdi = doji_kurulumu(1)
    c[-3] = mum(c[-3].time, 100, 100.3, 60, 100.2)                            # formasyonun ucu çok uzakta
    s, = [x for x in sade.sinyaller(c, alt, 6 * H, H, simdi + 3000) if x["form_t"] == c[-1].time]
    assert s["stop"] is None and "stop çok uzak" in s["neden"]
    c, alt, simdi = doji_kurulumu(1)
    alt = alt + [mum(simdi, 101.5, 101.6, 100, 100.2)]                        # hemen sonra kutuda kapanış
    monkeypatch.setattr(sade, "GEC_MS", 2 * H)                                # (1 saatlik mumla görülebilsin diye)
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + H)
    assert s["neden"] == "fiyat emirden önce kutuya döndü"
    tara = tara_sinyal(bot, monkeypatch, s)
    assert tara("AAAUSDT") == 0 and bot.st["elenen"][-1][6] == s["neden"]


def test_panel_neden_yok():
    st = {"coinler": ["AAAUSDT", "BBBUSDT"], "setups": {"k": {"symbol": "BBBUSDT"}}}
    assert "taranan 2 coin arasında yok" in panel.neden_yok(st, "zzz")
    assert "açık kayıt var" in panel.neden_yok(st, "bbb") and "kırılım olmadı" in panel.neden_yok(st, "aaa")


def test_neden_alindi(bot, monkeypatch):
    """47: geçen ölçüler mesajda, panel kaydında ve sayfada."""
    simdi = T0 + 700 * 4 * H
    _eleme_veri(monkeypatch, bot, simdi, 106.0)
    saat(monkeypatch, simdi)
    del bot.ele
    k = {**SINYAL, "t": simdi}
    assert bot.ele("AAAUSDT", k) == ""
    bot._emir("k", "AAAUSDT", "6h", k)
    for x in ("kutu hacmi 2.0x", "kırılım hacmi 2.0x", "coin 4h EMA200", "BTC 4h EMA200", "coin 4h EMA50", "coin günlük EMA50", "piyasa ısısı"):
        assert x in bot.tg.m[-1], x
    assert len(bot.st["setups"]["k"]["olcu"]) == 7 and "piyasa ısısı" in web_yayin.anlik(bot.st)["acik"][0]["neden"]


@pytest.mark.parametrize("tip", ["kapanis", "grup"])
def test_kapanis_fiyat_kacti(bot, monkeypatch, tip):
    """28: giriş 2 ve 3 o anki fiyattan yazılır; 0.25R'den çok uzaksa ya da fiyat yoksa işlem yok."""
    saat(monkeypatch, T0 + 95_000)
    tara = tara_sinyal(bot, monkeypatch, {**SINYAL, "tip": tip})
    monkeypatch.setattr(data, "son_fiyat", lambda s: 101.9)
    assert tara("AAAUSDT") == 0 and "uzaklaştı" in bot.st["elenen"][-1][6]
    monkeypatch.setattr(data, "son_fiyat", lambda s: 1 / 0)
    assert tara("BBBUSDT") == 0 and "alınamadı" in bot.st["elenen"][-1][6]
    monkeypatch.setattr(data, "son_fiyat", lambda s: 101.5)
    assert tara("CCCUSDT") == 1
    s = next(iter(bot.st["setups"].values()))["setup"]
    assert (s["stage"], s["entry"], s["entry_time"]) == (sade.ACIK, 101.5, T0 + 60_000) and s["extra"]["tps"][0] == 105.0


def test_borsaya_sadece_giris1(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    giden = []
    bot.cuzdan = SimpleNamespace(acik=True, niyet=lambda *a: None, emir_ver=lambda key, rec, s: giden.append((rec["symbol"], s.H, s.stop, s.direction)))
    ac(bot, "KAGITUSDT", tip="kapanis", giris_t=T0)
    ac(bot, "IYIUSDT")
    assert giden == [("IYIUSDT", 101.0, 98.0, "UP")]                         # 19
    assert "borsaya gitmez" in bot.tg.m[0] and "borsaya gitmez" not in bot.tg.m[1]
    ac(bot, "GRUPUSDT", tip="grup", giris_t=T0)
    assert len(giden) == 1 and "kutuya dönüş → 1h kırılım" in bot.tg.m[2]    # 53


def test_emir_hemen_kaydedilir(bot, monkeypatch):
    """30: borsa emri verilirken program ölürse niyet kaydı diskte; normalde silinir."""
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    asil = b.limit

    def oldu(*a):
        raise KeyboardInterrupt
    b.limit = oldu
    with pytest.raises(KeyboardInterrupt):
        ac(bot)
    x, = sade.durum_oku()[0]["borsa_belirsiz"].values()
    assert (x["sym"], x["giris"], x["stop"]) == ("AAAUSDT", 101.0, 98.0)
    bot.st["setups"].clear()
    bot.st["borsa_belirsiz"].clear()
    b.limit = asil
    ac(bot)
    st = sade.durum_oku()[0]
    assert st["borsa_belirsiz"] == {} and len(st["borsa"]) == 1


def test_takip_uyku_sonrasi_ve_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot, stop=99.0)
    saat(monkeypatch, T0 + 24 * H + 5000)                                     # 7: bilgisayar bir gün uyudu
    istek = []

    def fetch(kaynak_, sym, tf, limit):
        istek.append((tf, limit))
        m = [mum(T0 + i * M15, 101, 101.5, 100.5, 101) for i in range(8)]
        return m + [mum(T0 + 8 * M15, 101, 108, 101, 107)]
    monkeypatch.setattr(data, "fetch", fetch)
    bot.takip()
    assert istek[0][0] == "15m" and istek[0][1] >= 96
    assert bot.st["setups"] == {}
    r, = sade.islemler()
    assert r["sonuc"] == "HEDEF" and r["tip"] == "kenar" and float(r["r"]) > 1.8
    assert "Kutuya değince: 1 işlem" in bot.tg.m[-1]
    monkeypatch.setattr(web_yayin, "HERE", sade.ISLEM.parent)
    monkeypatch.setattr(panel, "BASE", sade.ISLEM.parent)
    assert panel.grup(panel.islemler(), "kenar")[0] == 1 and web_yayin.anlik(bot.st)["turler"][0]["n"] == 1


def test_veri_gelmeyen_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot)

    def yok(*a, **k):
        raise RuntimeError("coin yok")
    monkeypatch.setattr(data, "fetch", yok)
    monkeypatch.setattr(sade, "VERISIZ_TUR", 3)
    kapanan = []
    monkeypatch.setattr(bot, "_borsa_kapat", lambda key, s: kapanan.append(key))
    saat(monkeypatch, T0 + H)
    bot.takip()
    bot.takip()
    assert len(bot.st["setups"]) == 1 and not kapanan
    bot.takip()
    assert bot.st["setups"] == {} and "AAAUSDT" in bot.tg.s[-1] and len(kapanan) == 1    # 21


def test_uzun_kapanis_kaydi_silmez(bot, monkeypatch):
    """21: bot 4 gün kapalıydı ve ilk istek koptu: kayıt durur, veri gelince sayaç sıfırlanır."""
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    saat(monkeypatch, T0 + 96 * H)
    monkeypatch.setattr(data, "fetch", lambda *a, **k: 1 / 0)
    bot.takip()
    r, = bot.st["setups"].values()
    assert r["verisiz"] == 1
    monkeypatch.setattr(data, "fetch", lambda *a, **k: [mum(T0 + i * M15, 105, 106, 104, 105) for i in range(8)])
    bot.takip()
    assert "verisiz" not in r


def test_sonuc_iki_kez_yazilmaz(bot, monkeypatch):
    """44: sonuç yazıldı, durum yazılmadan bot kapandı; yeniden açılınca aynı işlem tekrar biter."""
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    (key, rec), = bot.st["setups"].items()
    s = rec["setup"]
    s.update(stage="pozisyonda", entry=101.0, entry_time=T0)
    sade._bitir(s, s["stop"], T0 + H, "STOP")
    eski = json.loads(json.dumps(rec))
    bot._olay(key, rec, ("bitti",))
    assert sade.durum_oku()[0]["setups"] == {}                                # hemen diske
    bot.st["setups"][key] = eski
    bot._olay(key, eski, ("bitti",))
    r, = sade.islemler()
    assert r["borsa"] == "1" and r["kurgu"] == sade.KURGU


def test_borsa_yeri_isareti(bot, monkeypatch):
    """46: yalnız cüzdan yerine sığan ilk 5 işlem gerçek hesap şartına sayılır; mum kapanışı yer tutmaz."""
    saat(monkeypatch, T0 + 3000)
    ac(bot, "KAGITUSDT", tip="kapanis", giris_t=T0)
    for i in range(7):
        ac(bot, f"C{i}USDT")
    assert [r.get("borsa") for r in bot.st["setups"].values()] == [None] + [1] * 5 + [0] * 2


def test_ara_bildirilir(bot, monkeypatch):
    """48."""
    t = [1000.0]
    monkeypatch.setattr(sade.time, "time", lambda: t[0])
    bot._ara()
    t[0] += 120
    bot._ara()
    assert bot.tg.s == []
    t[0] += 3 * 3600
    bot._ara()
    assert len(bot.tg.s) == 1 and "3 saat" in bot.tg.s[0]


def test_liste_yoksa_haber(bot, monkeypatch):
    """38: coin listesi hiç alınamıyorsa sessiz kalmaz, saatte bir söyler."""
    bot.semboller, bot.sembol_t = [], 0
    monkeypatch.setattr(data, "binance_universe", lambda *a: 1 / 0)
    bot.tara()
    bot.tara()
    assert len(bot.tg.s) == 1 and "coin listesi" in bot.tg.s[0]


def test_bozuk_durum(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "DURUM", tmp_path / "canli_state_sade.json")
    sade.DURUM.write_text("{yarım", encoding="utf-8")
    st, uyari = sade.durum_oku()
    assert st["setups"] == {} and "bozuk" in uyari                           # 11
    assert [p.read_text(encoding="utf-8") for p in tmp_path.glob("*bozuk*")] == ["{yarım"]


def test_iki_bot(tmp_path):
    kod = "import sade; print(sade.tek_bot()); input()"
    ort = dict(os.environ, DURBUN_DIR=str(tmp_path), PYTHONPATH=str(KOK))
    a = subprocess.Popen([sys.executable, "-c", kod], env=ort, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert a.stdout.readline().strip() == "True"
        b = subprocess.run([sys.executable, "-c", kod], env=ort, input="\n", capture_output=True, text=True, timeout=60)
        assert b.stdout.strip() == "False"                                   # 12
    finally:
        a.communicate("\n", timeout=20)
    c = subprocess.run([sys.executable, "-c", kod], env=ort, input="\n", capture_output=True, text=True, timeout=60)
    assert c.stdout.strip() == "True"


def test_ayar_hatali(monkeypatch):
    for k, v in (("SADE_TP", "3,2,1"), ("TOP_N", "20"), ("SADE_DILIM", "7m"), ("TIMEZONE", "Yok/Yok")):
        monkeypatch.setenv(k, v)
    a = sade.Ayar()
    assert a.tps == (1, 2, 3) and a.top_n == 200 and a.tfs == list(sade.ALT)   # 8


def test_token_loga_yazilmaz(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:GIZLI")
    try:
        raise RuntimeError("https://api.telegram.org/bot123:GIZLI/x")
    except RuntimeError:
        r = logging.LogRecord("x", 20, "", 0, "hata https://api.telegram.org/bot%s/x", ("123:GIZLI",), sys.exc_info())
    m = sade.TokenGizle("%(levelname)s %(message)s").format(r)
    assert "RuntimeError" in m and m.count("***") >= 2 and "GIZLI" not in m   # 9: hata dökümünde de


def test_eski_pozisyon_uyarisi(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "HERE", tmp_path)
    assert sade.eski_pozisyonlar() == ""
    (tmp_path / "canli_state_mustafa.json").write_text(json.dumps({"borsa": {"a": {"sym": "XUSDT"}}}))
    assert sade.eski_pozisyonlar() == "XUSDT"                                # 18


def test_grafik_hatasi(bot, monkeypatch):
    import sade_grafik
    saat(monkeypatch, T0 + 3000)
    bot.a.grafik = True
    c = doji_kurulumu()[0]
    monkeypatch.setattr(data, "fetch_artimli", lambda *a: c)
    monkeypatch.setattr(sade_grafik, "ciz", lambda *a: 1 / 0)
    ac(bot)
    assert len(bot.tg.m) == 1                                                # 20
    monkeypatch.undo()
    rec = next(iter(bot.st["setups"].values()))
    assert sade_grafik.ciz(rec, c, 6 * H, bot.a.tz)[:4] == b"\x89PNG"


# ---------------------------------------------------------------- cüzdan
def _cuzdan(monkeypatch, bot):
    monkeypatch.setenv("CUZDAN_MOD", "demo")
    b = SahteBorsa()
    b._bilgi["AAAUSDT"] = b._bilgi["ETHUSDT"]
    bot.cuzdan = cuzdan.Uygulayici(bot.tg, bot.st, b)
    return b


def test_cuzdan_stop_tasimaz(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    ac(bot)
    (oid, e), = b.emirler.items()
    e.update(status="FILLED", executedQty=str(e["adet"]))
    b.poz["AAAUSDT"] = float(e["adet"])
    bot.cuzdan.tick(bot.st["setups"])
    tp = [x["fiyat"] for i, x in b.emirler.items() if i != oid]
    assert tp == [104.0, 107.0, 110.0]
    assert [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"] == [98.0]
    b.poz["AAAUSDT"] = float(e["adet"]) * 2 / 3                              # TP1 doldu
    bot.cuzdan.tick(bot.st["setups"])
    assert [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"] == [98.0]      # 17


def test_cuzdan_sure_doldu_tekrar_dener(bot, monkeypatch):
    b = _cuzdan(monkeypatch, bot)
    bot.st["borsa"]["k"] = {"sym": "AAAUSDT", "up": True, "giris": 101, "stop": 98, "tps": [], "adet": "1", "oid": 1,
                            "faz": "poz", "t": 0}
    b.poz["AAAUSDT"] = 1.0
    asil = b.piyasa_kapat

    def kopuk(*a):
        raise RuntimeError("ağ")
    b.piyasa_kapat = kopuk
    bot.cuzdan.sure_doldu("k")
    assert "k" in bot.st["borsa"]
    b.piyasa_kapat = asil
    bot.cuzdan.tick({})
    assert bot.st["borsa"] == {} and b.poz.get("AAAUSDT", 0) == 0


# ---------------------------------------------------------------- panel
def test_panel_ayar_kontrol():
    iyi = {"TELEGRAM_BOT_TOKEN": "1:a", "SADE_TP": "1,2,3", "TOP_N": "200", "RISK_YUZDE": "0,5", "KASA": ""}
    y, h = panel.ayar_kontrol(iyi)
    assert h is None and y["RISK_YUZDE"] == "0.5" and y["SADE_TP"] == "1,2,3"
    for k, v in (("TELEGRAM_BOT_TOKEN", "x"), ("SADE_TP", "1,2"), ("SADE_TP", "3,2,1"), ("TOP_N", "49"), ("KASA", "çok")):
        y, h = panel.ayar_kontrol({**iyi, k: v})
        assert y is None and h[0] == k
    assert len(panel.ALANLAR) == 7


def test_gercek_hesap_sarti():
    """46."""
    import datetime as dt
    g = lambda i: (dt.datetime(2026, 1, 5) + dt.timedelta(days=i)).strftime("%d.%m.%Y %H:%M")          # noqa: E731
    satir = lambda r, borsa="1", tip="kenar": [{"tip": tip, "borsa": borsa, "r": str(x), "giris_zamani": g(i)} for i, x in enumerate(r)]   # noqa: E731
    tamam = lambda rows: [t for _, t in panel.gercek_sart(rows)]                                         # noqa: E731
    assert tamam([]) == [False, False] and tamam(satir([1.9, -1] * 49)) == [False, False]                # 100'den az
    assert tamam(satir([1.9, -1] * 60)) == [True, True]                                                  # +0.45R, düzenli
    sans = [-1.0] * 100 + [12.0] * 10                                                                    # tek haftadan gelen kâr
    assert sum(sans) / 110 > 0.1 and tamam(satir(sans)) == [True, False]
    assert tamam(satir([1.9, -1] * 60, borsa="0")) == [False, False] and tamam(satir([1.9, -1] * 60, tip="kapanis")) == [False, False]


def test_panel_env_korur(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "BASE", tmp_path)
    (tmp_path / ".env").write_text("# not\nCUZDAN_MOD=demo\nTOP_N=100\n", encoding="utf-8")
    monkeypatch.setenv("TOP_N", "100")
    panel.env_yaz({"TOP_N": "150"})
    assert panel.env_oku() == {"CUZDAN_MOD": "demo", "TOP_N": "150"}
    assert (tmp_path / ".env").read_text(encoding="utf-8").startswith("# not\n")


# ---------------------------------------------------------------- 16: bot kodu = ölçüm kodu
def test_olcum_kodu_ayni(tmp_path, monkeypatch):
    np, pd = pytest.importorskip("numpy"), pytest.importorskip("pandas")
    pytest.importorskip("numba")
    pytest.importorskip("pyarrow")
    import gecmis_test as g
    rng, n = np.random.default_rng(3), 96 * 400
    for s in ("AAAUSDT", "BTCUSDT"):
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
        o = np.r_[100.0, c[:-1]]
        f = 1 + abs(rng.normal(0, 0.002, (2, n)))
        pd.DataFrame(dict(t=T0 + np.arange(n) * M15, o=o, h=np.maximum(o, c) * f[0], l=np.minimum(o, c) / f[1], c=c,
                          v=rng.lognormal(0, 1, n))).to_parquet(tmp_path / f"{s}.parquet")
    monkeypatch.setattr(g, "VERI", tmp_path)
    r = g._esit("AAAUSDT")
    assert r["kurulum"] > 50 and r["sonuc"] > 20
    assert (r["ayni"], r["fazla"], r["buyuk_ayni"], r["trend_ayni"], r["sonuc_ayni"]) == (r["kurulum"], 0, r["buyuk"], r["trend"], r["sonuc"])


# ---------------------------------------------------------------- A6c: grup kurgusu
GRUP = [(100, 102, 100, 101.8), (101.8, 101.9, 101.1, 101.3), (101.3, 101.4, 100.2, 100.5), (100.5, 100.7, 99.5, 99.8), (99.8, 100.2, 99.4, 99.9), (99.9, 100.9, 99.7, 100.6),
        (100.6, 100.8, 99.2, 99.6), (99.6, 100.0, 99.0, 99.8), (99.8, 101.2, 99.7, 101.0)]      # çıkış, dönüş, küçük tepe 100.9, iğne 99, kırılım


def grup_kurulumu(yon=1, mumlar=GRUP):
    c, alt, _ = doji_kurulumu(kir=mumlar)
    if yon < 0:
        c, alt = [ters_mum(x) for x in c], [ters_mum(x) for x in alt]
    return c, alt, alt[-1].time + H + 3000


@pytest.mark.parametrize("yon", [1, -1])
def test_grup_giris(yon):
    """52: çıkış → dönüş → kırılım kapanışı. Stop iğnenin (99) ötesinde."""
    c, alt, simdi = grup_kurulumu(yon)
    k, = [k for k in sade.sinyaller(c, alt, 6 * H, H, simdi) if k["tip"] == "grup"]
    ayna = lambda x: x if yon > 0 else 199 - x                               # noqa: E731
    assert (k["yon"], k["giris"], k["neden"]) == (yon, pytest.approx(ayna(101.0)), "")
    assert yon * (ayna(99.0) - k["stop"]) == pytest.approx(0.5 * sade.atr(alt, len(alt) - 1))


def test_grup_iptal():
    """52: kutuya dönmeden, küçük tepe kırılmadan ya da kutu bozulduktan sonra giriş yok."""
    tip = lambda m: [k for k in sade.sinyaller(*grup_kurulumu(1, m)[:2], 6 * H, H, grup_kurulumu(1, m)[2]) if k["tip"] == "grup"]   # noqa: E731
    assert tip(GRUP)
    assert not tip([(a + 2.5, b + 2.5, d + 2.5, e + 2.5) for a, b, d, e in GRUP])                # kutuya hiç değmedi
    assert not tip([*GRUP[:-1], (99.8, 101.2, 99.7, 100.8)])                             # tepe 100.9 kapanışla geçilmedi
    assert not tip([*GRUP[:6], (100.6, 100.8, 97, 97.5), (97.5, 98.6, 97.4, 98.5), GRUP[-1]])   # 97.5: uzak kenarın (98) ötesinde kapandı
    assert not tip([(100, 100.1, 97, 97.5), *GRUP[1:]]) or tip([(100, 100.1, 97, 97.5), *GRUP[1:]])[0]["yon"] < 0   # doji aşağı çıktı


def test_1h_yalniz_grup():
    """51: 1h kutudan Giriş 1/2 çıkmaz."""
    c, alt, simdi = doji_kurulumu()
    kucult = lambda m, t: [Candle(T0 + (x.time - T0) // t, x.open, x.high, x.low, x.close, x.volume, -1.0) for x in m]   # noqa: E731
    assert [k["tip"] for k in sade.sinyaller(c, alt, 6 * H, H, simdi)] == ["kenar"]
    assert sade.sinyaller(kucult(c, 6), kucult(alt, 6), H, H // 6, T0 + (simdi - T0) // 6) == []
    c, alt, simdi = grup_kurulumu()
    assert [k["tip"] for k in sade.sinyaller(kucult(c, 6), kucult(alt, 6), H, H // 6, T0 + (simdi - T0) // 6 + 3000)] == ["grup"]


def test_eski_dilim_listesi(bot, monkeypatch):
    """54: eski .env'deki varsayılan liste 1h'yi kapatmasın; kullanıcının kendi seçimi korunur."""
    monkeypatch.setenv("SADE_DILIM", "4h,6h,12h,1d,1w")
    assert sade.Ayar().tfs == list(sade.ALT) and "1h" in sade.ALT
    monkeypatch.setenv("SADE_DILIM", "4h,1d")
    assert sade.Ayar().tfs == ["4h", "1d"]


def test_mumlar_bir_kez_iner(monkeypatch):
    """Tarama aynı alt dilimi önce kısa sonra uzun indirmez (dakikalık istek sınırı)."""
    ist = []
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n: ist.append((tf, n)) or [])
    sade.Bot._mumlar("AAAUSDT", list(sade.ALT))
    for tf in ("15m", "1h", "4h"):
        n = [x for t, x in ist if t == tf]
        assert n == sorted(n, reverse=True), tf
