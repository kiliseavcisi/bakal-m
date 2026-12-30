"""KUTUDAN_KUTUYA.md: asıl model (M1-M12) ve hata kataloğu (Y1-Y26). Ağ kullanılmaz."""
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "tests"), str(KOK / "arastirma")]
import cuzdan  # noqa: E402
import data  # noqa: E402
import kume  # noqa: E402
import panel  # noqa: E402
import sade  # noqa: E402
import web_yayin  # noqa: E402
from pattern import Candle  # noqa: E402
from test_cuzdan import SahteBorsa  # noqa: E402
from test_sade import Tg  # noqa: E402

H, G, DK, M5, M15 = 3_600_000, 86_400_000, 60_000, 300_000, 900_000
T = 1_766_016_000_000 // G * G
# (bilindiği an, yön, alt, üst, dilim, ad): paylaşılan işlemin dizilimi, long 102, stop 95'in arkası
UC = np.array([[T - 9 * H, 1, 95, 100, 2 * H, 4], [T - 8 * H, 1, 96, 101, 4 * H, 2], [T - 7 * H, 1, 96.5, 101.5, 8 * H, 3], [T - 6 * H, 1, 97, 102, 12 * H, 3]], float)
KARSI = np.array([[T - 20 * H, -1, 120, 125, G, 3], [T - 30 * H, -1, 140, 145, 12 * H, 3], [T - 40 * H, -1, 160, 165, G, 3]], float)
KUTU = np.vstack([UC, KARSI])
UP = 1, T - 5 * H, 96.0
STOP = 95 * .999


def tek(k, T, fiyat, kirilim, degdi=None):
    """12 saat ölçeğinin kurulumu (paylaşılan işlemin ölçeği)."""
    return next(iter(kume.planlar(k, T, fiyat, kirilim, [12 * H], degdi)), None)


def ters(k):
    return np.c_[k[:, 0], -k[:, 1], 200 - k[:, 3], 200 - k[:, 2], k[:, 4:]]


def m1(*f, bas=T, adim=DK):
    return [Candle(bas + i * adim, *x) for i, x in enumerate(f)]


# ---------------------------------------------------------------- M4-M6
def test_kurulum_ve_ayna():
    z = tek(KUTU, T, 105, UP)
    assert (z["y"], z["e"], z["n"]) == (1, 102, 4) and z["stop"] == pytest.approx(STOP) and z["karsi"][0][:2] == [120, 125] and [b[0] for b in z["karsi"]] == [120, 140, 160]
    assert z["e"] * (1 + z["u"] * z["hd"]) == pytest.approx(120)
    s = tek(ters(KUTU), T, 95, (-1, UP[1], 104.0))
    assert (s["y"], s["e"], s["karsi"][0][:2]) == (-1, 98, [75, 80]) and s["stop"] == pytest.approx(105 * 1.001)
    assert tek(UC, T, 105, UP) is None                             # karşı kutu yok
    assert tek(KUTU[1:], T, 105, UP) is None                       # üç dilim


def olcekli(k, kat):
    """Aynı dizilim, bütün dilimler `kat` kadar küçük."""
    k = k.copy()
    k[:, 4] *= kat
    return k


def test_butun_dilimler():
    """M3, M5: 15 dakikadan 2 haftaya; ETH dizilimi her ölçekte aranır, büyük ölçek önce."""
    d = sorted(sade.K_DILIM)
    assert d[0] == 15 * DK and d[-1] == 14 * G and len(d) == 15 and [sade.dilim_ad(x) for x in d][:5] == ["15dk", "30dk", "45dk", "1s", "2s"]
    assert min(sade.K_OLCEK) == 2 * H and max(sade.K_OLCEK) == 14 * G and sade.K_OLCEK == sorted(sade.K_OLCEK, reverse=True)
    assert [z["S"] for z in kume.planlar(olcekli(KUTU, 1 / 4), T, 105, UP, sade.K_OLCEK)] == [3 * H]      # 30dk, 1s, 2s, 3s
    kucuk = olcekli(KUTU, 1 / 8)
    ust = kucuk.copy()
    ust[:4, 2:4] += 2                                                                     # küçük ölçek fiyata daha yakın
    z = kume.planlar(np.vstack([KUTU, ust[:4]]), T, 105, UP, [12 * H, 1.5 * H])
    assert [(q["S"], q["e"]) for q in z] == [(12 * H, 102), (1.5 * H, 104)]
    assert not kume.planlar(olcekli(KUTU, 7), T, 105, (1, T, 96.0), [12 * H])                   # dizilim ölçeğin dışında


def test_bant():
    E, D, DE = 3, 2, 4
    b = lambda S, *x: kume.bant(np.array([q[0] for q in x], float) * H, np.array([q[1] for q in x]), S * H)      # noqa: E731
    assert b(12, (12, E), (8, E), (4, D), (2, DE)) and b(12, (8, E), (6, D), (4, D), (3, D))
    assert not b(12, (12, E), (8, E), (6, D), (6, DE))                                    # küçükte doji yok
    assert not b(12, (12, D), (8, D), (6, E), (4, D))                                     # büyükte engulf yok
    assert not b(12, (12, E), (11, E), (10, E), (4, D))                                   # neredeyse aynı dilimler ayrı sayılmaz


def test_oku_dilimler_olcumle_ayni():
    """Yeni dilimlerin kutuları eski okuyucuyla aynı; haftalık mum pazartesi başlar."""
    rg = np.random.default_rng(2)
    c = 100 * np.exp(np.cumsum(rg.normal(0, .01, 2900)))
    a = np.c_[T - (2900 - np.arange(2900)) * H, np.r_[100, c[:-1]], np.maximum(np.r_[100, c[:-1]], c) * 1.002, np.minimum(np.r_[100, c[:-1]], c) * .998, c]
    eski, yeni = kume.kutular(a, T), np.vstack([kume.oku(a, ms, T) for ms in kume.DILIMLER.values()])
    assert np.array_equal(eski, yeni) and len(yeni) > 50
    hf = kume.oku(a, 7 * G, T, 4 * G)
    assert len(hf) and all((t - 4 * G) % (7 * G) == 0 for t in hf[:, 0])
    h = np.array([[(x.time, x.open, x.high, x.low, x.close)][0] for x in sade.birlestir([Candle(int(r[0]), *map(float, r[1:])) for r in a], "3d", T)], float)
    assert set(kume.oku(a, 3 * G, T, sade.KAYMA["3d"])[:, 0]) <= set(h[:, 0] + 3 * G)


def saat1(guc=4.0, hacim=300.0, pay=.6, y=1, an=T - 8 * H, n=800):
    """Sakin 1s mumlar (ATR 1, hacim 100), `an`da açılan mum güçlü."""
    t = T - H * np.arange(n, 0, -1)
    s = np.c_[t, np.full(n, 100.), np.full(n, 100.5), np.full(n, 99.5), np.full(n, 100.), np.full(n, 100.), np.full(n, 50.)]
    i = int(np.searchsorted(t, an))
    s[i, 2 if y > 0 else 3] = s[i, 4] = 100 + y * guc
    s[i, 5:] = hacim, hacim * (pay if y > 0 else 1 - pay)
    return s


def eth(s, k=KUTU, kir=UP, fiyat=105, S=(12 * H,)):
    return kume.planlar(k, T, fiyat, kir, list(S), None, s)


def test_guclu_cikis():
    """M5b: ETH'deki gibi güçlü çıkış şart; zayıf, geç ya da bilinmeyen değer emir verdirmez."""
    z = eth(saat1())[0]
    assert z["e"] == 102 and z["guc"] == pytest.approx((4, 3, .6, T - 8 * H))
    assert eth(saat1(y=-1), ters(KUTU), (-1, UP[1], 104.0), 95)[0]["guc"][2] == pytest.approx(.6)
    for bozuk in (saat1(guc=1.9), saat1(hacim=190), saat1(pay=.53), saat1(y=-1), saat1(an=T - 2 * H), saat1(an=T - 40 * H), saat1(n=300)):
        assert eth(bozuk) == []
    b = saat1()
    b[:, 6] = -1                                                   # alıcı payı bilinmiyor
    assert eth(b) == []
    b[:, 6] = b[:, 5] * 3                                          # fiyatla çarpılmış pay
    assert eth(b) == [] and eth(np.zeros((0, 7))) == []


def test_kok_kutuda():
    """M5b: yapıyı kıran hareket bu kutudan başlamadıysa girilmez; bütün dilimler modelinde aranmaz."""
    assert eth(saat1(), kir=(1, UP[1], 103.0)) == [] and eth(saat1(), kir=(1, UP[1], 90.0)) == [] and tek(KUTU, T, 105, (1, UP[1], 90.0))
    a = yuru(3)
    y, an, kok = kume.choch(a)
    j = int(np.searchsorted(a[:, 0], an - M15))
    assert kok in (a[:j + 1, 3] if y > 0 else a[:j + 1, 2]) and y * (a[j, 4] - kok) > 0


def test_kok_ve_guc_olcumle_ayni():
    """Canlı kod ile ölçüm kodu (neden25, model24) aynı kökü ve gücü bulur."""
    N = pytest.importorskip("neden25")
    for i in range(8):
        a = yuru(i)
        assert kume.choch(a)[2] == pytest.approx(N.kokler(a[:, 2], a[:, 3], a[:, 4], 9)[-1])
    rg = np.random.default_rng(5)
    a = yuru(1, 900)
    a[:, 0] = T - H * np.arange(900, 0, -1)
    v = rg.uniform(10, 100, 900)
    s = np.c_[a[:, :5], v, v * rg.uniform(.3, .7, 900)]
    for y in (1, -1):
        for en, P in ((T - 60 * H, T), (T - 90 * H, T - 20 * H)):
            assert kume.ayrilis(s, en, P, y) == pytest.approx(tuple(N.ayrilis(s[:, 0].astype(np.int64), *s[:, 1:].T.copy(), en, P, y)))


def test_choch_sarti():
    assert tek(KUTU, T, 105, (0, 0, 0.0)) is None and tek(KUTU, T, 105, (-1, T, 0.0)) is None
    assert tek(KUTU, T, 105, (1, T - 60 * H, 96.0)) is None              # kırılım kutulardan eski


def test_hedef_emir_aninda():
    """Emir anından sonra oluşan karşı kutu hedefi değiştirmez; öncesinde bilinen değiştirir."""
    yeni = np.array([[UP[1] + H, -1, 108, 110, 2 * H, 3]], float)
    assert tek(np.vstack([KUTU, yeni]), T, 105, UP)["karsi"][0][0] == 120
    yeni[0, 0] = UP[1] - H
    assert tek(np.vstack([KUTU, yeni]), T, 105, UP)["karsi"][0][0] == 108
    degdi = np.r_[np.zeros(len(KUTU), bool), True]
    assert tek(np.vstack([KUTU, yeni]), T, 105, UP, degdi)["karsi"][0][0] == 120
    gec = KUTU.copy()
    gec[3, 0] = T + 1
    assert tek(gec, T, 105, UP) is None                            # daha bilinmeyen kutu


def test_yakin_hedef_atlanir():
    yakin = np.array([[T - 20 * H, -1, 102.3, 103, 2 * H, 3]], float)
    assert tek(np.vstack([KUTU, yakin]), T, 105, UP)["karsi"][0][0] == 120
    yakin[0, 2:4] = 102.5, 103
    assert tek(np.vstack([KUTU, yakin]), T, 105, UP)["karsi"][0][0] == 102.5


def yuru(tohum, n=1000):
    rg = np.random.default_rng(tohum)
    c = 100 * np.exp(np.cumsum(rg.normal(0, .004, n)))
    o = np.r_[100, c[:-1]]
    return np.c_[T - (n - np.arange(n)) * M15, o, np.maximum(o, c) * 1.001, np.minimum(o, c) * .999, c]


def elle(a, pv=9):
    """M4'ün düz yazılmış hali."""
    h, l, c, y, an, tp, tb = a[:, 2], a[:, 3], a[:, 4], 0, 0, np.inf, -np.inf      # noqa: E741
    for j in range(len(a)):
        k = j - pv
        if k >= pv:
            if h[k] >= max(h[k - pv:k]) and h[k] > max(h[k + 1:j + 1]):
                tp = h[k]
            if l[k] <= min(l[k - pv:k]) and l[k] < min(l[k + 1:j + 1]):
                tb = l[k]
        if c[j] > tp:
            y, an, tp = 1, int(a[j, 0]) + M15, np.inf
        elif c[j] < tb:
            y, an, tb = -1, int(a[j, 0]) + M15, -np.inf
    return y, an


def test_choch_olcumle_ayni():
    yon = [kume.choch(yuru(i))[:2] for i in range(20)]
    assert yon == [elle(yuru(i)) for i in range(20)] and {y for y, _ in yon} == {1, -1}


def test_choch_gelecegi_gormez():
    a = yuru(5)
    for n in range(300, 1000, 53):
        y, an, _ = kume.choch(a[:n])
        assert an <= a[n - 1, 0] + M15 and (y, an) == elle(a[:n])
    assert kume.choch(a[:10]) == (0, 0, 0.0)


# ---------------------------------------------------------------- M9-M12
def kayit(stage=sade.EMIR, y=1):
    z = tek(KUTU if y > 0 else ters(KUTU), T, 105 if y > 0 else 95, (y, UP[1], 96.0 if y > 0 else 104.0))
    ex = {"gun": 30, "paylar": [.5, .5], "girise": True, "surer": True, "tp_n": 0, "iz_n": 0, "kondu": T}
    sade.Bot._hedef_yaz(ex, z)
    s = {"direction": "UP" if y > 0 else "DOWN", "stage": sade.EMIR, "H": z["e"], "stop": z["stop"], "entry": z["e"], "entry_time": 0, "exit_time": 0, "r": 0., "son": T, "extra": ex}
    if stage == sade.ACIK:
        sade.emir_doldu(s, T)
    return s


def test_dolum():
    s = kayit()
    assert sade.emir_ilerlet(s, m1((105, 106, 101.98, 103)), DK) == [] and s["extra"]["degdi"] == T            # değdi ama %0,05 geçmedi
    assert sade.emir_ilerlet(s, m1((103, 104, 101.9, 103), bas=T + DK), DK) == [("doldu",)] and s["stage"] == sade.ACIK and s["entry_time"] == T + DK
    s = kayit()
    sade.emir_ilerlet(s, m1((105, 106, 101.98, 103)), DK)
    assert sade.emir_ilerlet(s, m1((103, 109.5, 103, 109), bas=T + DK), DK)[0][0] == "düştü"                      # 1R kaçtı
    s = kayit()
    sade.emir_ilerlet(s, m1((105, 106, 101.98, 103)), DK)
    assert sade.emir_ilerlet(s, m1((103, 104, 103, 103), bas=T + 4 * H), DK)[0][0] == "düştü"
    s = kayit()
    assert sade.emir_ilerlet(s, m1((105, 130, 104, 129)), DK) == []                                               # değmeden uzaklaşan emre tarama bakar


def test_dolum_mumunda_hedef_yok():
    s, m = kayit(), m1((121, 122, 101, 103), (103, 104, 102, 103))
    assert sade.emir_ilerlet(s, m, DK) == [("doldu",)] and sade.ilerlet(s, m, DK) == [] and s["extra"]["tp_n"] == 0
    s, m = kayit(), m1((103, 122, 94, 100))
    sade.emir_ilerlet(s, m, DK)
    assert sade.ilerlet(s, m, DK) == [("bitti",)] and s["sonuc"] == "STOP" and s["r"] == pytest.approx(-1 - .0015 * 102 / (102 - STOP), abs=1e-3)


def test_yarisi_satilir():
    s = kayit(sade.ACIK)
    olay = sade.ilerlet(s, m1((103, 104, 102.5, 103), (118, 121, 117, 119), (119, 119, 101.9, 102)), DK)
    assert olay == [("tp", 1), ("bitti",)] and s["sonuc"] == "TP1+GİRİŞ"
    assert s["r"] == pytest.approx(.5 * 18 / (102 - STOP) - .0015 * 102 / (102 - STOP), abs=2e-3)


@pytest.mark.parametrize("y", (1, -1))
def test_devam_stop_kutuya(y):
    """Karşı kutu 15m kapanışla kırılınca stop arkasına geçer, sonrakinde yine; hiç geri gitmez."""
    ay = lambda *f: f if y > 0 else (200 - f[0], 200 - f[2], 200 - f[1], 200 - f[3])      # noqa: E731
    yer = lambda x: x * .999 if y > 0 else (200 - x) * 1.001      # noqa: E731
    s = kayit(sade.ACIK, y)
    m = m1(ay(103, 104, 102.5, 103), ay(118, 126, 117, 126), ay(126, 146, 125, 146), ay(146, 147, 141, 142), adim=M15)
    assert sade.ilerlet(s, m[:2], M15) == [("tp", 1), ("kutu",)] and s["extra"]["iz"] == pytest.approx(yer(120)) and sade.simdiki_stop(s) == s["extra"]["iz"]
    assert sade.ilerlet(s, m[2:], M15) == [("kutu",)] and s["extra"]["iz"] == pytest.approx(yer(140)) and s["extra"]["iz_n"] == 2
    assert sade.ilerlet(s, m1(ay(142, 142, 130, 131), bas=T + 4 * M15, adim=M15), M15) == [("bitti",)] and s["sonuc"] == "TP1+KUTU"
    risk = abs(s["H"] - s["stop"])
    fon = .0003 * 5 / 96 if y > 0 else 0
    assert s["r"] == pytest.approx(.5 * 18 / risk + .5 * abs(yer(140) - s["H"]) / risk - (.0015 + fon) * s["H"] / risk, abs=1e-3)


def test_igne_stopu_tasimaz():
    s = kayit(sade.ACIK)
    sade.ilerlet(s, m1((103, 104, 102.5, 103), (118, 130, 117, 124.9), adim=M15), M15)
    assert s["extra"]["tp_n"] == 1 and not s["extra"].get("iz")
    s = kayit(sade.ACIK)                                                    # 1m mumda yalnız 15 dakikanın sonundaki kapanış
    sade.ilerlet(s, m1(*[(126, 127, 125.5, 126)] * 14), DK)
    assert not s["extra"].get("iz")
    sade.ilerlet(s, m1((126, 127, 125.5, 126), bas=T + 14 * DK), DK)
    assert s["extra"]["iz_n"] == 1


def test_eski_islem_surer():
    s = {"direction": "UP", "stage": sade.ACIK, "H": 100., "stop": 90., "entry_time": T, "son": T, "extra": {"tps_r": [1, 8], "paylar": [.25, .75], "girise": True, "tp_n": 0, "gun": 14}}
    assert sade.ilerlet(s, m1((100, 111, 100, 110), (110, 181, 109, 180)), DK) == [("tp", 1), ("tp", 2), ("bitti",)] and s["sonuc"] == "HEDEF"


# ---------------------------------------------------------------- bot: M7-M8
class Sahne:
    """Tek coinlik bot: kutular ve kırılım elle verilir, mumlar sahte, cüzdan sahte Demo."""
    def __init__(self, mp, yol):
        self.an, self.fiyat, self.k, self.kirilim, self.m1, self.bozuk = T, 104.5, KUTU, UP, [], False
        self.b = SahteBorsa()
        self.b._bilgi["AUSDT"] = dict(self.b._bilgi["ETHUSDT"])
        self.mp, self.yol = mp, yol
        self.ac()

    def ac(self, st=None):
        self.bot = sade.Bot(sade.Ayar(), Tg(), st or sade.durum_oku()[0])
        self.bot.semboller, self.bot.sembol_t = ["AUSDT"], time.time()
        self.bot.cuzdan = cuzdan.Uygulayici(self.bot.tg, self.bot.st, borsa=self.b)
        return self.bot

    def mum(self, sym, t, an):
        if self.bozuk:
            raise RuntimeError("mum yok")
        ms = data.INTERVAL_MS[t]
        return [Candle(an // ms * ms - (i + 1) * ms, *[self.fiyat] * 4) for i in range(200)][::-1]

    def tur(self, dk=5, *f):
        """dk dakika geçer (f: son dakikanın 1m mumu), sonra takip + tarama + cüzdan."""
        self.an += dk * DK
        self.m1 = [Candle(self.an - DK, *(f or [self.fiyat] * 4))]
        if f:
            self.fiyat = f[3]
        self.bot.takip()
        self.bot.tara()
        self.bot.cuzdan.tick(self.bot.st["setups"])

    @property
    def rec(self):
        (r,) = self.bot.st["setups"].values()
        return r

    def giris(self):
        return [e for e in self.b.emirler.values() if not e["reduce"]]

    def stoplar(self):
        return [a["tetik"] for a in self.b.algolar.values() if a["durum"] == "NEW"]


@pytest.fixture
def s(tmp_path, monkeypatch):
    for ad in ("TOP_N", "KASA", "RISK_YUZDE", "CUZDAN_TOPLAM", "CUZDAN_ACIK", "CUZDAN_YER", "CUZDAN_EN_COK", "CUZDAN_GUNLUK_ZARAR", "CUZDAN_KALDIRAC", "CUZDAN_ONAY"):
        monkeypatch.delenv(ad, raising=False)
    for ad, v in (("GRAFIK", "0"), ("CUZDAN_MOD", "demo"), ("CUZDAN_RISK", "1")):
        monkeypatch.setenv(ad, v)
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    monkeypatch.setattr(cuzdan, "ACIL_DOSYA", tmp_path / "acil.json")
    monkeypatch.setattr(cuzdan, "DOLUM_DOSYA", tmp_path / "dolum.csv")
    monkeypatch.setattr(cuzdan.Uygulayici, "yok_sn", 0)
    x = Sahne(monkeypatch, tmp_path)
    monkeypatch.setattr(sade, "now_ms", lambda: x.an + 3000)
    monkeypatch.setattr(cuzdan, "_simdi_ms", lambda: x.an + 3000)
    monkeypatch.setattr(sade, "temel_mumlar", x.mum)
    monkeypatch.setattr(kume, "seri", lambda *a: (None, None))
    monkeypatch.setattr(kume, "oku", lambda *a: np.zeros((0, 6)))
    monkeypatch.setattr(kume, "tazeler", lambda *a: x.k)
    monkeypatch.setattr(kume, "choch", lambda *a: x.kirilim)
    monkeypatch.setattr(data, "son_fiyat", lambda sym: x.fiyat)
    monkeypatch.setattr(data, "fetch_beri", lambda sym, tf, bas: [m for m in x.m1 if m.time >= bas])
    return x


def test_limit_emir_konur(s):
    s.tur()
    (e,) = s.giris()
    assert (e["side"], e["fiyat"], e["status"]) == ("BUY", 102, "NEW") and s.stoplar() == [pytest.approx(STOP, abs=.01)]
    assert float(e["adet"]) == pytest.approx(1000 * .01 * .25 / (102 - STOP), rel=.01)          # risk: kasanın %0,25'i
    assert s.rec["setup"]["stage"] == sade.EMIR and s.rec["kurgu"] == "kutudan_2"
    s.tur()
    assert len(s.giris()) == 1                                                              # ikinci emir yok


def test_uzaklasinca_silinir(s):
    s.fiyat = 112
    s.tur()
    assert not s.giris() and s.bot.st["izlenen"][0][7] == "limit"                          # 1,4R uzak: izlenir
    s.fiyat = 105
    s.tur()
    s.fiyat = 112
    s.tur()
    assert [e["status"] for e in s.giris()] == ["NEW"]                                      # 2R'ye kadar durur
    s.fiyat = 118
    s.tur()
    assert [e["status"] for e in s.giris()] == ["CANCELED"] and s.stoplar() == [] and not s.bot.st["setups"]
    s.fiyat = 105
    s.tur()
    assert [e["status"] for e in s.giris()] == ["CANCELED", "NEW"] and len({e["cid"] for e in s.giris()}) == 2


@pytest.mark.parametrize("bozan", ("choch", "kutu"))
def test_kurulum_bozulunca_silinir(s, bozan):
    s.tur()
    if bozan == "choch":
        s.kirilim = -1, T, 104.0
    else:
        s.k = KUTU[1:]
    s.tur(15)
    assert not s.bot.st["setups"] and s.giris()[0]["status"] == "CANCELED" and any("silindi" in m for m in s.bot.tg.m)


def test_buyuk_olcek_yerine_gecer(s):
    """Küçük dilimin bekleyen emri, aynı coinde büyük dilimin kurulumu gelince ona bırakır."""
    s.k = np.vstack([olcekli(UC, 1 / 4), KARSI])
    s.tur()
    assert s.rec["htf"] == "3h" and s.giris()[0]["status"] == "NEW"
    s.k = np.vstack([s.k, UC - [0, 0, .5, .5, 0, 0]])
    s.tur(15)
    assert [(e["status"], e["fiyat"]) for e in s.giris()] == [("CANCELED", 102), ("NEW", 102)] and s.rec["setup"]["stop"] == pytest.approx(94.5 * .999)


def test_hedef_guncellenir(s):
    s.tur()
    s.k = np.vstack([UC, KARSI[1:]])
    s.tur(15)
    assert s.rec["setup"]["extra"]["tps"] == [140] and next(iter(s.bot.cuzdan.k.values()))["tps"] == [140] and len(s.giris()) == 1


def test_fiyat_gecmisse_emir_yok(s):
    s.mp.setattr(data, "son_fiyat", lambda sym: 101.9)
    s.tur()
    assert not s.giris() and not s.bot.st["setups"]


def test_yer_ve_risk(s):
    dolu = {f"k{i}": {"symbol": f"X{i}", "pay": .25, "kurgu": sade.KURGU, "tip": "kutu", "setup": {"stage": sade.ACIK, "son": s.an + G, "extra": {}, "direction": "UP"}} for i in range(30)}
    s.bot.st["setups"].update(dolu)
    s.tur()
    s.tur()
    assert not s.giris() and [e[6] for e in s.bot.st["elenen"]] == ["yer yok (30 emir ve işlem açık)"]
    s.bot.st["setups"] = {k: {**v, "pay": 1.0} for k, v in list(dolu.items())[:10]}
    s.bot.st["gorulen"] = {}
    s.tur()
    assert not s.giris() and "risk" in s.bot.st["elenen"][-1][6]


def test_bayat_mumda_emir_yok(s):
    s.bozuk = True
    s.tur()
    assert not s.giris() and s.bot.kalan == ["AUSDT"]


def test_dogrulanamayan_emir_silinir(s):
    s.tur()
    s.bozuk = True
    s.tur(55)
    assert len(s.bot.st["setups"]) == 1
    s.tur(10)
    assert not s.bot.st["setups"] and s.giris()[0]["status"] == "CANCELED"


def test_degen_emir_durur(s):
    """Fiyat değince kutu taze sayılmaz; bekleyen emri tarama silmez."""
    s.tur()
    s.k = KARSI
    s.tur(15, 103, 103, 101.99, 102.5)
    assert s.rec["setup"]["stage"] == sade.EMIR and s.giris()[0]["status"] == "NEW"
    s.tur(5, 102.5, 102.6, 101.9, 102.2)
    assert s.rec["setup"]["stage"] == sade.ACIK


def dolu(s):
    s.tur()
    s.b.doldur(1)
    s.tur(5, 102.5, 102.6, 101.9, 102.2)
    assert s.rec["setup"]["stage"] == sade.ACIK
    return next(iter(s.bot.cuzdan.k.values()))


def test_borsa_once_dolarsa(s):
    s.tur()
    s.b.doldur(1)
    s.bot.cuzdan.tick(s.bot.st["setups"])
    s.tur(1, 103, 103, 102.1, 102.5)                                         # kâğıtta %0,05 geçilmedi
    assert s.rec["setup"]["stage"] == sade.ACIK and any("doldu" in m for m in s.bot.tg.m)


def test_borsa_dolmazsa(s):
    s.tur()
    s.tur(5, 102.5, 102.6, 101.9, 102.2)
    assert s.rec["setup"]["stage"] == sade.ACIK and s.giris()[0]["status"] == "NEW"
    s.tur(20, 102.5, 102.6, 102.4, 102.5)
    assert s.giris()[0]["status"] == "CANCELED"


def test_silinirken_dolan_emir(s):
    s.tur()
    s.b.doldur(1)                                                            # bot daha görmedi
    s.kirilim = -1, T, 104.0
    s.tur(15)
    assert s.b.poz["AUSDT"] > 0 and len(s.bot.st["setups"]) == 1 and len(s.stoplar()) == 1
    s.tur(1)
    assert s.rec["setup"]["stage"] == sade.ACIK and "sil" not in s.rec["setup"]["extra"] and s.b.poz["AUSDT"] > 0


def test_borsa_stopu_kutuya(s):
    k = dolu(s)
    (tp,) = [e for e in s.b.emirler.values() if e["reduce"]]
    assert tp["fiyat"] == 120 and tp["adet"] == pytest.approx(Decimal(k["adet"]) / 2, abs=Decimal("0.001"))
    s.tur(5, 118, 121, 118, 121)
    assert s.stoplar() == [102]
    s.an += 10 * DK                                                         # sonraki mum 15 dakikanın sonunda kapanır
    s.tur(5, 121, 126, 121, 126)
    assert s.stoplar() == [pytest.approx(120 * .999, abs=.01)] and any("kırıldı" in m for m in s.bot.tg.m)
    s.tur(15, 126, 146, 126, 146)
    assert s.stoplar() == [pytest.approx(140 * .999, abs=.01)]
    s.b.poz["AUSDT"] = 0.0
    s.tur(5, 146, 146, 139, 139)
    assert not s.bot.st["setups"] and s.stoplar() == [] and sade.islemler()[0]["sonuc"] == "TP1+KUTU" and float(sade.islemler()[0]["r"]) > 3


def kir(s):
    s.tur(5, 118, 121, 118, 121)
    s.an += 10 * DK                                                         # sonraki mum 15 dakikanın sonunda kapanır


def test_kutu_stopu_konamazsa(s):
    k = dolu(s)
    kir(s)
    asil, dene = s.b.stop, []

    def bozuk(sym, side, tetik, cid):
        dene.append(cid)
        if cid.startswith("mk"):
            raise cuzdan.BorsaHata(-1001, "borsa meşgul")
        return asil(sym, side, tetik, cid)
    s.b.stop = bozuk
    s.tur(5, 121, 126, 121, 126)
    assert s.stoplar() == [102] and k.get("iz") is None and [d[:2] for d in dene] == ["mk", "mg"] * 2
    s.b.stop = asil
    s.bot.cuzdan.tick(s.bot.st["setups"])
    assert s.stoplar() == [pytest.approx(119.88, abs=.01)] and k["iz_n"] == 1


def test_kutu_stopu_yarida_kalirsa(s):
    """Yeni stop borsaya kondu, kayda yazılmadan bot kapandı."""
    k = dolu(s)
    kir(s)
    s.tur(5, 121, 126, 121, 126)
    n = s.b.an
    for a in ("iz", "iz_n"):
        k.pop(a)
    s.bot.cuzdan.tick(s.bot.st["setups"])
    assert s.b.an == n and k["iz_n"] == 1 and s.stoplar() == [pytest.approx(119.88, abs=.01)]
    s.b.algo_iptal(k["stop_id"])                                             # elle silindi: aynı seviyeye geri konur
    k["stop_bakildi"] = 0
    s.bot.cuzdan.tick(s.bot.st["setups"])
    assert s.stoplar() == [pytest.approx(119.88, abs=.01)]


def test_kutu_stopu_fiyat_donmus(s):
    dolu(s)
    kir(s)
    asil = s.b.stop
    s.b.stop = lambda sym, side, t, cid: (_ for _ in ()).throw(cuzdan.BorsaHata(-2021, "hemen tetiklenir")) if cid.startswith("mk") else asil(sym, side, t, cid)
    s.tur(5, 121, 126, 121, 126)
    assert s.b.poz["AUSDT"] == 0


def test_yarisi_kucukse(s):
    s.b._bilgi["AUSDT"]["min_tutar"] = 20.0
    k = dolu(s)
    (tp,) = [e for e in s.b.emirler.values() if e["reduce"]]
    assert tp["adet"] == Decimal(k["adet"]) and tp["fiyat"] == 120


def test_yeniden_baslatmada_emir_durur(s):
    s.tur()
    s.bot.kaydet()
    b = s.ac(json.loads(json.dumps(s.bot.st)))
    b.st["setups"]["eski"] = {"symbol": "ESKI", "kurgu": "kutu_13", "setup": {"stage": sade.EMIR}}
    assert b.eski_emirleri_sil() == 1 and [r["symbol"] for r in b.st["setups"].values()] == ["AUSDT"]
    s.tur()
    assert len(s.giris()) == 1 and s.giris()[0]["status"] == "NEW"


def test_kapaliyken_dolan(s):
    s.tur()
    s.bot.kaydet()
    s.b.doldur(1)
    assert len(s.stoplar()) == 1                                             # bot kapalı, stop borsada
    s.ac(sade.durum_oku()[0])
    s.tur(180, 103, 103, 101.9, 102.5)
    assert s.rec["setup"]["stage"] == sade.ACIK and sum(e["reduce"] for e in s.b.emirler.values()) == 1 and len(s.stoplar()) == 1


def test_mesajlar(s):
    s.tur()
    m = s.bot.tg.m[0]
    assert all(x in m for x in ("AUSDT", "LONG", "limit emri", "102", "120", "satıcı kutusu", "12s engulf", "ChoCh"))
    s.b.doldur(1)
    s.tur(5, 102.5, 102.6, 101.9, 102.2)
    s.tur(5, 118, 121, 118, 121)
    assert any("yarısı kapandı" in x for x in s.bot.tg.m)
    assert "1 açık, 0 limit emri" in s.bot.sayim()


def test_grafik(s):
    pytest.importorskip("matplotlib")
    import sade_grafik
    from datetime import timezone
    s.tur()
    for ad in ("doji", "engulf", "doji+engulf"):
        assert sade_grafik.ciz({**s.rec, "formasyon": ad}, m1(*[(100, 104, 99, 103)] * 20, adim=H), H, timezone.utc)[:4] == b"\x89PNG"


def test_panel_bekleyen(s):
    s.tur()
    assert panel.bekleyenler(s.bot.st)[0][-1].startswith("limit emri kondu")
    s.bot.st["izlenen"] = [["B", "4h", "doji", -1, 1, 2, 1.4, "limit"]]
    assert panel.bekleyenler(s.bot.st)[1][5] == "1.4R uzak" and web_yayin.anlik(s.bot.st)["ozet"]["acik"] == 0


# ---------------------------------------------------------------- M1, geçiş, gerçek hesap kilidi
def test_model_ayari(monkeypatch):
    for ad, kural in ((None, "karma_2"), ("karma", "karma_2"), ("eth", "kutudan_3"), ("kutudan", "kutudan_2"), (" Kutu_13 ", "kutu_13"), ("bozuk", "karma_2")):
        monkeypatch.delenv("MODEL", raising=False) if ad is None else monkeypatch.setenv("MODEL", ad)
        sade.model_kur()
        assert min(sade.K_OLCEK) == (12 * H if kural in ("kutudan_3", "karma_2") else 2 * H)
        assert sade.KURGU == cuzdan.KURAL == kural and sum(sade.YER.values()) == int(cuzdan.YER)


def test_gercek_onay_duser(monkeypatch):
    monkeypatch.setenv("CUZDAN_MOD", "gercek")
    monkeypatch.setenv("CUZDAN_ONAY", "kutu_13")
    assert not cuzdan.Uygulayici(Tg(), {}, borsa=SahteBorsa()).yeni_emir


def test_gercek_sart(monkeypatch):
    monkeypatch.setattr(panel, "env_oku", lambda: {"MODEL": "eth"})
    panel.model_kur()
    satir = lambda n: [{"tip": "kutu", "r": "1", "pay": ".25", "giris_zamani": f"{1 + i % 28:02d}.{1 + i % 6:02d}.2027 10:00"} for i in range(n)]      # noqa: E731
    assert [x[1] for x in panel.gercek_sart(satir(249))] == [False, False] and [x[1] for x in panel.gercek_sart(satir(250))] == [True, True]
    assert not panel.gercek_sart([{**x, "tip": "ana"} for x in satir(400)])[0][1]


def test_karma_gercek_sart(monkeypatch):
    """Karmada altı yerin her biri 50 işlem ister; birinin sayısı ötekini kapatmaz."""
    panel.GIRIS.clear()
    panel.GIRIS.update({k: k for k in sade.ESKI_MODEL[1]})
    monkeypatch.setattr(panel, "env_oku", lambda: {})
    panel.model_kur()
    assert list(panel.GIRIS) == [*sade.ESKI_MODEL[1], "kutu"]
    satir = lambda tip, n: [{"tip": tip, "r": "1", "pay": ".25", "giris_zamani": f"{1 + i % 28:02d}.{1 + i % 6:02d}.2027 10:00"} for i in range(n)]      # noqa: E731
    hepsi = [x for t in panel.GIRIS for x in satir(t, 50)]
    assert panel.gercek_sart(hepsi)[0][1] and not panel.gercek_sart(hepsi[:-1])[0][1] and not panel.gercek_sart(satir("ana", 400))[0][1]


# ---------------------------------------------------------------- M13: karma
@pytest.fixture
def k(s, monkeypatch):
    """Karma: eski modelin adayları `s.eski` listesinden gelir, ETH kurgusunun kutuları sahneden."""
    monkeypatch.setenv("MODEL", "karma")
    sade.model_kur()
    s.eski, s.guc = [], (3.0, 3.0, .6, T)
    monkeypatch.setattr(kume, "ayrilis", lambda *a: s.guc)
    monkeypatch.setattr(sade.Bot, "_mumlar", lambda b, sym, an: ({}, {"1h": s.mum(sym, "1h", an)}))
    monkeypatch.setattr(sade.Bot, "_olc", lambda *a: None)
    monkeypatch.setattr(sade.Bot, "_yerles", lambda *a: None)
    monkeypatch.setattr(sade.Bot, "ele", lambda *a: "")
    monkeypatch.setattr(sade, "kurulumlar", lambda c, m, an, b: ([dict(x, t=an) for x in s.eski], []))
    s.ac()
    return s


ADAY = {"kurgu": "ana", "yon": 1, "giris": 104.5, "stop": 100., "hedef": 8., "gun": 14, "hacim": 2., "tf": "4h", "kir": "1h", "ad": "durbun", "pay": .25, "alt": 100., "ust": 101., "ta": T}


def test_karma_iki_model(k):
    """İki model aynı taramada çalışır, ayrı coinlerde birlikte açılır, toplam yer 40."""
    k.b._bilgi["BUSDT"] = dict(k.b._bilgi["ETHUSDT"])
    asil = sade.kurulumlar
    k.mp.setattr(sade.Bot, "_mumlar", lambda b, sym, an: (sym, {"1h": k.mum(sym, "1h", an)}))
    k.mp.setattr(sade, "kurulumlar", lambda c, m, an, b: asil(c, m, an, b) if c == "BUSDT" else ([], []))
    k.bot.semboller, k.eski = ["AUSDT", "BUSDT"], [ADAY]
    k.mp.setattr(sade.Bot, "_plan", lambda b, sym, an, _p=sade.Bot._plan: _p(b, sym, an) if sym == "AUSDT" else ([], _p(b, sym, an)[1]))
    k.tur()
    tip = {r["symbol"]: (r["tip"], r["setup"]["stage"], r["kurgu"]) for r in k.bot.st["setups"].values()}
    assert tip == {"AUSDT": ("kutu", sade.EMIR, "karma_2"), "BUSDT": ("ana", sade.ACIK, "karma_2")}
    assert sum(sade.YER.values()) == int(cuzdan.YER) == 40 and sade.YER["kutu"] == 10 and sum(sade.ESKI_MODEL[2].values()) == 30
    assert "ETH kurgusu 1/10" in k.bot.sayim() and "8R 1/10" in k.bot.sayim() and "güçlü çıkış" in "".join(k.bot.tg.m)


def test_karma_ayni_coin(k):
    """Y34: bir coinde tek işlem; önce gelen kalır, ikinci emir gitmez."""
    k.eski = [ADAY]
    k.tur()
    assert k.rec["tip"] == "ana" and len(k.bot.st["setups"]) == 1
    k.tur()
    assert len(k.bot.st["setups"]) == 1


def test_karma_emir_varken_eski_aday(k):
    k.tur()
    assert k.rec["tip"] == "kutu"
    k.eski = [ADAY]
    k.tur()
    assert k.rec["tip"] == "kutu" and any("zaten açık" in x[-1] for x in k.bot.st["elenen"])


def test_karma_zayif_cikis(k):
    k.guc = 1.5, 3.0, .6, T
    k.tur()
    assert not k.bot.st["setups"]


def test_karma_veri_ve_sinir(k, monkeypatch):
    """Y35: iki modelden birinde verisi gelmeyen coin yeniden denenir; hız sınırında tarama bitmiş sayılmaz."""
    monkeypatch.setattr(sade.Bot, "_plan", lambda *a: 1 / 0)
    k.tur()
    assert k.bot.kalan == ["AUSDT"] and k.bot.deneme == 1

    def sinir(*a):
        raise data.HizSiniri("dur")
    monkeypatch.setattr(sade.Bot, "_plan", sinir)
    k.tur()
    assert k.bot.kalan == ["AUSDT"] and k.bot.deneme == 0


def test_karma_emir_yeniden_baslatmada_durur(k):
    k.tur()
    st = json.loads(json.dumps(k.bot.st))
    assert k.ac(st).eski_emirleri_sil() == 0 and len(k.bot.st["setups"]) == 1


from test_uctan_uca import Dur, durum, sahne  # noqa: E402, F401


@pytest.mark.parametrize("model_ad,yazi", (("kutudan", "model: <b>Kutudan kutuya"), ("eth", "model: <b>Kutudan kutuya"), ("karma", "model: <b>Karma")))
def test_main_yeni_modelle(sahne, monkeypatch, model_ad, yazi):  # noqa: F811
    """Program yeni modelle açılır: eski emir silinir, eski açık işlem kalır, eski sonuç kenara alınır, kollar durur."""
    monkeypatch.setenv("MODEL", model_ad)
    eski = {"symbol": "ESKI", "kurgu": "kutu_13", "tip": "ana", "pay": .25, "htf": "1d", "formasyon": "durbun", "olcu": [], "setup": {
        "direction": "UP", "stage": sade.EMIR, "H": 100., "stop": 90., "entry_time": 1, "son": int(sahne.saat[0] * 1000) + G, "extra": {"tps": [180.], "tps_r": [8], "tp_n": 0}}}
    acik = {**eski, "symbol": "ACIK", "setup": {**eski["setup"], "stage": sade.ACIK}}
    (sahne.yol / "canli_state_sade.json").write_text(json.dumps({"setups": {"a": eski, "b": acik}}))
    sade.ISLEM.write_text(",".join(sade.ALANLAR) + "\nA,UP,,1,1,1,1,STOP,-1,,1d,durbun,ana,k,kutu_13,0.5\n", encoding="utf-8")

    def tur(n):
        raise Dur
    sahne(tur)
    m = "\n".join(sahne.tg.m + sahne.tg.s)
    assert [r["symbol"] for r in durum(sahne)["setups"].values()] == ["ACIK"] + ["AAAUSDT"] * (model_ad == "karma") and yazi in m and sade.islemler() == []
    assert list(sahne.yol.glob("canli_islemler_sade_eski_*.csv")) and "Hata" not in m and bool(sahne.b.emirler) == (model_ad == "karma")
