"""KAGIT_KOLLAR.md hata kataloğunun testleri."""
import json
import sys
import threading
import types
from datetime import timezone
from pathlib import Path

import numpy as np
import pytest
import requests

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "arastirma")]
import data  # noqa: E402
import kagit  # noqa: E402

H, M5, G = kagit.SAAT, kagit.DK5, kagit.GUN
T0 = 1_672_531_200_000 // kagit.DILIM * kagit.DILIM      # 2023-01-01


@pytest.fixture
def k(tmp_path, monkeypatch):
    monkeypatch.setattr(kagit, "DURUM", tmp_path / "d.json")
    monkeypatch.setattr(kagit, "ISLEM", tmp_path / "i.csv")
    monkeypatch.setattr(data, "piyasa", lambda: "futures")
    an = [T0 + 20_000]
    monkeypatch.setattr(data, "_now_ms", lambda: an[0])
    monkeypatch.setattr(kagit, "Model", lambda yol: types.SimpleNamespace(adlar=[], puanla=lambda s: kagit.sira(np.arange(len(s), dtype=float))))
    x = kagit.Kagit()
    x.an = an
    return x


class Bot:
    def __init__(self):
        self.giden = []
        self.tg = types.SimpleNamespace(send_sahip=self.giden.append)
        self.a = types.SimpleNamespace(tz=timezone.utc)

    def _ele_genis(self, sym, k, c):
        return ""


def mum(t, o, h=None, l=None, c=None):      # noqa: E741
    return types.SimpleNamespace(time=t, open=o, high=h or o, low=l or o, close=c or o)


def seri(n=2200, son=T0, tohum=0, hacim=1e6):
    rg = np.random.default_rng(tohum)
    c = 10 * np.exp(np.cumsum(rg.normal(0, .01, n)))
    return [(son - (n - i) * H, c[i] * 1.004, c[i] * .996, c[i], hacim, hacim / 2) for i in range(n)]


def test_cuzdana_dokunmaz():
    yazi = (KOK / "kagit.py").read_text(encoding="utf-8")
    assert "import cuzdan" not in yazi and "bot.cuzdan" not in yazi and "emir_ver" not in yazi and "API_KEY" not in yazi and "/order" not in yazi


def test_ozellikler_egitimle_ayni(tmp_path, monkeypatch):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("numba")
    import f3
    import ortak
    monkeypatch.setattr(ortak, "V", str(tmp_path) + "/")
    bas, n = T0 - 130 * G, 130 * 288
    for s, tohum, ilk in (("BTCUSDT", 1, 0), ("ESKIUSDT", 2, 0), ("YENIUSDT", 3, 288 * 100)):      # YENI: 30 günlük coin
        rg = np.random.default_rng(tohum)
        t = bas + np.arange(ilk, n) * M5
        c = 100 * np.exp(np.cumsum(rg.normal(0, .003, len(t))))
        q = rg.lognormal(11.5, 1, len(t))
        d = pd.DataFrame({"t": t, "o": np.r_[c[0], c[:-1]], "h": c * 1.002, "l": c * .998, "c": c, "q": q, "b": q * rg.uniform(.3, .7, len(t))})       # Binance alanı gibi USDT
        if s == "ESKIUSDT":
            d = d.drop(range(20_000, 20_030))                                     # 2,5 saatlik boşluk
            d.loc[21_000:21_050, ["q", "b"]] = 0.0                                # sıfır hacimli saatler
        d.to_parquet(tmp_path / f"{s}.parquet")
        pd.DataFrame({"t": np.arange(t[0] // (8 * H) + 1, T0 // (8 * H) + 1) * 8 * H, "f": rg.normal(1e-4, 1e-4, (T0 // (8 * H)) - t[0] // (8 * H))}).to_parquet(tmp_path / f"{s}.fon")
    f3.basla()

    def saatlik(s):
        d = pd.read_parquet(tmp_path / f"{s}.parquet")                            # eğitim kodundan geçmeden, borsanın vereceği gibi (K20)
        S = d.groupby(d.t // H).agg({"h": "max", "l": "min", "c": "last", "q": "sum", "b": "sum"})
        return [(int(i) * H, *map(float, x)) for i, x in zip(S.index, S.to_numpy())]
    btc_m = saatlik("BTCUSDT")
    for s in ("ESKIUSDT", "YENIUSDT"):
        A, m, X = f3.bir(s), saatlik(s), ortak.oku(s)
        ft, fr, ilk = X[7], np.diff(X[8]), int(X[0][0])
        adlar = [a for a in A.columns if a not in ("T", "coin", "y", "s24") and not (a[0] in "RB" and a[1] in "LS")]
        assert len(adlar) > 50
        for T in A["T"].iloc[[-1, -7, -60]]:
            T = int(T)
            o = kagit.ozellikler(kagit.izgara(m, T), np.log(kagit.izgara(btc_m, T)[2]), ft, fr, T, ilk)
            b = A[A["T"] == T].iloc[0]
            for a in adlar:
                x = float(b[a])
                x = x if np.isfinite(x) else np.nan
                assert (np.isnan(x) and np.isnan(o[a])) or abs(x - o[a]) <= 2e-4 * max(1, abs(x)), (s, T, a, x, o[a])
            assert o["_s24"] == pytest.approx(b["s24"], rel=1e-9)


def test_alici_payi_oran():
    """K20: model eşikleri pay ölçeğinde; fiyatla çarpılmış veriyle eğitilseydi binlere çıkardı."""
    m = kagit.Model(KOK / "kagit_model.npz")
    i = [m.adlar.index(a) for a in ("al4", "al24", "al168")]
    es = np.concatenate([a["es"][np.isin(a["oz"], i)] for a in m.ag.values()])
    assert len(es) > 100 and np.abs(es).max() <= .5


def test_model_tahmini():
    m = kagit.Model(KOK / "kagit_model.npz")
    with np.load(Path(__file__).parent / "kagit_ornek.npz") as z:
        F = z["F"].astype(float)
        for (j, e), a in m.ag.items():
            assert np.allclose(m.agac(a, F), z[f"{j}_{e}"], atol=1e-9)
    n = len(m.adlar)
    assert F.shape[1] == n + n - 1 + len(kagit.ORTANCA)
    rg = np.random.default_rng(0)
    s = [dict(zip(m.adlar, map(float, r))) for r in rg.normal(size=(60, n))]
    p = m.puanla(s)
    assert p.min() > 0 and p.max() == 1 and not np.isnan(p).any()


def test_cikis_olcumle_ayni():
    pytest.importorskip("numba")
    from ortak import oyna
    rg, farkli = np.random.default_rng(5), set()
    for deneme in range(300):
        n = 400
        t = np.arange(n) * M5
        c = 100 * np.exp(np.cumsum(rg.normal(0, .004, n)))
        o = np.r_[c[0], c[:-1]] * np.exp(rg.normal(0, .003, n))
        h, l = np.maximum(o, c) * 1.002, np.minimum(o, c) * .998                  # noqa: E741
        y, u, he, gun = int(rg.choice([1, -1])), float(rg.uniform(.02, .1)), float(rg.choice([.35, .5])), 1
        R, B, E = oyna(t, o, h, l, c, np.zeros(0, np.int64), np.zeros(1), np.array([10 * M5]), np.array([y]), np.zeros(1), H, np.array([u]), np.array([u * he]), np.array([gun * G]), kagit.MASRAF, 1 << 60)
        p = kagit.pozisyon("short", "X", y, o[10], u, he, gun, 10 * M5 + 7000, "a")
        s = kagit.ilerlet(p, list(zip(t.tolist(), o, h, l, c)))
        assert s is not None
        farkli.add(s[0])
        assert (y * (s[1] / o[10] - 1) - kagit.MASRAF) / u == pytest.approx(R[0]) and s[2] + M5 == B[0]
    assert farkli == {"STOP", "HEDEF", "SÜRE"}


def test_sira_pandas_ile_ayni():
    pd = pytest.importorskip("pandas")
    a = np.array([3, 1, 1, np.nan, 2, 2, 2, 9.0])
    assert np.allclose(kagit.sira(a), pd.Series(a).rank(pct=True), equal_nan=True)


def test_kapanmamis_mum():
    m = seri()
    once = kagit.izgara(m, T0)
    sonra = kagit.izgara(m + [(T0, 99, 99, 99, 9e9, 9e9)], T0)
    assert np.array_equal(once, sonra) and once[2, -1] == m[-1][3]


def kur(k, monkeypatch, n=60, bozuk=()):
    adlar = ["BTCUSDT"] + [f"C{i:02d}USDT" for i in range(n)]
    monkeypatch.setattr(kagit, "liste", lambda: {a: 0 for a in adlar})
    istek = []

    def saatlik(s, bas):
        istek.append(s)
        if s in bozuk:
            raise requests.ConnectionError("yok")
        return [x for x in seri(tohum=adlar.index(s)) if x[0] >= bas]
    monkeypatch.setattr(kagit, "saatlik", saatlik)
    monkeypatch.setattr(kagit, "fonlama", lambda s, a, b: [(T0 - 8 * H, 1e-4)])
    monkeypatch.setattr(data, "son_fiyat", lambda s: 10.0)
    return istek


def doldur(k):
    for _ in range(8):
        k.sinyal()


def test_ilk_doldurma_parca_parca(k, monkeypatch):
    istek = kur(k, monkeypatch)
    k.an[0] = T0 + 3 * H + 1000
    k.sinyal()
    assert len(istek) == kagit.PARCA and istek[0] == "BTCUSDT" or "BTCUSDT" in istek[:4]


def test_puan(k, monkeypatch):
    kur(k, monkeypatch)
    doldur(k)
    T, p = k.puan
    assert T == T0 and len(p) == 60 and sum(v <= kagit.S_PAY for v, _ in p.values()) == 12 and all(.01 <= u <= .45 for _, u in p.values())
    n = k.puan
    k.sinyal()
    assert k.puan is n                                       # aynı an ikinci kez hesaplanmaz


def test_gec_acilista_puan_hesaplanir(k, monkeypatch):
    kur(k, monkeypatch)
    k.an[0] = T0 + 2 * H
    doldur(k)
    assert k.puan[0] == T0 and len(k.puan[1]) == 60


def test_eksik_veride_sinyal_yok(k, monkeypatch):
    kur(k, monkeypatch, bozuk={f"C{i:02d}USDT" for i in range(10)})
    doldur(k)
    assert k.puan == (0, {})


def kisa(sym="AUSDT", t=T0 + H, yon=-1, giris=10.0, hacim=2.0):
    return sym, {"yon": yon, "t": t, "hacim": hacim, "giris": giris, "ad": "at nalı", "tf": "4h", "alt": 9.9, "ust": 10.4}


def test_short_formasyon(k, monkeypatch):
    monkeypatch.setattr(data, "son_fiyat", lambda s: 10.0)
    k.puan = (T0, {"AUSDT": (.1, .2), "BUSDT": (.21, .2), "CUSDT": (.1, .2), "DUSDT": (.05, .2), "EUSDT": (.01, .2)})
    k.short_adaylar([])
    assert not k.st["acik"]                                  # zayıf coin var, formasyon yok: işlem yok
    k.short_adaylar([kisa(), kisa(t=T0 + H + 1), kisa("BUSDT"), kisa("CUSDT", yon=1), kisa("DUSDT", giris=10.5), kisa("ZUSDT")])
    assert [p["sym"] for p in k.st["acik"]] == ["AUSDT"]     # B yeterince zayıf değil, C long, D'de fiyat kaçmış, Z puansız
    p = k.st["acik"][0]
    assert p["y"] == -1 and p["stop"] == pytest.approx(12) and p["hedef"] == pytest.approx(10 - 2 * .35)
    assert "at nalı 4h kutu 9.9-10.4" in p["formasyon"] and "short" in p["formasyon"]
    k._yaz(p, "HEDEF", .3, T0 + M5)
    assert k.islemler()[0]["formasyon"] == p["formasyon"]
    k.st["acik"] = []
    k.short_adaylar([kisa()])
    assert not k.st["acik"]                                  # aynı kutuya ikinci kez girilmez
    y = {a: b for a, b in kisa("EUSDT")[1].items() if a != "ad"}
    k.short_adaylar([("EUSDT", y)])
    assert not k.st["acik"]                                  # formasyonu yazılamayan işlem açılmaz


def test_bayat_puanla_giris_yok(k, monkeypatch):
    monkeypatch.setattr(data, "son_fiyat", lambda s: 10.0)
    k.puan = (T0, {"AUSDT": (.1, .2)})
    k.short_adaylar([kisa(t=T0 - 1), kisa(t=T0 + kagit.PUAN_OMUR + 1)])
    assert not k.st["acik"]
    k.short_adaylar([kisa(t=T0 + kagit.PUAN_OMUR)])
    assert len(k.st["acik"]) == 1


def test_eski_surumden_gecis(k):
    p = ac(k)
    ac(k, "genis", 1)
    k._yaz(p, "STOP", -1.0, T0)
    k._yaz({**p, "kol": "genis", "anahtar": "g"}, "HEDEF", .5, T0)
    st = {a: b for a, b in k.st.items() if a != "surum"} | {"sinyal": T0, "atlanan": 3}
    kagit.DURUM.write_text(json.dumps(st), encoding="utf-8")
    x = kagit.Kagit()
    assert [q["kol"] for q in x.st["acik"]] == ["genis"] and [r["kol"] for r in x.islemler()] == ["genis"] and "yenilendi" in x.mesaj[0]
    assert len(list(kagit.DURUM.parent.glob("canli_kagit_eski_*.csv"))) == 1
    x.kaydet()
    assert not kagit.Kagit().mesaj                           # ikinci açılışta tekrar ayıklanmaz


def ac(k, kol="short", y=-1, e=10.0, u=.1):
    p = kagit.pozisyon(kol, "AUSDT", y, e, u, .35, 10, T0, f"{kol}|AUSDT|1")
    k.st["acik"].append(p)
    return p


def test_fonlama_gelmezse_beklenir(k, monkeypatch):
    ac(k)
    k.an[0] = T0 + 2 * M5 + 1000
    monkeypatch.setattr(data, "fetch_beri", lambda s, tf, bas: [mum(T0, 10), mum(T0 + M5, 10, l=9)])

    def yok(*a):
        raise requests.ConnectionError("yok")
    monkeypatch.setattr(kagit, "fonlama", yok)
    k.takip()
    assert len(k.st["acik"]) == 1 and not k.islemler()
    monkeypatch.setattr(kagit, "fonlama", lambda *a: [(T0, .5), (T0 + M5, .01)])      # giriş anındaki fonlama sayılmaz
    k.an[0] += M5
    k.takip()
    r = k.islemler()
    assert not k.st["acik"] and r[0]["sonuc"] == "HEDEF" and float(r[0]["r"]) == pytest.approx((.035 - .0015 + .01) / .1, abs=1e-4)


def test_yeniden_baslatma(k, monkeypatch):
    p = ac(k)
    k.kaydet()
    y = kagit.Kagit()
    assert y.st["acik"] == [p]
    y._yaz(p, "STOP", -1.0, T0 + M5)                         # sonuç yazıldı, durum kaydedilmeden kapandı
    y._yaz(p, "STOP", -1.0, T0 + M5)
    assert len(y.islemler()) == 1


def test_kaldirilan_coin(k, monkeypatch):
    ac(k)

    def hata(kod):
        def f(*a):
            r = requests.Response()
            r.status_code = kod
            raise requests.HTTPError(response=r)
        return f
    monkeypatch.setattr(kagit, "fonlama", lambda *a: [])
    k.an[0] = T0 + 4 * G
    monkeypatch.setattr(data, "fetch_beri", hata(503))
    k.takip()
    assert len(k.st["acik"]) == 1                            # sunucu hatası coin kalktı demek değil
    monkeypatch.setattr(data, "fetch_beri", hata(400))
    k.an[0] += M5
    k.takip()
    assert not k.st["acik"] and k.islemler()[0]["sonuc"] == "KALKTI"


def aday(sym="AUSDT", hacim=2.0, giris=10.0):
    return sym, {"yon": 1, "t": T0, "hacim": hacim, "giris": giris, "stop": None, "kurgu": "her", "ad": "dürbün", "tf": "1h", "alt": 9.0, "ust": 9.9}


def test_genis_kol(k, monkeypatch):
    import sade
    monkeypatch.setattr(sade, "temel_mumlar", lambda *a: [])
    monkeypatch.setattr(sade, "ema_uzaklik", lambda *a: .05)
    monkeypatch.setattr(data, "son_fiyat", lambda s: 10.05)
    b = Bot()
    k.genis_adaylar(b, [aday(), aday(hacim=3), aday("BUSDT", giris=9.0)] + [aday(f"D{i}USDT") for i in range(30)])
    acik = [p["sym"] for p in k.st["acik"]]
    assert acik[0] == "AUSDT" and len(acik) == kagit.G_YER and len(set(acik)) == len(acik) and "BUSDT" not in acik      # BUSDT'de fiyat kaçmış
    p = k.st["acik"][0]
    assert p["stop"] == pytest.approx(10.05 * .88) and p["hedef"] == pytest.approx(10.05 * 1.06)


def test_hata_taramayi_durdurmaz(k, monkeypatch):
    import sade

    def patla(*a):
        raise data.HizSiniri("dur")
    monkeypatch.setattr(sade, "temel_mumlar", patla)
    k.genis_adaylar(Bot(), [aday()])
    monkeypatch.setattr(data, "son_fiyat", patla)
    k.puan = (T0, {"AUSDT": (.1, .2)})
    k.short_adaylar([kisa()])
    assert not k.st["acik"]
    for ad in ("takip", "sinyal"):
        monkeypatch.setattr(k, ad, patla)
    k.calis()


def test_ana_donguyu_bekletmez(k, monkeypatch):
    dur, n = threading.Event(), []
    monkeypatch.setattr(k, "calis", lambda: (n.append(1), dur.wait(5)))
    b = Bot()
    k.tur(b)
    k.tur(b)
    assert len(n) == 1                                       # iş sürerken ikincisi başlamaz, tur beklemez
    dur.set()


def test_spotta_short_kapali(k, monkeypatch):
    monkeypatch.setattr(data, "piyasa", lambda: "spot")
    x = kagit.Kagit()
    assert x.model is None and "spot" in x.mesaj[0]


def test_model_yoksa(k, monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.setattr(kagit, "DURUM", tmp_path / "d2.json")
    monkeypatch.setattr(kagit, "MODEL", tmp_path / "yok.npz")
    monkeypatch.setattr(data, "piyasa", lambda: "futures")
    x = kagit.Kagit()
    assert x.model is None and "model dosyası" in x.mesaj[0]


def test_bozuk_durum(k):
    kagit.DURUM.write_text("{bozuk", encoding="utf-8")
    x = kagit.Kagit()
    assert x.st["acik"] == [] and "okunamadı" in x.mesaj[0] and list(kagit.DURUM.parent.glob("canli_kagit_bozuk_*"))


def test_gunluk_ozet(k, monkeypatch):
    import sade
    p = ac(k)
    k._yaz(p, "HEDEF", .3, T0 + M5)
    monkeypatch.setattr(sade, "islemler", lambda: [{"giris_zamani": "02.01.2023 10:00", "r": "-1", "kurgu": sade.KURGU}, {"giris_zamani": "02.01.2022 10:00", "r": "5", "kurgu": sade.KURGU}])
    b = Bot()
    k.gunluk(b)
    k.an[0] += 20 * G
    k.gunluk(b)
    k.gunluk(b)
    assert len(b.giden) == 1 and "2 işlem, kârda %50, -0.7R" in b.giden[0] and "20. gün" in b.giden[0]
    json.dumps(k.st)
