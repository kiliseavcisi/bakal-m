"""Formasyon araştırma verisi: her dürbün / at nalı için oluştuğu andaki özellikler + sonuç.

Çıktı: CSV (bir satır = bir formasyon). Sonuçlar:
  r2   : formasyon kapanışından sonraki mumun açılışında giriş, stop 1.5 ATR, hedef 2R
  riz  : aynı giriş, 3 ATR izleyen stop
  mfe  : stop olmadan önce lehte gidilen en uzak mesafe (R)
Özellikler formasyonun 4. mumu kapandığı anda bilinen bilgilerden hesaplanır (geleceğe bakmaz).
"yön_" ile başlayanlar işlem yönüne göre işaretlenmiştir: + değer = işlem yönünde.

Kullanım: python arastirma.py VERI_KLASORU cikti.csv
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from filters import cmf, key_levels, near_level, rsi
from pattern import Candle, detect, detect_nal, is_star
from strateji_tarama import atr, ema, load


def breadth_map(files):
    tot, bel = {}, {}
    for f in files:
        t, o, h, l, c, v = load(f, "4h")
        if len(c) < 260:
            continue
        e = ema(c, 200)
        for i in range(200, len(c)):
            tot[t[i]] = tot.get(t[i], 0) + 1
            bel[t[i]] = bel.get(t[i], 0) + (c[i] < e[i])
    return {k: bel[k] / tot[k] for k in tot if tot[k] >= 10}


def outcome(i, d, o, h, l, c, A):
    k = i + 1
    if k >= len(c) - 2:
        return None
    e = o[k]
    risk = 1.5 * A[i]
    if not np.isfinite(risk) or risk < 0.002 * e:
        return None
    end = min(k + 300, len(c))
    H, L, C, AT = h[k:end], l[k:end], c[k:end], A[k:end]
    cost = 0.001 * e / risk
    stop, tp = e - d * risk, e + d * 2 * risk
    hs = (L <= stop) if d > 0 else (H >= stop)
    ht = (H >= tp) if d > 0 else (L <= tp)
    js = int(np.argmax(hs)) if hs.any() else len(H)
    jt = int(np.argmax(ht)) if ht.any() else len(H)
    r2 = (-1 if js <= jt else 2) - cost if min(js, jt) < len(H) else d * (C[-1] - e) / risk - cost
    fav = (np.maximum.accumulate(H) - e) if d > 0 else (e - np.minimum.accumulate(L))
    mfe = float(fav[js - 1] / risk) if js > 0 else 0.0
    if d > 0:
        lvl = np.maximum.accumulate(np.maximum(stop, np.maximum.accumulate(H) - 3 * AT))
        lvl = np.r_[stop, lvl[:-1]]
        out = L <= lvl
    else:
        lvl = np.minimum.accumulate(np.minimum(stop, np.minimum.accumulate(L) + 3 * AT))
        lvl = np.r_[stop, lvl[:-1]]
        out = H >= lvl
    j = int(np.argmax(out)) if out.any() else None
    riz = (d * (lvl[j] - e) / risk if j is not None else d * (C[-1] - e) / risk) - cost
    return round(r2, 3), round(riz, 3), round(mfe, 2)


def main():
    root, out = Path(sys.argv[1]), sys.argv[2]
    files = sorted((root / "4h").glob("*.parquet"))
    BR = breadth_map(files)
    btc = load(root / "4h" / "BTC.parquet", "4h")
    btc_t, btc_c = btc[0], btc[4]
    btc_e = ema(btc_c, 200)
    btc_pos = {int(t): (c > e) for t, c, e in zip(btc_t, btc_c, btc_e)}
    rows = []
    for f in files:
        t, o, h, l, c, v = load(f, "4h")
        n = len(c)
        if n < 300:
            continue
        A = atr(h, l, c, 14)
        e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200)
        cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i], v[i]) for i in range(n)]
        R = rsi(cs)
        F = cmf(cs)
        KL = key_levels(cs)
        rnd = np.random.default_rng(abs(hash(f.stem)) % 2**32)
        rastgele = set(rnd.choice(np.arange(210, n - 2), size=min(n - 212, 600), replace=False).tolist())
        for i in range(210, n - 2):
            w = cs[i - 3:i + 1]
            cands = [("durbun", detect(w)), ("nal", detect_nal(w))]
            if i in rastgele:  # karşılaştırma: formasyon olmayan rastgele mum, rastgele yön
                from pattern import Signal
                cands.append(("rastgele", Signal("UP" if rnd.random() < 0.5 else "DOWN", 0.0, tuple(w))))
            for form, sig in cands:
                if not sig:
                    continue
                d = 1 if sig.direction == "UP" else -1
                res = outcome(i, d, o, h, l, c, A)
                if res is None:
                    continue
                a = A[i]
                hi4, lo4 = max(x.high for x in w), min(x.low for x in w)
                ext = lo4 if d > 0 else hi4  # formasyonun dip/tepe ucu
                br = BR.get(int(t[i]))
                vol20 = np.mean(v[i - 23:i - 3]) if i > 25 else np.nan
                rows.append(dict(
                    coin=f.stem, form=form, yon=d, t=int(t[i]),
                    yil=datetime.fromtimestamp(t[i] / 1000, tz=timezone.utc).year,
                    r2=res[0], riz=res[1], mfe=res[2],
                    # genel piyasa (işlem yönünde + : yön ile uyumlu)
                    yon_genislik=round((br - 0.5) * -d * 2, 3) if br is not None else "",
                    yon_btc=(1 if btc_pos.get(int(t[i]), None) == (d > 0) else -1) if int(t[i]) in btc_pos else "",
                    # coinin trendi
                    yon_ema200=round(d * (c[i] - e200[i]) / a, 2),
                    yon_ema50=round(d * (c[i] - e50[i]) / a, 2),
                    yon_egim50=round(d * (e50[i] - e50[i - 10]) / a, 2),
                    # geri çekilme: formasyon ucu EMA20/50'ye ne kadar yakın (ATR)
                    uc_ema20=round(d * (ext - e20[i]) / a, 2),
                    uc_ema50=round(d * (ext - e50[i]) / a, 2),
                    # önceki hareket: formasyondan önceki 20 mum (işlem yönünde +)
                    yon_onceki20=round(d * (c[i - 4] - c[i - 24]) / a, 2),
                    # formasyonun kendisi
                    boy_atr=round((hi4 - lo4) / a, 2),
                    son_govde_atr=round(abs(c[i] - o[i]) / a, 2),
                    hacim_orani=round(v[i] / vol20, 2) if vol20 and np.isfinite(vol20) and vol20 > 0 else "",
                    yon_cmf=round(d * F[i], 3),
                    yon_rsi=round(d * (R[i] - 50), 1),
                    seviye=1 if form != "rastgele" and near_level(sig, KL[i - 3]) else 0,
                    yildiz=1 if form == "durbun" and is_star(cs[i - 13:i + 1], sig) else 0,
                    saat=datetime.fromtimestamp(t[i] / 1000, tz=timezone.utc).hour,
                ))
        print(f.stem, len(rows), file=sys.stderr)
    with open(out, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"{len(rows)} formasyon -> {out}")


if __name__ == "__main__":
    main()
