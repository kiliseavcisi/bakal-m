"""Çoklu zaman dilimi araştırması: 4h bağlam (kalite koşulları) + 1h dürbün tetiği.

Her 1 saatlik dürbün / at nalı için:
  - 1h özellikleri: önceki 20 mum hareketi, hacim oranı, son mum gövdesi (ATR)
  - 4h bağlamı (son KAPANMIŞ 4h mumu): coin EMA50 tarafı + eğimi, BTC EMA200 tarafı
  - sonuçlar (giriş bir sonraki 1h açılışı, stop 1.5 ATR(1h)):
      tp03 / tp05 / tp1 : 0.3R / 0.5R / 1R hedefe stoptan önce ulaştı mı (1/0) ve R'si
      riz               : kaydırmalı stop (her +1R'de 1R) R'si
Rastgele 1h mumları da aynı özelliklerle eklenir (form=rastgele).

Kullanım: python arastirma_1h.py VERI_KLASORU cikti.csv   (VERI/15m/*.parquet)
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pattern import Candle, Signal, detect, detect_nal
from strateji_tarama import atr, ema

FEE = 0.001


def resample(path: Path):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close", "volume"]).set_index("date").sort_index()
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    out = []
    for tf in ("1h", "4h"):
        x = df.resample(tf).agg(agg).dropna()
        t = (x.index.astype("int64") // 10**6).to_numpy()
        if t[0] < 10**11:
            t = (x.index.astype("int64") // 10**3).to_numpy()
        out.append((t, *(x[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close", "volume"))))
    return out


def sonuc(i, d, o, h, l, c, A):
    k = i + 1
    e = o[k]
    risk = 1.5 * A[i]
    if not np.isfinite(risk) or risk < 0.002 * e:
        return None
    end = min(k + 500, len(c))
    H, L = h[k:end], l[k:end]
    cost = FEE * e / risk
    stop = e - d * risk
    hs = (L <= stop) if d > 0 else (H >= stop)
    js = int(np.argmax(hs)) if hs.any() else len(H)
    out = {}
    for ad, r in (("tp03", 0.3), ("tp05", 0.5), ("tp1", 1.0), ("tp2", 2.0)):
        tp = e + d * r * risk
        ht = (H >= tp) if d > 0 else (L <= tp)
        jt = int(np.argmax(ht)) if ht.any() else len(H)
        hit = jt < js
        out[ad] = int(hit)
        out["r_" + ad] = round((r if hit else -1.0) - cost, 3)
    # kaydırmalı stop
    trail, best, riz = -1.0, 0, None
    for j in range(len(H)):
        lv = lambda x: e + d * x * risk
        if (L[j] <= lv(trail)) if d > 0 else (H[j] >= lv(trail)):
            riz = trail
            break
        while (H[j] >= lv(best + 1)) if d > 0 else (L[j] <= lv(best + 1)):
            best += 1
            trail = best - 1.0
    if riz is None:
        riz = d * (c[end - 1] - e) / risk
    out["riz"] = round(riz - cost, 3)
    return out


def main():
    root, outp = Path(sys.argv[1]), sys.argv[2]
    files = sorted((root / "15m").glob("*.parquet"))
    b1, b4 = resample(root / "15m" / "BTC.parquet")
    bt4, bc4 = b4[0], b4[4]
    be = ema(bc4, 200)
    btc_up = {int(t): c > e for t, c, e in zip(bt4[200:], bc4[200:], be[200:])}
    rows = []
    rng = np.random.default_rng(7)
    for f in files:
        (t, o, h, l, c, v), (t4, o4, h4, l4, c4, v4) = resample(f)
        n = len(c)
        if n < 1500 or len(c4) < 300:
            continue
        A = atr(h, l, c, 14)
        A4 = atr(h4, l4, c4, 14)
        e50 = ema(c4, 50)
        e50h = ema(c, 50)
        cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i], v[i]) for i in range(n)]
        H4 = 4 * 3_600_000
        rastgele = set(rng.choice(np.arange(300, n - 2), size=min(n - 302, 1500), replace=False).tolist())
        for i in range(300, n - 2):
            # 1h mumu i kapandığında son KAPANMIŞ 4h mumu: açılışı + 4h <= bu mumun kapanışı
            kapanis = t[i] + 3_600_000
            j = int(np.searchsorted(t4, kapanis - H4, side="right")) - 1
            if j < 60:
                continue
            w = cs[i - 3:i + 1]
            cands = [("durbun", detect(w)), ("nal", detect_nal(w))]
            if i in rastgele:
                cands.append(("rastgele", Signal("UP" if rng.random() < 0.5 else "DOWN", 0.0, tuple(w))))
            for form, sig in cands:
                if not sig:
                    continue
                d = 1 if sig.direction == "UP" else -1
                res = sonuc(i, d, o, h, l, c, A)
                if res is None:
                    continue
                vol20 = np.mean(v[i - 23:i - 3])
                rows.append(dict(
                    coin=f.stem, form=form, yon=d, t=int(t[i]),
                    yil=datetime.fromtimestamp(t[i] / 1000, tz=timezone.utc).year,
                    # 4h bağlam
                    T4=int(d * (c4[j] - e50[j]) > 0 and d * (e50[j] - e50[j - 10]) > 0),
                    B4=int(btc_up.get(int(t4[j])) == (d > 0)) if int(t4[j]) in btc_up else 0,
                    P4=int(-1 <= d * (c4[j - 4] - c4[j - 24]) / A4[j] <= 2),
                    # 1h özellikleri
                    onceki20_1h=round(d * (c[i - 4] - c[i - 24]) / A[i], 2),
                    hacim_1h=round(v[i] / vol20, 2) if vol20 > 0 else 0,
                    govde_1h=round(abs(c[i] - o[i]) / A[i], 2),
                    ema50_1h=round(d * (c[i] - e50h[i]) / A[i], 2),
                    **res,
                ))
        print(f.stem, len(rows), file=sys.stderr)
    with open(outp, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"{len(rows)} satır -> {outp}")


if __name__ == "__main__":
    main()
