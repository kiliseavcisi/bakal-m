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


# (açılış, tepe, dip, kapanış): 98-101 kutusunda tepe 100.5, iğne 98.6, son mum 100.5'i kapanışla kırar
IC = [(100, 100, 99.5, 99.8), (99.8, 100.1, 99.6, 100), (100, 100.5, 99.9, 100.2), (100.2, 100.2, 99.2, 99.6),
      (99.6, 99.8, 98.6, 99.6), (99.6, 100.1, 99.1, 100), (100, 100.9, 99.9, 100.8)]


def ters_mum(x):
    return mum(x.time, 199 - x.open, 199 - x.low, 199 - x.high, 199 - x.close, x.volume)


def doji_kurulumu(yon=1, ic=IC):
    """6h doji (kutu 98-101), sonra kutunun içinde 1h kırılım (son mum)."""
    c = duz(30, T0, 6 * H)
    t = T0 + 30 * 6 * H
    ta = t + 6 * H
    d = mum(t, 100, 101, 98, 100.1, 300)
    alt = duz(40, ta - 40 * H, H) + [mum(ta + i * H, *x, v=300 if i == len(ic) - 1 else 100) for i, x in enumerate(ic)]
    if yon < 0:
        d, alt = ters_mum(d), [ters_mum(x) for x in alt]
    return c + [d], alt, ta + len(ic) * H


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


@pytest.fixture
def bot(tmp_path, monkeypatch):
    for k in ("SADE_ISLEM", "SADE_TP", "SADE_DILIM", "TOP_N", "KASA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GRAFIK", "0")
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    b = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])
    b.semboller, b.sembol_t = ["AAAUSDT"], time.time()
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


def test_kutu_ici_kirilim_emir():
    c, alt, simdi = doji_kurulumu()
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + 3000)
    assert (s["ad"], s["yon"], s["alt"], s["ust"]) == ("doji", 1, 98, 101)
    assert s["giris"] == pytest.approx((98.6 + 100.9) / 2)                          # iğne 98.6, hareketin tepesi 100.9
    assert s["stop"] == pytest.approx(98.6 - 0.5 * sade.atr(alt, len(alt) - 1))     # son iğnenin ötesi + nefes
    assert s["kutu_hacim"] == pytest.approx(3) and s["kir_hacim"] == pytest.approx(3)
    c, alt, simdi = doji_kurulumu(-1)
    s, = sade.sinyaller(c, alt, 6 * H, H, simdi + 3000)
    assert s["yon"] == -1 and s["giris"] == pytest.approx(199 - 99.75) and s["stop"] > 199 - 98.6


def test_seviye_kutu_icinde():
    """Katalog 24."""
    c, alt, _ = doji_kurulumu()
    f = (30, "doji", 0, 98, 101)
    assert sade.kirilim(f, c, alt, 6 * H, H, 1)[1:] == (98.6, 100.9)
    assert sade.kirilim((30, "doji", 0, 98, 100.4), c, alt, 6 * H, H, 1) is None        # kırılan tepe kutunun dışında
    yukarida = [mum(x.time, x.open + 5, x.high + 5, x.low + 5, x.close + 5) if i >= 40 else x for i, x in enumerate(alt)]
    assert sade.kirilim(f, c, yukarida, 6 * H, H, 1) is None                            # kutuya hiç dönmedi


def test_kutu_kirilirsa_iptal_ve_sure():
    f = (30, "doji", 1, 98, 101)
    c, alt, _ = doji_kurulumu(ic=IC[:4] + [(99.6, 99.8, 97, 97.5)] + IC[5:])
    assert sade.kirilim(f, c, alt, 6 * H, H, 1) is None                                 # uzak kenarın altında kapandı
    c, alt, _ = doji_kurulumu(ic=IC[:6] + [(100, 100.1, 99.5, 100)] * 40 + IC[6:])
    assert sade.kirilim(f, c, alt, 6 * H, H, 1) is None                                 # 6 üst mum içinde kırılmadı


# ---------------------------------------------------------------- hata kataloğu
def test_kapanmamis_mum():
    c, alt, simdi = doji_kurulumu()
    assert sade.sinyaller(c, alt, 6 * H, H, simdi - 1000) == []            # 1: kırılım mumu henüz kapanmadı


def test_gec_sinyal():
    c, alt, simdi = doji_kurulumu()
    assert sade.sinyaller(c, alt, 6 * H, H, simdi + 16 * 60_000) == []     # 6


def test_stop_sinirlari():
    assert sade.seviyeler(99.8, 100.2, 98, 101, 0.1, 1) == pytest.approx((100, 99))     # 14: dar stop %1'e genişler
    assert sade.seviyeler(100.2, 99.8, 98, 101, 0.1, -1) == pytest.approx((100, 101))
    assert sade.seviyeler(87, 113, 80, 120, 1, 1) is None                               # %12'den uzak
    assert sade.seviyeler(0.0, 0.0, 0.0, 0.0, 0.0, 1) is None


def test_fib_kutu_disinda():
    assert sade.seviyeler(98.6, 104, 98, 101, 0.5, 1) is None                           # 24: hareket uzamış, 0.5 kutunun üstünde
    assert sade.seviyeler(100.4, 95, 98, 101, 0.5, -1) is None


def test_eski_kural_kaydi_sayilmaz(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    bot.yildiz = lambda s, k: True
    bot._emir("AAAUSDT", "6h", SINYAL)
    (key, rec), = bot.st["setups"].items()
    rec["kurgu"] = "eski"
    rec["setup"].update(sonuc="STOP", r=-1.0, stage="bitti")
    bot._olay(key, rec, ("bitti",))
    assert sade.islemler() == [] and "sayılmadı" in bot.tg.m[-1]                        # 25


def test_eski_sonuclar_arsivlenir(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "ISLEM", tmp_path / "canli_islemler_sade.csv")
    assert sade.sonuc_arsivle() == ""
    sade.ISLEM.write_text("sembol,yon\nA,UP\n", encoding="utf-8")
    assert "sıfırdan" in sade.sonuc_arsivle() and not sade.ISLEM.exists()    # 25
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
    assert rec["setup"]["extra"]["tps"] == pytest.approx([99.75 + k * (99.75 - rec["setup"]["stop"]) for k in (1, 2, 3)])
    assert "AAAUSDT" in bot.tg.m[0] and "doji" in bot.tg.m[0] and "⭐" not in bot.tg.m[0]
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


def test_esit_igne_tepeyi_kacirmaz():
    """24: aynı fiyatta biten ikinci iğnenin mumu da hareketin tepesine sayılır."""
    c, alt, _ = doji_kurulumu(ic=[*IC[:5], (99.6, 100.95, 98.6, 100), (100, 100.9, 99.9, 100.8)])
    assert sade.kirilim((30, "doji", 0, 98, 101), c, alt, 6 * H, H, 1)[1:] == (98.6, 100.95)


def test_buyuk_yon(monkeypatch):
    c, alt, simdi = doji_kurulumu()
    yon = lambda a, t, p=99.75: sade.buyuk_yon(c, a, 6 * H, H, t, p)           # noqa: E731
    assert yon(alt[:-1], simdi - H) == 0                                       # 27: kutu daha kırılmadı
    assert yon(alt, simdi) == 1
    assert yon(alt, simdi, 105) is None                                        # fiyat kutunun dışında
    assert yon(alt, simdi + 6 * 6 * H) is None                                 # kutu eskidi
    c, alt, simdi = doji_kurulumu(-1)
    assert yon(alt, simdi, 99.25) == -1
    c, alt, simdi = doji_kurulumu(ic=IC[:4] + [(99.6, 99.8, 97, 97.5)] + IC[5:])
    monkeypatch.setattr(sade, "formasyonlar", lambda c: [(30, "nal", 1, 98, 101)])
    assert yon(alt, simdi) is None                                             # bozulmuş kutu baz alınmaz


def _gunluk(simdi, alt_, ust):
    ta = simdi - len(IC) * H
    return duz(30, ta - 31 * 24 * H, 24 * H) + [mum(ta - 24 * H, 99.8, ust, alt_, 99.9)]


@pytest.mark.parametrize("ust,adet", [(100.4, 0), (101, 1)])
def test_buyuk_kutu_baz(bot, monkeypatch, ust, adet):
    """27: 6h long sinyali; günlük kutu (98-100.4) kırılmadıysa emir yok, (98-101) yukarı kırıldıysa var."""
    c, alt, simdi = doji_kurulumu()
    g = _gunluk(simdi, 98, ust)
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n: {"6h": c, "1h": alt, "1d": g}.get(tf, [])[-n:])
    monkeypatch.setattr(bot.a, "tfs", ["6h", "1d"])
    monkeypatch.setattr(sade, "sinyaller", lambda c_, a, u, *z, asil=sade.sinyaller: asil(c_, a, u, *z) if u == 6 * H else [])
    saat(monkeypatch, simdi + 3000)
    bot.tara()
    assert len(bot.st["setups"]) == adet


def test_buyuk_kutu_verisi_yoksa_emir_yok(bot, monkeypatch):
    c, alt, simdi = doji_kurulumu()
    bot.semboller = ["AAAUSDT"]

    def f(s, tf, n):
        if tf == "1w":
            raise RuntimeError("koptu")
        return {"6h": c, "1h": alt}.get(tf, [])[-n:]
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, simdi + 3000)
    monkeypatch.setattr(sade.Bot, "_mumlar", staticmethod(lambda s, d, asil=sade.Bot._mumlar: asil(s, d) if d == ["1w"] else asil(s, ["6h"])))
    bot.tara()
    assert bot.st["setups"] == {} and "1/1" in bot.tg.s[0]                     # 28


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


def _yildiz_veri(monkeypatch, bot, simdi, son=100.0):
    """4h EMA50'den ~%7, günlük EMA50'den %20'den az uzakta yükselen seri."""
    def f(sym, tf, limit):
        a = data.INTERVAL_MS[tf]
        n = min(limit, 300 if tf == "1d" else 600)
        g = {"4h": 0.003, "1d": 0.004}[tf]
        bas = simdi // a * a - n * a
        return [mum(bas + i * a, x := son * (1 - g) ** (n - i), x, x, x) for i in range(n)]
    monkeypatch.setattr(data, "fetch_artimli", f)
    bot.isi = lambda y: 0.1


def test_yildiz(bot, monkeypatch):
    simdi = T0 + 3000
    saat(monkeypatch, simdi)
    _yildiz_veri(monkeypatch, bot, simdi)
    k = {"yon": 1, "kutu_hacim": 1.6, "kir_hacim": 1.6}
    assert bot.yildiz("AAAUSDT", k)
    assert not bot.yildiz("AAAUSDT", {**k, "yon": -1})                       # trende ters
    assert not bot.yildiz("AAAUSDT", {**k, "kir_hacim": 1.4})
    bot.isi = lambda y: 0.3
    assert not bot.yildiz("AAAUSDT", k)                                      # piyasa ısınmış


def test_yildiz_veri_yoksa_yok(bot, monkeypatch):
    simdi = T0 + 3000
    saat(monkeypatch, simdi)
    k = {"yon": 1, "kutu_hacim": 2, "kir_hacim": 2}
    _yildiz_veri(monkeypatch, bot, simdi - 30 * 24 * H)                      # 3: bayat
    assert not bot.yildiz("AAAUSDT", k)
    _yildiz_veri(monkeypatch, bot, simdi)
    bot.isi = lambda y: None
    assert not bot.yildiz("AAAUSDT", k)

    def yok(*a):
        raise RuntimeError("yok")
    monkeypatch.setattr(data, "fetch_artimli", yok)
    bot.isi = lambda y: 0.1
    assert not bot.yildiz("AAAUSDT", k)


SINYAL = {"ad": "doji", "yon": 1, "giris": 101.0, "stop": 98.0, "alt": 98.5, "ust": 101.0, "t": T0, "form_t": T0 - 6 * H,
          "kutu_hacim": 2.0, "kir_hacim": 2.0}


def test_yer_siniri_ve_yildizli_modu(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    bot.yildiz = lambda s, k: False
    for i in range(sade.MAX_KAYIT + 2):
        bot._emir(f"C{i}USDT", "6h", SINYAL)
    assert len(bot.st["setups"]) == sade.MAX_KAYIT and bot.st["atlanan"] == 2
    bot.yildiz = lambda s, k: True                                           # ⭐ grubunun yeri ayrı
    assert bot._emir("C0USDT", "6h", {**SINYAL, "form_t": 1}) == 1
    assert bot._emir("C0USDT", "6h", {**SINYAL, "form_t": 2}) == 0           # aynı coin bir kez
    bot.a.yildizli, bot.yildiz = True, lambda s, k: False
    assert bot._emir("YENIUSDT", "6h", SINYAL) == 0


def test_borsaya_sadece_yildizli(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    giden = []
    bot.cuzdan = SimpleNamespace(emir_ver=lambda key, rec, s: giden.append((rec["symbol"], s.H, s.stop, s.direction)))
    bot.yildiz = lambda s, k: s == "IYIUSDT"
    bot._emir("KOTUUSDT", "6h", SINYAL)
    bot._emir("IYIUSDT", "6h", SINYAL)
    assert giden == [("IYIUSDT", 101.0, 98.0, "UP")]                         # 19


def test_takip_uyku_sonrasi_ve_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    bot.yildiz = lambda s, k: True
    bot._emir("AAAUSDT", "6h", {**SINYAL, "stop": 99.0})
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
    assert r["sonuc"] == "HEDEF" and r["yildiz"] == "1" and float(r["r"]) > 1.8
    assert "⭐ Elemeden geçen: 1 işlem" in bot.tg.m[-1]
    monkeypatch.setattr(web_yayin, "HERE", sade.ISLEM.parent)
    monkeypatch.setattr(panel, "BASE", sade.ISLEM.parent)
    assert panel.grup(panel.islemler(), True)[0] == 1 and web_yayin.anlik(bot.st)["ml"]["alinan_n"] == 1


def test_veri_gelmeyen_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    bot.yildiz = lambda s, k: False
    bot._emir("AAAUSDT", "6h", SINYAL)

    def yok(*a, **k):
        raise RuntimeError("coin yok")
    monkeypatch.setattr(data, "fetch", yok)
    saat(monkeypatch, T0 + 24 * H)
    bot.takip()
    assert len(bot.st["setups"]) == 1
    saat(monkeypatch, T0 + 73 * H)
    bot.takip()
    assert bot.st["setups"] == {} and "AAAUSDT" in bot.tg.s[-1]             # 21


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
    for k, v in (("SADE_TP", "3,2,1"), ("TOP_N", "abc"), ("SADE_DILIM", "7m"), ("TIMEZONE", "Yok/Yok")):
        monkeypatch.setenv(k, v)
    a = sade.Ayar()
    assert a.tps == (1, 2, 3) and a.top_n == 200 and a.tfs == list(sade.ALT) and not a.yildizli   # 8


def test_token_loga_yazilmaz(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:GIZLI")
    r = logging.LogRecord("x", 20, "", 0, "hata https://api.telegram.org/bot%s/x", ("123:GIZLI",), None)
    assert sade.TokenGizle().filter(r) and "GIZLI" not in r.getMessage()     # 9


def test_eski_pozisyon_uyarisi(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "HERE", tmp_path)
    assert sade.eski_pozisyonlar() == ""
    (tmp_path / "canli_state_mustafa.json").write_text(json.dumps({"borsa": {"a": {"sym": "XUSDT"}}}))
    assert sade.eski_pozisyonlar() == "XUSDT"                                # 18


def test_grafik_hatasi(bot, monkeypatch):
    import sade_grafik
    saat(monkeypatch, T0 + 3000)
    bot.yildiz = lambda s, k: False
    bot.a.grafik = True
    c = doji_kurulumu()[0]
    monkeypatch.setattr(data, "fetch_artimli", lambda *a: c)
    monkeypatch.setattr(sade_grafik, "ciz", lambda *a: 1 / 0)
    bot._emir("AAAUSDT", "6h", SINYAL)
    assert len(bot.tg.m) == 1                                                # 20
    monkeypatch.undo()
    rec = next(iter(bot.st["setups"].values()))
    assert sade_grafik.ciz(rec, c, 6 * H, bot.a.tz)[:4] == b"\x89PNG"


# ---------------------------------------------------------------- cüzdan
def _cuzdan(monkeypatch, bot):
    monkeypatch.setenv("CUZDAN_MOD", "demo")
    monkeypatch.setenv("MUSTAFA_CIKIS", "mustafa")
    b = SahteBorsa()
    b._bilgi["AAAUSDT"] = b._bilgi["ETHUSDT"]
    bot.cuzdan = cuzdan.Uygulayici(bot.tg, bot.st, b)
    return b


def test_cuzdan_stop_tasimaz(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    bot.yildiz = lambda s, k: True
    bot._emir("AAAUSDT", "6h", SINYAL)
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
                            "faz": "poz", "t": 0, "be": False, "sabit": True}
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
    for k, v in (("TELEGRAM_BOT_TOKEN", "x"), ("SADE_TP", "1,2"), ("SADE_TP", "3,2,1"), ("TOP_N", "5"), ("KASA", "çok")):
        y, h = panel.ayar_kontrol({**iyi, k: v})
        assert y is None and h[0] == k
    assert len(panel.ALANLAR) == 8


def test_panel_env_korur(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "BASE", tmp_path)
    (tmp_path / ".env").write_text("# not\nCUZDAN_MOD=demo\nTOP_N=100\n", encoding="utf-8")
    monkeypatch.setenv("TOP_N", "100")
    panel.env_yaz({"TOP_N": "150"})
    assert panel.env_oku() == {"CUZDAN_MOD": "demo", "TOP_N": "150"}
    assert (tmp_path / ".env").read_text(encoding="utf-8").startswith("# not\n")
