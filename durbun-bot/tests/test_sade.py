"""Kural motoru: SADE_ALGORITMA.md adımları (A1-A11) ve hata kataloğu. Ağ kullanılmaz."""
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

H, GUN = 3_600_000, 86_400_000
T0 = 1_766_016_000_000 // GUN * GUN


def mum(t, o, h, l, c, v=100.0):
    return Candle(int(t), o, h, l, c, v, -1.0)


def duz(n, bas, adim, fiyat=100.0):
    """Formasyon üretmeyen tekdüze mumlar (hep yeşil, gövdeli)."""
    return [mum(bas + i * adim, fiyat, fiyat + 0.3, fiyat - 0.1, fiyat + 0.2) for i in range(n)]


def ters_mum(x):
    return mum(x.time, 200 - x.open, 200 - x.low, 200 - x.high, 200 - x.close, x.volume)


# (açılış, tepe, dip, kapanış). Kutu 99-104.
CIKIS = [(104.5, 105.5, 104.3, 105), (105, 106, 104.9, 105.5)]
YATAY = [(101.5, 102.1, 101.3, 101.6)] * 4                                      # tepe için sağda solda 9 mum gerekir
DONUS = [(105.5, 105.6, 103, 103.2), (103.2, 103.3, 102.5, 102.8), (102.8, 103.2, 102, 102.4), (102.4, 102.9, 101.5, 101.8), *YATAY,
         (101.8, 102.5, 101.2, 101.5), (101.5, 102.6, 101.3, 102.4), (102.4, 103.4, 102.2, 102.6),          # tepe 103.4
         *YATAY, (102.6, 102.9, 101.5, 101.7), (101.7, 102.2, 101, 101.3), (101.3, 102, 100.6, 101), (101, 101.8, 100.2, 100.5), (100.5, 101.5, 100, 101.2)]
CHOCH = [(101.2, 103.8, 101.1, 103.6)]
ARA = [(103.6, 104.2, 103.2, 103.4), (103.4, 103.7, 102.8, 103), (103, 103.4, 102.4, 102.6), (102.6, 103.1, 102.1, 102.5),   # yeni tepe 104.2
       *YATAY, (102.5, 103.2, 102.2, 103), (103, 103.9, 102.8, 103.7)]
BOS = [(103.7, 104.9, 103.6, 104.6)]
YOL = CIKIS + DONUS + CHOCH + ARA + BOS


def kurulum(yon=1, yol=YOL, hacim=300.0, once=600):
    """(günlük mumlar, 1h mumlar, an): günlük dürbün kutusu, sonra 1h yol. `an` = son 1h mumun kapanışı."""
    t = T0 + 30 * GUN
    c = duz(29, T0, GUN) + [mum(t - GUN, 100.2, 100.3, 99.9, 100)] + [mum(t, 104, 104.2, 101.8, 102, hacim), mum(t + GUN, 102, 102.2, 99.5, 100, hacim),
                            mum(t + 2 * GUN, 100.2, 102.3, 99, 101.9, hacim), mum(t + 3 * GUN, 101.9, 105, 101.8, 104.5, hacim)]
    ta = t + 4 * GUN
    c += [mum(ta + i * GUN, 102, 102.3, 101.9, 102.2) for i in range(len(yol) // 24)]
    m = duz(once, ta - once * H, H, 102.0) + [mum(ta + i * H, *x) for i, x in enumerate(yol)]
    if yon < 0:
        c, m = [ters_mum(x) for x in c], [ters_mum(x) for x in m]
    return c, m, ta + len(yol) * H


def bak(c, m, an, tf="1d"):
    return sade.kurulumlar({tf: sade.canli_kutular(c, tf, an)}, m)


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
    for k in ("TOP_N", "KASA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GRAFIK", "0")
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    b = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])
    b.semboller, b.sembol_t = ["AAAUSDT"], time.time()
    b.ele = lambda s, k: "" if k["stop"] else "stop"
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    monkeypatch.setattr(data, "fetch_beri", lambda *a: [])
    monkeypatch.setattr(data, "saat_kontrol", lambda: None)
    return b


def saat(monkeypatch, t):
    monkeypatch.setattr(sade, "now_ms", lambda: int(t))


def kaynak(monkeypatch, c, m):
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: {"1d": c, "1h": m}.get(tf, [])[-n:])


# ---------------------------------------------------------------- A2-A3 kutular
def test_dort_mumluk_formasyonlar():
    d = [mum(0, 10, 10.2, 8.8, 9), mum(1, 9, 9.2, 7.8, 8), mum(2, 8, 9.2, 7.5, 9), mum(3, 9, 10.7, 8.9, 10.5)]
    assert sade.dortlu(d) == [(3, "durbun", 1, 7.5, 10)]
    n = [mum(0, 10, 10.2, 8.8, 9), mum(1, 9, 10.2, 8.8, 10), mum(2, 10, 10.1, 8.5, 9.2), mum(3, 9.1, 10.8, 9, 10.6)]
    assert sade.dortlu(n) == [(3, "nal", 1, 8.5, 10)]
    ters = [mum(x.time, 20 - x.open, 20 - x.low, 20 - x.high, 20 - x.close) for x in d]
    assert sade.dortlu(ters) == [(3, "durbun", -1, 10, 12.5)]


def test_engulf_ve_doji():
    """Engulf ve doji+engulf yalnız 1d ve 1w'de; tek doji hiçbir dilimde kutu değil."""
    e = duz(4, 0, 1) + [mum(4, 101, 101.2, 99.8, 100), mum(5, 99.9, 102, 99.5, 101.5)]
    assert (5, "engulf", 1, 99.5, 101) in sade.kutular(e, sade.KUTU["1d"]) and sade.kutular(e, sade.KUTU["12h"]) == []
    t = [ters_mum(x) for x in e]
    assert (5, "engulf", -1, 99, 100.5) in sade.kutular(t, sade.KUTU["1w"])
    d = duz(4, 0, 1) + [mum(4, 100, 101, 99, 100.05)]
    assert sade.kutular(d, sade.KUTU["1d"]) == []
    d.append(mum(5, 100, 102, 99.8, 101.8))
    assert [f for f in sade.kutular(d, sade.KUTU["1d"]) if f[1] == "doji+engulf"] == [(5, "doji+engulf", 1, 99, 101)]
    d[-1] = mum(5, 100, 102, 99.8, 100.9)                                    # dojinin tepesinin altında kapandı
    assert sade.kutular(d, sade.KUTU["1d"]) == []


def test_hacim():
    c, _, an = kurulum()
    (f, h, ta), = sade.canli_kutular(c, "1d", an)
    assert f[1:] == ("durbun", 1, 99, 104) and h == pytest.approx(300 / ((17 * 100 + 3 * 300) / 20)) and ta == c[33].time + GUN
    assert sade.canli_kutular(kurulum(hacim=150.0)[0], "1d", an) == []       # hacimsiz
    assert sade.hacim_orani(c[-8:], 7) == 0.0                                # öncesinde 8 mum yok
    assert sade.canli_kutular(c, "1d", ta + 16 * GUN) and not sade.canli_kutular(c, "1d", ta + 16 * GUN + 1)     # ömrü 16 mum


def test_gunlukten_toplama(monkeypatch):
    """77: Binance'te olmayan dilimler temel mumlardan toplanır; bitmemiş ve yarım grup yok; 3d Binance'teki gün, haftalıklar pazartesi başlar."""
    bas = 20_809 * GUN                                                        # Binance'te 3 günlük mumun açıldığı bir gün
    g = [mum(bas + i * GUN, 100 + i, 110 + i, 90 - i, 101 + i, 10) for i in range(7)]
    x = sade.birlestir(g, "3d", bas + 7 * GUN)
    assert [(k.time, k.open, k.high, k.low, k.close, k.volume) for k in x] == [(bas, 100, 112, 88, 103, 30), (bas + 3 * GUN, 103, 115, 85, 106, 30)]
    assert all(k.time % (6 * GUN) == 0 for k in sade.birlestir(g, "6d", bas + 99 * GUN))
    yil = duz(720, T0 - 720 * GUN, GUN)
    for tf in ("1w", "2w"):
        assert all(time.gmtime(k.time / 1000).tm_wday == 0 for k in sade.dilim(yil, tf, T0))
    for tf in sade.TEMEL["1d"][1]:
        x = sade.dilim(yil, tf, T0)
        assert len(x) >= 49 and all(b.time - a.time == data.INTERVAL_MS[tf] for a, b in zip(x, x[1:])) and x[0].volume == 100 * data.INTERVAL_MS[tf] // GUN
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n, taze=None: g)
    assert sade.temel_mumlar("A", "1d", bas + 7 * GUN) == g
    with pytest.raises(RuntimeError):
        sade.temel_mumlar("A", "1d", bas + 8 * GUN)                            # günlük mum bayat


def test_dilim_istek_sayisi(monkeypatch):
    """78: 24 dilim için Binance'ten yalnız 15m, 1h, 1d istenir. İlk taramadan sonra bir günde coin başına 57 istek, hepsi ağırlık 1."""
    assert len(sade.KUTU) == 24
    t0, say = T0 - 7 * GUN, []
    simdi = [t0 + 2000]
    monkeypatch.setattr(data, "_now_ms", lambda: simdi[0])
    monkeypatch.setattr(data, "_MUM_OB", {})

    def binance(sym, tf, n, start=None):
        a = data.INTERVAL_MS[tf]
        son = simdi[0] // a * a
        say.append((tf, data._agirlik("klines", {"limit": n})))
        ilk = max(son - (n - 1) * a, -(-(start or 0) // a) * a)
        return duz(max(0, (son - ilk) // a), ilk, a)
    monkeypatch.setattr(data, "fetch_binance", binance)
    sade.Bot._mumlar("A", t0)
    assert {tf for tf, _ in say} == {"15m", "1h", "1d"} and sum(w for _, w in say) <= 25
    say.clear()
    taramalar = sorted({sade.tarama_ani(t0 + i * 60_000) for i in range(1, 1441)} - {t0})
    for an in taramalar:
        simdi[0] = an + 2000
        canli, m, kisa = sade.Bot._mumlar("A", an)
        assert m[-1].time + H == an // H * H and kisa[-1].time + 45 * 60_000 == an // (45 * 60_000) * 45 * 60_000
    assert len(say) == 24 + 32 + 1 and all(w == 1 for _, w in say)


def test_kirkbes_dakika_taramasi(bot, monkeypatch):
    """79-80: 45m mum kapanınca da taranır, 45m kutunun ChoCh/BoS'u 45m'de aranır; o sırada saat başındaki eski 1h BoS yeniden açılmaz."""
    q = 15 * 60_000
    assert [sade.tarama_ani(T0 + i * q + 5000) - T0 for i in range(7)] == [0, 0, 0, 3 * q, 4 * q, 4 * q, 6 * q]
    c, m, an = kurulum()
    kir = 45 * 60_000
    son = an // (3 * H) * 3 * H + 3 * kir                                       # 45m kapanışı, saat başı değil
    assert son % H
    kisa = [mum(son - (len(m) - i) * kir, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(m)]
    kutu = ((3, "durbun", 1, 99.0, 104.0), 2.0, son - len(YOL) * kir)
    monkeypatch.setattr(sade, "OMUR", 60)
    (k,), _ = sade.kurulumlar({"45m": [kutu]}, m[:1], kisa)
    assert (k["tf"], k["t"], k["dip"]) == ("45m", son, 101.1) and k["stop"] == pytest.approx(101.1 - sade.atr(kisa, len(kisa) - 1))
    gun = {"1d": sade.canli_kutular(c, "1d", an)}
    yeni = [mum(an + kir - (30 - i) * kir, 104.6, 104.7, 104.5, 104.6) for i in range(30)]
    assert len(sade.kurulumlar(gun, m, ())[0]) == 1 and sade.kurulumlar(gun, m, yeni)[0] == []


# ---------------------------------------------------------------- A4-A5 giriş
@pytest.mark.parametrize("yon", [1, -1])
def test_giris(yon):
    c, m, an = kurulum(yon)
    (k,), bekleyen = bak(c, m, an)
    p = (lambda x: x) if yon > 0 else (lambda x: 200 - x)
    assert (k["tf"], k["ad"], k["yon"], k["t"], k["giris"], k["dip"]) == ("1d", "durbun", yon, an, pytest.approx(p(104.6)), pytest.approx(p(101.1)))
    assert k["stop"] == pytest.approx(p(101.1) - yon * 1.0 * sade.atr(m, len(m) - 1)) and bekleyen == []


def test_kirilim_sirasi():
    """53: sıranın her adımı zorunlu."""
    for yol, asama in ((CIKIS, None), (CIKIS + DONUS, "choch"), (CIKIS + DONUS + CHOCH + ARA, "bos")):
        g, b = bak(*kurulum(yol=yol))
        assert g == [] and [x[6] for x in b] == ([asama] if asama else [])
    assert bak(*kurulum(yol=DONUS + CHOCH + ARA + BOS)) == ([], [])                                  # kutudan hiç çıkmadı (104'ün altında başladı)
    kapanis = CIKIS + DONUS[:6] + [(101.5, 101.6, 98, 98.5)] + DONUS[6:] + CHOCH + ARA + BOS
    assert bak(*kurulum(yol=kapanis)) == ([], [])                                                    # uzak kenarın ötesinde kapandı
    assert bak(*kurulum(yol=[CIKIS[0], (105, 119.5, 104.9, 105.5)] + DONUS + CHOCH + ARA + BOS)) == ([], [])      # dönmeden 3 kutu boyu uzaklaştı
    igne = CIKIS + DONUS + [(101.2, 103.8, 101.1, 103.3)]
    assert bak(*kurulum(yol=igne))[1][0][6] == "choch"                                               # iğne yetmez, kapanış gerekir


def test_kapanmamis_mum():
    c, m, an = kurulum()
    g, b = bak(c, m[:-1], an - H)
    assert g == [] and b[0][6] == "bos"                                      # 1: BoS mumu henüz yok


def test_bos_gectiyse_girilmez():
    """6, 54: BoS bir önceki mumdaysa giriş yok; kutu da artık beklenmez."""
    c, m, an = kurulum(yol=YOL + [(104.6, 105, 104.2, 104.8)])
    assert bak(c, m, an) == ([], [])


def test_en_hacimli_kutu_kalir():
    c, m, an = kurulum()
    kutu = sade.canli_kutular(c, "1d", an)[0]
    g, _ = sade.kurulumlar({"12h": [], "1d": [kutu, (kutu[0], 9.0, kutu[2])]}, m)
    assert [k["hacim"] for k in g] == [9.0]


@pytest.mark.parametrize("yon", [1, -1])
def test_stop_choch_mumunda(yon):
    """67: ChoCh'tan önceki daha derin dip de, sonraki iğne de stopun yerini değiştirmez."""
    igne = ARA[:3] + [(102.6, 103.1, 99.5, 102.5)] + ARA[4:]
    (k,), _ = bak(*kurulum(yon, CIKIS + DONUS + CHOCH + igne + BOS))
    assert k["dip"] == pytest.approx(101.1 if yon > 0 else 98.9)


@pytest.mark.parametrize("yon", [1, -1])
def test_choch_dibi_kirilmis(yon):
    """68: BoS kapanışı ChoCh mumunun dibinden aşağıda → stop yok, işlem yok."""
    duzluk = [(99.6, 99.9, 99.2, 99.5)] * 9
    alcak = [(103.6, 103.7, 99.4, 99.6), *duzluk, (99.6, 100.3, 99.5, 100), *duzluk, (99.7, 101, 99.6, 100.8)]    # yeni tepe 100.3, BoS 100.8 < 101.1
    (k,), _ = bak(*kurulum(yon, CIKIS + DONUS + CHOCH + alcak))
    assert k["giris"] == pytest.approx(100.8 if yon > 0 else 99.2) and k["dip"] == pytest.approx(101.1 if yon > 0 else 98.9)
    assert k["stop"] is None


def test_ayni_mumda_formasyon_sirasi():
    """69: aynı mumda biten farklı kutular: önce dürbün, sonra at nalı, engulf, doji+engulf."""
    c = duz(4, 0, 1) + [mum(4, 104, 104.2, 101.8, 102), mum(5, 102, 102.2, 100.4, 101), mum(6, 101, 101.6, 100.9, 101.05), mum(7, 101, 105, 100.8, 104.5)]
    ad = [f[1] for f in sade.kutular(c, sade.KUTU["1d"]) if f[0] == 7]
    assert "doji+engulf" in ad and len(ad) > 1 and ad == [x for x in sade.AD if x in ad]


def test_stop_sinirlari():
    assert sade.stop_yeri(100, 95, 0.5, 1) == pytest.approx(94.5) and sade.stop_yeri(100, 105, 0.5, -1) == pytest.approx(105.5)
    assert sade.stop_yeri(100, 99.9, 0.1, 1) is None and sade.stop_yeri(100, 85, 0.5, 1) is None and sade.stop_yeri(0.0, 0.0, 0.0, 1) is None


def test_oynaklik_sirasi():
    """55."""
    m = [mum(i, 100, 101, 99, 100) for i in range(200)]
    assert sade.oynaklik(m) == pytest.approx(0.02) and sade.oynaklik(m[:99]) is None
    o = {"A": 1, "B": 2, "C": 2, "D": 4}
    assert [sade.sira(o, x) for x in "ABCD"] == [0.25, 0.625, 0.625, 1.0]


# ---------------------------------------------------------------- A10 takip
def _kayit(yon=1, giris=100.0, stop=98.0, tps=(8.0,), **ek):
    return {"direction": "UP" if yon > 0 else "DOWN", "stage": sade.ACIK, "H": giris, "stop": stop, "entry": giris, "entry_time": 0,
            "son": 0, "extra": {"tps_r": list(tps), "tps": [0] * len(tps), "tp_n": 0, "gun": 14, **ek}}


def test_ayni_mumda_once_stop():
    s = _kayit()
    assert sade.ilerlet(s, [mum(0, 101, 101, 99.9, 100.5), mum(60_000, 100, 120, 97, 100)], 60_000) == [("bitti",)]
    assert s["sonuc"] == "STOP" and s["r"] == pytest.approx(-1 - 0.0015 / 0.02, abs=1e-3)                # 15


def test_hedef_ve_sure():
    s = _kayit()
    assert sade.ilerlet(s, [mum(0, 100, 115.9, 98.1, 110)], 60_000) == [] and s["stop"] == 98.0         # stop taşınmaz, ara satış yok
    assert sade.ilerlet(s, [mum(60_000, 110, 116, 109, 115)], 60_000) == [("tp", 1), ("bitti",)]
    assert s["sonuc"] == "HEDEF" and s["r"] == pytest.approx(8 - 0.075, abs=1e-3)
    s = _kayit(-1, 100, 102)
    sade.ilerlet(s, [mum(0, 99, 100.1, 84, 84)], 60_000)
    assert s["sonuc"] == "HEDEF" and s["r"] == pytest.approx(8 - 0.075)
    s = _kayit()
    assert sade.ilerlet(s, [mum(13 * GUN, 100, 101, 100, 101)], 60_000) == []
    sade.ilerlet(s, [mum(14 * GUN - 60_000, 100, 101, 100, 101)], 60_000)
    assert s["sonuc"] == "SÜRE" and s["r"] == pytest.approx(0.5 - (0.0015 + 14 * 0.0003) / 0.02)       # long: fonlama da düşülür


def test_eski_uc_hedefli_islem_biter():
    """24: önceki kuraldan kalan açık işlem kendi hedefleriyle ve süresiyle sürer."""
    s = _kayit(tps=(1.0, 2.0, 3.0))
    del s["extra"]["gun"]
    o = sade.ilerlet(s, [mum(0, 101, 104.5, 100, 104), mum(15 * GUN, 104, 104, 103, 103), mum(16 * GUN, 104, 104, 97, 98)], 60_000)
    assert o == [("tp", 1), ("tp", 2), ("bitti",)] and s["sonuc"] == "TP2+STOP"


# ---------------------------------------------------------------- tarama
def test_tarama_ve_ayni_sinyal_bir_kez(bot, monkeypatch):
    c, m, an = kurulum()
    kaynak(monkeypatch, c, m)
    saat(monkeypatch, an + 3000)
    bot.tara()
    (key, rec), = bot.st["setups"].items()
    s = rec["setup"]
    assert (s["stage"], s["H"], s["entry_time"]) == (sade.ACIK, 104.6, an) and s["extra"]["tps"] == pytest.approx([104.6 + 8 * (104.6 - s["stop"])])
    for x in ("AAAUSDT", "LONG", "1d dürbün", "ChoCh", "BoS", "Hedef (8R, hepsi)"):
        assert x in bot.tg.m[0], x
    bot.kaydet()
    b2 = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])                    # 10: yeniden başlatma
    b2.semboller, b2.sembol_t, b2.ele = bot.semboller, bot.sembol_t, bot.ele
    b2.st["setups"].clear()
    b2.tara()
    assert b2.st["setups"] == {} and b2.tg.m == []


test_ayni_sinyal_bir_kez = test_tarama_ve_ayni_sinyal_bir_kez


def test_gec_sinyal(bot, monkeypatch):
    c, m, an = kurulum(yol=YOL + [(104.6, 105, 104.2, 104.8)])
    kaynak(monkeypatch, c, m)
    saat(monkeypatch, an + 3000)
    bot.tara()
    assert bot.st["setups"] == {} and bot.st["elenen"] == []                # 6


def test_bayat_mum_islem_yok(bot, monkeypatch):
    """1: Binance son mumu daha vermediyse coin taranmış sayılmaz, bir dakika sonra yeniden bakılır."""
    c, m, an = kurulum()
    saat(monkeypatch, an + 3000)
    kaynak(monkeypatch, c, m[:-1])
    bot.tara()
    assert bot.st["setups"] == {} and bot.kalan == ["AAAUSDT"]
    kaynak(monkeypatch, c, m)
    bot.tara()
    assert len(bot.st["setups"]) == 1 and bot.kalan == []


def test_veri_yok_coin_atlanir(bot, monkeypatch):
    c, m, an = kurulum()

    def f(sym, tf, n, taze=None):
        if sym != "AAAUSDT":
            raise RuntimeError("bağlantı koptu")
        return {"1d": c, "1h": m}.get(tf, [])[-n:]
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, an + 3000)
    bot.semboller = ["BOZUK1", "BOZUK2", "AAAUSDT"]
    bot.tara()
    assert len(bot.st["setups"]) == 1 and len(bot.tg.s) == 1 and "2/3" in bot.tg.s[0]     # 2, 4


def test_cok_hata_yeniden_tarar(bot, monkeypatch):
    """61: kopuklukta saatin sinyali kaybolmaz; deneme sayısı sınırlıdır; kopukken 200 coin tek tek beklenmez."""
    c, m, an = kurulum()
    istek = []
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: istek.append(sym) or 1 / 0)
    saat(monkeypatch, an + 3000)
    bot.semboller = [f"C{i}" for i in range(199)] + ["AAAUSDT"]
    bot.tara()
    assert len(istek) == 20 and len(bot.kalan) == 200
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: {"1d": c, "1h": m}.get(tf, [])[-n:] if sym == "AAAUSDT" else 1 / 0)
    bot.semboller = bot.kalan = bot.kalan[-3:]
    bot.tara()
    assert len(bot.st["setups"]) == 1 and len(bot.kalan) == 2
    for _ in range(30):
        bot.tara()
    assert bot.deneme == sade.DENEME


def test_ban_taramayi_keser(bot, monkeypatch):
    c, m, an = kurulum()

    def f(*a, **k):
        raise data.HizSiniri("bekle")
    monkeypatch.setattr(data, "fetch_artimli", f)
    saat(monkeypatch, an + 3000)
    bot.tara()
    assert bot.deneme == 0 and bot.kalan == ["AAAUSDT"]                     # 5
    kaynak(monkeypatch, c, m)
    bot.tara()
    assert len(bot.st["setups"]) == 1


def test_dolar_coinleri_yok(bot, monkeypatch):
    monkeypatch.setattr(data, "binance_universe", lambda q, n: ["BTCUSDT", "RWUSDUSDT"])
    monkeypatch.setattr(data, "binance_ticks", dict)
    bot.sembol_t = 0
    assert bot.coinler() == ["BTCUSDT"]


def test_gecmis_boyu(bot, monkeypatch):
    """57: 1h geçmişi en eski canlı kutuya yetecek kadar istenir; günlük kutuda 2000, eski haftalık kutuda 3000 mum."""
    c, m, an = kurulum()
    istek = []
    haftalik = [mum(an - an % (7 * GUN) - (33 - i) * 7 * GUN + 4 * GUN - 7 * GUN, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(c)]
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: istek.append((tf, n)) or {"1d": c, "1h": m}.get(tf, []))
    sade.Bot._mumlar("A", an)
    assert sorted(istek) == [("15m", 320), ("1d", 720), ("1h", 2000)]
    eski = haftalik + duz(14, haftalik[-1].time + 7 * GUN, 7 * GUN)
    son = eski[-1].time + 7 * GUN
    gunluk = [mum(x.time + i * GUN, *((x.open, x.high, x.low, x.close) if i == 0 else (x.close,) * 4), x.volume / 7) for x in eski for i in range(7)]
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: istek.append((tf, n)) or {"1d": gunluk, "1h": [mum(son - H, 1, 1, 1, 1)]}.get(tf, []))
    sade.Bot._mumlar("A", son)
    assert ("1h", 3000) in istek


# ---------------------------------------------------------------- eleme ve yer
K = {"tf": "1d", "ad": "durbun", "yon": 1, "alt": 99.0, "ust": 104.0, "ta": T0 - 10 * H, "hacim": 2.0, "t": T0, "dip": 100.0, "giris": 104.6, "stop": 99.6}


def _eleme(bot, monkeypatch, egim=0.003, son=T0):
    """4h EMA200'ün üstünde yükselen seri; 100 coinden 40'ı bizimkinden sakin."""
    del bot.ele
    a, n = 4 * H, 600
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, k, taze=None: [mum(son - (n - i) * a, x := 100 * (1 + egim) ** i, x, x, x) for i in range(n)])
    bot.semboller = [f"C{i}" for i in range(99)] + ["AAAUSDT"]
    bot.oynak = {**{f"C{i}": i for i in range(99)}, "AAAUSDT": 39.5}


def test_eleme(bot, monkeypatch):
    """A5-A7: her şartın kendi nedeni yazılır."""
    _eleme(bot, monkeypatch)
    k = dict(K)
    assert bot.ele("AAAUSDT", k) == "" and k["olcu"][0] == "kutu hacmi 2.0x" and "%41" in k["olcu"][2]
    assert "trendi ters" in bot.ele("AAAUSDT", {**K, "yon": -1})
    assert "stop" in bot.ele("AAAUSDT", {**K, "stop": None})
    bot.oynak["AAAUSDT"] = 90.5
    assert "sakin değil" in bot.ele("AAAUSDT", dict(K))
    del bot.oynak["AAAUSDT"]
    assert "çok yeni" in bot.ele("AAAUSDT", dict(K))
    asil = data.fetch_artimli
    monkeypatch.setattr(data, "fetch_artimli", lambda *a, **k: asil(*a)[-150:])      # bir aylık coin: neden yazılır, boşuna yeniden denenmez
    assert ac(bot) == "elendi" and "4h EMA200 için 200 mum yok" in bot.st["elenen"][-1][6]


def test_veri_yoksa_islem_yok_sonra_denenir(bot, monkeypatch):
    """3, 55: eksik ya da bayat veride işlem yok, aday kaybolmaz."""
    _eleme(bot, monkeypatch, son=T0 - 3 * GUN)                               # bayat 4h
    assert bot._aday("AAAUSDT", dict(K)) == "veri" and bot.st["gorulen"] == {} == bot.st["setups"]
    monkeypatch.setattr(sade, "ema_uzaklik", lambda *a: 0.05)
    bot.oynak = {f"C{i}": i for i in range(49)}                              # coinlerin yarısından azı ölçüldü
    assert bot._aday("AAAUSDT", dict(K)) == "veri" and bot.st["setups"] == {}
    bot.oynak = {**{f"C{i}": i for i in range(60)}, "AAAUSDT": 0.5}
    monkeypatch.setattr(data, "son_fiyat", lambda s: 1 / 0)
    assert bot._aday("AAAUSDT", dict(K)) == "veri" and bot.st["setups"] == {}     # anlık fiyat yok
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    saat(monkeypatch, T0 + 60_000)
    assert bot._aday("AAAUSDT", dict(K)) == "acildi" and len(bot.st["setups"]) == 1


def ac(bot, sym="AAAUSDT", **ek):
    return bot._aday(sym, {**K, **ek})


def test_fiyat_kacti(bot, monkeypatch):
    """28: 0.25R'den çok uzaklaştıysa işlem yok; kayıt gerçek fiyata yazılır."""
    saat(monkeypatch, T0 + 95_000)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 105.9)
    assert ac(bot) == "elendi" and "uzaklaştı" in bot.st["elenen"][-1][6]
    monkeypatch.setattr(data, "son_fiyat", lambda s: 105.5)
    assert ac(bot, "BBBUSDT") == "acildi"
    s = next(iter(bot.st["setups"].values()))["setup"]
    assert (s["H"], s["entry_time"], s["extra"]["biter"]) == (105.5, T0 + 60_000, T0 + 16 * 60_000)
    assert s["extra"]["tps"] == pytest.approx([105.5 + 8 * 5.9]) and s["extra"]["borsa_fiyat"] == pytest.approx(105.5 * 1.003)


def test_yer_siniri(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    assert ac(bot, "C0USDT") == "acildi" and ac(bot, "C0USDT", ad="nal") == "elendi" and "zaten" in bot.st["elenen"][-1][6]
    next(iter(bot.st["setups"].values()))["kurgu"] = "eski"                 # önceki kuralın işlemi yer tutmaz
    assert [ac(bot, f"C{i}USDT") for i in range(1, 8)] == ["acildi"] * 5 + ["elendi"] * 2
    assert bot.st["elenen"][-1][6] == "yer yok (5 işlem açık)"


def test_en_hacimli_once(bot, monkeypatch):
    """56: liste sırası değil kutu hacmi belirler."""
    c, m, an = kurulum()
    saat(monkeypatch, an + 3000)
    bot.semboller = [f"C{i}USDT" for i in range(8)]

    def f(sym, tf, n, taze=None):
        g = kurulum(hacim=300.0 + 20 * int(sym[1]))[0]
        return {"1d": g, "1h": m}.get(tf, [])[-n:]
    monkeypatch.setattr(data, "fetch_artimli", f)
    bot.tara()
    assert [r["symbol"] for r in bot.st["setups"].values()] == [f"C{i}USDT" for i in (7, 6, 5, 4, 3)]


def test_elenen_nedeni(bot, monkeypatch):
    """29: neden saklanır, aynı kutu ikinci kez yazılmaz, panelde coin adıyla bulunur, 7 gün sonra silinir."""
    saat(monkeypatch, T0 + 3000)
    bot.ele = lambda s, k: "coin sakin değil (oynaklık sırası %80)"
    ac(bot)
    ac(bot)
    ac(bot, "BBBUSDT")
    assert len(bot.st["elenen"]) == 2 and bot.tg.m == []
    r, = panel.elenenler(bot.st, "aaa")
    assert r[:4] == ("AAAUSDT", "LONG", "1d dürbün", "coin sakin değil (oynaklık sırası %80)")
    assert web_yayin.anlik(bot.st)["elenen"][0]["sembol"] == "BBBUSDT"
    assert bot._elenen(sade.datetime.fromtimestamp(T0 / 1000, bot.a.tz).date().isoformat()) == "2 (en çok: coin sakin değil)"
    monkeypatch.setattr(bot, "takip", lambda: None)
    monkeypatch.setattr(bot, "tara", lambda: None)
    for gun, kalan in ((6, 2), (8, 0)):
        saat(monkeypatch, T0 + gun * GUN)
        bot.tur()
        assert len(bot.st["elenen"]) == kalan


def test_izlenen_kutular(bot, monkeypatch):
    """29: girişe yaklaşan kutular panelde aşamasıyla görünür; giriş olunca listeden çıkar."""
    c, m, an = kurulum()
    kaynak(monkeypatch, c, m[:-1])
    saat(monkeypatch, an - H + 3000)
    bot.tara()
    (coin, yon, kutu, alt, ust, hacim, asama), = panel.bekleyenler(bot.st)
    assert (coin, yon, kutu) == ("AAAUSDT", "LONG", "1d dürbün") and asama == "ChoCh oldu, BoS bekleniyor"
    assert "BoS bekleniyor" in panel.neden_yok({**bot.st, "coinler": ["AAAUSDT"]}, "aaa") and web_yayin.anlik(bot.st)["ozet"]["bekleyen"] == 1
    kaynak(monkeypatch, c, m)
    saat(monkeypatch, an + 3000)
    bot.tara()
    assert panel.bekleyenler(bot.st) == [] and len(bot.st["setups"]) == 1


def test_panel_neden_yok():
    st = {"coinler": ["AAAUSDT", "BBBUSDT"], "setups": {"k": {"symbol": "BBBUSDT"}}}
    assert "taranan 2 coin arasında yok" in panel.neden_yok(st, "zzz")
    assert "açık kayıt var" in panel.neden_yok(st, "bbb") and "oluşmadı" in panel.neden_yok(st, "aaa")


def test_neden_alindi(bot, monkeypatch):
    """47: geçen ölçüler mesajda, kayıtta ve sayfada."""
    saat(monkeypatch, T0 + 3000)
    _eleme(bot, monkeypatch)
    assert ac(bot) == "acildi"
    for x in ("kutu hacmi 2.0x", "coin 4h EMA200", "oynaklık sırası"):
        assert x in bot.tg.m[-1], x
    assert "oynaklık sırası" in web_yayin.anlik(bot.st)["acik"][0]["neden"]


# ---------------------------------------------------------------- kural değişikliği
def test_eski_kural_kaydi_sayilmaz(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    (key, rec), = bot.st["setups"].items()
    rec["kurgu"] = "yol_1"
    rec["setup"].update(sonuc="STOP", r=-1.0, stage="bitti")
    bot._olay(key, rec, ("bitti",))
    assert sade.islemler() == [] and "sayılmadı" in bot.tg.m[-1]             # 24


def test_eski_emirler_silinir(bot, monkeypatch):
    """24: önceki kuralın dolmamış emri silinir (borsada da), dolmuş işlemi kalır."""
    saat(monkeypatch, T0 + 3000)
    iptal = []
    for s in ("AAAUSDT", "BBBUSDT", "CCCUSDT"):
        ac(bot, s)
    bot.cuzdan = SimpleNamespace(iptal=iptal.append, sure_doldu=lambda k: 1 / 0)
    a, b, _ = bot.st["setups"].values()
    a["kurgu"] = b["kurgu"] = "yol_1"
    a["setup"]["stage"] = sade.EMIR
    assert bot.eski_emirleri_sil() == 1 and [r["symbol"] for r in bot.st["setups"].values()] == ["BBBUSDT", "CCCUSDT"]
    assert len(iptal) == 1 and iptal[0].startswith("AAAUSDT")


def test_eski_sonuclar_arsivlenir(tmp_path, monkeypatch):
    monkeypatch.setattr(sade, "ISLEM", tmp_path / "canli_islemler_sade.csv")
    assert sade.sonuc_arsivle() == ""
    sade.ISLEM.write_text("sembol,yon\nA,UP\n", encoding="utf-8")
    assert "sıfırdan" in sade.sonuc_arsivle() and not sade.ISLEM.exists()    # 24
    assert len(list(tmp_path.glob("*_eski_*.csv"))) == 1
    sade.ISLEM.write_text(",".join(sade.ALANLAR) + "\n" + "A,UP,,1,1,1,1,STOP,-1,,1d,durbun,kutu,k," + sade.KURGU + "\n", encoding="utf-8")
    assert sade.sonuc_arsivle() == "" and sade.ISLEM.exists()
    with open(sade.ISLEM, "a", encoding="utf-8") as f:
        f.write("A,UP,,1,1,1,1,STOP,-1,,1d,durbun,kutu,k2,kutu_0\n")
    assert "sıfırdan" in sade.sonuc_arsivle()


# ---------------------------------------------------------------- takip
def test_takip_uyku_sonrasi_ve_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    saat(monkeypatch, T0 + GUN + 5000)                                        # 7: bilgisayar bir gün uyudu
    istek = []

    def beri(sym, tf, bas):
        istek.append((tf, bas))
        return [mum(T0, 104.6, 105, 104, 105), mum(T0 + 900_000, 105, 146, 104, 145)]
    monkeypatch.setattr(data, "fetch_beri", beri)
    bot.takip()
    assert istek == [("15m", T0)] and bot.st["setups"] == {}
    r, = sade.islemler()
    assert r["sonuc"] == "HEDEF" and r["tip"] == "kutu" and float(r["r"]) > 7.9 and "1 işlem kapandı" in bot.tg.m[-1]
    monkeypatch.setattr(web_yayin, "HERE", sade.ISLEM.parent)
    monkeypatch.setattr(panel, "BASE", sade.ISLEM.parent)
    assert panel.grup(panel.islemler(), "kutu")[0] == 1 and web_yayin.anlik(bot.st)["ozet"]["islem"] == 1


def test_veri_gelmeyen_kayit(bot, monkeypatch):
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    monkeypatch.setattr(data, "fetch_beri", lambda *a: 1 / 0)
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
    monkeypatch.setattr(data, "fetch_beri", lambda *a: 1 / 0)
    bot.takip()
    r, = bot.st["setups"].values()
    assert r["verisiz"] == 1
    monkeypatch.setattr(data, "fetch_beri", lambda *a: [mum(T0 + i * 900_000, 105, 106, 104, 105) for i in range(8)])
    bot.takip()
    assert "verisiz" not in r


def test_sonuc_iki_kez_yazilmaz(bot, monkeypatch):
    """44: sonuç yazıldı, durum yazılmadan bot kapandı; yeniden açılınca aynı işlem tekrar biter."""
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    (key, rec), = bot.st["setups"].items()
    s = rec["setup"]
    sade._bitir(s, s["stop"], T0 + H, "STOP")
    eski = json.loads(json.dumps(rec))
    bot._olay(key, rec, ("bitti",))
    assert sade.durum_oku()[0]["setups"] == {}                                # hemen diske
    bot.st["setups"][key] = eski
    bot._olay(key, eski, ("bitti",))
    r, = sade.islemler()
    assert r["kurgu"] == sade.KURGU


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
    for k, v in (("TOP_N", "20"), ("RISK_YUZDE", "çok"), ("TIMEZONE", "Yok/Yok")):
        monkeypatch.setenv(k, v)
    a = sade.Ayar()
    assert a.top_n == 200 and a.risk == 1 and a.saat(T0)                      # 8


def test_eski_ayarlar_kurali_bozmaz(monkeypatch):
    """62: .env'de önceki sürümün TP ve dilim satırları kalmış."""
    monkeypatch.setenv("SADE_TP", "1,2,3")
    monkeypatch.setenv("SADE_DILIM", "30m,1h")
    a = sade.Ayar()
    assert not hasattr(a, "tps") and not hasattr(a, "tfs") and tuple(sade.KUTU) == ("45m", "90m", "1h", "2h", "3h", "4h", "5h", "6h", "8h", "9h", "10h", "12h", "16h", "18h", "36h", "1d", "2d", "3d", "4d", "5d", "6d", "1w", "10d", "2w") and sade.HEDEF == 8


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
    c = kurulum()[0]
    kaynak(monkeypatch, c, [])
    asil = sade_grafik.ciz
    monkeypatch.setattr(sade_grafik, "ciz", lambda *a: 1 / 0)
    ac(bot)
    assert len(bot.tg.m) == 1                                                # 20
    rec = next(iter(bot.st["setups"].values()))
    for ad in sade.KUTU["1d"]:
        assert asil({**rec, "formasyon": ad}, c, GUN, bot.a.tz)[:4] == b"\x89PNG"


# ---------------------------------------------------------------- cüzdan
def _cuzdan(monkeypatch, bot):
    monkeypatch.setenv("CUZDAN_MOD", "demo")
    for k in ("CUZDAN_RISK", "CUZDAN_GUNLUK_ZARAR", "CUZDAN_MAX_POZ", "CUZDAN_KALDIRAC"):
        monkeypatch.delenv(k, raising=False)
    b = SahteBorsa()
    b._bilgi["AAAUSDT"] = b._bilgi["ETHUSDT"]
    bot.cuzdan = cuzdan.Uygulayici(bot.tg, bot.st, b)
    return b


def test_borsa_girisi(bot, monkeypatch):
    """60, B3-B5: emir o anki fiyatın biraz ötesine, risk bakiyenin %1'i, stop hemen borsada; 15 dakikada dolmazsa silinir."""
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    ac(bot)
    (_, e), = b.emirler.items()
    assert e["fiyat"] == pytest.approx(104.91) and float(e["adet"]) == pytest.approx(1000 * 0.01 / 5, abs=0.001)
    assert [a["tetik"] for a in b.algolar.values()] == [99.6]
    x, = bot.st["setups"].values()
    bot.cuzdan.tick(bot.st["setups"])
    assert e["status"] == "CANCELED"                                          # T0 geçmişte: süre çoktan doldu
    assert bot.st["borsa"] == {} and len(bot.st["setups"]) == 1 and [a["durum"] for a in b.algolar.values()] == ["CANCELED"]


def test_cuzdan_tek_hedef(bot, monkeypatch):
    """17, 59: pozisyonun tamamı tek hedefe; stop yerinden oynamaz."""
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    ac(bot)
    (oid, e), = b.emirler.items()
    e.update(status="FILLED", executedQty=str(e["adet"]))
    b.poz["AAAUSDT"] = float(e["adet"])
    bot.cuzdan.tick(bot.st["setups"])
    (tp,) = [x for i, x in b.emirler.items() if i != oid]
    assert tp["reduce"] and tp["fiyat"] == pytest.approx(144.6) and tp["adet"] == e["adet"]
    bot.cuzdan.tick(bot.st["setups"])
    assert [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"] == [99.6] and len(b.emirler) == 2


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
    assert (x["sym"], x["giris"], x["stop"]) == ("AAAUSDT", 104.6, 99.6)
    for k in ("setups", "borsa_belirsiz", "gorulen"):
        bot.st[k].clear()
    b.limit = asil
    ac(bot)
    st = sade.durum_oku()[0]
    assert st["borsa_belirsiz"] == {} and len(st["borsa"]) == 1


def test_eski_onay_yeni_kurala_gecmez(bot, monkeypatch):
    """19: gerçek hesap onayı kuralın adına bağlı; eski onayla yalnız açık kalan işlem izlenir."""
    assert cuzdan.KURAL == sade.KURGU
    monkeypatch.setenv("CUZDAN_MOD", "gercek")
    monkeypatch.setenv("CUZDAN_ONAY", "1")
    assert not cuzdan.Uygulayici(bot.tg, {}).acik                             # borsada kalan yok: kapalı
    b = SahteBorsa()
    b._bilgi["AAAUSDT"] = b._bilgi["ETHUSDT"]
    b.izinler = dict
    bot.st["borsa"] = {"eski": {"sym": "ETHUSDT"}}
    bot.cuzdan = cuzdan.Uygulayici(bot.tg, bot.st, b)
    assert bot.cuzdan.acik and "yeni emir gönderilmez" in bot.cuzdan.durum()
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    assert b.emirler == {} and bot.st["borsa_belirsiz"] == {} and len(bot.st["setups"]) == 1
    monkeypatch.setenv("CUZDAN_ONAY", sade.KURGU)
    assert cuzdan.Uygulayici(bot.tg, {}).yeni_emir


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
    iyi = {"TELEGRAM_BOT_TOKEN": "1:a", "TOP_N": "200", "RISK_YUZDE": "0,5", "KASA": ""}
    y, h = panel.ayar_kontrol(iyi)
    assert h is None and y["RISK_YUZDE"] == "0.5"
    for k, v in (("TELEGRAM_BOT_TOKEN", "x"), ("TOP_N", "49"), ("KASA", "çok")):
        y, h = panel.ayar_kontrol({**iyi, k: v})
        assert y is None and h[0] == k
    assert len(panel.ALANLAR) == 6


def test_gercek_hesap_sarti():
    """46."""
    import datetime as dt
    g = lambda i: (dt.datetime(2026, 1, 5) + dt.timedelta(days=i)).strftime("%d.%m.%Y %H:%M")          # noqa: E731
    satir = lambda r, tip="kutu": [{"tip": tip, "r": str(x), "giris_zamani": g(i)} for i, x in enumerate(r)]   # noqa: E731
    tamam = lambda rows: [t for _, t in panel.gercek_sart(rows)]                                         # noqa: E731
    assert tamam([]) == [False, False] and tamam(satir([1.9, -1] * 49)) == [False, False]                # 100'den az
    assert tamam(satir([1.9, -1] * 60)) == [True, True]                                                  # +0.45R, düzenli
    sans = [-1.0] * 100 + [12.0] * 10                                                                    # tek haftadan gelen kâr
    assert sum(sans) / 110 > 0.1 and tamam(satir(sans)) == [True, False]
    assert tamam(satir([1.9, -1] * 60, tip="kenar")) == [False, False]


def test_panel_dolum_ozeti():
    """73: yalnız bu kuralın tamamlanmış dolumları, aynı işlemin kâğıt sonucuyla yan yana."""
    d = lambda k, r, g, kural=cuzdan.KURAL, tam="1": {"key": k, "borsa_r": r, "giris_farki_r": g, "kurgu": kural, "tam": tam}     # noqa: E731
    kagit = [{"key": "a", "r": "8"}, {"key": "b", "r": "-1"}]
    assert "yok" in panel.dolum_ozeti(kagit, [d("a", "7", "0.1", "kutu_1"), d("b", "", "", tam="0"), d("c", "1", "0")], cuzdan.KURAL)
    m = panel.dolum_ozeti(kagit, [d("a", "7", "0.1"), d("b", "-1.2", "0.06")], cuzdan.KURAL)
    assert "2 işlem" in m and "+2.90R" in m and "+3.50R" in m and "0.08R kötü" in m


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
    rng, n = np.random.default_rng(3), 96 * 900
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    o = np.r_[100.0, c[:-1]]
    a = np.abs(rng.normal(0, 0.003, (2, n)))
    v = rng.lognormal(0, 1, n) * np.repeat(rng.lognormal(0, 1, n // 96), 96)
    pd.DataFrame({"t": T0 - (n - np.arange(n)) * 900_000, "o": o, "h": np.maximum(o, c) * (1 + a[0]), "l": np.minimum(o, c) * (1 - a[1]), "c": c,
                  "v": v}).to_parquet(tmp_path / "AAAUSDT.parquet")
    monkeypatch.setattr(g, "VERI", tmp_path)
    r = g._esit("AAAUSDT")
    assert r["kurulum"] >= 15 and r["ayni"] == r["kurulum"] and r["fazla"] == 0 == r["eksik"], r
    assert r["trend"] == r["trend_ayni"] and r["oynak"] == r["oynak_ayni"] and r["sonuc"] == r["sonuc_ayni"] >= 5, r
