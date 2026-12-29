"""Kutu (arz/talep bölgesi) modeli testi - 15m.

Mantık (klasik arz/talep bölgesi kutuları):
  1. Kutu  : sert bir kırılım mumundan (gövde >= IMP*ATR ve son 20 mumun tepesini/dibini
             kapanışla kıran) hemen önceki 1-3 küçük gövdeli "baz" mum.
             Talep kutusu (LONG) = [baz dibi, baz gövde üstü]; arz kutusu (SHORT) tersi.
  2. Bekle : fiyat ilk kez kutuya geri dönsün (en fazla BEKLE mum içinde).
  3. Giriş :
       limit : kutu üst kenarına limit emir (dokunduğu mumda dolar)
       onay  : dokunuştan sonra 15m kapanış minör tepeyi (dokunuştan önceki 8 mumun en
               yükseği) geçerse kapanıştan giriş - "15dk kapanış ile confirme"
  4. Stop  : kutu dibi - 0.1 ATR  (onayda: kutu dibi ile dokunuş sonrası en dip fitilin küçüğü)
  5. Hedef : 1R / 1.5R / 2R / 3R ve "kutu boyu" hedefleri (giriş + 2.1x, 3.5x kutu = fib 1.272/1.618)
Karşılaştırma: aynı stop mesafesi ve hedeflerle rastgele zaman + rastgele yön.

Kullanım: python kutu_test.py VERI_KLASORU [--giris limit|onay] [--trend] [--imp 1.5]
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from strateji_tarama import atr, ema

FEE = 0.001
HEDEF_R = (1.0, 1.5, 2.0, 3.0)
HEDEF_KUTU = (2.1, 3.5)  # giriş + n x kutu boyu (fib 1.272 / 1.618 karşılığı)
UFUK = 500  # en fazla ~5 gün tut


def load15(path):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close"]).set_index("date").sort_index()
    t = (df.index.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11:
        t = (df.index.astype("int64") // 10**3).to_numpy()
    return t, *(df[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close"))


def ilk(mask):
    return int(np.argmax(mask)) if mask.any() else len(mask)


def sonuc(d, e, stop, s, h, l, c, kutu, dolum_mumu=False):
    """s: kontrolün başladığı mum. dolum_mumu=True: s mumunda yalnız stop sayılır
    (limit dolduğu mumda hedefin önce mi sonra mı geldiği bilinmez - temkinli). Dönüş: {hedef: R}."""
    risk = abs(e - stop)
    end = min(s + UFUK, len(c))
    H, L = h[s:end], l[s:end]
    if len(H) == 0:
        return None
    js = ilk(L <= stop) if d > 0 else ilk(H >= stop)
    cost = FEE * e / risk
    out = {}
    hedefler = [(f"{r}R", r) for r in HEDEF_R] + [(f"{k}kutu", k * kutu / risk) for k in HEDEF_KUTU]
    for ad, r in hedefler:
        tp = e + d * r * risk
        jt = ilk(H >= tp) if d > 0 else ilk(L <= tp)
        if dolum_mumu and jt == 0:
            jt = 1 + (ilk(H[1:] >= tp) if d > 0 else ilk(L[1:] <= tp))
        if jt < js:
            out[ad] = r - cost
        elif js < len(H):
            out[ad] = -1.0 - cost
        else:
            out[ad] = d * (c[end - 1] - e) / risk - cost
    return out


def coin(args):
    path, giris, imp, trend, bekle = args
    t, o, h, l, c = load15(path)
    n = len(c)
    if n < 5000:
        return []
    A = atr(h, l, c, 14)
    body = np.abs(c - o)
    e800 = ema(c, 800)  # ~4h EMA50
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    hi20 = np.array([h[max(0, j - 20):j].max() if j > 0 else h[0] for j in range(n)])
    lo20 = np.array([l[max(0, j - 20):j].min() if j > 0 else l[0] for j in range(n)])
    rows = []
    son_bitis = -1
    for j in range(1000, n - 3):
        a = A[j - 1]
        for d in (1, -1):
            if d * (c[j] - o[j]) < imp * a:
                continue
            if not ((c[j] > hi20[j]) if d > 0 else (c[j] < lo20[j])):
                continue
            # baz: j-1 ve gerisinde en fazla 3 küçük gövdeli mum
            b = j - 1
            if body[b] > 0.6 * a:
                continue
            bas = b
            while bas > j - 3 and body[bas - 1] <= 0.6 * a:
                bas -= 1
            if d > 0:
                alt = l[bas:j].min()
                ust = np.maximum(o[bas:j], c[bas:j]).max()
            else:
                ust = h[bas:j].max()
                alt = np.minimum(o[bas:j], c[bas:j]).min()
            kutu = ust - alt
            if kutu < 0.2 * a or kutu > 3 * a:
                continue
            if trend:
                if d * (c[j] - e800[j]) <= 0 or d * (e800[j] - e800[j - 160]) <= 0:
                    continue
            giris_cizgi = ust if d > 0 else alt
            # ilk geri dönüş
            k0, k1 = j + 2, min(j + 2 + bekle, n)
            if k0 >= n:
                continue
            tol = 0.0005 * giris_cizgi  # limitin dolması için çizginin biraz altına inmeli
            seg = (l[k0:k1] <= giris_cizgi - tol) if d > 0 else (h[k0:k1] >= giris_cizgi + tol)
            k = k0 + ilk(seg)
            if k >= k1 or k <= son_bitis:
                continue
            stop = (alt - 0.1 * a) if d > 0 else (ust + 0.1 * a)
            if giris == "limit":
                e = min(o[k], giris_cizgi) if d > 0 else max(o[k], giris_cizgi)
                if d * (e - stop) <= 0:
                    continue
                s = k  # dolum mumunda stop da görülürse stop say (temkinli)
            else:
                minor = h[k - 8:k + 1].max() if d > 0 else l[k - 8:k + 1].min()
                e = None
                ekstrem = l[k] if d > 0 else h[k]
                for m in range(k + 1, min(k + 25, n - 1)):
                    if (l[m] <= stop) if d > 0 else (h[m] >= stop):
                        break
                    ekstrem = min(ekstrem, l[m]) if d > 0 else max(ekstrem, h[m])
                    if (c[m] > minor) if d > 0 else (c[m] < minor):
                        e, s = c[m], m + 1
                        stop = min(stop, ekstrem - 0.1 * a) if d > 0 else max(stop, ekstrem + 0.1 * a)
                        break
                if e is None:
                    continue
            risk = abs(e - stop)
            if risk < 0.003 * e:
                continue
            res = sonuc(d, e, stop, s, h, l, c, kutu, dolum_mumu=(giris == "limit"))
            if res is None:
                continue
            yil = datetime.fromtimestamp(t[k] / 1000, tz=timezone.utc).year
            rows.append(dict(coin=path.stem, form="kutu", yon=d, yil=yil, risk_pct=risk / e, **res))
            # aynı riskle rastgele karşılaştırma
            rr = int(rng.integers(1000, n - 10))
            rd = 1 if rng.random() < 0.5 else -1
            re_ = o[rr]
            rres = sonuc(rd, re_, re_ - rd * risk / e * re_, rr, h, l, c, kutu / e * re_)
            if rres:
                ryil = datetime.fromtimestamp(t[rr] / 1000, tz=timezone.utc).year
                rows.append(dict(coin=path.stem, form="rastgele", yon=rd, yil=ryil, risk_pct=risk / e, **rres))
            son_bitis = k  # aynı coinde üst üste binmesin (basit)
    return rows


def ozet(rows, baslik):
    import pandas as pd
    df = pd.DataFrame(rows)
    if df.empty:
        print("işlem yok")
        return
    hed = [f"{r}R" for r in HEDEF_R] + [f"{k}kutu" for k in HEDEF_KUTU]
    print(f"\n=== {baslik} ===")
    print(f"kutu işlem: {(df.form == 'kutu').sum()}  ortalama risk %{100 * df[df.form == 'kutu'].risk_pct.mean():.2f}")
    for form in ("kutu", "rastgele"):
        x = df[df.form == form]
        print(f"\n[{form}]  n={len(x)}")
        print("hedef     ort.R   kazanma%   IS(2020-23)  OOS(2024-26)")
        for hd in hed:
            v = x[hd]
            isv = x[x.yil <= 2023][hd].mean()
            oos = x[x.yil >= 2024][hd].mean()
            print(f"{hd:8s} {v.mean():+.3f}   {100 * (v > 0).mean():5.1f}      {isv:+.3f}       {oos:+.3f}")
    x = df[df.form == "kutu"]
    print("\nyıllara göre (kutu, 2R):", x.groupby("yil")["2.0R"].agg(["count", "mean"]).round(3).to_dict("index"))
    print("yön (kutu, 2R):", x.groupby("yon")["2.0R"].mean().round(3).to_dict())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("veri")
    ap.add_argument("--giris", default="limit", choices=["limit", "onay"])
    ap.add_argument("--imp", type=float, default=1.5)
    ap.add_argument("--trend", action="store_true")
    ap.add_argument("--bekle", type=int, default=96)
    ap.add_argument("--coins", type=int, default=0)
    a = ap.parse_args()
    files = sorted((Path(a.veri) / "15m").glob("*.parquet"))
    if a.coins:
        files = files[:a.coins]
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, [(f, a.giris, a.imp, a.trend, a.bekle) for f in files]):
            rows += r
            print(".", end="", file=sys.stderr, flush=True)
    ozet(rows, f"giriş={a.giris} imp={a.imp} trend={a.trend} bekle={a.bekle}")


if __name__ == "__main__":
    main()
