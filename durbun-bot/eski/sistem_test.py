"""Grubun sistemi uçtan uca: büyük TF'de formasyon -> kutuya dönüş -> alt TF'de confirme (ChoCh)
-> kutudan LİMİT emir.

  1. Üst TF (4h / 1d / 1w) dürbün veya at nalı; kutu = [en düşük iğne, gövde çizgisi] (düşüşte tersi).
  2. En fazla BEKLE üst-mum içinde fiyat kutuya döner.
  3. Dokunuştan sonra en fazla 48 alt-TF mumu içinde formasyon yönünde ChoCh (5/5 pivot, kapanış).
     Bu arada fiyat kutunun 0.5 boy ötesine giderse iptal.
  4. ChoCh'tan sonra kutuya limit emir: "ust" = kutunun yakın kenarı, "orta" = kutunun ortası (meq).
     Emir 96 alt-TF mumu geçerli; dolmadan fiyat 3R kaçarsa iptal.
     "ltf" = alt TF kutusu: confirme hareketinin başladığı dip/tepe mumu; limit üst kenarında,
     stop altında (küçük stop).
  5. Stop = kutunun uzak kenarı ile dokunuştan sonraki en uç iğnenin ötesi (%0.1 pay).
Çıkışlar (R, %0.1 komisyon): r1/r2/r3, b2 (girişten 2x formasyon boyu), m123 (Mustafa: 1/2/3R
üçte bir, TP1'de stop girişe), grup (0.5/1/1.5/2R dörtte bir, TP2'de stop girişe).
Her işlem için aynı risk ile rastgele zaman + rastgele yön karşılaştırması yazılır.
Özellikler: T = coinin günlük trendi işlem yönünde, B = BTC günlük trendi işlem yönünde.

Kullanım: python sistem_test.py VERI --htf 1d --ltf 1h [--bekle 10] [--giris ust|orta]
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from pattern import Candle, detect, detect_nal, nal_box
from structure import structure_events

FEE = 0.001
AGG = dict(open="first", high="max", low="min", close="last")
KOD = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D", "1w": "W-MON"}


def ilk(m):
    return int(np.argmax(m)) if m.any() else len(m)


def ornek(df, tf):
    x = df if tf == "15m" else df.resample(KOD[tf], label="left", closed="left").agg(AGG).dropna()
    t = (x.index.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11:
        t = (x.index.astype("int64") // 10**3).to_numpy()
    return t, *(x[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))


def gunluk_trend(df):
    d = df.resample("1D").agg(AGG).dropna()
    e = d.close.ewm(span=50, adjust=False).mean()
    tr = np.sign(d.close - e) * (np.sign(d.close - e) == np.sign(e.diff(5)))
    return tr.shift(1)  # o gün içinde bilinen: önceki günün kapanışı


def cikislar(d, e, stop, s, h, l, c, boy, ufuk, dolum):
    risk = abs(e - stop)
    end = min(s + ufuk, len(c))
    H, L = h[s:end], l[s:end]
    if len(H) < 2:
        return None
    fav = d * ((H if d > 0 else L) - e) / risk
    adv = d * ((L if d > 0 else H) - e) / risk
    if dolum:  # limit dolum mumunda hedef sayılmaz (sıra bilinmez), stop sayılır
        fav = fav.copy()
        fav[0] = -np.inf
    son = d * (c[end - 1] - e) / risk
    js = ilk(adv <= -1)
    cost = FEE * e / risk
    out = {}

    def hedef(r):
        jt = ilk(fav >= r)
        return r if jt < js else (-1.0 if js < len(H) else son)

    for ad, r in (("r1", 1.0), ("r2", 2.0), ("r3", 3.0), ("b2", 2 * boy / risk)):
        out[ad] = hedef(r) - cost

    def kademe(adimlar, be_k):
        kar, k, st, n = 0.0, 0, -1.0, len(adimlar)
        for j in range(len(H)):
            if adv[j] <= st:
                return kar + (n - k) / n * st
            while k < n and fav[j] >= adimlar[k]:
                kar += adimlar[k] / n
                k += 1
                if k >= be_k:
                    st = 0.0
            if k == n:
                return kar
        return kar + (n - k) / n * son

    out["m123"] = kademe((1.0, 2.0, 3.0), 1) - cost
    out["grup"] = kademe((0.5, 1.0, 1.5, 2.0), 2) - cost
    out["tp1"] = int(ilk(fav >= 0.5) < js)
    return out


def coin(args):
    path, htf, ltf, bekle, giris, pay = args
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close"]).set_index("date").sort_index()
    btc = pd.read_parquet(path.parent / "BTC.parquet", columns=["date", "close", "open", "high", "low"]).set_index("date").sort_index()
    t, o, h, l, c = ornek(df, ltf)
    T, O, Hh, Ll, C = ornek(df, htf)
    n = len(c)
    if n < 2000 or len(C) < 40:
        return []
    per = int(np.median(np.diff(T[:50])))
    ltf_ms = int(np.median(np.diff(t[:50])))
    ufuk = int(10 * 86_400_000 / ltf_ms) if htf != "1w" else int(30 * 86_400_000 / ltf_ms)
    tr, btr = gunluk_trend(df), gunluk_trend(btc)
    gun = lambda ms, s: s.asof(pd.Timestamp(ms, unit="ms", tz="UTC")) if len(s) else 0
    pc = np.r_[c[0], c[:-1]]
    A = pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).ewm(alpha=1 / 14, adjust=False).mean().values
    cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i]) for i in range(n)]
    ev = structure_events(cs, 5, 5, "close")
    ev_idx = np.array([e.index for e in ev])
    hc = [Candle(int(T[i]), O[i], Hh[i], Ll[i], C[i]) for i in range(len(C))]
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    rows = []
    for i in range(3, len(hc) - 1):
        w = hc[i - 3:i + 1]
        for form, sig in (("durbun", detect(w)), ("nal", detect_nal(w))):
            if not sig:
                continue
            d = 1 if sig.direction == "UP" else -1
            hi, lo = max(x.high for x in w), min(x.low for x in w)
            boy = hi - lo
            alt, ust = nal_box(sig) if form == "nal" else ((lo, sig.line) if d > 0 else (sig.line, hi))
            if ust <= alt or boy <= 0:
                continue
            kap = T[i] + per
            k0 = int(np.searchsorted(t, kap))
            k1 = min(int(np.searchsorted(t, T[i] + per * (bekle + 1))), n)
            if k0 >= n - 2:
                continue
            yakin = ust if d > 0 else alt
            k = k0 + ilk((l[k0:k1] <= yakin) if d > 0 else (h[k0:k1] >= yakin))
            if k >= k1:
                continue
            p = int(np.searchsorted(ev_idx, k))
            ch = None
            while p < len(ev) and ev[p].index <= k + 48:
                if ev[p].kind == "CHOCH" and ev[p].direction == sig.direction:
                    ch = ev[p]
                    break
                p += 1
            if ch is None:
                continue
            j = ch.index
            ara = l[k:j + 1].min() if d > 0 else h[k:j + 1].max()
            if (ara < alt - 0.5 * boy) if d > 0 else (ara > ust + 0.5 * boy):
                continue
            if giris == "ltf":
                # alt TF kutusu: confirme hareketinin başladığı dip mumu (dokunuştan ChoCh'a kadarki en uç mum)
                q = k + int(np.argmin(l[k:j + 1]) if d > 0 else np.argmax(h[k:j + 1]))
                if d > 0:
                    k_alt, k_ust = l[q], max(o[q], c[q])
                else:
                    k_alt, k_ust = min(o[q], c[q]), h[q]
                if k_ust - k_alt < 0.002 * c[j]:  # gövde çok ince: mumun tamamı
                    k_alt, k_ust = l[q], h[q]
                # nefes payı: alt TF ATR'sinin "pay" katı kadar kutunun ötesi
                stop = (k_alt - pay * A[j]) * 0.999 if d > 0 else (k_ust + pay * A[j]) * 1.001
                lim = k_ust if d > 0 else k_alt
            else:
                stop = ((min(alt, ara) - pay * A[j]) * 0.999) if d > 0 else ((max(ust, ara) + pay * A[j]) * 1.001)
                lim = yakin if giris == "ust" else (alt + ust) / 2
            if d * (lim - stop) <= 0:
                continue
            risk = abs(lim - stop)
            if risk < 0.003 * lim:
                continue
            # limit emir: ChoCh mumundan sonra; dolmadan 3R kaçarsa iptal
            m0, m1 = j + 1, min(j + 97, n)
            if m0 >= n - 2:
                continue
            dol = (l[m0:m1] <= lim) if d > 0 else (h[m0:m1] >= lim)
            kac = (h[m0:m1] >= lim + 3 * risk) if d > 0 else (l[m0:m1] <= lim - 3 * risk)
            jd, jk = ilk(dol), ilk(kac)
            if jd >= len(dol) or jk < jd:
                continue
            m = m0 + jd
            e = min(o[m], lim) if d > 0 else max(o[m], lim)
            res = cikislar(d, e, stop, m, h, l, c, boy, ufuk, True)
            if res is None:
                continue
            ozel = dict(coin=path.stem, yon=d, yil=pd.Timestamp(t[m], unit="ms").year, risk=abs(e - stop) / e,
                        T=int(gun(t[m], tr) == d), B=int(gun(t[m], btr) == d))
            rows.append(dict(form=form, **ozel, **res))
            rr = int(rng.integers(50, n - 10))
            rd = 1 if rng.random() < 0.5 else -1
            re_ = o[rr]
            rres = cikislar(rd, re_, re_ - rd * ozel["risk"] * re_, rr, h, l, c, boy / e * re_, ufuk, False)
            if rres:
                rows.append(dict(form="rastgele", **{**ozel, "yon": rd, "yil": pd.Timestamp(t[rr], unit="ms").year,
                                                     "T": int(gun(t[rr], tr) == rd), "B": int(gun(t[rr], btr) == rd)},
                                 **rres))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("veri")
    ap.add_argument("--htf", default="1d")
    ap.add_argument("--ltf", default="1h")
    ap.add_argument("--bekle", type=int, default=10)
    ap.add_argument("--giris", default="ust", choices=["ust", "orta", "ltf"])
    ap.add_argument("--pay", type=float, default=0.0, help="stop nefes payı: alt TF ATR katı")
    ap.add_argument("--csv", default="")
    a = ap.parse_args()
    files = sorted((Path(a.veri) / "15m").glob("*.parquet"))
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, [(f, a.htf, a.ltf, a.bekle, a.giris, a.pay) for f in files]):
            rows += r
    D = pd.DataFrame(rows)
    if a.csv:
        D.to_csv(a.csv, index=False)
    print(f"\n=== {a.htf} formasyon -> {a.ltf} confirme -> kutudan limit ({a.giris}), stop payı {a.pay:g} ATR ===")
    EX = ("r2", "b2", "m123", "grup")
    for ad, x in (("dürbün", D[D.form == "durbun"]), ("at nalı", D[D.form == "nal"]),
                  ("dürbün+nal, T+B (trend)", D[(D.form != "rastgele") & (D["T"] == 1) & (D.B == 1)]),
                  ("rastgele", D[D.form == "rastgele"]),
                  ("rastgele, T+B", D[(D.form == "rastgele") & (D["T"] == 1) & (D.B == 1)])):
        if x.empty:
            continue
        print(f"{ad:26s} n={len(x):5d} risk %{100 * x.risk.median():.2f} TP1(0.5R) %{100 * x.tp1.mean():.0f} | "
              + " ".join(f"{k} {x[k].mean():+.3f}(IS {x[x.yil <= 2023][k].mean():+.3f}/OOS {x[x.yil >= 2024][k].mean():+.3f})"
                         for k in EX))


if __name__ == "__main__":
    main()
