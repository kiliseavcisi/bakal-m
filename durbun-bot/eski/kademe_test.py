"""Kutu zaman dilimi -> onay zaman dilimi kademe testi (5m taban veri).
Her (kutu TF, onay TF) çifti ayrı ayrı: tek formasyon kutusu (dürbün + at nalı), dokunuş 48 saat,
ic2 swing kırılımı (onay TF kapanışı), fib 0.618 limit, stop = bölgedeki uç (%1'den darsa genişletilir),
iz süren stop çıkışı (5m üzerinde, 10 gün). Filtre sütunları: btc/coin trendi, hacim oranı, 24 saat denge.
Veri: <klasor>/5m/<COIN>.parquet (date,open,high,low,close,volume) + <klasor>/taker/<COIN>.parquet (date,volume,taker).
Kullanım: python3 kademe_test.py <veri_klasoru> <cikti.csv>"""
import sys, numpy as np, pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from pattern import Candle, detect, detect_nal, nal_box

FEE = 0.001; FIB = 0.618; STOPMIN = 0.01; H = 3_600_000
AGG = dict(open="first", high="max", low="min", close="last", volume="sum", taker="sum")
KUTU = {"15min": 900_000, "30min": 1_800_000, "1h": H, "2h": 2 * H, "4h": 4 * H,
        "6h": 6 * H, "12h": 12 * H, "1D": 24 * H}
ONAY = {"5min": 300_000, "15min": 900_000, "1h": H}


def ilk(m): return int(np.argmax(m)) if m.any() else len(m)


def iz_cik(d, e, stop, s, h, l, c):
    risk = abs(e - stop); end = min(s + 2880, len(c)); Hh, Ll = h[s:end], l[s:end]
    if len(Hh) < 2: return None
    fav = d * ((Hh if d > 0 else Ll) - e) / risk; adv = d * ((Ll if d > 0 else Hh) - e) / risk
    fav = fav.copy(); fav[0] = -np.inf   # dolum mumunda kâr sayılmaz
    son = d * (c[end - 1] - e) / risk; cost = FEE * e / risk
    Mx = np.maximum.accumulate(fav)
    st_ = np.concatenate(([-1.0], np.maximum(np.floor(Mx[:-1]) - 1, -1.0)))
    jx = ilk(adv <= st_)
    return (st_[jx] if jx < len(Hh) else son) - cost, float(np.nanmax(fav[1:])) if len(fav) > 1 else 0.0


def kutular(df, tf, step):
    x = df.resample(tf).agg(AGG).dropna()
    T = (x.index.astype("int64") // 10**6).values
    cs = [Candle(int(T[i]), r.open, r.high, r.low, r.close) for i, r in enumerate(x.itertuples())]
    out = []
    for i in range(3, len(cs)):
        w = cs[i - 3:i + 1]
        for nal in (False, True):
            sig = detect_nal(w) if nal else detect(w)
            if not sig: continue
            if nal: a_, u_ = nal_box(sig)
            else: a_, u_ = (min(q.low for q in w), sig.line) if sig.direction == "UP" else (sig.line, max(q.high for q in w))
            if u_ > a_: out.append((int(T[i]) + step, 1 if sig.direction == "UP" else -1, a_, u_, int(nal)))
    return out


_btc = None


def coin(path):
    global _btc
    df = pd.read_parquet(path).set_index("date").sort_index(); df.index = df.index.as_unit("ns")
    tk = pd.read_parquet(path.parent.parent / "taker" / path.name).set_index("date").sort_index(); tk.index = tk.index.as_unit("ns")
    df["taker"] = tk.taker.reindex(df.index).fillna(0)
    if len(df) < 50_000: return []
    if _btc is None:
        b = pd.read_parquet(path.parent / "BTC.parquet").set_index("date").sort_index(); b.index = b.index.as_unit("ns"); b = b.resample("4h").agg(
            dict(close="last")).dropna()
        _btc = (b.close > b.close.ewm(span=200, adjust=False).mean()).shift(1)
    c4 = df.resample("4h").agg(AGG).dropna()
    e50 = c4.close.ewm(span=50, adjust=False).mean()
    cup = ((c4.close > e50) & (e50 > e50.shift(10))).shift(1); cdn = ((c4.close < e50) & (e50 < e50.shift(10))).shift(1)
    t5 = (df.index.astype("int64") // 10**6).values
    h5, l5, c5 = df.high.values, df.low.values, df.close.values
    seri = {}
    for otf, oms in ONAY.items():
        x = df if otf == "5min" else df.resample(otf).agg(AGG).dropna()
        seri[otf] = ((x.index.astype("int64") // 10**6).values, x.open.values, x.high.values, x.low.values,
                     x.close.values, x.volume.values, x.taker.values)
    rows = []
    for ktf, kms in KUTU.items():
        forms = kutular(df, ktf, kms)
        for otf, oms in ONAY.items():
            if oms >= kms or kms // oms > 96: continue   # onay kutudan küçük, en fazla 96 kat
            t, o, h, l, c, v, tb = seri[otf]; n = len(c); hiz = H // oms
            son_kur = -1
            for (tb0, d, zl, zu, nal) in forms:
                k0 = int(np.searchsorted(t, tb0))
                if k0 <= son_kur or k0 >= n - 50 or k0 < 100: continue
                yakin, uzak = (zl, zu) if d < 0 else (zu, zl)
                k1 = min(k0 + 48 * hiz, n)
                tk_ = ilk((h[k0:k1] >= yakin) if d < 0 else (l[k0:k1] <= yakin))
                if tk_ >= k1 - k0: continue
                k = k0 + tk_; ekst = h[k] if d < 0 else l[k]; iext = k; j = None
                for q in range(k, min(k + 24 * hiz, n - 2)):
                    if (c[q] > uzak) if d < 0 else (c[q] < uzak): break
                    if (h[q] > ekst) if d < 0 else (l[q] < ekst): ekst = h[q] if d < 0 else l[q]; iext = q
                    piv = None
                    for pp in range(iext - 1, k + 1, -1):
                        if pp + 2 > q: continue
                        if d < 0:
                            if l[pp] <= l[pp - 2:pp + 3].min(): piv = l[pp]; break
                        elif h[pp] >= h[pp - 2:pp + 3].max(): piv = h[pp]; break
                    if piv is None: continue
                    if (c[q] < piv) if d < 0 else (c[q] > piv):
                        if abs(ekst * (1.001 if d < 0 else 0.999) - piv) >= 0.003 * piv: j = q; break
                if j is None: continue
                son_kur = j
                uc = l[iext:j + 1].min() if d < 0 else h[iext:j + 1].max()
                seviye = uc + FIB * (ekst - uc)
                stop = ekst * (1.001 if d < 0 else 0.999)
                if abs(seviye - stop) < STOPMIN * seviye:
                    stop = seviye * (1 + STOPMIN) if d < 0 else seviye * (1 - STOPMIN)
                risk = abs(seviye - stop)
                if risk > 0.12 * seviye: continue
                # dolum: tetikten sonra 6 saat içinde (5m üzerinde), önce 1R kaçarsa iptal
                s5 = int(np.searchsorted(t5, t[j] + oms)); e5 = min(s5 + 72, len(c5))
                dol = (h5[s5:e5] >= seviye) if d < 0 else (l5[s5:e5] <= seviye)
                kac = (l5[s5:e5] <= seviye - risk) if d < 0 else (h5[s5:e5] >= seviye + risk)
                jd, jk = ilk(dol), ilk(kac)
                if jd >= len(dol) or jk < jd: continue
                mm = s5 + jd
                if (h5[mm] >= stop) if d < 0 else (l5[mm] <= stop): iz, mfe = -1 - FEE * seviye / risk, 0.0
                else:
                    r_ = iz_cik(d, seviye, stop, mm, h5, l5, c5)
                    if not r_: continue
                    iz, mfe = r_
                ts = pd.Timestamp(t[j], unit="ms", tz="UTC")
                ort = v[j - 96:j].mean() if j >= 96 else 0
                sv = v[max(0, j - 24 * hiz):j + 1].sum()
                dg = d * (2 * tb[max(0, j - 24 * hiz):j + 1].sum() - sv) / sv if sv > 0 else np.nan
                bu = _btc.asof(ts); cu = cup.asof(ts) if d > 0 else cdn.asof(ts)
                rows.append(dict(coin=path.stem, kutu=ktf, onay=otf, nal=nal, yon=d, tt=int(t[j]),
                                 ay=ts.strftime("%Y-%m"), risk=risk / seviye, iz=iz, mfe=mfe,
                                 hv=float(v[j] / ort) if ort > 0 else np.nan, denge=dg,
                                 btc=int(bool(bu) == (d > 0)) if bu == bu else 0, coin_tr=int(bool(cu)) if cu == cu else 0))
    return rows


if __name__ == "__main__":
    yollar = sorted((Path(sys.argv[1]) / "5m").glob("*.parquet"))
    rows = []
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(coin, yollar):
            rows += r; print(len(rows), flush=True)
    pd.DataFrame(rows).to_csv(sys.argv[2], index=False)
    print("bitti")
