"""Araştırma: Mustafa'nın "1 günlük formasyon + 1 saatlik hacimli formasyon dönüşü" kurgusu (XAUUSD swing örneği).

Kurulum: 1d dürbün / at nalı -> kutusu (bölge). Sonraki 10 gün içinde aynı yönde, kutusu günlük kutuyla kesişen
1h formasyon (dönüş). Hacim: 1h formasyon mumlarının en yükseği / önceki 20 saatin ortalaması (hv).
Giriş:  cizgi  = 1h formasyonun gövde çizgisine limit (geri çekilmede)
        bolge  = kesişim bölgesinin yakın kenarına limit
        piyasa = 1h formasyon kapanışından
        (limit 48 saat bekler; dolmadan +1R kaçarsa iptal)
Stop:   bolge  = kesişimin uzak kenarı ±%0.1 | form = 1h formasyonun dibi/tepesi ±%0.1
        gunluk = günlük kutunun uzak kenarı ±%0.1
Çıkış (en fazla 30 gün):
        r1 r2 r3 r5 = tamamı sabit hedefte | m123 = botun bugünkü yönetimi (1/2/3R üçte bir, TP1'de stop girişe)
        kos4h / kos1d = TP1 (1R) gelince 1/3 kapat + stop girişe, kalan 2/3 son 6 adet 4h / son 2 günlük mumun
                        dibinin (short: tepesinin) ötesine iz süren stop ile koşar (Mustafa: "TP ... 4000'e kadar")
        iz4h / iz1d   = tamamı, 1R'den sonra stop girişe ve aynı iz süren stop
Karşılaştırma: her işlem için aynı risk yüzdesiyle rastgele zaman + rastgele yön (piyasa girişi), aynı çıkışlar.

Kullanım: python gunluk_saatlik_test.py VERI(15m/*.parquet ya da tek bir 1m/15m parquet) cikti.csv
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

sys.path.insert(0, str(Path(__file__).parent))
from pattern import Candle, detect, detect_nal, nal_box  # noqa: E402

AGG = dict(open="first", high="max", low="min", close="last", volume="sum")
H1 = 3_600_000
D1 = 86_400_000
BEKLE = 240 * H1        # günlük formasyondan sonra 1h dönüş için en fazla 10 gün
LIMIT_MUM = 192         # 48 saat (15m)
UFUK = 2880             # 30 gün (15m)
CIKISLAR = ("r1", "r2", "r3", "r5", "m123", "kos4h", "kos1d", "iz4h", "iz1d")
HV_ESIK = (0.0, 1.5)


def formasyonlar(x: pd.DataFrame, step: int, hacim: bool):
    T = (x.index.astype("int64") // 10**6).values
    v = x.volume.values
    cs = [Candle(int(T[i]), r.open, r.high, r.low, r.close) for i, r in enumerate(x.itertuples())]
    out = []
    for i in range(3, len(cs)):
        w = cs[i - 3:i + 1]
        for ad, sig in (("durbun", detect(w)), ("nal", detect_nal(w))):
            if not sig:
                continue
            if ad == "nal":
                a_, u_ = nal_box(sig)
            else:
                a_, u_ = ((min(q.low for q in w), sig.line) if sig.direction == "UP"
                          else (sig.line, max(q.high for q in w)))
            hv = float("nan")
            if hacim and i >= 23:
                ort = v[i - 23:i - 3].mean()
                hv = v[i - 3:i + 1].max() / ort if ort > 0 else float("nan")
            out.append(dict(t=int(T[i]) + step, d=1 if sig.direction == "UP" else -1, a=a_, u=u_,
                            line=sig.line, ad=ad, hv=hv))
    return out


@njit(cache=True)
def sim(d, e, stop, s, end, h, l, c, t4, t1, ilk_say, maliyet):
    """Çıkışlar (R): r1 r2 r3 r5 m123 kos4h kos1d iz4h iz1d, sonra mfe."""
    risk = abs(e - stop)
    out = np.full(10, np.nan)
    hedef = (1.0, 2.0, 3.0, 5.0)
    bitti = np.zeros(4, np.bool_)
    m_kar, m_k, m_st, m_son = 0.0, 0, -1.0, False
    # kos/iz durumları: [kos4h, kos1d, iz4h, iz1d]
    k_tp = np.zeros(4, np.bool_)
    k_st = np.full(4, -1.0)
    k_kar = np.zeros(4)
    k_kalan = np.ones(4)
    k_son = np.zeros(4, np.bool_)
    mfe = 0.0
    son = 0.0
    for j in range(s, end):
        fav = d * ((h[j] if d > 0 else l[j]) - e) / risk
        adv = d * ((l[j] if d > 0 else h[j]) - e) / risk
        if j == s and not ilk_say:
            fav = -1e9
        son = d * (c[j] - e) / risk
        # sabit hedefler (aynı mumda önce stop)
        for q in range(4):
            if not bitti[q]:
                if adv <= -1:
                    out[q] = -1.0
                    bitti[q] = True
                elif fav >= hedef[q]:
                    out[q] = hedef[q]
                    bitti[q] = True
        # m123
        if not m_son:
            if adv <= m_st:
                out[4] = m_kar + (3 - m_k) / 3 * m_st
                m_son = True
            else:
                while m_k < 3 and fav >= m_k + 1:
                    m_k += 1
                    m_kar += m_k / 3
                    m_st = 0.0
                if m_k == 3:
                    out[4] = m_kar
                    m_son = True
        # koşanlar
        for q in range(4):
            if k_son[q]:
                continue
            tr = t4[j] if q % 2 == 0 else t1[j]
            if k_tp[q] and tr == tr:
                k_st[q] = max(k_st[q], d * (tr - e) / risk)
            if adv <= k_st[q]:
                out[5 + q] = k_kar[q] + k_kalan[q] * k_st[q]
                k_son[q] = True
                continue
            if not k_tp[q] and fav >= 1:
                k_tp[q] = True
                k_st[q] = 0.0
                if q < 2:
                    k_kar[q] = 1 / 3
                    k_kalan[q] = 2 / 3
        if adv > -1:
            mfe = max(mfe, fav)
        if bitti.all() and m_son and k_son.all():
            break
    for q in range(4):
        if not bitti[q]:
            out[q] = son
    if not m_son:
        out[4] = m_kar + (3 - m_k) / 3 * son
    for q in range(4):
        if not k_son[q]:
            out[5 + q] = k_kar[q] + k_kalan[q] * son
    for q in range(9):
        out[q] -= maliyet
    out[9] = mfe
    return out


def yukle(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.as_unit("ns")
    df = df.set_index("date").sort_index()
    if len(df) > 1 and (df.index[1] - df.index[0]) < pd.Timedelta("15min"):
        df = df.resample("15min").agg(AGG).dropna()
    return df


def coin(path):
    path = Path(path)
    df = yukle(path)
    altin = "XAU" in path.stem.upper() or "PAXG" in path.stem.upper()
    if len(df) < (8000 if altin else 20000):
        return []
    t = (df.index.astype("int64") // 10**6).values
    o, h, l, c = (df[k].values.astype(np.float64) for k in ("open", "high", "low", "close"))
    n = len(c)
    x4 = df.resample("4h").agg(AGG).dropna()
    xd = df.resample("1D").agg(AGG).dropna()
    x1 = df.resample("1h").agg(AGG).dropna()
    iz = {}
    for ad, x, k in (("4", x4, 6), ("1", xd, 2)):
        lo = x.low.rolling(k).min().shift(1).reindex(df.index, method="ffill").values
        hi = x.high.rolling(k).max().shift(1).reindex(df.index, method="ffill").values
        iz[ad] = (lo, hi)
    gun = formasyonlar(xd, D1, False)
    saat = formasyonlar(x1, H1, True)
    st = np.array([f["t"] for f in saat])
    maliyet_f = (lambda e, r: 0.3 / r) if altin else (lambda e, r: 0.001 * e / r)
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    rows = []
    for esik in HV_ESIK:
        kullanilan = set()
        for g in gun:
            i0 = int(np.searchsorted(st, g["t"], side="right"))
            secilen = None
            for i in range(i0, len(saat)):
                f = saat[i]
                if f["t"] - g["t"] > BEKLE:
                    break
                if f["d"] != g["d"] or i in kullanilan or not (f["hv"] >= esik or esik == 0):
                    continue
                zl, zu = max(g["a"], f["a"]), min(g["u"], f["u"])
                if zu > zl:
                    secilen = (i, f, zl, zu)
                    break
            if not secilen:
                continue
            i, f, zl, zu = secilen
            kullanilan.add(i)
            d = g["d"]
            k0 = int(np.searchsorted(t, f["t"]))
            if k0 < 200 or k0 >= n - 400:
                continue
            kap = c[k0 - 1]
            uzak = {"bolge": zl if d > 0 else zu, "form": f["a"] if d > 0 else f["u"],
                    "gunluk": g["a"] if d > 0 else g["u"]}
            girisler = {"cizgi": f["line"], "bolge": zu if d > 0 else zl, "piyasa": kap}
            for g_ad, lim in girisler.items():
                for s_ad, sv in uzak.items():
                    stop = sv * (0.999 if d > 0 else 1.001)
                    # limit fiyat zaten geçilmişse (long: kapanış limitin altında) piyasadan girilir
                    piyasa = g_ad == "piyasa" or ((kap <= lim) if d > 0 else (kap >= lim))
                    e = kap if piyasa else lim
                    risk = d * (e - stop)
                    if risk < 0.003 * e or risk > 0.15 * e:
                        continue
                    if piyasa:
                        mm, ilk_say = k0, True
                    else:
                        seg = slice(k0, min(k0 + LIMIT_MUM, n))
                        dol = (l[seg] <= e) if d > 0 else (h[seg] >= e)
                        kac = (h[seg] >= e + risk) if d > 0 else (l[seg] <= e - risk)
                        jd = int(np.argmax(dol)) if dol.any() else len(dol)
                        jk = int(np.argmax(kac)) if kac.any() else len(kac)
                        if jd >= len(dol) or jk < jd:
                            continue
                        mm, ilk_say = k0 + jd, False
                    tl, th = iz["4"]
                    dl, dh = iz["1"]
                    res = sim(d, e, stop, mm, min(mm + UFUK, n), h, l, c, tl if d > 0 else th,
                              dl if d > 0 else dh, ilk_say, maliyet_f(e, risk))
                    ts = pd.Timestamp(t[mm], unit="ms")
                    ozel = dict(coin=path.stem, esik=esik, giris=g_ad, stop=s_ad, yon=d, yil=ts.year,
                                tarih=ts.strftime("%Y-%m-%d %H:%M"), giris_fiyat=e, stop_fiyat=stop,
                                risk=risk / e, hv=f["hv"], gun_form=g["ad"], saat_form=f["ad"],
                                bekleme_saat=(f["t"] - g["t"]) / H1)
                    rows.append(dict(form="mustafa", **ozel, **dict(zip(CIKISLAR + ("mfe",), res))))
                    rr = int(rng.integers(300, n - UFUK - 10))
                    rd = 1 if rng.random() < 0.5 else -1
                    re_ = o[rr]
                    rstop = re_ * (1 - rd * risk / e)
                    rres = sim(rd, re_, rstop, rr, min(rr + UFUK, n), h, l, c, tl if rd > 0 else th,
                               dl if rd > 0 else dh, True, maliyet_f(re_, abs(re_ - rstop)))
                    rows.append(dict(form="rastgele", **{**ozel, "yon": rd}, **dict(zip(CIKISLAR + ("mfe",), rres))))
    return rows


def ozet(D: pd.DataFrame) -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    for esik in HV_ESIK:
        x = D[D.esik == esik]
        if x.empty:
            continue
        print(f"\n=== 1h hacim eşiği {esik:g}x ===")
        g = x.groupby(["giris", "stop", "form"])[list(CIKISLAR)].mean().round(3)
        g["n"] = x.groupby(["giris", "stop", "form"]).size()
        g["kazanc%"] = (x.assign(k=x.m123 > 0).groupby(["giris", "stop", "form"]).k.mean() * 100).round(0)
        g["risk%"] = (x.groupby(["giris", "stop", "form"]).risk.median() * 100).round(2)
        print(g.to_string())


if __name__ == "__main__":
    kaynak = Path(sys.argv[1])
    yollar = [kaynak] if kaynak.is_file() else sorted((kaynak / "15m").glob("*.parquet"))
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, yollar):
            rows += r
    D = pd.DataFrame(rows)
    D.to_csv(sys.argv[2], index=False)
    ozet(D)
