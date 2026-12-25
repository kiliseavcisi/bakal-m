"""Mustafa'nın elle yöntemi (826 grafik fotoğrafından): sert hareket -> fib 0.5-0.75 geri çekilme kutusu -> kutuya
iğne (likidite süpürmesi) -> gövde kapanışıyla kutunun üstüne (long) dönüş -> kutu kenarına limit (ya da kapanışta
market) giriş. Stop A = kutunun altı (fib 0.75) -%0.1, B = kutudaki iğnenin altı -%0.1. Hedef: hareketin tepesi
(fib 0), fib 1.272 uzantısı, ya da 1/2/3R; m123 = 1/3 her R'de, TP1'de stop girişe. Ücret %0.1 gidiş-dönüş.
Hareket: TF (15m / 1h) pivotları (3+3 mum) arasında en az MINMOVE oranında dip->tepe (long) / tepe->dip (short).
Karşılaştırma: aynı coinde rastgele zaman, aynı yön ve aynı risk yüzdesi.
Kullanım: python fib_test.py <veri_kökü (15m/*.parquet)> <çıktı.csv>"""
import os, sys, numpy as np, pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
FEE = 0.001
AGG = dict(open="first", high="max", low="min", close="last")
TFS = {"15min": (0.02, 96), "1h": (0.04, 192)}   # TF: (en az hareket, dokunuş bekleme 15m mum)
def ilk(m): return int(np.argmax(m)) if m.any() else len(m)
def cikis(d, e, stop, s, h, l, c, hedefler):
    r = abs(e - stop); end = min(s + 960, len(c)); H, L = h[s:end], l[s:end]
    if len(H) < 2: return None
    fav = d * ((H if d > 0 else L) - e) / r; adv = d * ((L if d > 0 else H) - e) / r
    js = ilk(adv <= -1); son = d * (c[end - 1] - e) / r; cost = FEE * e / r; out = {}
    for ad, R in hedefler.items():
        jt = ilk(fav >= R); out[ad] = (R if jt < js else (-1 if js < len(H) else son)) - cost
    kar, k, st, res = 0.0, 0, -1.0, None
    for j in range(len(H)):
        if adv[j] <= st: res = kar + (3 - k) / 3 * st; break
        while k < 3 and fav[j] >= k + 1: k += 1; kar += 1 / 3 * k; st = 0.0
        if k == 3: res = kar; break
    out["m123"] = (res if res is not None else kar + (3 - k) / 3 * son) - cost
    return out
def pivotlar(x, n=3):
    h, l = x.high.values, x.low.values; ph, pl = [], []
    for i in range(n, len(h) - n):
        if h[i] == h[i - n:i + n + 1].max(): ph.append(i)
        if l[i] == l[i - n:i + n + 1].min(): pl.append(i)
    return ph, pl
_btc = None
def coin(path):
    global _btc
    df = pd.read_parquet(path).set_index("date").sort_index()
    if len(df) < 20000: return []
    if _btc is None:
        b = pd.read_parquet(path.parent / "BTC.parquet").set_index("date").sort_index().resample("4h").agg(AGG).dropna()
        _btc = (b.close > b.close.ewm(span=200, adjust=False).mean()).shift(1)
    c4 = df.resample("4h").agg(AGG).dropna(); e50 = c4.close.ewm(span=50, adjust=False).mean()
    cu = ((c4.close > e50) & (e50 > e50.shift(10))).shift(1); cd = ((c4.close < e50) & (e50 < e50.shift(10))).shift(1)
    t = df.index; o, h, l, c = (df[k].values for k in ("open", "high", "low", "close")); n = len(c)
    v = df["volume"].values if "volume" in df else np.ones(n)
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32); rows = []
    for tf, (minmove, bekle) in TFS.items():
        x = df.resample(tf).agg(AGG).dropna(); step = pd.Timedelta(tf)
        ph, pl = pivotlar(x)
        sw = sorted([(i, 1) for i in ph] + [(i, -1) for i in pl])
        son_j = -1
        for (i0, k0), (i1, k1) in zip(sw, sw[1:]):
            if k0 == k1: continue
            d = 1 if k0 == -1 else -1                     # dip->tepe = long kurulumu
            A = x.low.iat[i0] if d > 0 else x.high.iat[i0]  # hareketin başı (fib 1)
            B = x.high.iat[i1] if d > 0 else x.low.iat[i1]  # hareketin ucu (fib 0)
            m = abs(B - A)
            if m < minmove * A: continue
            zt = B - d * 0.5 * m; zb = B - d * 0.75 * m     # long: zt kutunun üstü, zb altı
            k = int(t.searchsorted(x.index[i1 + 3] + step))  # pivot onayı (3 mum sonra)
            if k <= son_j or k >= n - 1100: continue
            dok = None; ext = None; j = None
            for q in range(k, min(k + bekle, n)):
                if (l[q] < A) if d > 0 else (h[q] > A): break           # hareketin başı kırıldı: iptal
                if dok is None and ((h[q] > B) if d > 0 else (l[q] < B)): break   # kutuya gelmeden yeni uç
                if (l[q] <= zt) if d > 0 else (h[q] >= zt):
                    dok = q if dok is None else dok
                    ext = l[q] if ext is None or (d > 0 and l[q] < ext) else (h[q] if ext is None or (d < 0 and h[q] > ext) else ext)
                    if d > 0: ext = min(ext, l[q])
                    else: ext = max(ext, h[q])
                if dok is not None and q > dok and ((c[q] > zt) if d > 0 else (c[q] < zt)): j = q; break
                if dok is not None and dok == q and ((c[q] > zt) if d > 0 else (c[q] < zt)) and \
                        ((l[q] < zt) if d > 0 else (h[q] > zt)): j = q; break   # aynı mumda iğne + gövde dönüş
            if j is None: continue
            son_j = j
            ts = t[j]; bu = _btc.asof(ts); cuu = cu.asof(ts); cdd = cd.asof(ts)
            trend = int(bool(bu) == (d > 0) and bool(cuu if d > 0 else cdd))
            hv = float(v[j] / v[j - 96:j].mean()) if j >= 96 and v[j - 96:j].mean() > 0 else np.nan
            derin = abs(B - ext) / m   # iğnenin fib derinliği (0.5-0.75 kutu; >0.75 kutunun altına sarktı)
            for st_ad, stop in (("A", zb - d * 0.001 * zb), ("B", ext - d * 0.001 * ext)):
                for gir_ad in ("limit", "kapanis"):
                    if gir_ad == "limit":
                        e = zt; risk = abs(e - stop)
                        if risk <= 0 or d * (e - stop) <= 0: continue
                        seg = slice(j + 1, min(j + 25, n))
                        dol = (l[seg] <= e) if d > 0 else (h[seg] >= e)
                        kac = (h[seg] >= e + risk) if d > 0 else (l[seg] <= e - risk)
                        jd, jk = ilk(dol), ilk(kac)
                        if jd >= len(dol) or jk < jd: continue
                        mm = j + 1 + jd
                        if (l[mm] <= stop) if d > 0 else (h[mm] >= stop): res = None
                    else:
                        mm = j + 1; e = o[mm]; risk = abs(e - stop)
                        if risk <= 0 or d * (e - stop) <= 0: continue
                    rp = risk / e
                    if rp < 0.003 or rp > 0.12: continue
                    hed = {"r1": 1, "r2": 2, "r3": 3, "tepe": abs(B - e) / risk, "f1272": abs(B + d * 0.272 * m - e) / risk}
                    if gir_ad == "limit" and ((l[mm] <= stop) if d > 0 else (h[mm] >= stop)):
                        res = {k_: -1 - FEE * e / risk for k_ in list(hed) + ["m123"]}
                    else:
                        res = cikis(d, e, stop, mm + (0 if gir_ad == "kapanis" else 0), h, l, c, hed)
                    if not res: continue
                    rr = int(rng.integers(500, n - 1000)); re_ = o[rr]
                    rres = cikis(d, re_, re_ * (1 - d * rp), rr, h, l, c, {k_: v_ for k_, v_ in hed.items()})
                    ozel = dict(coin=path.stem, tf=tf, yon=d, stop_tipi=st_ad, giris=gir_ad, risk=rp, trend=trend, hv=hv,
                                derin=derin, hareket=m / A, hedef_tepe=hed["tepe"], yil=int(ts.year))
                    rows.append(dict(form="fib", **ozel, **res))
                    if rres: rows.append(dict(form="rastgele", **ozel, **rres))
    return rows
if __name__ == "__main__":
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, sorted((Path(sys.argv[1]) / "15m").glob("*.parquet"))): rows += r
    D = pd.DataFrame(rows); D.to_csv(sys.argv[2], index=False)
    for (tf, st, g), x in D.groupby(["tf", "stop_tipi", "giris"]):
        f, r = x[x.form == "fib"], x[x.form == "rastgele"]
        print(f"{tf:5s} stop {st} {g:7s} n={len(f):6d} risk %{100*f.risk.median():.2f} | " + " ".join(
            f"{k} {f[k].mean():+.3f}/{r[k].mean():+.3f}" for k in ("r1", "r2", "tepe", "f1272", "m123")))
