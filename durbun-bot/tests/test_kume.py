"""KAGIT_KOLLAR.md, kutudan kutuya kolunun testleri (K23-K37)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "arastirma"), str(KOK / "tests")]
import data  # noqa: E402
import kagit  # noqa: E402
import kume  # noqa: E402
from pattern import Candle  # noqa: E402
from test_kagit import G, H, M5, T0, Bot, k  # noqa: E402, F401

M15 = 900_000


def yuru(tohum=1, gun=100, son=T0, oyn=.0035):
    """Kapanmış 5m mumlar (n, 5), `son`da biter."""
    rg, n = np.random.default_rng(tohum), gun * 288
    c = 100 * np.exp(np.cumsum(rg.normal(0, oyn, n)))
    o = np.r_[100, c[:-1]]
    return np.c_[son - (n - np.arange(n)) * M5, o, np.maximum(o, c) * (1 + rg.exponential(.001, n)), np.minimum(o, c) * (1 - rg.exponential(.001, n)), c]


class Mumlar:
    """mumlar() ile aynı sonuç, hazır listeden kesilir: uzun oynatma hızlı olsun."""
    def __init__(self, a):
        self.m = {ad: [Candle(int(r[0]), *map(float, r[1:])) for r in kume.topla(a, ms, T0)] for ad, ms in (("5m", M5), ("15m", M15), ("1h", H))}

    def al(self, an):
        return {ad: self.m[ad][:(an - self.m[ad][0].time) // ms][-n:] for ad, ms, n in (("5m", M5, 130), ("15m", M15, 1000), ("1h", H, 2900))}


def mumlar(a, an, bosluk=None):
    """Taramanın vereceği gibi: {"5m", "15m", "1h"} mum listeleri, `an`a kadar kapanmış."""
    out = {}
    for ad, ms, n in (("5m", M5, 2200), ("15m", M15, 1000), ("1h", H, 2900)):
        x = kume.topla(a, ms, an)[-n:]
        if bosluk == ad:
            x = np.delete(x, -20, 0)
        out[ad] = [Candle(int(r[0]), *map(float, r[1:])) for r in x]
    return out


# K = (bilindiği an, yön, alt, üst, dilim, ad)
UC = np.array([[0, 1, 95, 100, 2 * H, 4], [0, 1, 96, 101, 4 * H, 2], [0, 1, 96.5, 101.5, 8 * H, 3], [0, 1, 97, 102, 12 * H, 3]], float)      # paylaşılan işlemin dizilimi
KARSI = np.array([[0, -1, 120, 125, 24 * H, 1]], float)
BES = lambda *lh, o=103.: np.array([[T0 % (50 * G) + i * M5, o, h, l, o] for i, (l, h) in enumerate(lh)], float)      # noqa: E731, E741


def test_kume_kutulari_olcumle_ayni():
    pytest.importorskip("numba")
    pytest.importorskip("pandas")
    import gecmis_test as g
    a = kume.topla(yuru(), H, T0)
    top = 0
    for ms in kume.DILIMLER.values():
        A = kume.topla(a, ms, T0)
        t, o, h, l, c, _ = g.topla(*a.T, np.ones(len(a)), ms)                 # noqa: E741
        assert np.array_equal(A, np.c_[t, o, h, l, c])
        x, y = kume.formlar(A), np.vstack([g.formlar(*A[:, 1:].T), g.yutan(*A[:, 1:].T)])
        sira = lambda q: q[np.lexsort((q[:, 2], q[:, 1], q[:, 0]))]           # noqa: E731
        assert np.array_equal(sira(x), sira(y))
        top += len(x)
    assert top > 300


def test_kume_girisleri_olcumle_ayni(k, monkeypatch):  # noqa: F811
    """Bütün akış, 5 dakika 5 dakika; karşılığı arastirma/kume19.py girisler + dolum."""
    pytest.importorskip("numba")
    pytest.importorskip("pandas")
    import gecmis_test as g
    dizilim = kume.dizilim
    from kume_olcum import benzer, girisler, ilk
    monkeypatch.setattr(kume, "KUME_AD", (0, 1, 2, 3, 4))          # akış, bol girişli gevşek kuralla; dizilim şartı aşağıda ayrıca
    monkeypatch.setattr(kume, "dizilim", lambda dl, ad: len(set(dl)) >= 3)
    rg = np.random.default_rng(3)
    x = [(rg.choice([*kume.DILIMLER.values()], n), rg.integers(2, 5, n)) for n in rg.integers(3, 9, 500)]
    assert 50 < sum(dizilim(*q) for q in x) < 450 and all(dizilim(*q) == benzer(*q) for q in x)
    top, hepsi, gor, asil = 0, 0, [], kume.dokunus
    monkeypatch.setattr(kume, "dokunus", lambda *a: gor.extend(z := asil(*a)) or z)
    for tohum in range(6):
        a = yuru(tohum, 80)
        t, o, h, l, c = kume.topla(a, M15, T0).T                              # noqa: E741
        F = []
        for ms in kume.DILIMLER.values():
            A = g.topla(t, o, h, l, c, np.ones(len(t)), ms)
            f = np.vstack([g.formlar(*A[1:5]), g.yutan(*A[1:5])])
            F.append(np.c_[A[0][f[:, 0].astype(int)] + ms, f[:, 2:5], np.full(len(f), ms), f[:, 1]])
        F = np.vstack(F)
        t = t.astype(np.int64)
        Y, B, D = ilk(t, h, l, c, F[:, 0].astype(np.int64), F[:, 1].astype(np.int64), F[:, 2], F[:, 3], 60 * G)
        bas = T0 - 5 * G
        O = {(int(t[i]), y): (e, r, hd) for i, y, e, r, hd, _ in girisler(t, o, Y, B, D, F[:, 2], F[:, 3], F[:, 4], F[:, 5], (0, 1, 2, 3, 4), lambda dl, ad: len(set(dl)) >= 3) if t[i] >= bas and hd >= 1.5}
        s, M = f"C{tohum}", Mumlar(a)
        gor.clear()
        for an in range(bas, T0 + 1, M5):
            k.kume_bak(s, M.al(an), an)
            assert not k.kume_hata
        C = {(p["T"], p["y"]): (p["e"], p["u"], p["hd"]) for p in reversed(gor)}       # aynı mumda ilk değilen
        dogru = [q for q in O if q in C and np.allclose(O[q], C[q], rtol=1e-9)]
        top += len(dogru)
        hepsi += len(O)
    assert hepsi >= 8 and top >= .8 * hepsi, (top, hepsi)      # fark yalnız 10 günden eski dojinin yönünden (belge: bilinen farklar)


def test_kume_gelecegi_gormez():
    m = BES((99, 103))
    T = int(m[0, 0])
    z = kume.dokunus(np.vstack([UC, KARSI]), m, T)
    assert len(z) == 1 and z[0]["e"] == 102 and z[0]["stop"] == pytest.approx(95 * .999) and z[0]["n"] == 4
    gec = UC.copy()
    gec[1, 0] = T + 1                                              # mum açıldıktan sonra bilinen kutu
    assert kume.dokunus(gec, m, T) == []
    eski = UC.copy()
    eski[1, 0] = T - 60 * G - 1
    assert kume.dokunus(eski, m, T) == []
    a = kume.topla(yuru(), H, T0)
    assert (kume.kutular(a, T0 - H)[:, 0] <= T0 - H).all()


def test_kume_hedef_ve_stop():
    m = BES((99, 103))
    T = int(m[0, 0])
    z = kume.dokunus(np.vstack([UC, KARSI]), m, T)[0]
    assert z["e"] * (1 + z["u"] * z["hd"]) == pytest.approx(120) and z["karsi"] == ["at nalı", "1g", 120.0, 125.0]
    assert z["dayanak"] == ["12s engulf", "8s engulf", "4s doji", "2s doji+engulf"]
    yakin = KARSI.copy()
    yakin[0, 2] = 108                                              # 1,5R'den yakın karşı kutu
    assert kume.dokunus(np.vstack([UC, yakin]), BES((101.5, 103)), T) == []
    z = kume.dokunus(UC, m, T)[0]
    assert z["hd"] == 8 and z["karsi"] is None
    assert kume.dokunus(UC, BES((93, 103), o=94.), T) == []          # stopun ötesinde açılış
    ters = np.c_[UC[:, 0], -UC[:, 1], 200 - UC[:, 3], 200 - UC[:, 2], UC[:, 4:]]
    s = kume.dokunus(ters, BES((97, 101), o=97.), T)[0]
    assert s["y"] == -1 and s["e"] == 98 and s["stop"] == pytest.approx(105 * 1.001)


@pytest.mark.parametrize("ad", ["5m", "15m", "1h"])
def test_kume_bosluk(k, ad):  # noqa: F811
    a = yuru()
    k.kume_bak("AUSDT", mumlar(a, T0, ad), T0)
    assert "AUSDT" in k.kume_hata and "AUSDT" not in k.kume_an
    k.kume_bak("AUSDT", mumlar(a, T0 - H), T0)                        # bayat
    assert "AUSDT" not in k.kume_an
    k.kume_bak("AUSDT", mumlar(a, T0), T0)
    assert k.kume_an["AUSDT"] == T0 and not k.kume_hata


def test_kume_acilista_gecmise_girmez(k, monkeypatch):  # noqa: F811
    a, gor = yuru(), []
    monkeypatch.setattr(kume, "dokunus", lambda kt, m, bas: gor.append(bas) or [])
    k.kume_bak("AUSDT", mumlar(a, T0 - 3 * H), T0 - 3 * H)
    k.kume_bak("AUSDT", mumlar(a, T0), T0)                            # 3 saat ara
    assert set(gor) == {T0 - 3 * H, T0}
    gor.clear()
    k.kume_bak("AUSDT", mumlar(a, T0), T0)
    k.kume_an["AUSDT"] = T0 - 20 * 60_000                             # kısa ara: aradaki dokunuşa bakılır
    k.kume_bak("AUSDT", mumlar(a, T0), T0)
    assert T0 - 20 * 60_000 in gor


def emir(T, **kw):
    z = kume.dokunus(np.vstack([UC, KARSI]), BES((99, 103)), int(BES((99, 103))[0, 0]))[0]
    return {**z, "T": T, "son": T - 1, "sym": "AUSDT", "anahtar": f"kume2|AUSDT|1|{T}", **kw}


def test_kume_dolum():
    b = lambda *lh: np.array([[T0 + i * M5, 103, h, l, 103] for i, (l, h) in enumerate(lh)], float)      # noqa: E731, E741
    p = emir(T0)
    assert kume.dolum(p, b((102, 103), (101.96, 103)))[0] == "bekliyor"        # değdi ama %0,05 aşmadı
    assert kume.dolum(p, b((102, 103), (101.96, 103), (101.9, 103))) == ("doldu", T0 + 2 * M5)
    assert kume.dolum(emir(T0), b((102, 103), (102.5, 111))) == ("düştü", T0 + M5)            # dolmadan 1R kaçtı
    assert kume.dolum(emir(T0), b(*[(102, 103)] * 48, (90, 103))) == ("düştü", T0 + 48 * M5)   # 4 saat doldu


def test_kume_dolum_mumunda_hedef_yok():
    p = {**kagit.pozisyon("kume", "A", 1, 100, .05, 2, 14, T0, "x"), "limit": True}
    assert kagit.ilerlet(dict(p), [(T0, 100, 111, 99, 105)]) is None
    assert kagit.ilerlet(dict(p), [(T0, 100, 111, 94, 105)])[0] == "STOP"
    assert kagit.ilerlet(dict(p), [(T0, 100, 111, 99, 105), (T0 + M5, 105, 111, 105, 110)])[0] == "HEDEF"


def test_kume_yer(k):  # noqa: F811
    k.kume_dolan = [(T0, -3, f"C{i:02d}", emir(T0, sym=f"C{i:02d}", anahtar=f"k{i}")) for i in range(25)]
    k.kume_dolan += [(T0, -5, "C24", emir(T0, sym="C24", anahtar="cok")), (T0 + M5, -3, "C00", emir(T0, sym="C00", anahtar="ikinci"))]
    k.kume_yerles(T0)
    s = [p["sym"] for p in k.st["acik"]]
    assert len(s) == len(set(s)) == 20 and s[0] == "C24" and k.kume_dolan == []
    assert all(p["limit"] and p["gun"] == 14 and p["formasyon"].startswith("12s engulf + 8s engulf + 4s doji + 2s doji+engulf") for p in k.st["acik"])


def test_kume_emir_yeniden_baslatma(k):  # noqa: F811
    k.st["emir"] = [emir(T0), emir(T0 - 6 * H, anahtar="bayat")]
    k.st["gorulen"]["kume|AUSDT|1|1"] = T0
    k.kume_yerles(T0)
    y = kagit.Kagit()
    assert [p["anahtar"] for p in y.st["emir"]] == [f"kume2|AUSDT|1|{T0}"] and "kume|AUSDT|1|1" in y.st["gorulen"]
    assert kume.dolum(y.st["emir"][0], np.array([[T0, 103, 103, 101, 102]], float))[0] == "doldu"


def test_kume_ayni_dokunus_bir_emir(k, monkeypatch):  # noqa: F811
    a, z = yuru(), emir(0)
    monkeypatch.setattr(kume, "dokunus", lambda kt, m, bas: [{**z, "T": int(m[0, 0])}] if len(m) else [])
    monkeypatch.setattr(kume, "dolum", lambda p, m: ("bekliyor", 0))
    for an in (T0 - 2 * M5, T0 - M5, T0 - M5, T0):
        k.kume_bak("AUSDT", mumlar(a, an), an)
    assert len(k.st["emir"]) == 1


def test_kume_istek_gondermez(k, monkeypatch):  # noqa: F811
    monkeypatch.setattr(data, "_get", lambda *a, **b: pytest.fail("istek"))
    for ad in ("fetch_beri", "fetch_artimli", "fetch_binance", "son_fiyat"):
        monkeypatch.setattr(data, ad, lambda *a, **b: pytest.fail("istek"))
    k.kume_bak("AUSDT", mumlar(yuru(), T0), T0)
    k.kume_yerles(T0)
    assert not k.kume_hata and "requests" not in (KOK / "kume.py").read_text(encoding="utf-8")


def test_kume_mesaj(k, monkeypatch):  # noqa: F811
    monkeypatch.setattr(k, "calis", lambda: None)
    b, kt, m = Bot(), np.vstack([UC, KARSI]) + [T0 - G, 0, 0, 0, 0, 0], np.array([[T0 - M5, 104, 105, 103, 104]], float)
    for _ in range(2):
        k._kume_yakin("AUSDT", kt, m, T0, T0)
    k.kume_dolan = [(T0, -3, "AUSDT", emir(T0))]
    k.kume_yerles(T0)
    k.tur(b)
    k.tur(b)
    assert len(b.giden) == 1
    x = b.giden[0]
    assert x.count("Limit yeri") == 1 and x.count("Girildi") == 1 and "borsaya emir gitmedi" in x
    assert all(q in x for q in ("AUSDT LONG", "12s engulf, 8s engulf, 4s doji, 2s doji+engulf", "Giriş 102", "hedef 120", "1g at nalı kutusu 120-125"))
    k.st["gorulen"].clear()                                        # coin zaten açık: limit yeri yazılmaz
    k._kume_yakin("AUSDT", kt, m, T0, T0)
    assert k.kume_mesaj == []


def test_kume_kapanis_mesaji(k, monkeypatch):  # noqa: F811
    k.kume_dolan = [(T0, -3, "AUSDT", emir(T0))]
    k.kume_yerles(T0)
    k.kume_mesaj.clear()
    k.an[0] = T0 + H
    monkeypatch.setattr(data, "fetch_beri", lambda *a: [Candle(T0, 102, 103, 101, 102), Candle(T0 + M5, 102, 121, 102, 120)])
    monkeypatch.setattr(kagit, "fonlama", lambda *a: [])
    k.takip()
    assert k.st["acik"] == [] and "Kapandı" in k.kume_mesaj[0] and "HEDEF" in k.kume_mesaj[0]
    s = k.islemler()[0]
    assert s["kol"] == "kume" and float(s["r"]) == pytest.approx((120 / 102 - 1 - .0015) / ((102 - 95 * .999) / 102), abs=1e-3)
    oz = k.ozet([])
    assert "Şimdiki modelle birlikte: kapanan yok" in oz and "Kutudan kutuya (ayrı sayılır): 1 işlem" in oz


def test_kume_hata_taramayi_durdurmaz(k, monkeypatch):  # noqa: F811
    k.kume_bak("AUSDT", {}, T0)
    monkeypatch.setattr(k, "kaydet", lambda: 1 / 0)
    k.kume_yerles(T0)


def test_kume_sessizce_olmez(k):  # noqa: F811
    for s in ("A", "B"):
        k.kume_bak(s, {}, T0)
    k.kume_yerles(T0)
    k.kume_yerles(T0 + M5)
    assert sum("Kutudan kutuya kolu" in x for x in k.mesaj) == 1


def test_kume_eski_durum(k):  # noqa: F811
    kagit.DURUM.write_text(json.dumps({"acik": [], "gorulen": {}, "surum": kagit.SURUM, "bas": T0 - 5 * G, "gun": None}), encoding="utf-8")
    y = kagit.Kagit()
    assert y.st["emir"] == [] and y.st["kume_bas"] == k.an[0] and y.st["bas"] == T0 - 5 * G


def test_kume_formasyonlari():
    """B4: 8 saat ve üstü engulf, 4 saat ve altı doji ya da doji+engulf, en az dört dilim; dürbün ve at nalı kümeye girmez."""
    m = BES((99, 103))
    T = int(m[0, 0])
    for satir, ad in ((3, 0), (2, 1), (0, 0), (1, 1)):                # bir dilim başka formasyon: üç dilim kalır
        x = UC.copy()
        x[satir, 5] = ad
        assert kume.dokunus(x, m, T) == []
    x = UC.copy()
    x[[0, 1], 5] = 3                                                # küçük dilimde doji yok
    assert kume.dokunus(x, m, T) == []
    x = UC.copy()
    x[[2, 3], 5] = 2                                                # büyük dilimde engulf yok
    assert kume.dokunus(x, m, T) == []


def test_kume_kural_degisince(k):  # noqa: F811
    a = kagit.pozisyon("kume", "A", 1, 100, .05, 2, 14, T0, "kume|A|1|0")
    b = kagit.pozisyon("genis", "B", 1, 100, .05, 2, 14, T0, "genis|B|1|0")
    kagit.DURUM.write_text(json.dumps({"acik": [a, b], "emir": [a], "gorulen": {}, "surum": kagit.SURUM, "bas": 1, "gun": None, "kume_bas": 5}), encoding="utf-8")
    k._yaz(a, "STOP", -1.0, T0)
    y = kagit.Kagit()
    assert [p["sym"] for p in y.st["acik"]] == ["B"] and y.st["emir"] == [] and y.st["kume_bas"] == k.an[0] and y.st["bas"] == 1
    assert "Kutudan kutuya (ayrı sayılır): kapanan yok" in y.ozet([])
