"""Kural motoru: SADE_ALGORITMA.md adımları (A1-A11) ve hata kataloğu. Ağ kullanılmaz."""
import builtins
import dis
import json
import logging
import os
import subprocess
import sys
import time
import types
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


def mum(t, o, h, l, c, v=100.0, al=0.5):
    """al: alıcıların hacimdeki payı."""
    return Candle(int(t), o, h, l, c, v, al * v)


def duz(n, bas, adim, fiyat=100.0):
    """Formasyon üretmeyen tekdüze mumlar (hep yeşil, gövdeli)."""
    return [mum(bas + i * adim, fiyat, fiyat + 0.3, fiyat - 0.1, fiyat + 0.2) for i in range(n)]


GUNLUK = duz(90, T0 - 10 * GUN, GUN)              # karşı kutu aramak için günlük mum şart (A5d); içinde formasyon yok


def ters_mum(x):
    return mum(x.time, 200 - x.open, 200 - x.low, 200 - x.high, 200 - x.close, x.volume, 1 - x.taker / x.volume)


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


def kurulum(yon=1, yol=YOL, hacim=300.0, once=800, al=0.6, adim=H):
    """(günlük mumlar, 1h mumlar, an): günlük dürbün kutusu, sonra 1h yol (alıcı payı `al`). `an` = son 1h mumun kapanışı."""
    t = T0 + 30 * GUN
    c = duz(29, T0, GUN) + [mum(t - GUN, 100.2, 100.3, 99.9, 100)] + [mum(t, 104, 104.2, 101.8, 102, hacim), mum(t + GUN, 102, 102.2, 99.5, 100, hacim),
                            mum(t + 2 * GUN, 100.2, 102.3, 99, 101.9, hacim), mum(t + 3 * GUN, 101.9, 105, 101.8, 104.5, hacim)]
    ta = t + 4 * GUN
    c += [mum(ta + i * GUN, 102, 102.3, 101.9, 102.2) for i in range(len(yol) * adim // GUN)]
    m = duz(once, ta - once * adim, adim, 102.0) + [mum(ta + i * adim, *x[:4], al=x[4] if len(x) > 4 else al) for i, x in enumerate(yol)]
    if yon < 0:
        c, m = [ters_mum(x) for x in c], [ters_mum(x) for x in m]
    return c, m, ta + len(yol) * adim


def bak(c, m, an, tf="1d"):
    return sade.kurulumlar({tf: sade.canli_kutular(c, tf, an)}, {"5m": [], "15m": [], "1h": m, "4h": [], "1d": GUNLUK}, an)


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
    b._yerles = lambda s, k: None                                             # tek coinde oynaklık sırası anlamsız
    b.ele = lambda s, k: k.setdefault("pay", 0.25) and "" if k["stop"] else "stop"
    b._btc_yonu = lambda an: lambda t: 0                                      # BTC yönü kendi testinde sınanır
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
    assert sade.canli_kutular(c, "1d", ta + 32 * GUN) and not sade.canli_kutular(c, "1d", ta + 32 * GUN + 1)     # ömrü 16 mum, kırılırsa 16 mum daha


def test_gunlukten_toplama(monkeypatch):
    """77: Binance'te olmayan dilimler temel mumlardan toplanır; bitmemiş ve yarım grup yok; 3d Binance'teki gün, haftalıklar pazartesi başlar."""
    bas = 20_809 * GUN                                                        # Binance'te 3 günlük mumun açıldığı bir gün
    g = [mum(bas + i * GUN, 100 + i, 110 + i, 90 - i, 101 + i, 10) for i in range(7)]
    x = sade.birlestir(g, "3d", bas + 7 * GUN)
    assert [(k.time, k.open, k.high, k.low, k.close, k.volume) for k in x] == [(bas, 100, 112, 88, 103, 30), (bas + 3 * GUN, 103, 115, 85, 106, 30)]
    assert all(k.time % (6 * GUN) == 0 for k in sade.birlestir(g, "6d", bas + 99 * GUN))
    yil = duz(870, T0 - 870 * GUN, GUN)
    for tf in ("1w", "2w"):
        assert all(time.gmtime(k.time / 1000).tm_wday == 0 for k in sade.dilim(yil, tf, T0))
    for tf in sade.TEMEL["1d"][1]:
        x = sade.dilim(yil, tf, T0)
        assert len(x) >= 60 and all(b.time - a.time == data.INTERVAL_MS[tf] for a, b in zip(x, x[1:])) and x[0].volume == 100 * data.INTERVAL_MS[tf] // GUN
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n, taze=None: g)
    assert sade.temel_mumlar("A", "1d", bas + 7 * GUN) == g
    with pytest.raises(RuntimeError):
        sade.temel_mumlar("A", "1d", bas + 8 * GUN)                            # günlük mum bayat


def test_dilim_istek_sayisi(monkeypatch):
    """78, 91, 106, 111: 99 dilim için Binance'ten yalnız 5m, 15m, 1h, 4h, 1d istenir. İlk taramadan sonra 5 dakikada bir tek istek, bir günde coin başına 415, hepsi ağırlık 1."""
    assert len(sade.KUTU) == 99 and {"20m", "35m", "50m", "65m", "11h", "19h"} <= set(sade.KUTU)
    bot = sade.Bot(sade.Ayar(), Tg(), {})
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
    bot._mumlar("A", t0)
    assert {tf for tf, _ in say} == {"5m", "15m", "1h", "4h", "1d"} and sum(w for _, w in say) <= 55
    say.clear()
    for i in range(1, 289):
        an, once = t0 + i * sade.DK5_MS, len(say)
        simdi[0] = an + 2000
        _, m = bot._mumlar("A", an)
        for d in ("5m", "15m", "1h", "4h", "1d"):
            a = data.INTERVAL_MS[d]
            assert m[d][-1].time + a == an // a * a
        assert i % 3 == 0 or len(say) == once + 1
    assert len(say) == 288 + 96 + 24 + 6 + 1 and all(w == 1 for _, w in say)


def _kucuk(tf="45m"):
    """(küçük kutu, mumlar, an): 15 dakikalık mumda ChoCh + BoS, alıcılar baskın; saatlikte kırılım yok. `an` saat başı değil."""
    q = sade.DK15_MS
    an = T0 + 40 * GUN + H + q
    _, m, _ = kurulum(adim=q, once=300)
    m = [mum(an - (len(m) - i) * q, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(m)]
    saatlik = duz(800, an // H * H - 800 * H, H, 102.0)[:-4] + [mum(an // H * H - (4 - i) * H, 102, 102.3, 101.9, 102.2, al=0.6) for i in range(4)]
    return ((3, "durbun", 1, 99.0, 104.0), 2.0, an - len(YOL) * q), {"5m": [], "15m": m, "1h": saatlik, "4h": [], "1d": GUNLUK}, an


def test_onbes_dakika_taramasi():
    """79-80, 105: 5 dakikada bir taranır; 30m-3h45 kutunun ChoCh/BoS'u 15m'de aranır, stop 2 ATR ötede; saat başındaki eski 1h BoS yeniden açılmaz."""
    q = 15 * 60_000
    assert [sade.tarama_ani(T0 + i * sade.DK5_MS + 5000) - T0 for i in range(4)] == [i * sade.DK5_MS for i in range(4)]
    kutu, mumlar, an = _kucuk()
    assert an % H
    m = mumlar["15m"]
    g = {k["kurgu"]: k for k in sade.kurulumlar({"45m": [kutu]}, mumlar, an)[0]}
    k = g["kucuk"]
    assert set(g) == {"kucuk", "genis"} and (k["tf"], k["kir"], k["t"], k["dip"], k["hedef"], k["gun"]) == ("45m", "15m", an, 101.1, 8, 14)
    assert k["stop"] == pytest.approx(101.1 - 2 * sade.atr(m, len(m) - 1))
    assert [k["kurgu"] for k in sade.kurulumlar({"75m": [kutu]}, mumlar, an)[0]] == ["kucuk"]            # geniş stop 75m kutuya bakmaz
    sessiz = {**mumlar, "1h": duz(800, an // H * H - 800 * H, H, 102.0)}
    assert [x[6] for x in sade.kurulumlar({"75m": [kutu]}, sessiz, an)[1]] == ["denge"]                   # alıcı üstün değil: bekler
    c, m, an = kurulum()
    gun, mumlar = {"1d": sade.canli_kutular(c, "1d", an)}, {"5m": [], "15m": [], "1h": m, "4h": [], "1d": GUNLUK}
    assert len(sade.kurulumlar(gun, mumlar, an)[0]) == 1 and sade.kurulumlar(gun, mumlar, an + sade.DK5_MS)[0] == []


def test_ic_ice_kutu():
    """103, A5b: küçük kutu yalnız sağlam, süresi dolmamış, aynı yönde, en az 4 kat ve en az yarısını kaplayan büyük kutunun içindeyse 16R ve 30 gün."""
    kutu, mumlar, an = _kucuk()
    b = lambda lo=98.0, hi=103.0, y=1, ta=an // H * H - 20 * H: ((3, "nal", y, lo, hi), 2.0, ta)      # noqa: E731
    def ic(tf="4h", kucuk="45m", m=mumlar, **ek):
        k, = [k for k in sade.kurulumlar({kucuk: [kutu], tf: [b(**ek)]}, m, an)[0] if k["kurgu"] == "kucuk"]
        assert (k["hedef"], k["gun"]) == ((16, 30) if k["ic"] else (8, 14))
        return k["ic"]
    assert ic() == "4h" and ic("16h") == "16h" and ic("7h") == "7h" and ic("6d") == "6d"
    assert ic("3h") == "" and ic(kucuk="75m") == "" and ic("5h", "75m") == "5h"                                               # 4 saatten küçük; 4 kattan az
    assert ic(y=-1) == "" and ic(hi=101.4) == "" and ic(hi=101.6) == "4h"                                 # ters yön; yarısından azı içinde
    assert ic(ta=an - 64 * H - 1) == "" and ic(ta=an - 64 * H) == "4h" and ic(ta=an + 1) == ""             # süresi doldu; daha oluşmadı
    h = mumlar["1h"]
    kirik = lambda i, c: {**mumlar, "1h": [*h[:i], mum(h[i].time, 102, 102.3, c, c, al=0.6), *h[i + 1:]]}      # noqa: E731
    assert ic(m=kirik(-5, 97.9)) == "" and ic(m=kirik(-5, 98.0)) == "4h" and ic(m=kirik(-30, 97.9)) == "4h"      # uzak kenarın ötesinde kapandı; kutudan önce
    iki = sade.kurulumlar({"45m": [kutu], "4h": [b()], "12h": [b()]}, mumlar, an)[0]
    assert [k["ic"] for k in iki if k["kurgu"] == "kucuk"] == ["12h"]                                      # en büyüğü yazılır


def test_kutu_hafizasi(bot, monkeypatch):
    """107-108: dilimin mumu kapanmadıkça kutu yeniden hesaplanmaz; geciken temel mum gelince hesaplanır; sonuç hafızasızla aynı."""
    import random
    rnd, x, m = random.Random(5), 100.0, []
    for i in range(1000):
        y = x * (1 + rnd.gauss(0, 0.004))
        m.append(mum(T0 + i * sade.DK15_MS, x, max(x, y) * 1.001, min(x, y) * 0.999, y, rnd.lognormvariate(4, 0.8)))
        x = y
    asil, say, bulunan = sade.canli_kutular, [0], 0
    monkeypatch.setattr(sade, "canli_kutular", lambda *a: say.__setitem__(0, say[0] + 1) or asil(*a))
    canli = lambda L, an, ms: [k for k in L if an <= k[2] + sade.OMUR * ms]      # noqa: E731  süresi dolanı kurulumlar atar
    for tf in ("15m", "75m", "3h"):
        ms, say[0] = data.INTERVAL_MS[tf], 0
        for n in range(900, 1001):
            an = T0 + n * sade.DK15_MS
            L = canli(bot._kutular("A", tf, m[:n], an), an, ms)
            assert L == canli(asil(sade.dilim(m[:n], tf, an), tf, an), an, ms), (tf, n)
            bulunan += len(L)
        assert say[0] <= 101 * sade.DK15_MS // ms + 1 + (tf == "3h") * 100
    assert bulunan > 50
    an = (T0 + 990 * sade.DK15_MS) // (5 * sade.DK15_MS) * 5 * sade.DK15_MS
    n = (an - T0) // sade.DK15_MS
    bot._kutular("B", "75m", m[:n - 1], an)
    say[0] = 0
    bot._kutular("B", "75m", m[:n], an)
    assert say[0] == 1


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
    kutu, mumlar = sade.canli_kutular(c, "1d", an)[0], {"5m": [], "15m": [], "1h": m, "4h": [], "1d": GUNLUK}
    g, _ = sade.kurulumlar({"12h": [], "1d": [kutu, (kutu[0], 9.0, kutu[2])]}, mumlar, an)
    assert [k["hacim"] for k in g] == [9.0]
    erken = (kutu[0][0], "durbun", 1, 90.0, 104.0), 99.0, kutu[2] + 26 * H          # ChoCh'u başka mumda
    asil = sade.stop_yeri
    sade.stop_yeri = lambda g, dip, n, y: None if n < 0 else asil(g, dip, n, y)
    try:
        assert erken and len(sade.kurulumlar({"1d": [kutu]}, mumlar, an)[0]) == 1
    finally:
        sade.stop_yeri = asil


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
    for x in ("AAAUSDT", "LONG", "8R", "1d dürbün", "1h ChoCh", "1h BoS", "dengesi", "Hedef (8R, hepsi)", "Kasa 1000 USDT ile risk 2.50 USDT"):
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
    monkeypatch.setattr(data, "binance_universe", lambda q, n: (["BTCUSDT", "RWUSDUSDT"] + [f"C{i}USDT" for i in range(300)])[:n])
    monkeypatch.setattr(data, "binance_ticks", dict)
    bot.sembol_t = 0
    assert bot.coinler()[:2] == ["BTCUSDT", "C0USDT"] and len(bot.semboller) == bot.a.top_n


def test_gecmis_boyu():
    """57, 83, 95, 113, 123: istenen geçmiş, en eski canlı kutunun ömrüne + önceki tepeye + dengenin 720 saatine yeter; üst mumlar kutu ve hacme yeter."""
    saat_ = {t: n * data.INTERVAL_MS[t] / H for t, (n, _) in sade.TEMEL.items()}
    for tf in sade.KUTU:
        ms, d = data.INTERVAL_MS[tf], sade.kirilim(tf)
        omur = (1 if tf in sade.BES else 2) * sade.OMUR * ms / H              # A4c: ömrünün sonunda kırılan kutu 16 mum daha yaşar
        tepe = sade.ONCE * data.INTERVAL_MS[d] / H
        assert omur + sade.DENGE_NORMAL + 4 <= saat_["4h" if d in ("4h", "1d") else "1h"], tf
        assert omur + tepe <= saat_[d], tf
        assert min(sade.OMUR * ms / H, sade.GENIS_OMUR / H) + sade.ONCE / 4 <= saat_["15m"], tf
        k, a = ("5m", 1 / 6) if ms < H / 2 else ("15m", 0.5) if ms < 12 * H else ("1h", 2) if ms < 3 * GUN else ("4h", 8)      # 184: E3 de sığar
        assert (sade.OMUR + sade.EMIR_GERI) * ms / H + (sade.EMIR_TEPE + 2) * a <= saat_[k], tf
        assert (sade.ust_mum(tf) + 2) * ms / H <= saat_[sade.temel_dilim(tf)] and sade.ust_mum(tf) * ms / H >= omur + (1 + 20 + 4) * ms / H, tf
    assert sum(n for n, _ in sade.TEMEL.values()) <= 10_200                     # 123: 200 coinde 560 MB
    assert saat_["1h"] >= 200 + sade.OYNAK_SAAT + 337 and saat_["4h"] >= 4 * 200


# ---------------------------------------------------------------- eleme ve yer
K = {"kurgu": sade.ANA, "tf": "1d", "kir": "1h", "ad": "durbun", "yon": 1, "alt": 99.0, "ust": 104.0, "ta": T0 - 10 * H, "hacim": 2.0, "t": T0, "dip": 100.0,
     "giris": 104.6, "stop": 99.6, "ic": "", "karsi": float("inf"), "hedef": 8.0, "gun": 14, "hedef_yer": None, "hedef_kutu": False}
G = {**K, "kurgu": sade.GENIS, "kir": "15m", "stop": 92.0, "hedef": 0.5}


def _eleme(bot, monkeypatch, egim=0.001, son=T0):
    """Son 10 günde yükselen seri, `son`a kadar; 100 coinden 40'ı bizimkinden sakin."""
    bot.__dict__.pop("ele", None)
    bot.__dict__.pop("_yerles", None)
    n = 600
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, k, taze=None: [
        mum(son // (a := data.INTERVAL_MS[tf]) * a - (n - i) * a, x := 100 * (1 + egim) ** max(0, 60 - (n - 1 - i) * a / 4 / H), x, x, x) for i in range(n)])
    bot.semboller = [f"C{i}" for i in range(99)] + ["AAAUSDT"]
    bot.oynak = {**{f"C{i}": i for i in range(99)}, "AAAUSDT": 39.5}


def ac(bot, sym="AAAUSDT", **ek):
    """Bir adayı taramadaki sırayla geçirir: önce yeri (A7b), sonra eleme ve boş yer."""
    k = {**K, **ek}
    bot._yerles(sym, k)
    return bot._aday(sym, k)


def bakis(bot, **ek):
    """(aday, eleme nedeni)."""
    k = {**K, **ek}
    bot._yerles("AAAUSDT", k)
    return k, bot.ele("AAAUSDT", k)


def test_eleme(bot, monkeypatch):
    """A5-A7: her şartın kendi nedeni yazılır; oynak coin elenmez."""
    _eleme(bot, monkeypatch)
    k, neden = bakis(bot)
    assert neden == "" and k["olcu"][0] == "kutu hacmi 2.0x" and "%41" in k["olcu"][2]
    assert "trendi ters" in bakis(bot, yon=-1)[1] and "stop" in bakis(bot, stop=None)[1]
    k, neden = bakis(bot, kurgu=sade.KUCUK, ic="12h")
    assert neden == "" and "12h kutunun içinde" in k["olcu"]
    bot.oynak["AAAUSDT"] = 98.5
    assert bakis(bot)[1] == ""
    del bot.oynak["AAAUSDT"]
    assert "çok yeni" in bakis(bot)[1]
    asil = data.fetch_artimli
    monkeypatch.setattr(data, "fetch_artimli", lambda *a, **k: asil(*a)[-150:])      # bir aylık coin: neden yazılır, boşuna yeniden denenmez
    assert ac(bot) == "elendi" and "4h EMA200 için 200 mum yok" in bot.st["elenen"][-1][6]


def test_her_coin_kendi_yerinde(bot, monkeypatch):
    """101-102, A7b-A8: hiçbir coin elenmez; oynak coin kendi yerine gider, sakin coinin yerini yemez, yeri dolunca başka yere taşmaz."""
    _eleme(bot, monkeypatch)
    btc = [1]
    monkeypatch.setattr(sade, "yapi_yonu", lambda m: btc[0])
    A, U, R = sade.ANA, sade.KUCUK, sade.HER
    B, Z = 0.25 * 1.45, 0.25 * 0.48      # önü açık; BTC ters ya da coin oynaksa 2 puan, ikisi de iyiyse 3
    for kurgu, sira_, yon, yer, pay in ((A, 9.5, 1, A, 0.5 * 1.45), (A, 9.5, -1, A, Z), (A, 39.5, 1, A, B), (A, 60.5, 1, R, Z), (A, 98.5, 1, R, Z),
                                        (U, 9.5, 1, U, B), (U, 9.5, -1, R, Z), (U, 39.5, 1, R, B), (U, 98.5, 1, R, Z), (R, 9.5, 1, R, B)):
        bot.oynak["AAAUSDT"], btc[0] = sira_, yon
        k, neden = bakis(bot, kurgu=kurgu)
        assert (neden, k["kurgu"], k["pay"]) == ("", yer, pytest.approx(pay)), (kurgu, sira_, yon)
    c, m, an = kurulum()
    saat(monkeypatch, an + 3000)
    bot.semboller = [f"C{i}USDT" for i in range(8)]
    monkeypatch.setitem(sade.YER, A, 2)
    monkeypatch.setitem(sade.YER, R, 2)
    bot.ele = lambda s, k: ""
    bot._olc = lambda sym, *a: bot.oynak.__setitem__(sym, int(sym[1]))      # C0-C3 sakin, C4-C7 oynak ve kutuları daha hacimli
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: {"1d": kurulum(hacim=300.0 + 20 * int(sym[1]))[0] if sym != "BTCUSDT" else c, "1h": m}.get(tf, [])[-n:])
    bot.tara()
    assert [(r["symbol"][:2], r["tip"]) for r in bot.st["setups"].values()] == [("C3", A), ("C2", A), ("C7", R), ("C6", R)]
    assert {(e[1][:2], e[6]) for e in bot.st["elenen"]} == {("C1", "yer yok (8R: 2 işlem açık)"), ("C0", "yer yok (8R: 2 işlem açık)"),
                                                             ("C5", "yer yok (Her coin: 2 işlem açık)"), ("C4", "yer yok (Her coin: 2 işlem açık)")}


def test_ic_ice_hedef_ve_sure(bot, monkeypatch):
    """104: 16R ve 30 gün kayıtta, mesajda, takipte ve borsada aynı."""
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    assert ac(bot, kurgu=sade.KUCUK, tf="75m", kir="15m", ic="12h", hedef=16.0, gun=30) == "acildi"
    (oid, e), = b.emirler.items()
    e.update(status="FILLED", executedQty=str(e["adet"]))
    b.poz["AAAUSDT"] = float(e["adet"])
    bot.cuzdan.tick(bot.st["setups"])
    (tp,) = [x for i, x in b.emirler.items() if i != oid]
    r, = bot.st["setups"].values()
    x = r["setup"]
    assert tp["fiyat"] == pytest.approx(184.6) == x["extra"]["tps"][0] and x["extra"]["gun"] == 30 and r["tip"] == "kucuk"
    for y in ("Küçük kutu", "75m dürbün", "15m ChoCh", "Hedef (16R, hepsi)", bot.a.saat(T0 + 30 * GUN)):
        assert y in bot.tg.m[0], y
    assert sade.ilerlet(x, [mum(T0 + 20 * GUN, 110, 150, 105, 145)], 60_000, lambda t: 1) == []
    sade.ilerlet(x, [mum(T0 + 30 * GUN - 60_000, 145, 146, 144, 145)], 60_000)
    assert x["sonuc"] == "SÜRE"


def test_veri_yoksa_islem_yok_sonra_denenir(bot, monkeypatch):
    """3, 55: eksik ya da bayat veride işlem yok, aday kaybolmaz."""
    _eleme(bot, monkeypatch, son=T0 - 3 * GUN)                               # bayat 4h
    assert ac(bot) == "veri" and bot.st["gorulen"] == {} == bot.st["setups"]
    _eleme(bot, monkeypatch)
    bot.oynak = {f"C{i}": i for i in range(49)}                              # coinlerin yarısından azı ölçüldü
    assert ac(bot) == "veri" and bot.st["setups"] == {}
    bot.oynak = {**{f"C{i}": i for i in range(60)}, "AAAUSDT": 0.5}
    monkeypatch.setattr(data, "son_fiyat", lambda s: 1 / 0)
    assert ac(bot) == "veri" and bot.st["setups"] == {}     # anlık fiyat yok
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    saat(monkeypatch, T0 + 60_000)
    assert ac(bot) == "acildi" and len(bot.st["setups"]) == 1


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
    assert [ac(bot, f"C{i}USDT") for i in range(1, 13)] == ["acildi"] * 10 + ["elendi"] * 2
    assert bot.st["elenen"][-1][6] == "yer yok (8R: 10 işlem açık)"
    for n, (kurgu, ad) in enumerate(((sade.GENIS, "Geniş stop"), (sade.KUCUK, "Küçük kutu"), (sade.HER, "Her coin"))):      # ötekilerin 5'er yeri ayrı
        k = {**(G if kurgu == sade.GENIS else K), "kurgu": kurgu}
        assert [ac(bot, f"D{n}{i}USDT", **k) for i in range(6)] == ["acildi"] * 5 + ["elendi"] and bot.st["elenen"][-1][6] == f"yer yok ({ad}: 5 işlem açık)"
    assert "8R 10/10 açık · Geniş stop 5/5 açık · Küçük kutu 5/5 açık · Her coin 5/5 açık" in bot.sayim()


def test_en_hacimli_once(bot, monkeypatch):
    """56: liste sırası değil kutu hacmi belirler."""
    c, m, an = kurulum()
    saat(monkeypatch, an + 3000)
    bot.semboller = [f"C{i}USDT" for i in range(8)]
    monkeypatch.setitem(sade.YER, sade.ANA, 5)

    def f(sym, tf, n, taze=None):
        g = kurulum(hacim=300.0 + 20 * int(sym[1]))[0]
        return {"1d": g, "1h": m}.get(tf, [])[-n:]
    monkeypatch.setattr(data, "fetch_artimli", f)
    bot.tara()
    assert [r["symbol"] for r in bot.st["setups"].values()] == [f"C{i}USDT" for i in (7, 6, 5, 4, 3)]


def test_elenen_nedeni(bot, monkeypatch):
    """29: neden saklanır, aynı kutu ikinci kez yazılmaz, panelde coin adıyla bulunur, 7 gün sonra silinir."""
    saat(monkeypatch, T0 + 3000)
    bot.ele = lambda s, k: "coin trendi ters (4h EMA200), %-3.0"
    ac(bot)
    ac(bot)
    ac(bot, "BBBUSDT")
    assert len(bot.st["elenen"]) == 2 and bot.tg.m == []
    r, = panel.elenenler(bot.st, "aaa")
    assert r[:4] == ("AAAUSDT", "LONG", "1d dürbün (8R)", "coin trendi ters (4h EMA200), %-3.0")
    assert web_yayin.anlik(bot.st)["elenen"][0]["sembol"] == "BBBUSDT"
    assert bot._elenen(sade.datetime.fromtimestamp(T0 / 1000, bot.a.tz).date().isoformat()) == "2 (en çok: coin trendi ters)"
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
    kutu = sade.canli_kutular(c, "1d", an - H)[0]                             # 109: coin başına en çok 5 kutu, girişe en yakın ve en hacimli olanlar
    genc = kutu[0], 99.0, kutu[2] + 26 * H                                    # daha ChoCh bekliyor
    b = sade.kurulumlar({"1d": [genc, *((kutu[0], 2.0 + i, kutu[2]) for i in range(8))]}, {"5m": [], "15m": [], "1h": m[:-1], "4h": [], "1d": GUNLUK}, an - H)[1]
    assert [(x[5], x[6]) for x in b] == [(9.0 - i, "bos") for i in range(5)]


@pytest.mark.parametrize("m", [panel, sade, web_yayin])
def test_tanimsiz_ad_yok(m):
    """124: ekran kodu testte açılamaz; bir fonksiyonun kullandığı her genel ad modülde ya da Python'da tanımlı olmalı."""
    def adlar(kod, *islem):
        yield from (i.argval for i in dis.get_instructions(kod) if i.opname in islem)
        for x in kod.co_consts:
            if isinstance(x, types.CodeType):
                yield from adlar(x, *islem)
    kod = compile(Path(m.__file__).read_text(encoding="utf-8"), m.__file__, "exec")
    tanimli = {*vars(m), *vars(builtins), *adlar(kod, "STORE_GLOBAL"), "__annotations__"}
    assert set(adlar(kod, "LOAD_GLOBAL", "LOAD_NAME")) - tanimli == set()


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
    sade.ISLEM.write_text(",".join(sade.ALANLAR) + "\n" + "A,UP,,1,1,1,1,STOP,-1,,1d,durbun,ana,k," + sade.KURGU + ",0.5\n", encoding="utf-8")
    assert sade.sonuc_arsivle() == "" and sade.ISLEM.exists()
    with open(sade.ISLEM, "a", encoding="utf-8") as f:
        f.write("A,UP,,1,1,1,1,STOP,-1,,1d,durbun,ana,k2,kutu_6,0.5\n")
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
    assert r["sonuc"] == "HEDEF" and (r["tip"], r["pay"]) == ("ana", "0.25") and float(r["r"]) > 7.9 and "8R: 1 işlem" in bot.tg.m[-1]
    monkeypatch.setattr(web_yayin, "HERE", sade.ISLEM.parent)
    monkeypatch.setattr(panel, "BASE", sade.ISLEM.parent)
    assert panel.grup(panel.islemler(), "ana")[0] == 1 and web_yayin.anlik(bot.st)["ozet"]["islem"] == 1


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

    sade.DURUM.write_text("{yarım", encoding="utf-8")                         # 126: yedeklenemeyen bozuk dosyanın üstüne yazılmaz

    def kilitli(*a):
        raise PermissionError(13, "x")
    monkeypatch.setattr(sade.os, "replace", kilitli)
    with pytest.raises(SystemExit, match="yedeklenemedi"):
        sade.durum_oku()
    assert sade.DURUM.read_text(encoding="utf-8") == "{yarım"


def test_kilitli_durum_dosyasi(tmp_path, monkeypatch):
    """126: dosya bir an kilitliyse beklenir; açılmıyorsa bot boş başlamaz, dosyaya dokunmaz."""
    monkeypatch.setattr(sade, "DURUM", tmp_path / "canli_state_sade.json")
    sade.DURUM.write_text(json.dumps({"setups": {"k": {"symbol": "AAAUSDT"}}}), encoding="utf-8")
    say, asil = [0, 3], Path.read_bytes

    def oku(self):
        say[0] += 1
        if say[0] <= say[1]:
            raise PermissionError(13, "x")
        return asil(self)
    monkeypatch.setattr(Path, "read_bytes", oku)
    monkeypatch.setattr(sade.time, "sleep", lambda s: None)
    st, uyari = sade.durum_oku()
    assert list(st["setups"]) == ["k"] and not uyari and say[0] == 4
    say[:] = [0, 99]
    with pytest.raises(SystemExit, match="onsuz başlamaz"):
        sade.durum_oku()
    assert say[0] == 10 and [x.name for x in tmp_path.iterdir()] == [sade.DURUM.name]


def test_adim_hatasi_turu_durdurmaz(bot, monkeypatch):
    """132, 133: bir adımın hatası ötekileri atlatmaz; takip hata verirse tarama yapılmaz; 3 tur sürerse sahibine bir kez yazılır."""
    olan, bozuk = [], {"dinle"}

    def adim(ad):
        def f(*a, **k):
            olan.append(ad)
            if ad in bozuk:
                raise RuntimeError(ad)
        return f
    for nesne, ad in ((bot, "_saat"), (bot, "takip"), (bot, "tara"), (bot, "gunluk"), (bot.tg, "dinle")):
        monkeypatch.setattr(nesne, ad, adim(ad))
    bot.cuzdan, bot.web = SimpleNamespace(tick=adim("tick")), None
    bot.tur()
    assert olan == ["_saat", "dinle", "takip", "tara", "tick", "gunluk"] and sade.DURUM.exists() and bot.tg.s == []
    olan.clear()
    bozuk.add("takip")
    for _ in range(4):
        bot.tur()
    assert "tara" not in olan and olan.count("tick") == 4
    assert len(bot.tg.s) == 1 and "3 turdur hata veriyor (Telegram, takip)" in bot.tg.s[0]
    bozuk.clear()
    bot.tur()
    bot.tur()
    assert len(bot.tg.s) == 2 and "yeniden hatasız" in bot.tg.s[1]


def test_panel_durgun_bot(tmp_path):
    """133: süreç yaşıyor ama durum dosyası 20 dakikadır yazılmıyorsa panel sarı yanar; yeni açılan bot durgun sayılmaz."""
    yol, simdi = tmp_path / "canli_state_sade.json", time.time()
    assert not panel.durgun(yol, simdi - 600, simdi) and panel.durgun(yol, simdi - 1500, simdi)
    yol.write_text("{}", encoding="utf-8")
    assert not panel.durgun(yol, simdi - 9000, simdi) and panel.durgun(yol, simdi - 9000, simdi + 1500)


def test_listeden_cikan_bellekten_silinir(bot, monkeypatch):
    """137: liste yenilenince listede, BTC'de ve açık işlemde olmayan coinlerin verisi silinir."""
    hepsi = ["AAAUSDT", "ESKIUSDT", "ACIKUSDT", "BTCUSDT"]
    monkeypatch.setattr(data, "_MUM_OB", {(s, tf): ([], 0) for s in hepsi for tf in ("1h", "1d")})
    monkeypatch.setattr(data, "binance_universe", lambda *a: ["AAAUSDT"])
    monkeypatch.setattr(data, "binance_ticks", dict)
    bot.tarandi, bot.isi, bot.kutular = dict.fromkeys(hepsi, 1), dict.fromkeys(hepsi, (0, 0)), {(s, "1d"): (0, []) for s in hepsi}
    bot.st["setups"]["k"] = {"symbol": "ACIKUSDT"}
    bot.semboller = []
    assert bot.coinler() == ["AAAUSDT"]
    kalan = {"AAAUSDT", "ACIKUSDT", "BTCUSDT"}
    assert set(bot.tarandi) == set(bot.isi) == {s for s, _ in bot.kutular} == {s for s, _ in data._MUM_OB} == kalan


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
    assert not hasattr(a, "tps") and not hasattr(a, "tfs") and sade.GENIS_TF == {"45m", "90m", "1h", "2h", "3h", "4h", "5h", "6h", "8h", "9h", "10h", "12h", "16h", "18h", "36h", "1d", "2d", "3d", "4d", "5d", "6d", "1w", "10d", "2w"} and (sade.HEDEF, sade.UZUN, sade.HEDEF_GENIS) == ((8, 14), (16, 30), (0.5, 14))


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


# ---------------------------------------------------------------- denge, iki kurgu, piyasa ölçüleri
def _denge_yolu(*son):
    """BoS mumunda denge yok (alıcı payı normal), sonra `son` mumları."""
    return kurulum(yol=[*((*x, 0.5) for x in YOL), *son])


def test_denge_beklenir():
    """82, A4b: BoS'ta denge yoksa her kapanışta yeniden bakılır; durum saklanmaz, geçtiği mumdan sonra bir daha girilmez."""
    g, b = bak(*_denge_yolu())
    assert g == [] and [x[-1] for x in b] == ["denge"]
    alici, bos = (104.6, 105, 104.2, 104.8, 0.9), (104.6, 105, 104.2, 104.7, 0.5)
    (k,), b = bak(*_denge_yolu(bos, alici))
    assert b == [] and (k["giris"], k["dip"], k["t"]) == (104.8, 101.1, _denge_yolu(bos, alici)[2])
    assert bak(*_denge_yolu(bos, alici, bos)) == ([], [])                    # bir önceki mumda geçmişti
    assert bak(*_denge_yolu((104.6, 104.7, 98, 98.5, 0.5), alici)) == ([], [])    # beklerken kutu bozuldu
    assert bak(*_denge_yolu((*alici[:4], 0.1)))[0] == []                     # satıcılar baskın
    c, m, an = _denge_yolu(alici)
    (k,), _ = bak([ters_mum(x) for x in c], [ters_mum(x) for x in m], an)     # short: satıcı baskın olmalı
    assert k["yon"] == -1


def test_denge_kapanmis_saatten():
    """84: 15m mumun kapanışında, daha kapanmamış saatin alıcısı sayılmaz. Bayat ya da kısa geçmişte ölçü yok (şart sağlanmaz)."""
    m = duz(800, T0, H)
    son = T0 + 800 * H
    m[-1] = mum(m[-1].time, 100, 100, 100, 100, al=1.0)
    f = sade.denge_olcer(m, H)
    assert f(son) == pytest.approx(0.25 - 1 / 720) and f(son - 900_000) == pytest.approx(0) and f(son + 45 * 60_000) == f(son)
    assert not f(son + H) > -9 and not sade.denge_olcer(m[:700], H)(m[699].time + H) > -9                 # nan


def test_alici_hacmi_yoksa_islem_yok(bot, monkeypatch):
    """81: alıcı hacmi gelmeyen coinde işlem yok; gelince yeniden denenir."""
    c, m, an = kurulum()
    kaynak(monkeypatch, c, [*m[:-1], mum(m[-1].time, *YOL[-1], al=-0.01)])         # −1: yok
    saat(monkeypatch, an + 3000)
    bot.tara()
    assert bot.st["setups"] == {} and bot.kalan == ["AAAUSDT"]
    kaynak(monkeypatch, c, m)
    bot.tara()
    assert len(bot.st["setups"]) == 1


def test_buyuk_kutu_dort_saatte_kirilir():
    """85: 3 gün ve üstü kutunun ChoCh/BoS'u Binance'in kendi 4h mumunda, 3 mumluk tepeyle aranır; saatlikte olan sayılmaz."""
    _, m, an = kurulum(adim=4 * H)
    kutu = (3, "durbun", 1, 99.0, 104.0), 2.0, an - len(YOL) * 4 * H
    m1 = duz(800, an - 800 * H, H, 102.0)
    g = lambda tf, **ek: sade.kurulumlar({tf: [kutu]}, {"5m": [], "15m": [], "1h": m1, "4h": m, "1d": GUNLUK, **ek}, an)      # noqa: E731
    (k,), _ = g("3d")
    assert (k["kir"], k["t"], k["giris"]) == ("4h", an, 104.6)
    assert g("2d")[0] == []
    assert [sade.kirilim(x) for x in ("15m", "225m", "4h", "60h", "3d", "6d")] == ["5m", "15m", "1h", "1h", "4h", "4h"] and sade.PIVOT["4h"] == 3


def _kirik(yon=1, kir=98.5, tf="1d", ms=GUN, once_kir=3):
    """(ters yöndeki kutu, mumlar, an): `-yon` yönlü 99-104 kutusu kırılır, sonra `yon` yönünde çıkış → dönüş → ChoCh → BoS. Fiyatlar long için yazılı."""
    yol = [(102, 102.3, 101.8, 102.1)] * once_kir + [(102.1, 105.5, 102, 105)] + [(105, 106, 104.9, 105.5)] + DONUS + CHOCH + ARA + BOS
    an = T0 + 40 * GUN
    ta = an - len(yol) * H
    m = duz(800, ta - 800 * H, H, 102.0) + [mum(ta + i * H, *x, al=0.6) for i, x in enumerate(yol)]
    kutu = (3, "durbun", -yon, 99.0, 104.0)
    if yon < 0:
        m, kutu = [ters_mum(x) for x in m], (3, "durbun", -yon, 96.0, 101.0)
    return (kutu, 2.0, ta), {"5m": [], "15m": [], "1h": m, "4h": [], "1d": GUNLUK}, an


@pytest.mark.parametrize("yon", [1, -1])
def test_kirilan_kutu(yon):
    """112-114, A4c: uzak kenarın ötesinde kapanan kutu ters yönün kutusu olur; aynı kutudan eski yönde giriş çıkmaz; yeni ömür kırılımdan başlar."""
    kutu, mumlar, an = _kirik(yon)
    (k,), bekleyen = sade.kurulumlar({"1d": [kutu]}, mumlar, an)
    c = lambda x: x if yon > 0 else 200 - x      # noqa: E731
    assert (k["kurgu"], k["ad"], k["yon"], k["kir"], k["t"], k["giris"]) == ("kirik", "kirik durbun", yon, "1h", an, pytest.approx(c(104.6)))
    assert k["ta"] == kutu[2] and (k["hedef"], k["gun"]) == (8, 14) and yon * (k["giris"] - k["stop"]) > 0 and bekleyen == []
    s = sade.Seri(mumlar["1h"], "1h")
    alt, ust = kutu[0][3:]
    kt = kutu[2] + 3 * H
    assert sade.kirilma(-yon, alt, ust, kutu[2], kutu[2] + 16 * GUN, s) == kt
    assert sade.kirilma(-yon, alt, ust, kutu[2], kt, s) is None and sade.kirilma(-yon, alt, ust, kutu[2], kt + H, s) == kt      # ömür kırılım mumu kapanmadan bitti
    igne = [*mumlar["1h"]]
    i = next(j for j, x in enumerate(igne) if x.time == kt)
    for j in (i, i + 1):                                                       # yalnız iğneyle geçti, içeride kapandı
        x = igne[j]
        igne[j] = mum(x.time, c(102), *((106, 101) if yon > 0 else (99, 94)), c(103.9), al=0.6 if yon > 0 else 0.4)
    assert [k["kurgu"] for k in sade.kurulumlar({"1d": [kutu]}, {**mumlar, "1h": igne}, an)[0]] == []
    eski = sade.kurulumlar({"1d": [kutu]}, {**mumlar, "1h": mumlar["1h"][:-1]}, an - H)
    assert eski[0] == [] and [(x[1], x[2], x[6]) for x in eski[1]] == [("kirik durbun", yon, "bos")]                        # bekleyenlerde adı ve yönüyle


def test_kirilan_kutunun_omru():
    """113: kırılan kutu kırılımdan sonra 16 üst mum yaşar, ilk ömür bitmiş olsa da sürer; ömür bittikten sonraki kırılım sayılmaz; ikinci kez kırılan biter."""
    g = lambda n, tf="4h", ek=(): (lambda k, m, an: sade.kurulumlar({tf: [k]}, {**m, "1h": [*m["1h"][:-len(ek) or None], *ek]}, an)[0])(*_kirik(once_kir=n))      # noqa: E731
    kutu, mumlar, an = _kirik(once_kir=63)
    assert an - kutu[2] > 64 * H and len(g(63)) == 1                           # 4h kutunun 64 saatlik ömrünün son saatinde kırıldı, giriş ömür bittikten sonra
    assert g(64) == []                                                         # ömür bittikten sonra kırıldı
    c, m, son = kurulum(adim=4 * H)                                            # üst dilimden bulunan kutu da kırılım ömrü boyunca elde tutulur
    ta = c[33].time + GUN
    assert sade.canli_kutular(c, "1d", ta + 20 * GUN) == sade.canli_kutular(c, "1d", ta)
    yol = [(102, 102.3, 101.8, 102.1), (102.1, 105.5, 102, 105), *CIKIS, (105, 105.2, 98, 98.5), *DONUS[4:]] + CHOCH + ARA + BOS      # yukarı kırıldı, sonra aşağı
    m = duz(800, an - (800 + len(yol)) * H, H, 102.0) + [mum(an - (len(yol) - i) * H, *x, al=0.6) for i, x in enumerate(yol)]
    assert sade.kurulumlar({"1d": [((3, "durbun", -1, 99.0, 104.0), 2.0, an - len(yol) * H)]}, {**mumlar, "1h": m}, an)[0] == []


def test_kirilan_kutu_kendi_yerinde(bot, monkeypatch):
    """117-118, A7b, A8: kırılan kutu 5 kişilik kendi yerinde, en sonda seçilir; mesajda kırıldığı yazar; küçük kutuysa iç içe hedefi de alır."""
    _eleme(bot, monkeypatch)
    monkeypatch.setattr(sade, "yapi_yonu", lambda m: 1)
    for sira_ in (9.5, 60.5, 98.5):
        bot.oynak["AAAUSDT"] = sira_
        k, neden = bakis(bot, kurgu=sade.KIRIK, ad="kirik durbun")
        assert (neden, k["kurgu"], k["pay"]) == ("", sade.KIRIK, pytest.approx(0.25 * (1.45 if sira_ < 50 else 0.48)))
    assert list(sade.KURGULAR)[-2:] == [sade.KIRIK, sade.EMIRLI] and sade.YER[sade.KIRIK] == 5
    assert ac(bot, kurgu=sade.KIRIK, ad="kirik durbun") == "acildi"
    r, = bot.st["setups"].values()
    assert (r["tip"], r["formasyon"], r["form_t"]) == ("kirik", "kirik durbun", K["ta"] - GUN)
    assert "Kırılan kutu" in bot.tg.m[-1] and "1d dürbün kutusu ters yönde kırıldı → dönüş → 1h ChoCh" in bot.tg.m[-1]
    assert panel.FORMASYON["kirik durbun"] == web_yayin.FORMASYON["kirik durbun"] == "kırılan dürbün"
    kutu, mumlar, an = _kucuk()
    s = sade.Seri(mumlar["15m"], "15m")
    ters = (3, "durbun", -1, 99.0, 104.0), 2.0, kutu[2]                       # aynı aralıkta short kutusu, ilk mumda yukarı kırılır
    b = (3, "nal", 1, 98.0, 103.0), 2.0, an // H * H - 20 * H
    k, = [k for k in sade.kurulumlar({"45m": [ters], "4h": [b]}, mumlar, an)[0] if k["kurgu"] == "kirik"]
    assert (k["kurgu"], k["yon"], k["ic"], k["hedef"], k["gun"]) == ("kirik", 1, "4h", 16, 30)
    assert k["stop"] == pytest.approx(k["dip"] - sade.KUCUK_NEFES * sade.atr(s.m, len(s.m) - 1))


# ---------------------------------------------------------------- A4d geri dönüşlü yol. Kutu 99-104, kenara çeyrek boy: 105,25
def _inis(tepe=102.9):
    """Kutuya iniş, içeride 5 mumluk tepe, sonra en derin dip 100."""
    return [*CIKIS, (105.5, 105.6, 103, 103.2), (103.2, 103.3, 102.4, 102.6), (102.6, 102.8, 101.8, 102), *[(101.2, 101.8, 101, 101.4)] * 6, (101.4, tepe, 101.1, 102.5),
            (102.5, 102.6, 101.5, 101.7), (101.7, 101.9, 100.8, 101), (101, 101.2, 100.3, 100.5), (100.5, 100.9, 100, 100.4), (100.4, 101.2, 100.1, 101)]


G_CHOCH, G_DONUS, G_BOS = [(101, 103.4, 100.9, 103.2)], [(103.2, 104, 102.6, 102.8), (102.8, 103.1, 102.3, 102.9)], [(102.9, 104.8, 102.8, 104.6)]
GERI = _inis() + G_CHOCH + G_DONUS + G_BOS


def _geri(yol, yon=1, al=0.6):
    """(aşama, giriş ya da son mumun sırası, geri dönüşün dibi)."""
    c, m, an = kurulum(yon, yol, al=al)
    (_, _, y, lo, hi), _, ta = sade.canli_kutular(c, "1d", an)[0]
    asama, j, dip = sade.izle_geri(y, lo, hi, ta, ta + 16 * GUN, sade.Seri(m, "1h"), sade.GERI_PIVOT["1h"], sade.denge_olcer(m, H))
    return asama, j - 800, dip


@pytest.mark.parametrize("yon", [1, -1])
def test_geri_donuslu_yol(yon):
    """152, A4d: ChoCh, geri dönüş, BoS; her adım zorunlu. Stop geri dönüşün dibinin 0,25 ATR ötesinde, ilk yol bu mumda giriş vermez."""
    c, m, an = kurulum(yon, GERI)
    (k,), b = bak(c, m, an)
    p = (lambda x: x) if yon > 0 else (lambda x: 200 - x)
    assert (k["kurgu"], k["ad"], k["kir"], k["yon"], k["t"]) == ("ana", "geri durbun", "1h", yon, an) and [x[6] for x in b] == ["choch"] and (k["hedef"], k["gun"]) == (8, 14)
    assert (k["giris"], k["dip"]) == (pytest.approx(p(104.6)), pytest.approx(p(102.3))) and k["stop"] == pytest.approx(p(102.3) - yon * 0.25 * sade.atr(m, len(m) - 1))
    for yol, asama in ((_inis(), "choch"), (_inis() + G_CHOCH, "geri"), (GERI[:-1], "bos"), (_inis() + G_BOS, "geri"),      # ChoCh yokken yükseliş yalnız ChoCh'tur
                       (GERI[:-1] + [(102.9, 104.8, 102.8, 104)], "bos"), (_inis() + [(101, 103.4, 100.9, 102.9)], "choch")):   # iğne yetmez, üstünde kapanış gerekir
        assert _geri(yol, yon)[0] == asama
    assert _geri(GERI[:-3] + [(103.2, 103.4, 98, 98.9)] + GERI[-2:], yon)[0] == "bitti"                       # uzak kenarın ötesinde kapandı
    assert _geri([CIKIS[0], (105, 119.5, 104.9, 105.5)] + GERI[2:], yon)[0] == "bitti"                       # dönmeden 3 kutu boyu uzaklaştı
    assert _geri(GERI + [(104.6, 105, 104.2, 104.8)], yon)[:2] == ("giris", len(GERI) - 1) and bak(*kurulum(yon, GERI + [(104.6, 105, 104.2, 104.8)]))[0] == []      # eskidi


def test_geri_choch_kutu_icinde():
    """151: kırılan tepe kutunun kenarını çeyrek boydan çok geçiyorsa ChoCh sayılmaz; yeni tepe beklenir."""
    yol = lambda x: _inis(x) + [(101, x + 0.5, 100.9, x + 0.3)]      # noqa: E731
    assert _geri(yol(105.25))[0] == "geri" and _geri(yol(105.26))[0] == "choch"
    assert _geri(yol(105.26) + [(105.5, 106.5, 105, 106.2)])[0] == "choch"                                    # aynı tepe bir daha kırılmış sayılmaz
    assert _geri(yol(105.26) + [(105.5, 105.6, 101, 101.5)] + _inis()[5:] + G_CHOCH)[0] == "geri"             # içeride yeni tepe


def test_geri_dip_kirilirsa_bastan():
    """153: ChoCh'tan sonra en derin dip kırılırsa ChoCh silinir; yeni ChoCh, geri dönüş ve BoS gerekir."""
    yol = lambda dip: _inis() + G_CHOCH + [G_DONUS[0], (102.8, 103.1, dip, 102.9)] + G_BOS      # noqa: E731
    assert _geri(yol(100))[::2] == ("giris", 100) and _geri(yol(99.9))[0] == "choch"
    assert _geri(_inis() + G_CHOCH + [(103.2, 103.3, 99.9, 100.5)])[0] == "choch"                             # geri dönüş mumu dibi de kırdı
    yeni = [(101.2, 101.8, 101, 101.4)] * 6 + _inis()[11:] + G_CHOCH + G_DONUS
    assert _geri(yol(99.9)[:-1] + yeni)[0] == "bos" and _geri(yol(99.9)[:-1] + yeni + G_BOS)[::2] == ("giris", 102.3)


def test_geri_donmeden_bos_yok():
    """152, 154: kutuya dönmeden yükselen fiyat BoS sayılmaz; dönüş mumunun kendisi de."""
    c, uzak = _inis(105) + [(101, 106.2, 100.9, 106)], [(106, 107, 105.5, 106.8), (106.8, 108, 106.5, 107.9)]
    assert _geri(c + uzak)[0] == "geri"
    donus = [(107.9, 109, 105.25, 108.9)]                                                                     # hem kenara değdi hem 108'in üstünde kapandı
    assert _geri(c + uzak + [(107.9, 109, 105.26, 108.9)])[0] == "geri" and _geri(c + uzak + donus)[0] == "bos"
    assert _geri(c + uzak + donus + [(108.9, 109.5, 108, 109)])[0] == "bos"                                   # tepe geri dönüş mumunu da sayar
    assert _geri(c + uzak + donus + [(108.9, 109.5, 108, 109.2)])[::2] == ("giris", 105.25)


@pytest.mark.parametrize("yon", [1, -1])
def test_geri_denge_beklerken_dip(yon):
    """155: denge yoksa her kapanışta yeniden bakılır; beklerken geri dönüşün dibi kırılırsa bu yol biter."""
    g = lambda *son: _geri(GERI + list(son), yon, al=0.5)      # noqa: E731
    assert g()[0] == "denge"
    assert g((104.6, 105, 102.3, 103, 0.9)) == ("giris", len(GERI), pytest.approx(102.3 if yon > 0 else 97.7))
    assert g((104.6, 105, 102.2, 103, 0.9))[0] == "bitti"


def test_geri_yalniz_buyuk_kutuda():
    """A4d: 4 saatten küçük ve kırılmış kutuda bu yol yok; 3 gün ve üstünde 4h mumla, 3 mumluk tepeyle."""
    def g(tf, adim, kir):
        _, m, an = kurulum(yol=GERI, adim=adim)
        kutu = (3, "durbun", 1, 99.0, 104.0), 2.0, an - len(GERI) * adim
        assert sade.izle_geri(1, 99.0, 104.0, kutu[2], an, sade.Seri(m, kir), 5, lambda t: 1)[0] == "giris"
        return sade.kurulumlar({tf: [kutu]}, {"5m": [], "15m": [], "1h": duz(800, an - 800 * H, H, 102.0), "4h": [], "1d": GUNLUK, kir: m}, an)
    (k,), _ = g("4h", H, "1h")
    assert k["ad"] == "geri durbun" and (k := g("5h", H, "1h")[0][0])["kurgu"] == "ana" and k["ad"] == "geri durbun"
    (k,), _ = g("3d", 4 * H, "4h")
    assert (k["ad"], k["kir"], sade.GERI_PIVOT) == ("geri durbun", "4h", {"1h": 5, "4h": 3, "1d": 3})
    k, ((*_, asama),) = g("3h", 900_000, "15m")
    assert k == [] and asama == "choch"
    c, m, an = kurulum(yol=[(104, 104.2, 98, 98.5), *GERI])                                                   # önce uzak kenarın ötesinde kapandı
    assert not any("geri" in x["ad"] for x in bak(c, m, an)[0])


def test_iki_yol_tek_islem(bot, monkeypatch):
    """156: iki yol aynı mumda giriş verirse ilk yol kalır; biri açıkken öteki aynı coinde açmaz."""
    c, m, an = kurulum()
    assert _geri(YOL)[0] == "giris" and [k["ad"] for k in bak(c, m, an)[0]] == ["durbun"]
    assert ac(bot, ad="geri durbun") == "acildi" and ac(bot, ad="durbun", t=T0 + 5 * H) == "elendi"
    assert len(bot.st["setups"]) == 1 and "zaten açık" in bot.st["elenen"][-1][6]


def test_geri_yol_gorunur(bot, monkeypatch):
    """157: mesajda, panelde, web sayfasında, grafikte ve sonuç dosyasında hangi yol olduğu yazar."""
    import sade_grafik
    assert ac(bot, ad="geri durbun", tf="12h", kir="1h") == "acildi"
    for y in ("12h dürbün kutusu → dönüş → 1h ChoCh (kutuda) → kutuya geri dönüş → 1h BoS", "Stop (geri dönüş dibinin altı)"):
        assert y in bot.tg.m[0], y
    (key, r), = bot.st["setups"].items()
    assert "geri dönüşlü dürbün" in web_yayin.anlik(bot.st)["acik"][0]["kurulum"]
    assert {f"geri {k}" for k in ("durbun", "nal", "engulf", "doji+engulf")} <= set(panel.FORMASYON) & set(sade_grafik.AD)
    r["setup"].update(sonuc="STOP", r=-1.0, exit_time=T0 + H)
    bot._kaydet(key, r)
    assert sade.islemler()[0]["formasyon"] == "geri durbun"
    assert "geri dönüşün dibi" in sade.Bot.ele(bot, "AAAUSDT", {**G, "ad": "geri durbun", "stop": None, "dip": G["giris"] + 1})


def test_iki_yol_bir_satir():
    """159: iki yol da beklerken kutu listede bir kez, girişe yakın olan yolun aşamasıyla."""
    x, = bak(*kurulum(yol=GERI[:-1]))[1]
    y, = bak(*kurulum(yol=YOL[:-1]))[1]
    assert (x[1], x[6], y[1], y[6]) == ("geri durbun", "bos", "durbun", "bos")
    assert {*sade.ASAMA} == {*panel.ASAMA_AD} == {*panel.ASAMA_SIRA}


def test_onbes_dakikalik_kutu_bes_dakikada_kirilir():
    """119-120, A4-A5: 15m kutunun ChoCh/BoS'u 5m mumda aranır, 15m mumdaki sayılmaz; stop daha geniş nefesle; 5m verisi yoksa giriş yok."""
    q = sade.DK5_MS
    an = T0 + 40 * GUN + H + q
    _, m, _ = kurulum(adim=q, once=160)
    m = [mum(an - (len(m) - i) * q, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(m)]
    kutu, mumlar = ((3, "durbun", 1, 99.0, 104.0), 2.0, an - len(YOL) * q), _kucuk()[1]
    dort = {**mumlar, "5m": m, "15m": []}
    k, = sade.kurulumlar({"15m": [kutu]}, dort, an)[0]
    assert (k["kurgu"], k["kir"], k["t"], k["dip"]) == ("kucuk", "5m", an, 101.1) and an % sade.DK15_MS
    assert k["stop"] == pytest.approx(101.1 - sade.DAR_NEFES * sade.atr(m, len(m) - 1)) and sade.DAR_NEFES > sade.KUCUK_NEFES
    assert sade.kurulumlar({"15m": [kutu]}, {**dort, "5m": [], "15m": m}, an)[0] == []
    assert sade.kurulumlar({"30m": [kutu]}, dort, an)[0] == []


def test_bes_dakikanin_katlari():
    """122, A2, A4c, A7b: 35m, 65m gibi dilimler 5m mumlardan toplanır, yalnız "her coin" yerine gider, kırılanı ters kutu olmaz."""
    q = sade.DK5_MS
    m = [mum(T0 - (2200 - i) * q, 100 + i % 7, 107 + i % 5, 99 - i % 3, 101 + i % 7, 10) for i in range(2200)]
    for tf in sade.BES:
        x, ms = sade.dilim(m, tf, T0), data.INTERVAL_MS[tf]
        assert len(x) == sade.ust_mum(tf) and all(k.time % ms == 0 and k.volume == 10 * ms // q for k in x) and x[-1].time + ms == T0 // ms * ms
    assert sade.temel_dilim("65m") == "5m" and not set(sade.BES) & set(sade.GENIS_TF)
    kutu, mumlar, an = _kucuk()
    k, = sade.kurulumlar({"65m": [kutu]}, mumlar, an)[0]
    assert (k["kurgu"], k["kir"], k["hedef"]) == ("her", "15m", 8)
    ters = (3, "durbun", -1, 99.0, 104.0), 2.0, kutu[2]
    assert [k["kurgu"] for k in sade.kurulumlar({"75m": [ters]}, mumlar, an)[0]] == ["kirik"] and sade.kurulumlar({"65m": [ters]}, mumlar, an) == ([], [])


def test_haftalik_kutu_gunlukte_kirilir():
    """85, 98-100: 1 hafta ve üstü kutunun ChoCh/BoS'u Binance'in kendi kapanmış 1d mumunda, 3 mumluk tepeyle aranır; denge 4h'ten ölçülür."""
    _, m, an = kurulum(adim=GUN)
    kutu = (3, "durbun", 1, 99.0, 104.0), 2.0, an - len(YOL) * GUN
    d4 = duz(400, an - 400 * 4 * H, 4 * H, 102.0)
    alici = [*d4[:-1], mum(d4[-1].time, 102, 102.3, 101.9, 102.2, al=0.6)]
    g = lambda tf, gun=m, dort=alici, t=an: sade.kurulumlar({tf: [kutu]}, {"5m": [], "15m": [], "1h": duz(800, t - 800 * H, H, 102.0), "4h": dort, "1d": gun}, t)[0]      # noqa: E731
    (k,) = g("1w")
    assert (k["kir"], k["t"], k["giris"], k["dip"]) == ("1d", an, 104.6, 101.1) and k["stop"] == pytest.approx(101.1 - sade.atr(m, len(m) - 1))
    assert all(len(g(x)) == 1 for x in ("10d", "2w")) and g("6d") == []           # 6d kutu 4h'e bakar, orada kırılım yok
    assert g("1w", dort=d4) == []                                                  # alıcı üstün değil: bekler
    assert g("1w", gun=m[:-1]) == []                                               # son gün kapanmadı: BoS yok
    assert g("1w", gun=m[-5:]) == [] and g("1w", gun=[]) == []                     # yeni coin: tepe yok, işlem yok
    assert [sade.kirilim(x) for x in ("1w", "10d", "2w")] == ["1d"] * 3 and sade.PIVOT["1d"] == 3


def _genis(once=300):
    """(kutular, mumlar, an): 15 dakikalık mumda ChoCh + BoS; saatlikte hiçbir şey yok."""
    _, m, an = kurulum(adim=sade.DK15_MS, once=once, al=0.5)
    kutu = (3, "durbun", 1, 99.0, 104.0), 2.0, an - len(YOL) * sade.DK15_MS
    return kutu, {"5m": [], "15m": m, "1h": duz(800, an // H * H - 800 * H, H, 102.0), "4h": [], "1d": GUNLUK}, an


def test_genis_kurgu(bot, monkeypatch):
    """93, 95, G1, G5: 15m kırılım, denge şartı yok, stop gerçek girişin %12 ötesinde, hedef 0,5R; 9 günden yaşlı kutuya bakılmaz."""
    kutu, mumlar, an = _genis()
    (k,), _ = sade.kurulumlar({"1d": [kutu]}, mumlar, an)
    assert (k["kurgu"], k["kir"], k["giris"], k["stop"]) == ("genis", "15m", 104.6, pytest.approx(104.6 * 0.88))
    yasli = kutu[0], kutu[1], an - 9 * GUN - 1
    assert sade.kurulumlar({"1d": [yasli]}, mumlar, an)[0] == []
    saat(monkeypatch, an + 3000)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 105.0)
    k["pay"] = sade.PAY_GENIS
    bot.ele = lambda s, k: ""
    assert bot._aday("AAAUSDT", k) == "acildi"
    r, = bot.st["setups"].values()
    assert (r["tip"], r["setup"]["stop"], r["setup"]["extra"]["tps"]) == ("genis", pytest.approx(105 * 0.88), [pytest.approx(105 * 1.06)])
    for x in ("Geniş stop", "15m ChoCh", "Stop (geniş)", "%12.0", "0.5R", "risk 8.00 USDT: 67 USDT"):
        assert x in bot.tg.m[-1], x
    assert "dengesi" not in bot.tg.m[-1]


def test_iki_kurgu_ayni_coin(bot, monkeypatch):
    """88: iki yer aynı coinde aynı anda sinyal verirse yalnız 8R açılır; açık işlemi olan coinde öteki yerler de açmaz."""
    c, m, an = kurulum()
    kaynak(monkeypatch, c, m)
    saat(monkeypatch, an + 3000)
    g = {**G, "t": an, "hacim": 99.0, "stop": 104.6 * 0.88}
    asil = sade.kurulumlar
    monkeypatch.setattr(sade, "kurulumlar", lambda *a: ([dict(g), *asil(*a)[0]], []))
    bot.tara()
    assert [r["tip"] for r in bot.st["setups"].values()] == ["ana"] and "zaten açık" in bot.st["elenen"][-1][6]
    assert ac(bot, **{**G, "t": an + 900_000}) == "elendi"


def test_yapi_yonu():
    """A7b: BTC yapısı: son kırılan belirgin tepe (+1) ya da dip (−1); hiç kırılmadıysa 0."""
    _, m, _ = kurulum()
    assert sade.yapi_yonu(m) == 1 and sade.yapi_yonu([ters_mum(x) for x in m]) == -1 and sade.yapi_yonu(duz(30, 0, H)) == 0


def _karsi(kutular, yon=1, tf="4h", t=T0, giris=100.0, stop=95.0, m=None, gun=(1,)):
    m = duz(400, T0 - 400 * H, H) if m is None else m
    seri = {"1h": sade.Seri(m, "1h")}
    canli = {}
    for d, y, lo, hi, ta in kutular:
        canli.setdefault(d, []).append(((0, "durbun", y, lo, hi), 2.0, ta))
    return sade.karsi_kutu(canli, {"1d": gun, "1h": m}, seri, {"yon": yon, "tf": tf, "t": t, "giris": giris, "stop": stop})


def test_karsi_kutu():
    """141-142, A5c: öndeki en yakın karşı kutu. 1R = 5; fiyat 99,9-100,3 arasında yatay."""
    sonsuz, ta = float("inf"), T0 - 10 * H
    assert _karsi([("4h", -1, 107, 112, ta)]) == pytest.approx(1.4) and _karsi([]) == sonsuz
    assert _karsi([("1d", -1, 112, 115, ta), ("4h", -1, 108, 109, ta)]) == pytest.approx(1.6)             # en yakını
    assert _karsi([("4h", -1, 104.9, 112, ta), ("8h", -1, 111, 112, ta)]) == pytest.approx(2.2)           # 1R'den yakın olan atlanır
    assert _karsi([("4h", 1, 8.68, 8.99, ta)], yon=-1, giris=9.19, stop=9.39) == 1.0                      # tam 1R, ondalık hatası yutmaz
    assert _karsi([("4h", 1, 107, 112, ta)]) == sonsuz                                                    # aynı yönün kutusu engel değil
    assert _karsi([("3h", -1, 107, 112, ta)]) == sonsuz and _karsi([("3h", -1, 107, 112, ta)], tf="2h") == pytest.approx(1.4)      # küçük dilim sayılmaz
    assert all(_karsi([(d, -1, 107, 112, ta)], tf="15m") == sonsuz for d in ("45m", "65m", "8d", "2w"))   # 1h - 1w, 5 dakikanın katları hariç
    assert _karsi([("1w", -1, 107, 112, ta)], tf="8d") == sonsuz
    assert _karsi([("4h", 1, 88, 93, ta)], yon=-1, stop=105.0) == pytest.approx(1.4)                      # short'ta long kutusunun üst kenarı
    assert _karsi([("4h", -1, 107, 112, T0 + 1)]) == sonsuz and _karsi([("4h", -1, 107, 112, T0)]) == pytest.approx(1.4)      # girişten sonra oluşan sayılmaz
    assert _karsi([("4h", -1, 107, 112, T0 - 64 * H)]) == sonsuz and _karsi([("4h", -1, 107, 112, T0 - 64 * H + 1)]) == pytest.approx(1.4)      # ömür
    m = duz(400, T0 - 400 * H, H)
    kir = lambda i, k: [*m[:i], mum(m[i].time, 100, 113, 100, k), *m[i + 1:]]      # noqa: E731
    assert _karsi([("4h", -1, 107, 112, ta)], m=kir(-3, 112.5)) == sonsuz                                 # kapanışla kırıldı
    assert _karsi([("4h", -1, 107, 112, ta)], m=kir(-3, 111.9)) == pytest.approx(1.4)                     # yalnız iğne
    assert _karsi([("4h", -1, 107, 112, ta)], m=kir(-12, 112.5)) == pytest.approx(1.4)                    # kutudan önceki kapanış
    assert _karsi([("4h", -1, 107, 112, ta)], m=kir(-3, 112.5), t=T0 - 3 * H) == pytest.approx(1.4)       # girişten sonra kırıldı
    assert _karsi([("4h", 1, 88, 93, ta)], yon=-1, stop=105.0, m=[*m[:-3], mum(m[-3].time, 100, 100, 87, 87.5), *m[-2:]]) == sonsuz
    assert _karsi([], gun=[]) is None is _karsi([], m=[])                                                 # ölçülemedi
    c, m, an = kurulum()
    engel = (0, "nal", -1, 104.6 * 1.05, 120.0), 2.0, an - 5 * H
    mumlar = {"5m": [], "15m": [], "1h": m, "4h": [], "1d": c}
    for ek, bekle in (({}, sonsuz), ({"2d": [engel]}, None)):
        k, = [k for k in sade.kurulumlar({"1d": sade.canli_kutular(c, "1d", an), **ek}, mumlar, an)[0] if k["kurgu"] == sade.ANA]
        r = k["giris"] - k["stop"]
        assert k["karsi"] == (bekle or pytest.approx((104.6 * 1.05 - k["giris"]) / r)) and 1 < k["karsi"]


def test_risk_dort_soruya_gore(bot, monkeypatch):
    """143, A7c: dört sorudan en az üçü evetse pay x1,45, değilse x0,48. Cevapsız soru hayırdır. Pay kayda, mesaja ve cüzdana geçer."""
    saat(monkeypatch, T0 + 3000)
    _eleme(bot, monkeypatch)
    btc, inf = [1], float("inf")
    monkeypatch.setattr(sade, "yapi_yonu", lambda m: btc[0])
    for ic, kk, b, s, puan in (("1d", inf, 1, 39.5, 4), ("", inf, 1, 39.5, 3), ("1d", 1.5, 1, 39.5, 3), ("1d", inf, -1, 39.5, 3), ("1d", inf, 1, 60.5, 3), ("1d", 2.0, 0, 39.5, 3),
                               ("", 1.99, 1, 39.5, 2), ("", None, 1, 39.5, 2), ("", inf, 0, 39.5, 2), ("", inf, 1, 60.5, 2), ("", None, 0, 98.5, 0)):
        bot.oynak["AAAUSDT"], btc[0] = s, b
        k, neden = bakis(bot, kurgu=sade.KUCUK, ic=ic, karsi=kk)
        assert neden == "" and k["pay"] == pytest.approx(0.25 * (1.45 if puan >= 3 else 0.48)), (ic, kk, b, s)
        assert k["olcu"][-1] == f"güç {puan}/4, risk {'büyük' if puan >= 3 else 'küçük'}"
        assert k["olcu"][-2] == ("karşı kutu ölçülemedi" if kk is None else "önü açık" if kk >= 2 else f"karşı kutu {kk:.1f}R ötede")
    bot.oynak["AAAUSDT"], btc[0] = 9.5, 1
    b = _cuzdan(monkeypatch, bot)
    assert ac(bot) == "acildi"
    r, = bot.st["setups"].values()
    e, = b.emirler.values()
    assert r["pay"] == 0.725 and "güç 3/4, risk büyük" in bot.tg.m[0] and float(e["adet"]) * 5 == pytest.approx(7.25, rel=0.01)


def test_toplam_risk_siniri(bot, monkeypatch):
    """144-146, A8: açık payların toplamı 10'u geçmez; eski kuralın işlemleri de sayılır; risk %1'den büyükse sınır küçülür."""
    saat(monkeypatch, T0 + 3000)
    _eleme(bot, monkeypatch)
    monkeypatch.setattr(sade, "yapi_yonu", lambda m: 1)
    bot.oynak["AAAUSDT"] = 39.5
    acik = lambda *p: {f"k{i}": {"symbol": f"C{i}", "tip": "x", "kurgu": "kutu_10", **({} if x is None else {"pay": x}), "setup": {"stage": sade.ACIK}} for i, x in enumerate(p)}      # noqa: E731
    dene = lambda *p, **ek: (bot.st.update(setups=acik(*p), gorulen={}), ac(bot, **ek), bot.st["elenen"][-1][6] if bot.st["elenen"] else "")[1:]      # noqa: E731
    assert dene(*[0.8] * 12) == ("acildi", "")                                  # 9,6 + 0,3625
    assert bot._acik_risk() == pytest.approx(9.9625) and "toplam açık risk %10.0 (en çok %10)" in bot.sayim()
    sonuc, neden = dene(*[0.8] * 12, 0.05)
    assert sonuc == "elendi" and neden == "toplam risk sınırı dolu (şu an %9.7, en çok %10)" and "AAAUSDT" not in str(bot.st["setups"])
    assert dene(*[0.8] * 12, 0.05, karsi=1.5)[0] == "acildi"                    # küçük paylı aday sığar
    assert dene(*[None] * 39)[0] == "elendi" and dene(*[None] * 38)[0] == "acildi"      # payı yazmayan kayıt 0,25
    assert dene(*[5.0] * 9, 0.6)[0] == "acildi"                                 # cüzdan gibi: pay en çok 1
    bot.a.risk = 2.0
    assert dene(*[0.8] * 6)[0] == "elendi" and "şu an %9.6, en çok %10" in bot.st["elenen"][-1][6] and dene(*[0.8] * 5)[0] == "acildi"
    bot.a.risk = 0.5
    assert dene(*[0.8] * 12)[0] == "acildi" and dene(*[0.8] * 12, 0.05)[0] == "elendi"


def test_durma_siniri(bot, monkeypatch):
    """148: Demo'nun durma sınırları kapanan işlemlerden hesaplanır, aşılınca günlük özette yazılır."""
    from datetime import datetime, timedelta
    bas = datetime(2026, 1, 1, 10, 0)
    z = lambda gun: (bas + timedelta(days=gun)).strftime("%d.%m.%Y %H:%M")      # noqa: E731
    satir = lambda *x: [{"giris_zamani": z(max(0, g - 1)), "cikis_zamani": z(g), "r": str(r), "pay": "0.5"} for g, r in x]      # noqa: E731
    d = lambda gun, *x: sade.durma(satir(*x), bas + timedelta(days=gun), 10.0)      # noqa: E731
    assert d(0) == "" == d(400, (5, 100))
    assert d(80, (1, 40), (30, -108)) == "" and "ilk 3 ayda tepeden düşüş 545 USDT oldu (sınır 540)" == d(80, (1, 40), (30, -109))
    assert d(150, (1, 40), (100, -130)) == "" and "ilk 6 ayda tepeden düşüş 700" in d(150, (1, 40), (100, -140))
    assert d(150, (100, -140), (1, 40)) == d(150, (1, 40), (100, -140))         # sıra kapanış anına göre
    assert d(200, (1, 0), (190, -300)) == ""                                    # sınırın süresi geçmiş
    assert d(182, (1, -67)) == "" and "6. ay sonunda toplam -335 USDT (en az -330 olmalıydı)" == d(183, (1, -67)) and d(183, (1, -66)) == ""
    assert "12. ay sonunda toplam -5 USDT" in d(365, (1, -1)) and d(364, (1, -1)) == "" == d(365, (1, 0))
    assert sade.durma([{"r": "x"}, {}, *satir((30, -109))], bas, 10.0) and sade.durma([{"r": "x"}], bas, 10.0) == ""
    satirlar = lambda r: "\n".join([",".join(sade.ALANLAR), *(",".join({**x, "tip": "ana", "kurgu": sade.KURGU, "sembol": "A"}.get(a, "1") for a in sade.ALANLAR) for x in satir((30, r)))]) + "\n"      # noqa: E731
    for r, var in ((-109, True), (-50, False)):
        sade.ISLEM.write_text(satirlar(r), encoding="utf-8")
        saat(monkeypatch, datetime(2026, 2, 10, tzinfo=bot.a.tz).timestamp() * 1000)
        bot.st["gun"] = "2026-02-09"
        bot.gunluk()
        assert ("⛔ Durma sınırı aşıldı: ilk 3 ayda tepeden düşüş 545 USDT" in bot.tg.m[-1]) is var


def test_btc_verisi_yok(bot, monkeypatch):
    """89: BTC gelmezse 8R küçük riskle girer, küçük kutu "her coin" yerine geçer, geniş stop girmez ve yeniden denenir."""
    saat(monkeypatch, T0 + 3000)
    _eleme(bot, monkeypatch)
    bot.oynak["AAAUSDT"], bot.ust = 9.5, {f"C{i}": True for i in range(99)}
    monkeypatch.setattr(sade, "yapi_yonu", lambda m: 1)
    yer = lambda kurgu: [(k["kurgu"], k["pay"]) for k in [bakis(bot, kurgu=kurgu)[0]]][0]      # noqa: E731
    assert yer(sade.ANA) == (sade.ANA, pytest.approx(0.5 * 1.45)) and yer(sade.KUCUK) == (sade.KUCUK, pytest.approx(0.25 * 1.45))
    asil = data.fetch_artimli
    monkeypatch.setattr(data, "fetch_artimli", lambda s, *a, **k: 1 / 0 if s == "BTCUSDT" else asil(s, *a, **k))
    assert yer(sade.ANA) == (sade.ANA, pytest.approx(0.25 * 0.48)) and yer(sade.KUCUK) == (sade.HER, pytest.approx(0.25 * 0.48))
    assert ac(bot, **G) == "veri" and bot.st["setups"] == {} == bot.st["gorulen"]


def test_genislik_ve_isi(bot, monkeypatch):
    """90, G2-G4: her şartın nedeni yazılır; az coin ya da az sanal işlemle işlem yok."""
    saat(monkeypatch, T0 + 3000)
    _eleme(bot, monkeypatch, egim=0.003)
    g = lambda: bot.ele("AAAUSDT", dict(G))      # noqa: E731
    sicak = lambda r, n=300: {f"C{i}": (T0, [[r * n, n], [0.0, 0]]) for i in range(2)}      # noqa: E731
    bot.ust, bot.isi = {f"C{i}": i < 70 for i in range(100)}, sicak(0.1)
    k = dict(G)
    assert bot.ele("AAAUSDT", k) == "" and k["pay"] == sade.PAY_GENIS and "piyasa ısısı 0.10" in k["olcu"]
    bot.isi = {**sicak(0.3), "ESKI": (T0 - 2 * H, [[-9e9, 900], [0.0, 0]])}   # önceki saatin ölçüsü karışmaz
    assert "aşırı ısınmış" in g()
    bot.isi = sicak(0.1, 200)
    assert "yalnız 400 sanal işlem" in g()
    bot.isi = sicak(0.1)
    bot.ust = {f"C{i}": i < 55 for i in range(100)}
    assert "piyasa yönsüz" in g()
    for az in (49, 99):
        bot.semboller = [f"S{i}" for i in range(az * 2 + 2)]
        bot.ust = {f"C{i}": True for i in range(az)}
        with pytest.raises(RuntimeError, match="genişliği"):
            g()
    bot.semboller = bot.semboller[:60]
    bot.ust = {f"C{i}": True for i in range(40)}
    assert "coin az (40" in g()                                               # kısa liste: boşuna yeniden denenmez
    bot.semboller, bot.ust = ["A"] * 100, {f"C{i}": True for i in range(100)}
    _eleme(bot, monkeypatch, egim=0.0005)
    assert "trend zayıf" in g()
    _eleme(bot, monkeypatch, egim=0.006)
    assert "kaçmış" in g()
    asil = data.fetch_artimli
    monkeypatch.setattr(data, "fetch_artimli", lambda s, *a, **k: [ters_mum(x) for x in duz(600, T0 - 600 * 4 * H, 4 * H, 100.0)[:-1]] + [
        mum(T0 - 4 * H, 90, 90, 90, 90)] if s == "BTCUSDT" else asil(s, *a, **k))
    assert "BTC trendi ters" in g()


def test_isi_payi():
    """G4: 4 saatte bir iki yöne sanal giriş; %4,2 giden 0,35R, %12 ters giden −1R, masraf 0,0125R; son 14 günde girip son 7 günde kapananlar."""
    n, an = 800, T0 // (4 * H) * 4 * H
    duzgun = [mum(an - (n - i) * H, 100, 100, 100, 100) for i in range(n)]
    assert sade.isi_payi(duzgun, an)[0][1] <= 1                                # fiyat kımıldamadı: yalnız 336 saati dolan sayılır
    m = duzgun[:-10] + [mum(x.time, 100, 104.3, 100, 104) for x in duzgun[-10:]]           # 10 saat önce %4,3 yükseldi
    (l, ln), (s, sn) = sade.isi_payi(m, an)
    girisler = [x.time for x in m[:-10] if x.time >= an - 337 * H and x.time // H % 4 == 0]
    assert ln == len(girisler) and l == pytest.approx(ln * (0.35 - 0.0125)) and sn == 0
    m = duzgun[:-10] + [mum(x.time, 100, 113, 87, 100) for x in duzgun[-10:]]               # aynı mumda ikisi: önce stop
    (l, a), (s, b) = sade.isi_payi(m, an)
    assert a == b >= ln and l == pytest.approx(-a * 1.0125) == s


def test_kurgular_ayri_sayilir(tmp_path, monkeypatch):
    """92: R'ler kurgu kurgu yazılır, ortak toplam risk payıyla dolara çevrilir: mesajda, panelde ve sayfada aynı."""
    monkeypatch.setenv("KASA", "2000")
    monkeypatch.setenv("RISK_YUZDE", "1")
    monkeypatch.setattr(web_yayin, "HERE", tmp_path)
    s = [("ana", 8.0, 0.5), ("ana", -1.0, 0.25), ("genis", 0.4, 0.8), ("genis", -1.0, 0.8)]
    (tmp_path / "canli_islemler_sade.csv").write_text(",".join(sade.ALANLAR) + "\n" + "".join(
        f"A,UP,01.12.2026 10:00,1,1,1,1,X,{r},02.12.2026 10:00,1d,durbun,{t},{i},{sade.KURGU},{p}\n" for i, (t, r, p) in enumerate(s)), encoding="utf-8")
    rows = [{"tip": t, "r": str(r), "pay": str(p)} for t, r, p in s]
    usdt = (8 * 0.5 - 0.25 - 0.6 * 0.8) * 20
    m = sade.ozet(rows, sade.Ayar())
    assert "8R: 2 işlem, kârda %50, +7.00R" in m and "Geniş stop: 2 işlem, kârda %50, -0.60R" in m and f"{usdt:+,.2f} USDT" in m
    assert panel.dolar(rows, {"KASA": "2000", "RISK_YUZDE": "1"})[0] == pytest.approx(usdt)
    o = web_yayin.anlik({})
    assert o["ozet"]["toplam_usdt"] == pytest.approx(usdt) == sum(x["usdt"] for x in o["kapali"])
    assert [(x["islem"], x["toplam_r"]) for x in o["ozet"]["kurgular"]] == [(2, 7.0), (2, -0.6), (0, 0), (0, 0), (0, 0), (0, 0)] and "Kırılan kutu: kapanan yok" in m


def test_hisse_taranmaz(monkeypatch):
    """97: hisse kontratı borsanın tür alanından, spotta isim listesinden tanınır."""
    sp = [{"symbol": f"{b}USDT", "baseAsset": b, "status": "TRADING", "quoteAsset": "USDT"} for b in ("BTC", "SPCXB", "IRENB", "KORUB", "BNB", "ARB")]
    vd = [{**x, "contractType": "PERPETUAL", "underlyingType": t} for x, t in ((sp[0], "COIN"), ({**sp[1], "symbol": "YENIUSDT", "baseAsset": "YENI"}, "EQUITY"))]
    monkeypatch.setattr(data, "_get", lambda url, *a, **k: {"symbols": vd if "/fapi/" in url else sp} if "exchangeInfo" in url else [
        {"symbol": x["symbol"], "quoteVolume": "1"} for x in {y["symbol"]: y for y in sp + vd}.values()])
    assert sorted(data._universe_spot("USDT", 9)) == ["ARBUSDT", "BNBUSDT", "BTCUSDT"] and data._universe_fut("USDT", 9) == ["BTCUSDT"]


def test_atlanan_tarama(bot, monkeypatch):
    """96: tarama 15 dakikayı aştı ya da bağlantı koptu: son bir saatin girişi hâlâ yeni sayılır, daha eskisi değil. Açılışta yalnız son mum."""
    c, m, an = kurulum()
    ek = [mum(an + i * H, 104.6, 104.8, 104.5, 104.6) for i in range(3)]
    for sonra, once, acik in ((45 * 60_000, an - sade.DK15_MS, 1), (45 * 60_000, None, 0), (2 * H, an - sade.DK15_MS, 0)):
        for k in ("setups", "gorulen"):
            bot.st[k].clear()
        bot.tarama_an, bot.tarandi = 0, {"AAAUSDT": once} if once else {}
        kaynak(monkeypatch, c, m + ek[:sonra // H])
        saat(monkeypatch, an + sonra + 3000)
        bot.tara()
        assert len(bot.st["setups"]) == acik, (sonra, once)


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
    """60, B3-B5: emir o anki fiyatın biraz ötesine, risk kasanın %1'inin risk payı kadarı, stop hemen borsada; 15 dakikada dolmazsa silinir."""
    saat(monkeypatch, T0 + 3000)
    b = _cuzdan(monkeypatch, bot)
    ac(bot)
    (_, e), = b.emirler.items()
    assert e["fiyat"] == pytest.approx(104.91) and float(e["adet"]) == pytest.approx(1000 * 0.01 * 0.25 / 5, abs=0.001)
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
    assert cuzdan.KURAL == sade.KURGU and int(cuzdan.YER) == sum(sade.YER.values())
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


# ---------------------------------------------------------------- A2b, A5d: engulf desteği ve baskın karşı kutu
def _kutuluk(kutular, m=None):
    """Kutuları elle verilen Kutuluk. kutular: {(dilim, engulf mü): [(yön, alt, üst, hacim, doğuş)]}."""
    m = duz(2000, T0 - 2000 * H, H) if m is None else m
    k = sade.Kutuluk({"1h": m, "1d": GUNLUK}, {"1h": sade.Seri(m, "1h")}, T0)
    k.al = lambda tf, bas, yutan: kutular.get((tf, yutan), [])
    return k


def test_engulf_yalniz_destek():
    """176, A2b: engulf kutusu ancak aynı yönde, hacimli, yakın ve örtüşen bir dürbün ya da at nalıyla kutu sayılır."""
    dene = lambda tf, *q, yutan=False: _kutuluk({(tf, yutan): [q]}).destek(1, GUN, 99.0, 104.0, T0 - 2 * GUN, T0)      # noqa: E731
    iyi = (1, 98.0, 102.0, 2.0, T0 - 3 * GUN)
    assert dene("12h", *iyi) and dene("3h", *iyi) and dene("36h", *iyi)
    assert not dene("12h", *iyi, yutan=True)                                                    # başka bir engulf destek değil
    assert not dene("2h", *iyi) and not dene("2d", *iyi) and not dene("65m", *iyi)              # çok küçük, çok büyük, 5 dakikanın katı
    assert not dene("12h", -1, *iyi[1:]) and not dene("12h", 1, 95.0, 100.0, 2.0, T0 - 3 * GUN)      # ters yön; beşte biri örtüşüyor
    assert not dene("12h", *iyi[:4], T0 - 7 * GUN) and not dene("12h", *iyi[:4], T0 + 1)        # dört üst mumdan eski; girişten sonra
    t = T0 + 30 * GUN                                                                           # 1h yolda giriş veren günlük engulf
    c, m, an = kurulum()
    kutu = (0, "engulf", 1, 99.0, 104.0), 2.0, an - len(YOL) * H
    mumlar = {"5m": [], "15m": [], "1h": m, "4h": [], "1d": GUNLUK}
    assert an > t and sade.kurulumlar({"1d": [kutu]}, mumlar, an)[0] == []
    asil = sade.Kutuluk.destek
    try:
        sade.Kutuluk.destek = lambda self, *a: True
        assert [k["ad"] for k in sade.kurulumlar({"1d": [kutu]}, mumlar, an)[0]] == ["engulf"]
    finally:
        sade.Kutuluk.destek = asil


def test_hedef_baskin_kutu():
    """177-178, 190-191, A5d: hedef önündeki en yakın baskın karşı kutunun kenarından 0,1R önce. 1R = 5; fiyat 99,9-100,3 arasında yatay."""
    ta = T0 - 10 * H
    kutu = lambda lo, hi, h=3.0, y=-1, t=ta: (y, lo, hi, h, t)      # noqa: E731
    dene = lambda *q, tf="4h", y=1, eskir=True, m=None: _kutuluk({(tf, False): list(q)}, m).hedef(y, T0, 100.0, 5.0, eskir)      # noqa: E731
    assert dene(kutu(120, 125)) == 120 and dene(kutu(75, 80, y=1), y=-1) == 80 and dene() is None
    assert dene(kutu(140, 145), kutu(120, 125)) == 120 and dene(kutu(106, 108), kutu(120, 125)) == 120 and dene(kutu(110, 112), kutu(120, 125)) == 110      # en yakını; 1,5R'den yakını atlanır
    assert dene(kutu(107.5, 109)) == 107.5 and dene(kutu(107.4, 109)) is None                                  # sınır tam 1,5R
    assert dene(kutu(120, 125, h=2.9)) is None is dene(kutu(120, 125, y=1))                                  # zayıf; aynı yönün kutusu
    assert dene(kutu(120, 125, t=T0 + 1)) is None                                                            # girişten sonra oluştu
    assert dene(kutu(120, 125), tf="45m") is None is dene(kutu(120, 125), tf="8d")                           # 1h - 1w
    m = duz(2000, T0 - 2000 * H, H)
    kir = [*m[:-3], mum(m[-3].time, 100, 126, 100, 125.5), *m[-2:]]
    assert dene(kutu(120, 125), m=kir) is None and dene(kutu(120, 125), m=[*m[:-3], mum(m[-3].time, 100, 126, 100, 124.9), *m[-2:]]) == 120      # kapanışla kırılmış; yalnız iğne
    eski = kutu(120, 125, t=T0 - 70 * H)                                                                     # 4h kutunun ömrü 64 saat
    assert dene(eski) is None and dene(eski, eskir=False) == 120 and dene(kutu(120, 125, t=T0 - 61 * GUN), eskir=False) is None      # E5: 60 gün
    for y, stop, kenar, bekle in ((1, 95.0, 120.0, (3.9, 14, 119.5, True)), (-1, 105.0, 80.0, (3.9, 14, 80.5, True)), (1, 95.0, 107.5, (1.4, 14, 107.0, True)),
                                  (1, 95.0, 180.5, (16.0, 14, 180.0, True)), (1, 95.0, 180.6, (16.0, 14, None, True)), (1, 95.0, None, (8.0, 14, None, False))):      # en çok 16R
        k = {"yon": y, "giris": 100.0, "stop": stop}
        sade._hedef_koy(k, kenar, sade.HEDEF)
        assert (k["hedef"], k["gun"], k["hedef_yer"], k["hedef_kutu"]) == (pytest.approx(bekle[0]), bekle[1], bekle[2] and pytest.approx(bekle[2]), bekle[3])
    with pytest.raises(RuntimeError):
        sade.Kutuluk({"1h": m, "1d": []}, {"1h": sade.Seri(m, "1h")}, T0).hedef(1, T0, 100.0, 5.0, True)


# ---------------------------------------------------------------- E1-E8 emirli yol. 4h kutu 99-104, T0'da kapanır; tepe 106,6, dip 98,9
Q15 = sade.DK15_MS
INIS = [(110, 700), (105, 10), (106.5, 6), (99, 12), (101.5, 7), (100, 7)]
EMIR_YOLU = [*INIS, (103, 8), (101.8, 7), (108, 13)]                              # ChoCh 101,6'nın, BoS 104'ün üstünde kapanış
R_EMIR = 1.07 * (106.6 - 98.9)


def _zikzak(noktalar, bit=T0, yon=1):
    """(fiyat, kaç 15m mumda varılır) → `bit`te biten mumlar; iğneler gövdeden 0,1 taşar."""
    p = [110.0]
    for f, n in noktalar:
        p += [p[-1] + (f - p[-1]) * (i + 1) / n for i in range(n)]
    n = len(p) - 1
    m = [mum(bit - (n - i) * Q15, a, max(a, b) + 0.1, min(a, b) - 0.1, b) for i, (a, b) in enumerate(zip(p, p[1:]))]
    return m if yon > 0 else [ters_mum(x) for x in m]


def _emir(noktalar=EMIR_YOLU, yon=1, tf="4h", ad="durbun", ta=T0, an=T0, once=None, bit=T0, m=None):
    """Botun yazacağı emir ya da None."""
    m = _zikzak(noktalar, bit, yon) if m is None else m
    m1 = sade.birlestir(m, "1h", an)
    kutu = (0, ad, yon, 99.0, 104.0) if yon > 0 else (0, ad, yon, 96.0, 101.0)
    mumlar = {"5m": [], "15m": m, "1h": m1, "4h": [], "1d": GUNLUK}
    return next((k for k in sade.kurulumlar({tf: [(kutu, 2.0, ta)]}, mumlar, an, once or an - sade.DK5_MS)[0] if k["kurgu"] == sade.EMIRLI), None)


@pytest.mark.parametrize("yon", [1, -1])
def test_emirli_yol(yon):
    """167, 179, E1-E6: Fibonacci 1'e emir, 0'ın 0,07 ötesine stop; short long'un aynası; kutu kapanmadan emir yok."""
    k, p = _emir(yon=yon), (lambda x: x) if yon > 0 else (lambda x: 200 - x)
    assert (k["kurgu"], k["tf"], k["kir"], k["yon"], k["t"], k["biter"], k["hedef"], k["gun"]) == (sade.EMIRLI, "4h", "15m", yon, T0, T0 + 64 * H, 8.0, 14)
    assert k["giris"] == pytest.approx(p(106.6)) and k["dip"] == pytest.approx(p(98.9)) and k["stop"] == pytest.approx(p(98.9 - 0.07 * 7.7))
    assert _emir(yon=yon, ad="nal") and _emir(yon=yon, tf="11h") and not _emir(yon=yon, ad="engulf") and not _emir(yon=yon, ad="doji+engulf")      # E1
    assert not _emir(yon=yon, an=T0 - sade.DK5_MS) and not _emir(yon=yon, an=T0 + 2 * sade.DK5_MS)      # kutu kapanmadı; an önceki taramada geçti
    assert _emir(yon=yon, an=T0 + 2 * sade.DK5_MS, once=T0 - 1)                                          # atlanan taramanın emri kaybolmaz


def test_emirli_dilimler(monkeypatch):
    """187, E1-E2: emir 99 dilimin hepsinde aranır; kırılım mumu kutuya göre 5m, 15m, 1h ya da 4h; küçük kutuda fiyat son 5m kapanışından okunur."""
    gor = []
    monkeypatch.setattr(sade, "emir_ani", lambda y, lo, hi, ta, ms, s: gor.append(s.adim) or T0)
    monkeypatch.setattr(sade, "aralik", lambda *a: (100.0, 103.0))
    m = {t: duz(200, T0 - 200 * sade.data.INTERVAL_MS[t], sade.data.INTERVAL_MS[t], f) for t, f in (("5m", 104.0), ("15m", 102.0), ("1h", 104.0), ("4h", 104.0), ("1d", 104.0))}
    seri = {t: sade.Seri(x, t) for t, x in m.items()}
    kut = type("Kut", (), {"hedef": lambda self, *a: None})()
    k = {tf: sade.emirli(kut, m, seri, tf, (0, "durbun", 1, 100.0, 103.0), 2.0, T0, T0 - 1, T0) for tf in sade.KUTU}
    assert len(gor) == len(sade.KUTU) == 99
    kir = {tf: x // 60_000 for tf, x in zip(sade.KUTU, gor)}
    assert [kir[tf] for tf in ("15m", "25m", "30m", "35m", "1h", "4h", "11h", "12h", "68h", "3d", "1w", "2w")] == [5, 5, 15, 15, 15, 15, 15, 60, 60, 240, 240, 240]
    assert {tf for tf, x in k.items() if x} == {"15m", *sade.BES}             # 5m fiyatı emrin üstünde (104), 15m fiyatı altında (102)


@pytest.mark.parametrize("yon", [1, -1])
def test_emirli_5m_kirilim(yon):
    """188: 25m kutuda ChoCh ve BoS 5m, Fibonacci 10m mumda; bütün yol sahte ölçüm olmadan yürür."""
    p, ta = (lambda x: x) if yon > 0 else (lambda x: 200 - x), T0 - H // 2
    m = [mum(T0 - (T0 - x.time) // 3, x.open, x.high, x.low, x.close) for x in _zikzak([*EMIR_YOLU[:-1], (108, 1)], yon=yon)]
    mumlar = {"5m": m, "15m": sade.birlestir(m, "15m", T0), "1h": sade.birlestir(m, "1h", T0), "4h": [], "1d": GUNLUK}
    kutu = (0, "durbun", yon, 99.0, 104.0) if yon > 0 else (0, "durbun", yon, 96.0, 101.0)
    s = sade.Seri(m, "5m")
    t = sade.emir_ani(yon, kutu[3], kutu[4], ta, 25 * 60_000, s)
    assert ta < t <= T0
    k = next(k for k in sade.kurulumlar({"25m": [(kutu, 2.0, ta)]}, {x: [y for y in v if y.time + data.INTERVAL_MS[x] <= t] for x, v in mumlar.items()}, t)[0] if k["kurgu"] == sade.EMIRLI)
    assert (k["kir"], k["t"], k["biter"]) == ("5m", t, ta + 400 * 60_000)
    assert k["giris"] == pytest.approx(p(106.6)) and k["stop"] == pytest.approx(p(98.9 - 0.07 * 7.7))


def test_emirli_kirilim():
    """166, E2: iki kırılım da gerekir; arada dip kırılırsa ya da kutu bozulursa emir yok; BoS sonra gelirse emir o an yazılır."""
    kir = lambda *yol, ta=T0, n=0: sade.emir_ani(1, 99.0, 104.0, ta, 4 * H, sade.Seri(_zikzak(yol, T0 + n * Q15), "15m"))      # noqa: E731
    assert kir(*EMIR_YOLU) == T0
    assert kir(*INIS, (103, 8), (101.8, 7), (103.5, 4), (103.2, 2), (108, 7)) == T0                       # 185: önce yeni tepe (103,1), beş mum sonra kutu geçildi
    assert kir(*INIS, (103, 8), (101.8, 7), (103.5, 13)) is None                                          # tek kırılım; kutunun üstünde kapanış yok
    assert kir(*INIS, (103, 8), (99.3, 9), (108, 15)) is None                                             # ChoCh'tan sonra son dip (99,9) kırıldı, sonraki kırılım yeni ChoCh
    assert kir(*EMIR_YOLU[:-1], (103, 13), (107, 10), n=10) == T0 + 3 * Q15                               # BoS kutudan üç mum sonra (104,2)
    assert kir(*EMIR_YOLU[:-1], (103, 13), (98.5, 6), (107, 20), n=26) is None                            # önce uzak kenarın ötesinde kapandı
    assert kir(*EMIR_YOLU[:-1], (103, 13), (103.2, 300), (107, 10), n=310) is None                        # 16 üst mum doldu


@pytest.mark.parametrize("yon", [1, -1])
def test_fibonacci_araligi(yon):
    """179, 184, E3: 0 en derin dip, 1 ondan önceki son tepe; kutu dışarıda kalmaz; kapanmamış mum ve eksik geçmiş sayılmaz."""
    p = (lambda x: x) if yon > 0 else (lambda x: 200 - x)

    def uc(yol=EMIR_YOLU, lo=99.0, hi=104.0, t=T0, kes=0, ta=T0):
        lo, hi = (lo, hi) if yon > 0 else (200 - hi, 200 - lo)
        x = sade.aralik(yon, lo, hi, ta, 4 * H, t, "15m", _zikzak(yol, yon=yon)[kes:])
        return x and tuple(round(p(v), 6) for v in x)
    assert uc() == (98.9, 106.6)
    assert uc(lo=97.0) == (97.0, 106.6) and uc(hi=107.5) == (98.9, 107.5)                                 # kutu aralıktan taşıyor
    assert uc([*INIS[:3], (99, 12), (100.5, 4), (98, 6), *INIS[4:], *EMIR_YOLU[6:]]) == (97.9, 100.6)[:1] + (104.0,)      # son tepe alçaksa üst uç kutunun kenarı
    dip = [*EMIR_YOLU, (95, 1)]
    assert uc(dip)[0] == 94.9 and uc(dip, t=T0 - 1)[0] == 98.9                                            # son mum daha kapanmadıysa dip sayılmaz
    assert uc([(110, 600), (90, 3), (110, 3), (110, 200), *INIS[1:], *EMIR_YOLU[6:]])[0] == 98.9          # 10 üst mumdan eski dip sayılmaz
    assert uc([(130, 700), (99, 62), *INIS[4:], *EMIR_YOLU[6:]]) == (98.9, 130.1)
    assert uc([(130, 600), (99, 128), *INIS[4:], *EMIR_YOLU[6:]]) is None                                 # 60 mum geride tepe yok
    bas = len(_zikzak(EMIR_YOLU)) - 160
    assert uc(kes=bas - 124) == (98.9, 106.6) and uc(kes=bas - 118) is None                               # tepe aramaya yetecek geçmiş yok
    m = [x for x in _zikzak(EMIR_YOLU, yon=yon) if not T0 - 70 * H <= x.time < T0 - 60 * H]               # 189: borsa 10 saat durmuş, mum yok
    assert tuple(p(v) for v in sade.aralik(yon, *((99.0, 104.0) if yon > 0 else (96.0, 101.0)), T0, 4 * H, T0, "15m", m)) == pytest.approx((98.9, 106.6))


def test_emir_fiyat_gecmis(bot, monkeypatch):
    """168, E4, E6: emir yazılırken fiyat Fibonacci 1'in ötesinde olmalı; stop %0,3-15 dışında kalamaz."""
    assert _emir([*EMIR_YOLU[:-1], (106, 13)]) is None                                                    # BoS oldu ama 106,6 aşılmadı
    assert _emir([(130, 700), (99, 62), *INIS[4:], *EMIR_YOLU[6:-1], (131, 13)]) is None                  # stop %25 uzakta
    saat(monkeypatch, T0 + 3000)
    for f, neden in ((106.6, "emrin yerini geçmiş"), (106.0, "emrin yerini geçmiş"), (106.61 + 8 * R_EMIR, "hedefe varmış")):
        monkeypatch.setattr(data, "son_fiyat", lambda s, f=f: f)
        bot.st["gorulen"].clear()
        assert ac(bot, **E) == "elendi" and neden in bot.st["elenen"][-1][6] and not bot.st["setups"]


E = {**K, "kurgu": sade.EMIRLI, "tf": "4h", "kir": "15m", "ta": T0, "giris": 106.6, "stop": 106.6 - R_EMIR, "dip": 98.9, "karsi": None, "biter": T0 + 64 * H, "pay": sade.PAY_EMIR}


def emir_yaz(bot, monkeypatch, fiyat=108.0, **ek):
    """Bekleyen emri olan bot: (kimlik, kayıt)."""
    saat(monkeypatch, T0 + 3000)
    monkeypatch.setattr(data, "son_fiyat", lambda s: fiyat)
    assert ac(bot, **{**E, **ek}) == "acildi"
    return next(iter(bot.st["setups"].items()))


def takip(bot, monkeypatch, *m, dk=1):
    """`m` mumlarını borsadan gelmiş gibi işletir; son mumdan bir dakika sonra."""
    monkeypatch.setattr(data, "fetch_beri", lambda sym, tf, bas: [x for x in m if x.time >= bas])
    saat(monkeypatch, m[-1].time + dk * 60_000 + 5000)
    bot.takip()


def dk(i, o, h, l, c):      # noqa: E741
    return mum(T0 + i * 60_000, o, h, l, c)


def test_emir_dolar(bot, monkeypatch):
    """162, E7: fiyat emre değmeden işlem açılmaz; değdiği dakikada açılır, hedef ve süre o andan sayılır."""
    key, rec = emir_yaz(bot, monkeypatch)
    s = rec["setup"]
    assert (s["stage"], s["entry_time"], rec["pay"]) == (sade.EMIR, 0, 0.24)
    takip(bot, monkeypatch, dk(0, 108, 108.5, 106.61, 107), dk(1, 107, 109, 106.7, 108))
    assert s["stage"] == sade.EMIR and s["son"] == T0 + 120_000
    takip(bot, monkeypatch, dk(2, 108, 108, 106.6, 107))
    assert (s["stage"], s["entry_time"]) == (sade.ACIK, T0 + 120_000) and "emir doldu" in bot.tg.m[-1]
    takip(bot, monkeypatch, dk(3, 107, 106.6 + 8 * R_EMIR + 0.01, 107, 170))
    r, = sade.islemler()
    assert (r["sonuc"], r["tip"], r["pay"]) == ("HEDEF", "emirli", "0.24") and float(r["r"]) == pytest.approx(8 - 0.0015 * 106.6 / R_EMIR, abs=1e-3)
    s = _kayit(-1, 100.0, 102.0, stage=0)
    s["stage"], s["extra"]["biter"] = sade.EMIR, GUN
    assert sade.ilerlet(s, [mum(0, 98, 99.99, 97, 98)], 60_000) == [] and sade.ilerlet(s, [mum(60_000, 98, 100, 97, 98)], 60_000) == [("doldu",)]      # short: tepe değer


def test_emir_doldugu_mumda():
    """163, E8: dolduğu mumda hedef görülse de kâr yazılmaz, stop görülürse zarar yazılır."""
    s = _kayit(biter=GUN)
    s["stage"] = sade.EMIR
    assert sade.ilerlet(s, [mum(0, 101, 130, 99.9, 120)], 60_000) == [("doldu",)] and s["stage"] == sade.ACIK
    assert sade.ilerlet(s, [mum(60_000, 120, 121, 119, 120)], 60_000) == [("tp", 1), ("bitti",)]
    s = _kayit(biter=GUN)
    s["stage"] = sade.EMIR
    assert sade.ilerlet(s, [mum(0, 101, 130, 97.9, 120)], 60_000) == [("doldu",), ("bitti",)] and s["sonuc"] == "STOP"


def test_emir_silinir(bot, monkeypatch):
    """164-165, E7: fiyat önce hedefe giderse ya da kutunun süresi dolarsa emir silinir, sonuca yazılmaz."""
    for m, neden in ((dk(0, 108, 106.61 + 8 * R_EMIR, 107, 108), "gelmeden hedefe gitti"), (dk(64 * 60, 108, 108, 100, 101), "süresi doldu")):
        bot.st["gorulen"].clear()
        emir_yaz(bot, monkeypatch)
        takip(bot, monkeypatch, m)
        assert bot.st["setups"] == {} and neden in bot.tg.m[-1] and sade.islemler() == []


def test_emir_kapaliyken_dolar(bot, monkeypatch):
    """181: bot kapalıyken dolan ve stop olan emir, açılınca aradaki mumlarla sırayla sonuçlanır."""
    emir_yaz(bot, monkeypatch)
    takip(bot, monkeypatch, *[mum(T0 + i * Q15, 108, 108.2, dip, 107) for i, dip in enumerate((107, 106.5, 105, 98, 120))], dk=1000)      # 15 saatten uzun ara: 15m mumlar
    r, = sade.islemler()
    assert bot.st["setups"] == {} and r["sonuc"] == "STOP" and r["giris_zamani"] == bot.a.saat(T0 + Q15) and r["cikis_zamani"] == bot.a.saat(T0 + 4 * Q15)


def test_emir_bir_kez(bot, monkeypatch):
    """182: silinen emir aynı kutudan ikinci kez yazılmaz."""
    emir_yaz(bot, monkeypatch)
    takip(bot, monkeypatch, dk(0, 108, 200, 107, 108))
    assert bot.st["setups"] == {} and ac(bot, **E) == "elendi" and bot.st["setups"] == {}


def test_bekleyen_emir_acilista_kalir(bot, monkeypatch):
    """161: açılışta yalnız başka kuralın bekleyen emri silinir."""
    key, rec = emir_yaz(bot, monkeypatch)
    bot.kaydet()
    b = sade.Bot(sade.Ayar(), Tg(), sade.durum_oku()[0])
    assert b.eski_emirleri_sil() == 0 and b.st["setups"][key]["setup"]["stage"] == sade.EMIR
    b.st["setups"][key]["kurgu"] = "kutu_12"
    assert b.eski_emirleri_sil() == 1 and b.st["setups"] == {}


def test_emir_coini_ve_yeri_tutar(bot, monkeypatch):
    """169-170, E6: bekleyen emir coini, 10 yerden birini ve risk payını baştan tutar; açık işlem varken emir yazılmaz."""
    emir_yaz(bot, monkeypatch)
    assert ac(bot, **{**E, "ad": "nal"}) == "elendi" and "zaten" in bot.st["elenen"][-1][6] and bot._acik_risk() == pytest.approx(0.24)
    assert [ac(bot, f"C{i}USDT", **E) for i in range(11)] == ["acildi"] * 9 + ["elendi"] * 2 and "Emirli: 10 işlem açık" in bot.st["elenen"][-1][6]
    assert bot._acik_risk() == pytest.approx(2.4) and "Emirli 10/10 açık" in bot.sayim()
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    assert ac(bot, "DUSDT") == "acildi"                                       # öteki yollar kendi yerinde
    monkeypatch.setattr(data, "son_fiyat", lambda s: 108.0)
    del bot.st["setups"][next(iter(bot.st["setups"]))]
    assert ac(bot, "DUSDT", **E) == "elendi" and "zaten" in bot.st["elenen"][-1][6]
    bot.st["gorulen"].clear()
    bot.st["setups"]["x"] = {"symbol": "Y", "kurgu": "eski", "tip": "x", "pay": 1.0, "setup": {"stage": sade.ACIK, "direction": "UP"}}
    monkeypatch.setattr(sade, "RISK_SINIR", bot._acik_risk() + 0.2)
    assert ac(bot, "EUSDT", **E) == "elendi" and "toplam risk" in bot.st["elenen"][-1][6]


def test_emir_kucuk_kutu(bot, monkeypatch):
    """186, E6: 4 saatten küçük kutu yarım risk ve 10 yerin en çok 5'ini alır; büyük kutuya yer kalır."""
    for tf, pay in (("15m", 0.12), ("235m", 0.12), ("4h", 0.24), ("2w", 0.24)):
        k = {**E, "tf": tf}
        assert sade.Bot.ele(bot, "AAAUSDT", k) == "" and k["pay"] == pay
    kck = {**E, "pay": 0.12}
    emir_yaz(bot, monkeypatch, tf="235m", pay=0.12)
    assert [ac(bot, f"C{i}USDT", **{**(E if tf == "4h" else kck), "tf": tf}) for i, tf in enumerate(("15m", "35m", "1h", "3h", "2h", "4h"))] == ["acildi"] * 4 + ["elendi", "acildi"]
    assert "4 saatten küçük kutuda 5 işlem açık" in bot.st["elenen"][-1][6] and bot._acik_risk() == pytest.approx(5 * 0.12 + 0.24)


def test_emir_yarim_risk(bot, monkeypatch):
    """207-209, 212, E6b: açık işlemlerin ve bekleyen emirlerin riski ters yöne ağır basıyorsa yeni emrin payı yarıya iner; eşitse, aynı yöndeyse ya da
    öteki yollarda inmez. Pay kayda girer ve sonradan değişmez."""
    kayit = lambda i, yon, pay, asama=sade.ACIK, kurgu="eski": {"symbol": f"C{i}", "kurgu": kurgu, "tip": "x", "pay": pay, "setup": {"stage": asama, "direction": yon}}      # noqa: E731

    def dene(*x, k=E, fiyat=108.0):
        bot.st.update(setups={f"k{i}": kayit(i, *q) for i, q in enumerate(x)}, gorulen={})
        saat(monkeypatch, T0 + 3000)
        monkeypatch.setattr(data, "son_fiyat", lambda s: fiyat)
        assert ac(bot, **{**k, "olcu": []}) == "acildi"
        r = list(bot.st["setups"].values())[-1]
        return r["pay"], "risk yarım" in " ".join(r["olcu"])
    tam, yarim = (0.24, False), (pytest.approx(0.12), True)
    assert dene() == tam == dene(("UP", 0.5)) == dene(("UP", 0.5), ("DOWN", 0.4))
    assert dene(("DOWN", 0.01)) == yarim == dene(("UP", 0.3), ("DOWN", 0.4)) == dene(("DOWN", 0.24, sade.EMIR, sade.KURGU))
    assert dene(*[("UP", 0.1)] * 3, ("DOWN", 0.3)) == tam                      # 0,1 + 0,1 + 0,1 - 0,3 sıfırdan biraz büyük çıkar
    assert dene(("DOWN", 0.1), ("DOWN", 0.2), ("UP", 0.3)) == tam
    assert dene(*[("UP", 0.7)], *[("DOWN", 0.1)] * 7) == tam                   # sıfırın milyarda birkaçı altı eşit sayılır
    assert dene(("DOWN", 0.4), k={**E, "tf": "1h", "pay": 0.12}) == (pytest.approx(0.06), True)
    kisa = {**E, "yon": -1, "giris": 101.0, "stop": 101.0 + R_EMIR, "dip": 108.7}
    assert dene(("UP", 0.4), k=kisa, fiyat=100.0) == yarim and dene(("DOWN", 0.4), k=kisa, fiyat=100.0) == tam      # short'ta aynası
    assert dene(("DOWN", 5.0), k={**K, "pay": 0.25}, fiyat=104.6) == (0.25, False)      # piyasadan girişlerde uygulanmaz
    assert dene(("DOWN", 0.4)) == yarim and "açık işlemler ters yönde, risk yarım" in bot.tg.m[-1] and "risk 1.20 USDT" in bot.tg.m[-1]
    del bot.st["setups"]["k0"]                                                # ters işlem kapandı: yazılmış emrin payı değişmez
    takip(bot, monkeypatch, dk(0, 108, 108, 106, 107))
    bot.kaydet()
    r, = sade.durum_oku()[0]["setups"].values()
    assert r["pay"] == pytest.approx(0.12) and r["setup"]["stage"] == sade.ACIK


def test_emir_yarim_risk_borsada(bot, monkeypatch):
    """211, E6b: borsadaki adet de yarım; borsanın en küçük emrinin altında kalırsa gönderilmez, büyütülmez, kâğıtta sürer."""
    ters = {"x": {"symbol": "Y", "kurgu": "eski", "tip": "x", "pay": 0.5, "setup": {"stage": sade.ACIK, "direction": "DOWN", "extra": {}, "son": T0 + 10 * H}}}
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    tam = float(next(iter(b.emirler.values()))["adet"])
    bot.st.update(setups=dict(ters), gorulen={}, borsa={})
    b.emirler.clear()
    b.algolar.clear()
    saat(monkeypatch, T0 + 3000)
    assert ac(bot, **E) == "acildi" and float(next(iter(b.emirler.values()))["adet"]) == pytest.approx(tam / 2, rel=0.01)
    bot.st.update(setups=dict(ters), gorulen={}, borsa={})
    b.emirler.clear()
    b.algolar.clear()
    b._bilgi["AAAUSDT"] = {**b._bilgi["AAAUSDT"], "min_tutar": tam * 106.6 * .75}
    assert ac(bot, **E) == "acildi" and not b.emirler and "çok küçük" in bot.tg.s[-1] and len(bot.st["setups"]) == 2


def test_emir_yol_verir(bot, monkeypatch):
    """183, E6: aynı coinde piyasadan giriş gelince dolmamış emir silinir; giriş şartı geçmezse emir durur; dolmuşsa yol vermez."""
    key, rec = emir_yaz(bot, monkeypatch)
    assert ac(bot, giris=100.0, stop=99.0, t=T0 + 1) == "elendi" and "uzaklaştı" in bot.st["elenen"][-1][6] and key in bot.st["setups"]      # fiyat kaçmış: emir silinmez
    monkeypatch.setattr(sade, "RISK_SINIR", 0.3)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    assert ac(bot) == "acildi"                                                # emrin 0,24'ü boşalır, girişin 0,25'i sığar
    (r,), m = bot.st["setups"].values(), bot.tg.m
    assert r["tip"] == sade.ANA and "bekleyen emir silindi: aynı coinde piyasadan giriş geldi" in m[-2] and "Giriş (piyasadan)" in m[-1] and sade.islemler() == []
    bot.st["setups"].clear()
    bot.st["gorulen"].clear()
    _, rec = emir_yaz(bot, monkeypatch)
    rec["setup"]["stage"] = sade.ACIK
    assert ac(bot) == "elendi" and "zaten" in bot.st["elenen"][-1][6]


def test_emir_silinince_borsadan_da(bot, monkeypatch):
    """171, B5b: emir borsada aynı fiyatta bekler, stopu yanındadır; kâğıttan silinince borsadan da silinir, olmazsa yeniden denenir."""
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    (oid, e), = b.emirler.items()
    assert e["fiyat"] == pytest.approx(106.6) and [round(a["tetik"], 2) for a in b.algolar.values()] == [98.36] and "fiyatında bekliyor" in bot.tg.s[-1]
    monkeypatch.setattr(cuzdan, "_simdi_ms", lambda: T0 + 63 * H)
    bot.cuzdan.tick(bot.st["setups"])
    assert e["status"] == "NEW"                                               # 15 dakika sınırı beklerken işlemez
    asil = b.iptal
    b.iptal = lambda *a: 1 / 0
    takip(bot, monkeypatch, dk(0, 108, 200, 107, 108))
    assert bot.st["setups"] == {} and e["status"] == "NEW" and len(bot.st["borsa"]) == 1
    b.iptal = asil
    bot.cuzdan.tick(bot.st["setups"])
    assert e["status"] == "CANCELED" and bot.st["borsa"] == {} and all(a["durum"] == "CANCELED" for a in b.algolar.values())


def test_kagitta_dolan_borsada_dolmazsa(bot, monkeypatch):
    """172: kâğıtta dolduktan sonra borsadaki emre 15 dakika daha tanınır."""
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    (oid, e), = b.emirler.items()
    takip(bot, monkeypatch, dk(5, 108, 108, 106.6, 107))
    for dakika, durum in ((20, "NEW"), (21, "CANCELED")):
        monkeypatch.setattr(cuzdan, "_simdi_ms", lambda t=T0 + dakika * 60_000: t)
        bot.cuzdan.tick(bot.st["setups"])
        assert e["status"] == durum
    assert bot.st["borsa"] == {} and len(bot.st["setups"]) == 1               # kâğıt işlemi sürer


def test_borsada_once_dolarsa(bot, monkeypatch):
    """173: borsada dolmuş, kâğıtta dolmamış emir silinirse borsadaki pozisyon da kapatılır."""
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    monkeypatch.setattr(cuzdan, "_simdi_ms", lambda: T0 + H)
    b.doldur(1)
    bot.cuzdan.tick(bot.st["setups"])
    assert b.poz["AAAUSDT"] > 0 and len(bot.st["setups"]) == 1
    takip(bot, monkeypatch, dk(0, 108, 200, 107, 108))
    assert b.poz["AAAUSDT"] == 0 and bot.st["borsa"] == {} == bot.st["setups"]


def test_emir_borsadan_silinemezse(bot, monkeypatch):
    """183: yol veren emir borsadan silinmeden yeni giriş borsaya gitmez; silinince gider."""
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    asil = b.iptal
    b.iptal = lambda *a: 1 / 0
    assert ac(bot) == "acildi" and len(b.emirler) == 1 and "zaten pozisyon ya da emir var" in bot.tg.s[-1]
    b.iptal = asil
    bot.cuzdan.tick(bot.st["setups"])
    assert b.emirler[1]["status"] == "CANCELED" and bot.st["borsa"] == {}
    bot.st["setups"].clear()
    bot.st["gorulen"].clear()
    emir_yaz(bot, monkeypatch)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    assert ac(bot) == "acildi" and [e["status"] for e in b.emirler.values()] == ["CANCELED", "CANCELED", "NEW"] and len(bot.st["borsa"]) == 1


def test_gunluk_sinirda_bekleyen_emir(bot, monkeypatch):
    """174: günlük zarar sınırı aşılınca bekleyen emirler borsadan geri çekilir, dolmuş işlem kalır."""
    b = _cuzdan(monkeypatch, bot)
    emir_yaz(bot, monkeypatch)
    monkeypatch.setattr(cuzdan, "_simdi_ms", lambda: T0 + H)
    bot.cuzdan.tick(bot.st["setups"])
    assert b.emirler[1]["status"] == "NEW"
    b.bak = 500.0
    bot.cuzdan.gun_t = 0.0
    bot.cuzdan.tick(bot.st["setups"])
    assert b.emirler[1]["status"] == "CANCELED" and bot.st["borsa"] == {} and any("günlük" in x for x in bot.tg.s)


def test_emir_mesajlari(bot, monkeypatch):
    """175: emrin yazıldığı, dolduğu ve silindiği ayrı ayrı söylenir; seviyeler Fibonacci olarak yazar."""
    _, rec = emir_yaz(bot, monkeypatch, hedef=6.0, hedef_yer=150.0, hedef_kutu=True)
    m = bot.tg.m[-1]
    assert "emir yazıldı, fiyat bekleniyor" in m and "4h dürbün kutusu → 15m ChoCh → 15m BoS → fiyatın dönüşü bekleniyor" in m
    assert "Emir (limit, Fibonacci 1): <code>106.6" in m and "Stop (Fibonacci 0'ın altı)" in m and "Hedef (6R, satıcı kutusunun önü, hepsi)" in m and "Giriş (piyasadan)" not in m
    assert f"2R (<code>{106.6 + 2 * R_EMIR:.5g}</code>) görülünce BTC'nin 1h yapısı işleme tersse orada kapanır" in m
    takip(bot, monkeypatch, dk(0, 108, 108, 106, 107))
    assert "emir doldu, işlem açıldı" in bot.tg.m[-1] and len(bot.tg.m) == 2
    pytest.importorskip("matplotlib")
    import sade_grafik
    assert rec["fib"] == [98.9, 106.6] and sade_grafik.ciz(rec, duz(40, T0 - 40 * 4 * H, 4 * H, 105.0), 4 * H, bot.a.tz)[:4] == b"\x89PNG"


def test_emir_panelde(bot, monkeypatch):
    """175: panel ve web sayfası bekleyen emri açık işlemden ayırır."""
    key, rec = emir_yaz(bot, monkeypatch)
    (_, satir, k), = panel.acik_satirlar(bot.st)
    a = web_yayin.anlik(bot.st)
    assert k == key and satir[5:] == ("4h dürbün (emirli)", "emir bekliyor") and (a["acik"][0]["durum"], a["ozet"]["acik"], a["acik"][0]["zaman"]) == ("emir", 0, T0)
    takip(bot, monkeypatch, dk(0, 108, 108, 106, 107))
    a = web_yayin.anlik(bot.st)
    assert panel.acik_satirlar(bot.st)[0][1][6] == panel.zaman(T0) and (a["acik"][0]["durum"], a["ozet"]["acik"]) == ("pozisyon", 1)
    assert panel.EMIR == sade.EMIR == cuzdan.BEKLER and set(panel.GIRIS) == set(web_yayin.KURGU) == set(sade.KURGULAR)


# ---------------------------------------------------------------- A10b: 2R'de BTC'ye bakış
def _iki(yon=1, **ek):
    s = _kayit(yon, 100.0, 100.0 - 2 * yon, **ek)      # 1R = 2, 2R = 104 (short'ta 96), hedef 8R
    s["extra"]["iki_bekler"] = True
    return s


@pytest.mark.parametrize("yon", [1, -1])
def test_iki_r_btc(yon):
    """192-194, 198: 2R ilk görüldüğünde BTC işleme tersse orada kapanır; değilse hedefe bırakılır ve bir daha bakılmaz."""
    m = lambda i, o, h, l, c: mum(i * 60_000, o, h, l, c) if yon > 0 else ters_mum(mum(i * 60_000, o, h, l, c))      # noqa: E731, E741
    gor = []
    ters, ayni, belirsiz = lambda t: gor.append(t) or -yon, lambda t: yon, lambda t: 0      # noqa: E731
    s = _iki(yon)
    assert sade.ilerlet(s, [m(0, 100, 103.99, 99, 103)], 60_000, ters) == [] and not gor and s["extra"]["iki_bekler"]
    assert sade.ilerlet(s, [m(1, 103, 104, 102, 103)], 60_000, ters) == [("bitti",)] and gor == [60_000]
    assert s["sonuc"] == "BTC TERS 2R" and s["r"] == pytest.approx(2 - 0.075, abs=1e-3) and s["exit_time"] == 120_000
    s = _iki(yon)
    sade.ilerlet(s, [m(0, 100, 120, 99, 118)], 60_000, ters)                                        # 192: aynı mumda hedef de görüldü
    assert s["sonuc"] == "BTC TERS 2R"
    s = _iki(yon)
    sade.ilerlet(s, [m(0, 100, 104.5, 97.9, 100)], 60_000, ters)                                    # 193: aynı mumda stop
    assert s["sonuc"] == "STOP"
    for btc in (ayni, belirsiz):
        s = _iki(yon)
        assert sade.ilerlet(s, [m(0, 100, 105, 99, 104)], 60_000, btc) == [] and s["extra"]["iki_bekler"] is False
        s = json.loads(json.dumps(s))                                                               # 198: karar yeniden başlatmada durur
        assert sade.ilerlet(s, [m(1, 104, 106, 103, 105)], 60_000, ters) == []                      # 194
        assert sade.ilerlet(s, [m(2, 105, 116, 104, 115)], 60_000, ters)[-1] == ("bitti",) and s["sonuc"] == "HEDEF"
    s = _iki(yon)
    sade.ilerlet(s, [m(0, 100, 116, 99, 115)], 60_000, ayni)
    assert s["sonuc"] == "HEDEF"
    s = _iki(yon, biter=GUN)                                                                        # E8: dolduğu mumda bakılmaz
    s["stage"] = sade.EMIR
    assert sade.ilerlet(s, [m(0, 101, 105, 99.9, 103)], 60_000, ters) == [("doldu",)] and s["extra"]["iki_bekler"]


def test_iki_r_kimde(bot, monkeypatch):
    """195, 205: kontrol yalnız hedefi 2R'den uzak işlemde ve geniş stop dışındadır; eski kuraldan kalan kayıt kendi hedefiyle biter."""
    saat(monkeypatch, T0 + 3000)
    for i, (ek, var) in enumerate((({}, True), ({"hedef": 2.01}, True), ({"hedef": 2.0}, False), ({"hedef": 1.4}, False), ({**G, "stop": 92.0}, False))):
        assert ac(bot, f"C{i}USDT", **ek) == "acildi"
        r = list(bot.st["setups"].values())[-1]
        assert ("iki_bekler" in r["setup"]["extra"]) is var and ("görülünce BTC" in bot.tg.m[-1]) is var, ek
    s = _kayit()                                                                                    # eski kayıt: BTC yönü verilmese de işler
    assert sade.ilerlet(s, [mum(0, 100, 105, 99, 104)], 60_000) == []


def test_btc_yonu_zamani(bot, monkeypatch):
    """196: yön, işlenen mumun açılışına kadar kapanmış son 1h mumdan okunur; ölçümle aynı kural, iki yanında 5 mum."""
    del bot._btc_yonu
    yol = [100, 101, 102, 103, 104, 105, 104, 103, 102, 101, 100, 99.5, 102, 106, 106.5, 105, 104, 103, 102, 101, 100, 98]      # 13. mum 105'i, sonuncu 99,5'i kapanışla geçer
    m = [mum(T0 + i * H, a := yol[max(0, i - 1)], max(a, x) + 0.1, min(a, x) - 0.1, x) for i, x in enumerate(yol)]
    assert sade.yapi_yolu(m, 5) == [0] * 13 + [1] * 8 + [-1] and sade.yapi_yonu(m, 5) == -1 and sade.yapi_yonu([]) == 0
    monkeypatch.setattr(data, "fetch_artimli", lambda s, tf, n, taze=None: m)
    an = T0 + len(m) * H
    btc = bot._btc_yonu(an)
    assert [btc(t) for t in (T0, T0 + 14 * H - 1, T0 + 14 * H, an - 60_000, an)] == [0, 0, 1, 1, -1]
    bot.btc = (0, [], [])
    assert bot._btc_yonu(an - 1)(an) == 1                                                           # kapanmamış mum sayılmaz
    with pytest.raises(RuntimeError):
        bot._btc_yonu(an + H)                                                                       # 197: son mum gelmemiş


def test_btc_gelmezse_beklenir(bot, monkeypatch):
    """197-198: BTC mumu yokken 2R'yi bekleyen işlem ilerlemez, silinmez; gelince aradaki mumlar o saatin yönüyle işlenir. Ötekiler sürer."""
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    ac(bot, "BBBUSDT", hedef=1.5)
    a, b = (r["setup"] for r in bot.st["setups"].values())
    iki, yon = 104.6 + 2 * 5.0, [1]
    monkeypatch.setattr(sade, "VERISIZ_TUR", 1)
    bot._btc_yonu = lambda an: 1 / 0
    takip(bot, monkeypatch, dk(0, 104.6, 105, 104, 105), dk(1, 105, iki, 104, 105))
    assert a["son"] == T0 and b["sonuc"] == "HEDEF" and len(bot.st["setups"]) == 1 and "verisiz" not in next(iter(bot.st["setups"].values()))
    bot._btc_yonu = lambda an: lambda t: -1 if t >= T0 + 60_000 else yon[0]
    takip(bot, monkeypatch, dk(0, 104.6, 105, 104, 105), dk(1, 105, iki, 104, 105))
    assert bot.st["setups"] == {} and a["sonuc"] == "BTC TERS 2R" and "BTC TERS 2R" in bot.tg.m[-1] and [r["sonuc"] for r in sade.islemler()] == ["HEDEF", "BTC TERS 2R"]
    bot._btc_yonu = lambda an: (_ for _ in ()).throw(data.HizSiniri("dur"))
    bot.st["gorulen"].clear()
    ac(bot)
    (r,), n = bot.st["setups"].values(), len(bot.tg.m)
    son = r["setup"]["son"]
    takip(bot, monkeypatch, dk(3, 105, 200, 90, 105))                                               # hız sınırında tur kesilir
    assert r["setup"]["son"] == son and len(bot.st["setups"]) == 1 and len(bot.tg.m) == n


def test_hedef_emri_tasinir(bot, monkeypatch):
    """199, 201, 203, B6b: borsadaki hedef emri BTC terse dönünce 2R'ye, geri dönünce son hedefe taşınır; adedi kalan pozisyondur. Panel ve web de o anki hedefi gösterir."""
    b, yon = _cuzdan(monkeypatch, bot), [-1]
    bot._btc_yonu = lambda an: lambda t: yon[0]
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    (key, r), = bot.st["setups"].items()
    tur = lambda i, *m: (takip(bot, monkeypatch, *(m or [dk(i, 105, 106, 104, 105)])), bot.cuzdan.tick(bot.st["setups"]))      # noqa: E731
    hedefler = lambda: [(round(e["fiyat"], 2), e["status"], float(e["adet"])) for e in b.emirler.values() if e["reduce"]]      # noqa: E731
    adet = float(b.emirler[1]["adet"])
    b.doldur(1)
    tur(0)
    assert hedefler() == [(114.6, "NEW", adet)]                               # BTC baştan ters: emir doğrudan 2R'ye konur
    assert panel.acik_satirlar(bot.st)[0][1][4] == panel.fiyat(114.6) and web_yayin.anlik(bot.st)["acik"][0]["tp"] == pytest.approx([114.6])
    tur(1)
    assert len(hedefler()) == 1                                               # yön değişmedi, emre dokunulmaz
    yon[0] = 1
    b.poz["AAAUSDT"] = adet - 0.1                                             # bir kısmı satılmış
    tur(2)
    assert hedefler() == [(114.6, "CANCELED", adet), (144.6, "NEW", pytest.approx(adet - 0.1))] and len({e["cid"] for e in b.emirler.values()}) == 3
    yon[0] = -1
    tur(3)
    assert [x[:2] for x in hedefler()] == [(114.6, "CANCELED"), (144.6, "CANCELED"), (114.6, "NEW")] and panel.acik_satirlar(bot.st)[0][1][4] == panel.fiyat(114.6)
    yon[0] = 1
    tur(4, dk(4, 105, 115, 104, 114))                                         # 2R aynı yönde geçildi: bundan sonra BTC'ye bakılmaz
    yon[0] = -1
    tur(5, dk(5, 114, 115, 113, 114))
    assert [x for x in hedefler() if x[1] == "NEW"] == [(144.6, "NEW", pytest.approx(adet - 0.1))]
    r["setup"]["extra"]["iki_bekler"] = True                                  # 203: kâğıt 2R'de kapandı, borsadaki kaldı
    tur(6, dk(6, 114, 115, 113, 114))
    assert bot.st["setups"] == {} and b.poz["AAAUSDT"] == 0 and bot.st["borsa"] == {} and all(e["status"] != "NEW" for e in b.emirler.values())


def test_hedef_tasinamazsa(bot, monkeypatch):
    """200, 202: eski hedef emri silinemezse yenisi konmaz ve sonraki tur yeniden denenir; pozisyon bu arada kapandıysa emir konmaz."""
    b, yon = _cuzdan(monkeypatch, bot), [1]
    bot._btc_yonu = lambda an: lambda t: yon[0]
    saat(monkeypatch, T0 + 3000)
    ac(bot)
    b.doldur(1)
    tur = lambda i: (takip(bot, monkeypatch, dk(i, 105, 106, 104, 105)), bot.cuzdan.tick(bot.st["setups"]))      # noqa: E731
    acik = lambda: [round(e["fiyat"], 2) for e in b.emirler.values() if e["reduce"] and e["status"] == "NEW"]      # noqa: E731
    tur(0)
    assert acik() == [144.6]
    yon[0], asil = -1, b.iptal
    b.iptal = lambda *a: None                                                 # borsa "tamam" dedi ama emir duruyor
    tur(1)
    assert acik() == [144.6]
    b.iptal = lambda *a: 1 / 0
    tur(2)
    assert acik() == [144.6]
    b.iptal = asil
    tur(3)
    assert acik() == [114.6] and [a["durum"] for a in b.algolar.values()] == ["NEW"]      # stop hiç kalkmadı
    yon[0], koy = 1, b.limit
    b.limit = lambda *a, **k: 1 / 0                                           # eskisi silindi, yenisi konamadı
    tur(4)
    assert acik() == [] and any("TP emri konamadı" in x for x in bot.tg.s)
    b.limit = koy
    tur(5)
    assert acik() == [144.6]
    yon[0], n, poz = -1, len(b.emirler), iter([1.0, 0.0])
    monkeypatch.setattr(bot.cuzdan, "_poz", lambda k: next(poz, 0.0))         # 202: silerken pozisyon kapandı
    tur(6)
    assert len(b.emirler) == n and acik() == []


# ---------------------------------------------------------------- panel
def test_panel_ayar_kontrol():
    iyi = {"TELEGRAM_BOT_TOKEN": "1:a", "TOP_N": "200", "RISK_YUZDE": "0,5", "KASA": ""}
    y, h = panel.ayar_kontrol(iyi)
    assert h is None and y["RISK_YUZDE"] == "0.5"
    for k, v in (("TELEGRAM_BOT_TOKEN", "x"), ("TOP_N", "49"), ("KASA", "çok"), ("KASA", "5")):
        y, h = panel.ayar_kontrol({**iyi, k: v})
        assert y is None and h[0] == k
    assert len(panel.ALANLAR) == 6


def test_gercek_hesap_sarti():
    """46."""
    import datetime as dt
    g = lambda i: (dt.datetime(2026, 1, 5) + dt.timedelta(days=i)).strftime("%d.%m.%Y %H:%M")          # noqa: E731
    satir = lambda r, tip=None: [{"tip": tip or ("ana", "genis", "kucuk", "her", "kirik", "emirli")[i // 2 % 6], "pay": "0.5", "r": str(x), "giris_zamani": g(i)} for i, x in enumerate(r)]   # noqa: E731
    tamam = lambda rows: [t for _, t in panel.gercek_sart(rows)]                                         # noqa: E731
    assert tamam([]) == [False, False] and tamam(satir([1.9, -1] * 149)) == [False, False]               # iki yerde 50'den az
    assert tamam(satir([1.9, -1] * 154)) == [True, True]                                                 # +0.45R, düzenli
    sans = [-1.0] * 275 + [12.0] * 28                                                                    # tek haftadan gelen kâr
    assert sum(sans) / 303 > 0.1 and tamam(satir(sans)) == [True, False]
    assert tamam(satir([1.9, -1] * 154, tip="kutu")) == [False, False] == tamam(satir([1.9, -1] * 154, tip="ana"))      # altısından de en az 50


def test_panel_dolum_ozeti():
    """73: yalnız bu kuralın tamamlanmış dolumları, aynı işlemin kâğıt sonucuyla yan yana."""
    d = lambda k, r, g, kural=cuzdan.KURAL, tam="1": {"key": k, "borsa_r": r, "giris_farki_r": g, "kurgu": kural, "tam": tam}     # noqa: E731
    kagit = [{"key": "a", "r": "8", "tip": "ana"}, {"key": "b", "r": "-1", "tip": "ana"}, {"key": "g", "r": "0.4", "tip": "genis"}]
    assert "yok" in panel.dolum_ozeti(kagit, [d("a", "7", "0.1", "kutu_1"), d("b", "", "", tam="0"), d("c", "1", "0")], cuzdan.KURAL)
    m, n = panel.dolum_ozeti(kagit, [d("a", "7", "0.1"), d("b", "-1.2", "0.06"), d("g", "0.3", "-0.01")], cuzdan.KURAL).split("\n")
    assert "Geniş stop (1 işlem)" in n and "+0.30R" in n and "iyi" in n
    assert "2 işlem" in m and "+2.90R" in m and "+3.50R" in m and "0.08R kötü" in m


def test_panel_env_korur(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "BASE", tmp_path)
    (tmp_path / ".env").write_text("# not\nCUZDAN_MOD=demo\nTOP_N=100\n", encoding="utf-8")
    monkeypatch.setenv("TOP_N", "100")
    panel.env_yaz({"TOP_N": "150"})
    assert panel.env_oku() == {"CUZDAN_MOD": "demo", "TOP_N": "150"}
    assert (tmp_path / ".env").read_text(encoding="utf-8").startswith("# not\n")


# ---------------------------------------------------------------- 16: bot kodu = ölçüm kodu
def test_borsa_durunca_denge():
    """160: borsa üç saat durunca bot da ölçüm kodu da eski dengeyi kullanmaz; mum yeniden kapanınca ikisi aynı sayıyı görür."""
    np = pytest.importorskip("numpy")
    pytest.importorskip("numba")
    pytest.importorskip("pandas")
    import gecmis_test as g
    m = [mum(T0 + i * H, 100, 100.3, 99.9, 100.2, al=0.9 if i % 7 else 0.2) for i in range(900) if not 850 <= i < 853]
    f, dz = sade.denge_olcer(m, H), np.array([x.time + H for x in m])
    an = np.arange(T0 + 845 * H, T0 + 856 * H, 900_000)
    bot, olcum = [f(int(t)) for t in an], g.taze(dz, np.array([f(int(t)) for t in dz]), an, g.SAAT)
    assert np.array_equal(bot, olcum, equal_nan=True) and np.isnan(bot).sum() == 3 * 4      # son kapanıştan bir saat sonra bayatlar


def test_yarim_risk_iki_kod(bot, monkeypatch):
    """210, E6b: aynı aday sırasında bot ile ölçüm kodu aynı işlemleri aynı payla açar."""
    np, pd = pytest.importorskip("numpy"), pytest.importorskip("pandas")
    pytest.importorskip("numba")
    import gecmis_test as g
    rng, L = np.random.default_rng(4), []
    for i in range(160):
        emir, yon = rng.random() < .6, 1 if rng.random() < .5 else -1
        tf = ("1h", "4h")[int(rng.random() < .5)]
        L.append({"coin": f"C{rng.integers(40)}", "kurgu": "emirli" if emir else "her", "tf": tf, "yon": yon, "T": T0 + i * H, "hacim": 2.0, "R": 1.0,
                  "bitis": T0 + int(i + rng.integers(2, 40)) * H, "dolum": T0 + (i + 1) * H, "pay": (.24 if tf == "4h" else .12) if emir else (.12 if i % 2 else .3625)})
    d = pd.DataFrame(L)
    olcum = {i: (x.pay, x.coin) for i, x in g.sec(d).iterrows()}
    ac_, acik = {}, {}
    for i, x in d.iterrows():
        for q in [q for q, b in acik.items() if b <= x["T"]]:
            del acik[q], bot.st["setups"][q]
        for r in bot.st["setups"].values():                                   # bir saat önce yazılan emirler dolmuş
            r["setup"]["stage"] = sade.ACIK if r["yazildi"] < x["T"] else r["setup"]["stage"]
        saat(monkeypatch, x["T"])
        y, em = int(x.yon), x.kurgu == "emirli"
        monkeypatch.setattr(data, "son_fiyat", lambda s: 100 + y if em else 100.0)
        k = {**(E if em else K), "tf": x.tf, "yon": y, "giris": 100.0, "stop": 100.0 - 4 * y, "hedef": 8.0, "hedef_yer": None, "kurgu": sade.EMIRLI if em else sade.HER,
             "pay": x.pay, "t": int(x["T"]), "olcu": []}
        if ac(bot, x.coin, **k) == "acildi":
            q = list(bot.st["setups"])[-1]
            acik[q], ac_[i] = x.bitis, (bot.st["setups"][q]["pay"], x.coin)
            bot.st["setups"][q]["yazildi"] = int(x["T"])
    assert list(ac_) == list(olcum) and [v[1] for v in ac_.values()] == [v[1] for v in olcum.values()]
    assert [v[0] for v in ac_.values()] == pytest.approx([v[0] for v in olcum.values()])
    n = sum(v[0] < d.pay[i] - 1e-9 for i, v in ac_.items())
    assert 10 < n < sum(d.kurgu[i] == "emirli" for i in ac_) and len(ac_) < len(d)


def test_olcum_kodu_ayni(tmp_path, monkeypatch):
    np, pd = pytest.importorskip("numpy"), pytest.importorskip("pandas")
    pytest.importorskip("numba")
    pytest.importorskip("pyarrow")
    import gecmis_test as g
    assert dict(zip(g.YERLER, g.YER)) == sade.YER and {k: data.INTERVAL_MS[k] for k in sade.KUTU} == g.TF and {*g.ARA, *g.BES} == sade.ARA and set(g.BES) == set(sade.BES) and g.GENIS_TF == sade.GENIS_TF
    rng, n = np.random.default_rng(3), 288 * 900
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0023, n)))
    o = np.r_[100.0, c[:-1]]
    a = np.abs(rng.normal(0, 0.0017, (2, n)))
    v = rng.lognormal(0, 1, n) * np.repeat(rng.lognormal(0, 1, n // 288), 288)
    bes = T0 - (n - np.arange(n)) * sade.DK5_MS, o, np.maximum(o, c) * (1 + a[0]), np.minimum(o, c) * (1 - a[1]), c, v
    x15 = g.topla(*bes, g.DK15)
    al = np.zeros(n // 3)
    al[::4] = v.reshape(-1, 12).sum(1) * (0.5 + 0.15 * np.sin(np.arange(n // 12) / 5) + rng.normal(0, 0.03, n // 12))          # alıcı hacmi saatin ilk satırında
    (tmp_path / "5m").mkdir()
    pd.DataFrame(dict(zip("tohlcv", bes))).to_parquet(tmp_path / "5m" / "AAAUSDT.parquet")
    pd.DataFrame({**dict(zip("tohlcv", x15)), "b": al}).to_parquet(tmp_path / "AAAUSDT.parquet")
    pd.DataFrame({**dict(zip("tohlcv", [x15[0], *(1e4 / x15[z] for z in (1, 3, 2, 4)), x15[5]])), "b": al}).to_parquet(tmp_path / "BTCUSDT.parquet")      # BTC coinin tersine gider
    monkeypatch.setattr(g, "VERI5", tmp_path / "5m")
    monkeypatch.setattr(g, "VERI", tmp_path)
    g.btc_saat.cache_clear()
    r = g._esit("AAAUSDT")
    assert r["kurulum"] >= 15 and r["ayni"] == r["kurulum"] and r["fazla"] == 0 == r["eksik"], r
    assert r["olcu"] == r["olcu_ayni"] and r["sonuc"] == r["sonuc_ayni"] >= 5 and r["ic_ice"] >= 3 and r["kirik"] >= 5 and r["bes_dakika"] >= 3 and r["geri"] >= 3, r
    assert r["karsi"] == r["karsi_ayni"] >= 10 and 3 <= r["karsi_var"] < r["karsi"], r
    assert r["hedef"] == r["hedef_ayni"] >= 10 and r["hedef_kutu"] >= 1 and r["emir"] == r["emir_ayni"] >= 5 and 1 <= r["emir_doldu"] < r["emir"], r      # 180
    assert r["iki_r"] >= 1 and (g.HEDEF_AZ, g.HEDEF_ON, g.IKI_R, g.BTC_PV) == (sade.HEDEF_AZ, sade.HEDEF_ON, sade.IKI_R, sade.BTC_PV), r      # 204
    assert (g.GUCLU, g.ZAYIF, g.RISK_SINIR) == (sade.GUCLU, sade.ZAYIF, sade.RISK_SINIR)
    m = [Candle(int(x.t), x.o, x.h, x.l, x.c, x.v, -1.0) for x in pd.read_parquet(tmp_path / "AAAUSDT.parquet").itertuples()]
    s1 = sade.birlestir(m, "1h", T0)
    q = [np.array([getattr(x, k) for x in s1], float) for k in ("high", "low", "close")]
    assert g.yapi(*q, 9)[-1] == sade.yapi_yonu(s1)
    t = np.array([x.time for x in s1])
    R, E = g.sanal(t, *q)
    i, y = np.nonzero(~np.isnan(R))
    bit = t[E[i, y]] + H
    for z in (0, 1):
        k = (y == z) & (t[i] >= T0 - 337 * H) & (bit > T0 - 168 * H) & (bit <= T0)
        assert sade.isi_payi(s1, T0)[z] == [pytest.approx(R[i[k], z].sum()), int(k.sum())] and k.sum() > 20
