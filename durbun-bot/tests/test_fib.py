"""FIB_YONTEMI.md: 0,618 yöntemi (F1-F14), trend filtresi (T1-T4) ve hata kataloğu (Z1-Z30). Ağ kullanılmaz."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "tests")]
import bot as botmod  # noqa: E402
import cuzdan  # noqa: E402
import data  # noqa: E402
import fib  # noqa: E402
import golge  # noqa: E402
import kume  # noqa: E402
import panel  # noqa: E402
import sade  # noqa: E402
from pattern import Candle  # noqa: E402
from test_cuzdan import SahteBorsa  # noqa: E402
from test_sade import Tg  # noqa: E402

H, G, DK, M5, M15 = 3_600_000, 86_400_000, 60_000, 300_000, 900_000
T = 1_766_016_000_000 // G * G
GIRIS, STOP = 104 - .618 * 8, 96 - .05 * 8               # bacak 96 → 104


def yol(son=101.0, tepe=104.0, dip=96.0, geri=20, once=600):
    """5m kapanışlar: 100 çevresinde dalga (tepesi 101), dibe iniş, tepeye çıkış, `son`a dönüş."""
    dalga = [100 + math.sin(2 * math.pi * i / 96) for i in range(once)]
    ek = lambda a, b, n: [a + (b - a) * (i + 1) / n for i in range(n)]      # noqa: E731
    return dalga + ek(dalga[-1], dip, 30) + ek(dip, tepe, 40) + ek(tepe, son, geri)


def mumlar(c, an=T):
    o = [*c[:1], *c[:-1]]
    return [Candle(an - (len(c) - i) * M5, a, max(a, b), min(a, b), b, 1.0) for i, (a, b) in enumerate(zip(o, c))]


def m5(c, an=T):
    return kume.dizi(mumlar(c, an))


def ayna(c):
    return [200 - x for x in c]


# ---------------------------------------------------------------- F3-F6
def test_bacak_ve_ayna():
    (z, *_) = fib.bacaklar(m5(yol()), 1, T)
    assert (z["dip"], z["tepe"], z["y"]) == (96, 104, 1) and z["e"] == pytest.approx(GIRIS) and z["stop"] == pytest.approx(STOP) and z["u"] == pytest.approx((GIRIS - STOP) / GIRIS)
    (s, *_) = fib.bacaklar(m5(ayna(yol())), -1, T)
    assert (s["dip"], s["tepe"], s["y"]) == (104, 96, -1) and s["e"] == pytest.approx(200 - GIRIS) and s["stop"] == pytest.approx(200 - STOP) and s["u"] > 0
    assert not fib.bacaklar(m5(yol()), -1, T) or fib.bacaklar(m5(yol()), -1, T)[0]["dip"] != 96


def test_bacak_sartlari():
    """Z4, Z25: önceki tepe kırılmadı, dip kırıldı, bacak kısa, stop uzak, dip eski, geçmiş yok."""
    var = lambda c, an=T, y=1: [z for z in fib.bacaklar(m5(c, an), y, an) if z["dip"] == min(c)]      # noqa: E731
    assert var(yol())
    assert not var(yol(tepe=100.9, son=100)) and not var(yol(dip=99.4, tepe=100.5, son=100.3))
    assert not var(yol(dip=60, tepe=110, son=100))                                      # stop %12'den uzak
    assert not var(yol()[600:]) and not fib.bacaklar(m5([]), 1, T)
    assert not var(yol() + [101.0] * 880)                                               # 3 günden eski
    assert not [z for z in fib.bacaklar(m5(yol() + [95.0]), 1, T) if z["dip"] == 96]


def test_degen_bacak_biter():
    """Z6: 0,618'e bir kez değen bacak yeniden kurulum vermez."""
    assert not [z for z in fib.bacaklar(m5(yol(son=GIRIS - .01) + [101, 102, 101]), 1, T) if z["dip"] == 96]


def saatler(td, kat=3.0, n=260, an=T, sonra=1.0):
    s = np.array([(an - (n - i) * H, 100.0) for i in range(n)])
    i = int(np.searchsorted(s[:, 0], td // H * H))
    s[i, 1] *= kat
    s[i + 1:i + 2, 1] *= sonra
    return s


def test_hacim():
    td = T - 6 * H + 1000
    assert fib.hacim_kati(saatler(td), td, T) == pytest.approx(3) and fib.hacim_kati(saatler(td, 1, sonra=2.6), td, T) == pytest.approx(2.6)


def test_hacim_bilinmiyorsa_yok():
    td = T - 6 * H
    s = saatler(td)
    assert fib.hacim_kati(s[100:], td, T) is None and fib.hacim_kati(np.delete(s, 200, 0), td, T) is None and fib.hacim_kati(s[:0], td, T) is None
    s[:, 1] = 0
    assert fib.hacim_kati(s, td, T) is None


def test_kapanmamis_mum():
    """Z3: süren saatin hacmi ve süren mum sayılmaz."""
    td = T - H + 1000
    assert fib.hacim_kati(saatler(T - H, 9), td, T - 600_000) is None


KARSI = np.array([[T - 20 * H, -1, 103.0, 104.5, 4 * H, 3], [T - 30 * H, -1, 107.0, 108.0, G, 3]], float)
ALICI = np.array([[T - 20 * H, 1, 98.5, 99.5, 4 * H, 3], [T - 20 * H, 1, 98.0, 99.2, 2 * H, 2]], float)
KUTU = np.vstack([KARSI, ALICI])


def test_hedef_karsi_kutu(monkeypatch):
    """F5: en yakın taze karşı kutu; değilen, çok yakın ya da geç oluşan sayılmaz; yoksa kurulum yok."""
    monkeypatch.setattr(kume, "choch", lambda *a: (1, T - H, 96.0))
    m, s = m5(yol()), saatler(T - 5 * H - 1, 1)
    z = fib.kurulumlar(m, m, s, KUTU, T)[0]
    assert z["karsi"][0] == [103, 104.5, 4 * H, "engulf"] and z["hd"] == pytest.approx((103 - GIRIS) / (GIRIS - STOP)) and z["dayanak"] == [[4 * H, "engulf"], [2 * H, "doji"]]
    assert fib.kurulumlar(m, m, s, ALICI, T) == []
    yakin = KARSI.copy()
    yakin[0, 2:4] = GIRIS + .1, GIRIS + .5
    assert fib.karsi_kutular(yakin, 1, GIRIS, T, np.zeros(2, bool))[0][0] == 107
    assert fib.karsi_kutular(KARSI, 1, GIRIS, T, np.array([True, False]))[0][0] == 107
    monkeypatch.setattr(kume, "choch", lambda *a: (0, 0, 0.0))
    assert fib.kurulumlar(m, m, s, KUTU, T) == []


# ---------------------------------------------------------------- bot
class DugmeTg(Tg):
    def __init__(self):
        super().__init__()
        self.d, self.secimler = [], botmod.collections.deque()

    def send_dugmeli(self, t, d):
        self.s.append(t)
        self.d.append(d)


class Sahne:
    def __init__(self, mp, yol_):
        self.mp, self.yol, self.an, self.b = mp, yol_, T, SahteBorsa()
        self.c = {"AUSDT": yol()}
        self.kat, self.dk1, self.choch = {"AUSDT": 4.0}, {}, 1
        self.ac()

    def coin(self, *adlar, kat=4.0):
        for a in adlar:
            self.c[a], self.kat[a] = yol(), kat

    def ac(self, st=None, yeni=True):
        for a in ("AUSDT", *(f"C{i}USDT" for i in range(30))):
            self.b._bilgi[a] = dict(self.b._bilgi["ETHUSDT"])
        self.bot = sade.Bot(sade.Ayar(), DugmeTg(), st or sade.durum_oku()[0])
        self.bot.cuzdan = cuzdan.Uygulayici(self.bot.tg, self.bot.st, borsa=self.b)
        self.f = self.bot.fib = fib.Fib(self.bot, yeni)
        return self.bot

    def mum(self, sym, t, an):
        c = mumlar(self.c[sym], self.an)
        if t == "1h":
            dip = T - 5 * H                               # 60 mum önce
            return [Candle(self.an // H * H - (260 - i) * H, 1, 1, 1, 1, 100 * (self.kat[sym] if self.an // H * H - (260 - i) * H == dip else 1)) for i in range(260)]
        return c if t == "5m" else sade.birlestir(c, t, an)

    def tara(self, *ek):
        """ek: AUSDT'nin yeni 5m kapanışları; her biri için bir tarama."""
        for x in ek or (None,):
            if x is not None:
                self.an += M5
                for s in self.c:
                    self.c[s] = self.c[s] + [x if s == "AUSDT" else self.c[s][-1]]
            for s in self.c:
                self.bot.taze[s] = self.an // M15 * M15, KUTU, (1, T, 96.0)
                self.f.bak(s, self.an)
            self.f.yerles(self.an)
        self.bot.cuzdan.tick(self.bot._borsadakiler())

    def dakika(self, *f, n=1):
        """1m mumlar gelir (f: açılış, tepe, dip, kapanış), sonra takip, seçim, cüzdan."""
        for x in f or [None] * n:
            self.an1 = getattr(self, "an1", self.an + DK) + DK
            self.dk1.setdefault("AUSDT", []).append(Candle(self.an1 - DK, *(x or [self.c["AUSDT"][-1]] * 4)))
            self.f.takip()
            self.f.secimler()
            self.bot.cuzdan.tick(self.bot._borsadakiler())

    @property
    def rec(self):
        (r,) = self.f.acik.values()
        return r

    def giris(self):
        return [e for e in self.b.emirler.values() if not e["reduce"]]


@pytest.fixture
def s(tmp_path, monkeypatch):
    for ad in ("TOP_N", "KASA", "RISK_YUZDE", "CUZDAN_TOPLAM", "CUZDAN_ACIK", "CUZDAN_YER", "CUZDAN_EN_COK", "CUZDAN_GUNLUK_ZARAR", "CUZDAN_KALDIRAC", "CUZDAN_ONAY", "TREND_FILTRE"):
        monkeypatch.delenv(ad, raising=False)
    for ad, v in (("GRAFIK", "0"), ("CUZDAN_MOD", "demo"), ("CUZDAN_RISK", "1"), ("MODEL", "karma")):
        monkeypatch.setenv(ad, v)
    sade.model_kur()
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    monkeypatch.setattr(cuzdan, "ACIL_DOSYA", tmp_path / "acil.json")
    monkeypatch.setattr(cuzdan, "DOLUM_DOSYA", tmp_path / "dolum.csv")
    monkeypatch.setattr(cuzdan.Uygulayici, "yok_sn", 0)
    x = Sahne(monkeypatch, tmp_path)
    simdi = lambda: getattr(x, "an1", x.an) + 3000      # noqa: E731
    monkeypatch.setattr(sade, "now_ms", simdi)
    monkeypatch.setattr(cuzdan, "_simdi_ms", simdi)
    monkeypatch.setattr(sade, "temel_mumlar", lambda sym, t, an: x.mum(sym, t, an))
    monkeypatch.setattr(kume, "choch", lambda *a: (x.choch, T, 96.0))
    monkeypatch.setattr(data, "son_fiyat", lambda sym: x.c[sym][-1])
    monkeypatch.setattr(data, "fetch_beri", lambda sym, tf, bas: [m for m in x.dk1.get(sym, []) if m.time >= bas])
    return x


def test_guclu_emir_ve_bildirim(s):
    """F7, F12: hacmi güçlü kurulum Demo'da 0,618'e limit, stop dibin arkasında; bildirimde hacim katı ve iki düğme."""
    s.tara()
    (e,) = s.giris()
    assert (e["side"], e["status"]) == ("BUY", "NEW") and float(e["fiyat"]) == pytest.approx(GIRIS, abs=.01)
    assert float(e["adet"]) == pytest.approx(1000 * .01 * .25 / (GIRIS - STOP), rel=.02)
    r, m = s.rec, next(m for m in s.bot.tg.s if "0,618" in m)
    assert r["yer"] and r["guclu"] and r["bildirildi"] and "Hacim normalin 4.0 katı" in m and "Demo hesabında" in m and "4s engulf" in m
    assert s.bot.tg.d == [[[("✅ Al", "fib:al:1"), ("⏭ Geç", "fib:gec:1")]]] and not s.bot.st["setups"] and s.bot.tg.m == []
    s.tara()
    assert len(s.giris()) == 1 and len(s.f.acik) == 1


def test_guclu_zayif_ayri(s):
    """F8, Z24: hacmi zayıf kurulum bildirimsiz ve borsasız, ayrı sayılır."""
    s.kat["AUSDT"] = 1.2
    s.tara()
    assert not s.giris() and not s.rec["yer"] and not s.rec["guclu"] and not any("0,618" in m for m in s.bot.tg.s)
    s.tara(GIRIS - .5, 100, 103.5)
    assert s.rec["setup"]["extra"]["tp_n"] == 1
    s.tara(GIRIS - .5)
    (x,) = s.f.islemler()
    assert (x["grup"], x["yer"], x["secim"], x["sonuc"]) == ("zayif", "0", "bildirilmedi", "TP1+GİRİŞ") and float(x["r"]) > 0 and not s.f.acik
    assert "hacmi zayıf: 1 işlem" in s.f.satir() and "Hacmi güçlü: kapanan yok" in s.f.satir()


def test_uzaksa_beklenir(s):
    s.c["AUSDT"] = yol(son=103.9, geri=2)
    s.tara()
    assert not s.f.acik                                       # 1R'den uzak
    s.tara(101)
    assert s.rec["setup"]["stage"] == sade.EMIR


def test_gercek_hesaba_gitmez(s, monkeypatch):
    """Z1: onay verilmiş gerçek hesapta bile emir gitmez, kâğıtta sürer."""
    monkeypatch.setenv("CUZDAN_MOD", "gercek")
    monkeypatch.setenv("CUZDAN_ONAY", "karma_2")
    s.ac()
    assert s.bot.cuzdan.mod == "gercek" and s.bot.cuzdan.yeni_emir
    s.tara()
    assert not s.b.emirler and not s.b.algolar and not s.bot.cuzdan.belirsiz and s.rec["yer"] and any("Yalnız kâğıtta" in m for m in s.bot.tg.s)
    s.bot.cuzdan.emir_ver(next(iter(s.f.acik)), s.rec, sade._S(s.rec["setup"]))
    assert not s.b.emirler


def test_cuzdan_kapaliyken_kagit(s, monkeypatch):
    monkeypatch.setenv("CUZDAN_MOD", "kapali")
    s.ac()
    s.tara()
    s.dakika((101, 101, 99, 99.5))
    assert s.rec["setup"]["stage"] == sade.ACIK and s.rec["yer"] and not s.b.emirler


def test_ayri_sayilir(s):
    """Z2: Karma'nın yerine, riskine, sonucuna ve gerçek hesap şartına girmez."""
    s.tara()
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5, 95, 95.2))
    (x,) = s.f.islemler()
    assert (x["sonuc"], x["grup"], x["secim"]) == ("STOP", "guclu", "yok") and sade.islemler() == [] and s.bot._acik_risk() == 0 and "0/30" not in s.bot.sayim()
    panel.model_kur()
    assert "fib" not in panel.GIRIS and len(panel.GIRIS) == 6


def test_islem_akisi(s):
    """F10-F11: dolum, karşı kutuda yarısı, stop girişe, kutu kırılınca stop arkasına."""
    s.tara()
    s.dakika((101, 101, 99, 99.5))
    r = s.rec
    assert r["setup"]["stage"] == sade.ACIK and any("emir doldu" in m for m in s.bot.tg.s)
    s.an1 = T + 14 * DK
    s.dakika((99.5, 105, 99.5, 105))                          # 15m kapanışı kutunun (104,5) üstünde
    ex = r["setup"]["extra"]
    assert ex["tp_n"] == 1 and ex["iz"] == pytest.approx(103 * .999)
    s.dakika((105, 105, 102, 102))
    assert s.f.islemler()[0]["sonuc"] == "TP1+KUTU" and not s.f.acik


def test_yarim_r(s):
    """F15, Z31: aynı işlem 0,5R'de çıksaydı; asıl işlem önce biterse yer boşalır, karşılaştırma sürer, satır bir kez yazılır."""
    s.tara()
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5 + .55 * (GIRIS - STOP), 99.2, 100), (100, 100, 95, 95.2))
    (x,) = s.f.islemler()
    mas = .0015 * GIRIS / (GIRIS - STOP)
    assert float(x["r_yarim"]) == pytest.approx(.5 - mas, abs=.001) and x["sonuc"] == "STOP" and "0,5R'de çıksaydı: 1 işlem, kârda %100" in s.f.satir()
    r = {"setup": {"direction": "UP", "H": 100., "stop": 90., "entry_time": T, "extra": {"dolum": T}}}
    fib.yarim_r(r, [Candle(T, 100, 106, 99, 100, 1), Candle(T + DK, 100, 106, 89, 100, 1)], DK, 0, 0)
    assert r["r_yarim"] == -1                                 # dolum mumundaki hedef sayılmaz, aynı mumda önce stop


def test_yarim_r_asil_once_biterse(s, monkeypatch):
    kutu = KUTU.copy()
    kutu[0, 2:4] = 100, 100.6                                 # karşı kutu 0,27R'de
    monkeypatch.setattr(sys.modules[__name__], "KUTU", kutu)
    s.c["AUSDT"] = yol(son=99.6)
    s.tara()
    s.dakika((99.6, 99.6, 98.9, 99.5), (99.5, 100.1, 99.2, 100), (100, 100, 99, 99))
    r = s.rec
    assert r["setup"]["sonuc"] == "TP1+GİRİŞ" and r.get("r_yarim") is None and not s.f.yerdekiler() and s.f.islemler() == [] and s.f._yer_var("AUSDT") == ""
    s.an = T + 30 * DK
    s.f._mumla(next(iter(s.f.acik)), r, [Candle(r["y_son"], 99, 101.5, 99, 101, 1)], M5)
    assert not s.f.acik and float(s.f.islemler()[0]["r_yarim"]) > .4


def test_silinirken_dolar(s):
    """Z13: borsa doldurduysa kâğıt da dolar, emir silinmiş sayılmaz."""
    s.tara()
    (e,) = s.giris()
    s.b.iptal = lambda *a: (_ for _ in ()).throw(cuzdan.BorsaHata(0, "yok"))
    s.choch = -1
    s.tara()
    assert s.rec["setup"]["extra"]["sil"]
    e.update(status="FILLED", executedQty=e["adet"])
    s.b.poz["AUSDT"] = float(e["adet"])
    s.bot.cuzdan.tick(s.bot._borsadakiler())
    s.dakika()
    assert s.rec["setup"]["stage"] == sade.ACIK and s.b.poz["AUSDT"] > 0


def test_tepe_yenilenince(s):
    """F9, Z7: bacak uzayınca eski emir silinir, fiyat dönünce yeni 0,618'e konur."""
    s.tara()
    s.tara(103, 106)
    assert not s.f.acik and s.giris()[0]["status"] == "CANCELED" and any("bacak uzadı" in m for m in s.bot.tg.s)
    s.tara(104, 102)
    assert s.rec["setup"]["H"] == pytest.approx(106 - .618 * 10) and len(s.giris()) == 2


def test_choch_donunce_silinir(s):
    s.tara()
    s.choch = -1
    s.tara()
    assert not [r for r in s.f.acik.values() if r["setup"]["direction"] == "UP"] and s.giris()[0]["status"] == "CANCELED"


def test_yer_ve_risk(s):
    """Z8: 10 yer, hacmi büyük olan önce; kalanlar kâğıtta. Karma'nın riski de sayılır."""
    s.coin(*(f"C{i}USDT" for i in range(12)))
    for i in range(12):
        s.kat[f"C{i}USDT"] = 5 + i
    s.tara()
    yer = {r["symbol"] for r in s.f.acik.values() if r["yer"]}
    assert len(yer) == 10 and len(s.f.acik) == 13 and yer == {f"C{i}USDT" for i in range(2, 12)} and len(s.giris()) == 10
    s.f.acik.clear()
    s.bot.st["setups"] = {f"k{i}": {"symbol": f"X{i}", "pay": 1.0, "tip": "ana", "kurgu": sade.KURGU, "setup": {"stage": sade.ACIK}} for i in range(9)}
    assert s.f._yer_var("AUSDT") == ""
    s.bot.st["setups"]["k9"] = {**s.bot.st["setups"]["k0"], "symbol": "Y", "pay": .8}
    assert "risk" in s.f._yer_var("AUSDT")


def test_cuzdan_yeri_ayri(s):
    """Z9: Karma'nın borsa yeri doluyken 0,618, 0,618'inki doluyken Karma emir verebilir."""
    s.bot.cuzdan.max_poz = 1
    s.bot.cuzdan.k["Z|kutu|1|1"] = {"sym": "ZUSDT", "adet": "0", "giris": 1, "stop": .9, "faz": "pozisyon", "up": True, "t": 0}
    s.coin("C1USDT")
    s.f._koy("AUSDT", True, dict(s_kur(s)), s.an)
    s.f._koy("C1USDT", True, dict(s_kur(s)), s.an)
    assert len(s.giris()) == 2


def s_kur(s):
    m = m5(s.c["AUSDT"], s.an)
    return fib.kurulumlar(m, m, saatler(T - 5 * H, 4), KUTU, s.an)[0]


def test_bildirim_siniri(s, monkeypatch):
    """Z10: günlük sınır dolunca emir açılır, bildirim gitmez."""
    monkeypatch.setattr(fib, "BILDIRIM", 2)
    s.coin("C1USDT", "C2USDT", "C3USDT")
    s.tara()
    assert len(s.giris()) == 4 and len(s.bot.tg.d) == 2 and sum(r["bildirildi"] for r in s.f.acik.values()) == 2


def test_hiz_siniri(s, monkeypatch):
    """Z11: sınırda takip durur, kayıt ve borsadaki stop kalır."""
    s.tara()

    def dur(*a):
        raise data.HizSiniri("dur")
    monkeypatch.setattr(data, "fetch_beri", dur)
    s.dakika(n=2)
    assert len(s.f.acik) == 1 and s.f.hata == 0 and [a for a in s.b.algolar.values() if a["durum"] == "NEW"]


def test_karma_onceliklidir(s):
    """Z12: coin doluysa kâğıt; Karma gelince bekleyen emir Demo'dan çekilir, kâğıtta sürer."""
    s.tara()
    s.f.yol_ver("AUSDT")
    assert s.giris()[0]["status"] == "CANCELED" and not s.rec["yer"] and not s.f.yerdekiler() and any("Demo hesabından çekildi" in m for m in s.bot.tg.s)
    s.tara(GIRIS - .5)
    assert s.rec["setup"]["stage"] == sade.ACIK
    s.f.acik.clear()
    s.f.st["biten"].clear()
    s.c["AUSDT"] = yol()
    s.bot.st["setups"]["k"] = {"symbol": "AUSDT", "pay": .25, "tip": "ana", "kurgu": sade.KURGU, "setup": {"stage": sade.ACIK, "extra": {}}}
    s.f._koy("AUSDT", True, s_kur(s), s.an)
    assert not s.rec["yer"] and len(s.giris()) == 1


def test_dolan_islem_karma_gelince_kalir(s):
    s.tara()
    s.dakika((101, 101, 99, 99.5))
    s.f.yol_ver("AUSDT")
    assert s.rec["yer"] and s.rec["setup"]["stage"] == sade.ACIK


# ---------------------------------------------------------------- F13
def bas(s, secim="al", no=1):
    s.bot.tg.secimler.append((no, secim, sade.now_ms()))


def test_secim_emre_dokunmaz(s):
    """Z17: Geç denilen emir de borsada kalır ve sonucu ayrı sayılır; son basılan geçerli."""
    s.tara()
    bas(s)
    bas(s, "gec")
    s.dakika()
    assert s.rec["secim"] == "gec" and s.giris()[0]["status"] == "NEW" and any("Emir yine açık" in m for m in s.bot.tg.s)
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5, 95, 95.2))
    assert s.f.islemler()[0]["secim"] == "gec" and "Geç dediklerin: 1 işlem" in fib.ozet(s.f.islemler())


def test_gec_secim(s):
    """Z15, Z18: fiyat değdikten sonra ya da bitmiş kurulumda basılan sayılmaz."""
    s.tara()
    s.dakika((101, 101, 99, 99.5))
    bas(s)
    s.dakika((99.5, 99.5, 99.5, 99.5))
    assert s.rec["secim"] is None and any("fiyat girişe gelmişti" in m for m in s.bot.tg.s)
    bas(s, no=99)
    s.f.secimler()
    assert "sayılmadı" in s.bot.tg.s[-1]


def test_gec_secim_ayni_dakika(s):
    """Z15: seçim alındı, ama fiyat daha önce başlayan mumda değmiş: dolumda geri alınır."""
    s.tara()
    s.dakika()
    s.rec["secim"], s.rec["secim_t"] = "al", s.an1 + 30_000
    s.dakika((101, 101, 99, 99.5))
    assert s.rec["secim"] is None and any("sonra geldi" in m for m in s.bot.tg.s)


def test_dugme_yolu(tmp_path, monkeypatch):
    """Z14, Z16: düğme yalnız sahibin sohbetinden ve bizim biçimimizde; sıraya yazılır, düğmeli mesaj yalnız sahibe gider."""
    monkeypatch.setattr(botmod, "OFFSET_FILE", tmp_path / "o.json")
    monkeypatch.setattr(botmod, "ABONE_FILE", tmp_path / "a.json")
    (tmp_path / "a.json").write_text(json.dumps([{"id": "9"}]))
    tg, giden = botmod.Telegram("1:x", ["5"]), []
    q = lambda i, cid, d: {"update_id": i, "callback_query": {"id": str(i), "data": d, "message": {"chat": {"id": cid}}}}      # noqa: E731

    def api(metod, **p):
        giden.append((metod, p))
        return {"ok": True, "result": [q(1, 5, "fib:al:7"), q(2, 9, "fib:al:7"), q(3, 5, "fib:sat:7"), q(4, 5, "fib:gec:8"), {"update_id": 5, "callback_query": {"id": "5"}}]} if metod == "getUpdates" else {"ok": True}
    monkeypatch.setattr(tg, "_api", api)
    tg.dinle()
    assert [x[:2] for x in tg.secimler] == [(7, "al"), (8, "gec")] and "callback_query" in giden[0][1]["allowed_updates"]
    assert sum(m == "answerCallbackQuery" for m, _ in giden) == 5 and json.loads((tmp_path / "o.json").read_text())["offset"] == 6
    tg.send_dugmeli("x", [[("Al", "fib:al:1")]])
    assert giden[-1][1]["chat_id"] == "5" and giden[-1][1]["reply_markup"]["inline_keyboard"][0][0] == {"text": "Al", "callback_data": "fib:al:1"} and tg.kuyruk == []
    p = botmod.Postaci(tg)
    p.send_dugmeli("y", [[("Al", "fib:al:2")]])
    p.is_.join()
    assert giden[-1][1]["text"] == "y" and p.secimler is tg.secimler


# ---------------------------------------------------------------- dayanıklılık
def test_yeniden_baslatma(s):
    """Z19, Z20: emir, seçim, sayaç ve takip yeri diskten sürer; ikinci emir gitmez."""
    s.tara()
    bas(s)
    s.dakika()
    st = json.loads(json.dumps(s.bot.st))
    s.ac(st)
    assert s.rec["secim"] == "al" and s.f.st["bildirim"] == 1 and len(s.f.acik) == 1
    s.tara()
    assert len(s.giris()) == 1
    s.dakika((101, 101, 99, 99.5))
    assert s.rec["setup"]["stage"] == sade.ACIK
    s.ac(json.loads(json.dumps(s.bot.st)), yeni=False)       # model değişti: dolmuş işlem sürer
    assert len(s.f.acik) == 1


def test_model_degisince_emir_silinir(s):
    s.tara()
    s.ac(json.loads(json.dumps(s.bot.st)), yeni=False)
    s.dakika()
    assert not s.f.acik and s.giris()[0]["status"] == "CANCELED"


def test_dogrulanamayan_emir(s):
    """Z5."""
    s.tara()
    s.f.yerles(s.an + H + M5)
    assert not s.f.acik and s.giris()[0]["status"] == "CANCELED"


def test_dosya_kilitli(s, monkeypatch):
    """Z21: yazılamayan sonuç silinmez, sonraki turda bir kez yazılır."""
    s.tara()
    asil = fib.Fib.dosya.fget
    monkeypatch.setattr(fib.Fib, "dosya", property(lambda f: s.yol))      # klasör açılamaz
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5, 95, 95.2))
    assert s.rec["setup"]["stage"] == "bitti"
    monkeypatch.setattr(fib.Fib, "dosya", property(asil))
    s.dakika(n=2)
    assert len(s.f.islemler()) == 1 and not s.f.acik


def test_hata_karmaya_gecmez(s, monkeypatch):
    """Z22."""
    monkeypatch.setattr(fib, "kurulumlar", lambda *a: 1 / 0)
    for _ in range(4):
        s.tara()
        s.f.takip()
    assert sum("3 turdur hata" in m for m in s.bot.tg.s) == 1


def test_borsa_almazsa_kagitta_surer(s):
    s.b.poz["AUSDT"] = 1.0                                    # elle açılmış pozisyon
    s.tara()
    assert not s.giris() and not s.rec["yer"] and any("zaten pozisyon" in m for m in s.bot.tg.s)


# ---------------------------------------------------------------- trend filtresi
def test_trend_ayari(monkeypatch):
    """Z26, Z27: boş ve bozuk değer kapalı; açılınca kural adı değişir, onay düşer."""
    monkeypatch.setenv("MODEL", "karma")
    for d, kural in ((None, "karma_2"), ("", "karma_2"), ("0", "karma_2"), ("evet", "karma_2"), ("1", "karma_1")):
        monkeypatch.delenv("TREND_FILTRE", raising=False) if d is None else monkeypatch.setenv("TREND_FILTRE", d)
        sade.model_kur()
        assert sade.KURGU == cuzdan.KURAL == kural and sade.YER["kutu"] == 10 and cuzdan.YER == "40"
    monkeypatch.setenv("CUZDAN_MOD", "gercek")
    monkeypatch.setenv("CUZDAN_ONAY", "karma_2")
    assert not cuzdan.Uygulayici(Tg(), {}).yeni_emir
    monkeypatch.setenv("MODEL", "kutu_13")
    sade.model_kur()
    assert sade.KURGU == "kutu_13"
    assert next(a for a in panel.ALANLAR if a[0] == "TREND_FILTRE")[3]["Kapalı"] == "0" == panel.VARSAYILAN["TREND_FILTRE"]


def dort(yon, n=300):
    d = 4 * H
    return [Candle(T - (n - i) * d, *[100 + yon * i * .1] * 4) for i in range(n)]


def test_trend_kapali(s, monkeypatch):
    """T2, Z28: kapalıyken ters işlem ve yeni coin geçer, etiketlenir; açıkken elenir; eksik veri iki halde de hata."""
    k = lambda **x: {"yon": -1, "t": T, "giris": 100., "stop": 103., "dip": 103., "ad": "durbun", "hacim": 2., "ic": "", "kurgu": "ana", "pay": .25, "yer_olcu": [], **x}      # noqa: E731
    s.bot.semboller = []
    m = {"x": dort(1)}
    monkeypatch.setattr(sade, "temel_mumlar", lambda *a: m["x"])
    a = k()
    assert s.bot.ele("AUSDT", a) == "" and a["trend"] == "ters" and "trende ters" in " ".join(a["olcu"])
    b = k(yon=1, stop=97., dip=97.)
    assert s.bot.ele("AUSDT", b) == "" and b["trend"] == "uygun"
    m["x"] = dort(1, 50)
    c = k()
    assert s.bot.ele("AUSDT", c) == "" and c["trend"] == "yeni"
    m["x"] = []
    with pytest.raises(RuntimeError):
        s.bot.ele("AUSDT", k())
    monkeypatch.setenv("TREND_FILTRE", "1")
    sade.model_kur()
    m["x"] = dort(1)
    assert "trendi ters" in s.bot.ele("AUSDT", k())
    m["x"] = dort(1, 50)
    assert "çok yeni" in s.bot.ele("AUSDT", k())


def test_filtreli_karsilastirma(s, monkeypatch):
    """T3-T4, Z29: ters işlem Karma'nın yerini doldursa da trend yönündeki aday filtreli kayda girer, borsaya gitmez."""
    k = lambda t, y=1: {"yon": y, "t": T, "giris": 101., "stop": 101. - 3 * y, "hedef": 8., "gun": 14, "dip": 98., "ad": "durbun", "hacim": 2., "ic": "", "kurgu": "ana", "pay": .25, "trend": t,      # noqa: E731
                        "tf": "4h", "kir": "1h", "alt": 100., "ust": 101., "ta": T}
    s.bot.golge = golge.Golge(s.bot)
    monkeypatch.setitem(sade.YER, "ana", 1)
    monkeypatch.setattr(sade.Bot, "ele", lambda *a: "")
    s.coin("C1USDT")
    assert s.bot._aday("AUSDT", k("ters", -1)) == "acildi" and s.bot._aday("C1USDT", k("uygun")) == "elendi"
    (g,) = s.bot.golge.acik.values()
    assert g["symbol"] == "C1USDT" and len(s.giris()) == 1 and [r["trend"] for r in s.bot.st["setups"].values()] == ["ters"]
    s.c["C1USDT"] = s.c["C1USDT"] + [97.0]
    s.an += M5
    s.bot.golge.bak("C1USDT", s.an)
    (x,) = s.bot.golge.islemler()
    assert (x["sonuc"], x["trend"]) == ("STOP", "uygun") and not s.bot.golge.acik and sade.islemler() == []
    m = s.bot.golge.satir([{"tip": "ana", "r": "2", "pay": "0.5", "trend": "ters"}, {"tip": "kutu", "r": "9", "pay": "1", "trend": ""}])
    assert "1 işlem, +1.00" in m and "filtre açık olsaydı: 1 işlem, -" in m


def test_elenen_aday_golgeye_girmez(s, monkeypatch):
    s.bot.golge = golge.Golge(s.bot)
    monkeypatch.setattr(sade.Bot, "ele", lambda b, sym, k: "stop çok yakın")
    s.bot._aday("AUSDT", {"kurgu": "ana", "tf": "4h", "ad": "durbun", "yon": 1, "t": T, "trend": "uygun"})
    assert not s.bot.golge.acik


def test_exe_modulleri():
    for f in (KOK / "EXE_OLUSTUR.bat", KOK.parent / ".github/workflows/durbun-exe.yml"):
        assert all(f"--hidden-import {m} " in f.read_text(encoding="utf-8", errors="replace") for m in ("fib", "golge", "kume"))




# ---------------------------------------------------------------- destek etiketi (D1-D4)
def test_destek_kurali():
    """Z34, Z35: kırılmamış, aynı yönde kutu sayılır; at nalının kendi engulf'u ve işlemin kendi kutusu sayılmaz."""
    x = np.array([[T + i * H, 100, 101, 99, 100] for i in range(50)], float)
    b = lambda ad, y=1, alt=99., ust=100., t=T + 5 * H, ms=4 * H: [t, y, alt, ust, ms, ad]      # noqa: E731
    d = lambda *k, y=1, kendi=None, x=x: kume.destek(np.array(k, float).reshape(-1, 6), x, y, 99.5, 101, kendi)      # noqa: E731
    assert d(b(3)) == "engulf" and d(b(1)) == "at nalı" and d(b(3), b(1, t=T + 9 * H)) == "engulf + at nalı"
    assert d(b(3), b(1)) == "at nalı"                                          # aynı mum
    assert d(b(3), b(1, ms=8 * H)) == "engulf + at nalı"                       # başka dilim
    assert d() == d(b(0)) == d(b(4)) == d(b(3, -1)) == d(b(3, alt=90., ust=99.)) == d(b(3), kendi=(4 * H, 99., 100.)) == "yok"
    kir = x.copy()
    kir[20, 4] = 98.9
    assert d(b(3), x=kir) == "yok" and d(b(3, t=T + 21 * H), x=kir) == "engulf"      # kırılma oluşumdan önceyse sayılmaz
    assert d(b(3, -1, 100., 102.), y=-1) == "engulf" and d(b(3, t=T - H)) == "yok"


def test_destek_gelecege_bakmaz(s, monkeypatch):
    """Z35: kapanmamış mum ve bayat veri; etiket gerçek mumlardan çıkar, bilinmiyorsa boştur."""
    r = np.random.default_rng(2)
    c = 100 + r.normal(0, .4, 2000 * 4).cumsum() * .3
    son = T // H * H
    m = {"15m": [Candle(son - (8000 - i) * 3 * M5, c[max(0, i - 1)], max(c[max(0, i - 1)], c[i]) + .05, min(c[max(0, i - 1)], c[i]) - .05, c[i], 1) for i in range(8000)]}
    m["1h"] = [Candle(q[0].time, q[0].open, max(z.high for z in q), min(z.low for z in q), q[-1].close, 4) for q in (m["15m"][i:i + 4] for i in range(0, 8000, 4))]
    monkeypatch.setattr(sade, "temel_mumlar", lambda sym, t, an: m[t])
    s.an = son
    e = c[-1]
    ilk = {(y, w): s.bot.destek("AUSDT", y, e - w, e + w) for y in (1, -1) for w in (.1, 5)}
    assert set(ilk.values()) <= {"engulf", "at nalı", "engulf + at nalı", "yok"} and "engulf" in ilk[1, 5] + ilk[-1, 5]
    for t, adim in (("15m", 3 * M5), ("1h", H)):
        m[t] = m[t] + [Candle(son, e, 1e6, 1, 1, 1)]           # henüz kapanmadı
    assert ilk == {(y, w): s.bot.destek("AUSDT", y, e - w, e + w) for y in (1, -1) for w in (.1, 5)}
    m["15m"] = m["15m"][:-9]
    assert s.bot.destek("AUSDT", 1, e - 5, e + 5) == ""


def test_destek_islemi_etkilemez(s, monkeypatch):
    """D2, Z32: etiket mesajda ve dosyada; hesaplanamazsa emir yine borsada, satır etiketsiz."""
    sira = []
    asil = s.bot.cuzdan.emir_ver
    monkeypatch.setattr(s.bot.cuzdan, "emir_ver", lambda *a: (sira.append("emir"), asil(*a))[1])
    monkeypatch.setattr(kume, "seri", lambda *a: (np.ones((1, 5)), None))
    monkeypatch.setattr(kume, "destek", lambda *a: (sira.append("etiket"), "engulf")[1])
    s.tara()
    assert sira == ["emir", "etiket"] and s.rec["destek"] == "engulf" and any("Destek (4 saat ve üstü): <b>engulf</b>" in m for m in s.bot.tg.s)
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5 + .55 * (GIRIS - STOP), 99.2, 100), (100, 100, 95, 95.2))
    (x,) = s.f.islemler()
    assert x["destek"] == "engulf" and "Desteğe göre, hacmi güçlü: engulf: 1 işlem" in s.f.satir()


def test_destek_hesaplanamazsa(s, monkeypatch):
    monkeypatch.setattr(kume, "seri", lambda *a: 1 / 0)
    s.tara()
    assert len(s.giris()) == 1 and s.rec["destek"] == "" and not any("Destek (" in m for m in s.bot.tg.s) and not s.f.hatali


def test_eski_model_destegi(s, monkeypatch):
    """D1-D2: aralık ChoCh dibi ile giriş; işlemin kendi kutusu verilir; günlük özette ayrı sayılır."""
    al = []
    monkeypatch.setattr(sade.Bot, "ele", lambda *a: "")
    monkeypatch.setattr(sade.Bot, "destek", lambda b, *a: (al.append(a), "at nalı")[1])
    k = {"yon": 1, "t": T, "giris": 101., "stop": 97., "hedef": 8., "gun": 14, "dip": 98., "ad": "durbun", "hacim": 2., "ic": "", "kurgu": "ana", "pay": .25, "trend": "uygun",
         "giris_t": s.an, "tf": "4h", "kir": "1h", "alt": 100., "ust": 101., "ta": T}
    assert s.bot._aday("AUSDT", k) == "acildi" and al == [("AUSDT", 1, 98., 101., (4 * H, 100., 101.))]
    (key, rec), = s.bot.st["setups"].items()
    rec["setup"]["sonuc"] = "STOP"
    assert any("Destek (4 saat ve üstü): <b>at nalı</b>" in m for m in s.bot.tg.m) and dict(zip(sade.ALANLAR, s.bot._satir(key, rec)))["destek"] == "at nalı"
    x = lambda d, r: {"destek": d, "r": r, "pay": "0.5", "tip": "ana"}      # noqa: E731
    assert sade.destek_ozet([x("engulf", "2"), x("yok", "-1"), x("", "9"), {"r": "9", "pay": "1"}]) == "engulf: 1 işlem, kârda %100, +1.00 · desteksiz: 1 işlem, kârda %0, -0.50"


def test_yeni_sutun_sayaci_sifirlamaz(s):
    """D3, Z33: önceki sürümün dosyası yerinde kalır; başka başlığa dokunulmaz; 0,618 dosyası da taşınır."""
    satir = "A,UP,,1,1,1,1,STOP,-1,01.01.2027 10:00,1d,durbun,ana,k," + sade.KURGU + ",0.5,uygun"
    sade.ISLEM.write_text(",".join(sade.ALANLAR[:-1]) + "\n" + satir + "\n", encoding="utf-8")
    assert sade.sonuc_arsivle() == "" and not list(s.yol.glob("*_eski_*")) and not list(s.yol.glob("*.tmp"))
    (x,) = sade.islemler()
    assert (x["key"], x["trend"], x["destek"]) == ("k", "uygun", "") and sade.ISLEM.read_text(encoding="utf-8").splitlines()[0] == ",".join(sade.ALANLAR)
    once = sade.ISLEM.read_bytes()
    assert sade.sonuc_arsivle() == "" and sade.ISLEM.read_bytes() == once
    baska = s.yol / "x.csv"
    baska.write_text("a,b\n1,2\n", encoding="utf-8")
    sade.sutun_ekle(baska, sade.ALANLAR)
    assert baska.read_text(encoding="utf-8") == "a,b\n1,2\n"
    s.f.dosya.write_text(",".join(fib.ALANLAR[:-1]) + "\n" + ",".join(["A"] + ["1"] * 15 + [fib.KURGU, "0.4"]) + "\n", encoding="utf-8")
    s.tara()
    s.dakika((101, 101, 99, 99.5), (99.5, 99.5, 95, 95.2))
    a, b = s.f.islemler()
    assert a["r_yarim"] == "0.4" and a["destek"] == "" and b["sonuc"] == "STOP" and b["destek"] in ("", "yok")
