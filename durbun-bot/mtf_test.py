"""MTF modeli geri testi (altın botlarının mantığı): günlük trend + BTC yönü, 15m dürbün, stop son N üst-TF mumunun tepesi/dibi.

Kullanım: python mtf_test.py VERI   (VERI/15m/*.parquet)
"""
import sys, numpy as np, pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from pattern import Candle, detect
S = Path(sys.argv[1]); FEE = 0.001; UFUK = 96 * 10
AGG = dict(open="first", high="max", low="min", close="last")
def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().values
def ilk(m): return int(np.argmax(m)) if m.any() else len(m)
def cik(d, e, stop, s, h, l, c):
    risk = abs(e - stop); end = min(s + UFUK, len(c)); H, L = h[s:end], l[s:end]
    if len(H) < 2: return None
    fav = d * ((H if d > 0 else L) - e) / risk; adv = d * ((L if d > 0 else H) - e) / risk
    son = d * (c[end-1] - e) / risk; js = ilk(adv <= -1); cost = FEE * e / risk
    out = {}
    for r in (1.0, 2.0, 3.0):
        jt = ilk(fav >= r); out[f"r{int(r)}"] = (r if jt < js else (-1 if js < len(H) else son)) - cost
    best = np.maximum.accumulate(fav)
    lvl = np.r_[-1.0, np.where(best[:-1] >= 1, np.floor(best[:-1]) - 1, -1.0)]
    jk = ilk(adv <= lvl); out["kay"] = (lvl[jk] if jk < len(H) else son) - cost
    # grup: TP 0.5/1/1.5/2R çeyrekler, TP2'de stop girişe
    kar, k, stop_r = 0.0, 0, -1.0; res = None
    for j in range(len(H)):
        if adv[j] <= stop_r: res = kar + (4 - k) / 4 * stop_r; break
        while k < 4 and fav[j] >= 0.5 * (k + 1):
            k += 1; kar += 0.25 * 0.5 * k
            if k >= 2: stop_r = 0.0
        if k == 4: res = kar; break
    out["grup"] = (res if res is not None else kar + (4 - k) / 4 * son) - cost
    out["tp1"] = int(ilk(fav >= 0.5) < js)
    return out
def coin(path):
    df = pd.read_parquet(path).set_index("date").sort_index()
    btc = pd.read_parquet(path.parent / "BTC.parquet").set_index("date").sort_index()
    t = df.index; o, h, l, c = (df[k].values for k in ("open", "high", "low", "close"))
    n = len(c)
    if n < 20000: return []
    d1 = df.resample("1D").agg(AGG).dropna(); b1 = btc.resample("1D").agg(AGG).dropna()
    e1 = pd.Series(ema(d1.close.values, 50), d1.index); be = pd.Series(ema(b1.close.values, 50), b1.index)
    # günlük trend (önceki kapanmış gün): +1/-1/0
    tr = np.sign(d1.close - e1) * ((np.sign(d1.close - e1) == np.sign(e1.diff(5))))
    btr = np.sign(b1.close - be)
    tr = tr.shift(1).reindex(t, method="ffill").fillna(0).values
    btr = btr.shift(1).reindex(btc.index.union(t), method="ffill").reindex(t).fillna(0).values
    h4 = df.resample("4h").agg(AGG).dropna(); h1 = df.resample("1h").agg(AGG).dropna()
    def uc(T, N, tf):  # her 15m mum için: son N KAPANMIŞ üst TF mumunun tepe/dip
        hh = T.high.rolling(N).max().shift(1); ll = T.low.rolling(N).min().shift(1)
        return hh.reindex(t, method="ffill").values, ll.reindex(t, method="ffill").values
    S4 = uc(h4, 6, "4h"); S1 = uc(h1, 10, "1h")
    cs = [Candle(0, o[i], h[i], l[i], c[i]) for i in range(n)]
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    rows = []; mesgul = -1
    for i in range(3000, n - 2):
        d = int(tr[i])
        if d == 0 or btr[i] != d: continue
        sig = detect(cs[i-3:i+1]); form = None
        if sig and (1 if sig.direction == "UP" else -1) == d: form = "durbun"
        elif rng.random() < 0.01: form = "rastgele"
        if not form or i <= mesgul: continue
        e = o[i+1]
        for ad, (HH, LL) in (("orion_4hx6", S4), ("leo_1hx10", S1)):
            stop = (LL[i] * 0.999) if d > 0 else (HH[i] * 1.001)
            if not np.isfinite(stop) or d * (e - stop) <= 0: continue
            risk = abs(e - stop) / e
            if risk < 0.003 or risk > 0.15: continue
            r = cik(d, e, stop, i + 1, h, l, c)
            if r: rows.append(dict(form=form, stop_tipi=ad, yil=t[i].year, risk=risk, **r))
        if form == "durbun": mesgul = i + 16
    return rows
if __name__ == "__main__":
    files = sorted((S / "15m").glob("*.parquet")); rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, files): rows += r
    D = pd.DataFrame(rows)
    for (st, f), x in D.groupby(["stop_tipi", "form"]):
        print(f"{st:11s} {f:8s} n={len(x):6d} risk %{100*x.risk.median():.2f} TP1(0.5R) %{100*x.tp1.mean():.0f} | " +
              " ".join(f"{k} {x[k].mean():+.3f}(IS {x[x.yil<=2023][k].mean():+.3f}/OOS {x[x.yil>=2024][k].mean():+.3f})" for k in ("grup", "r2", "kay")))
