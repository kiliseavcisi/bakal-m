"""Kutu modeli araştırma verisi: formasyon kutusu -> kutuya dönüş -> 15m ChoCh/BOS.

Kurallar geniş tutulur (12 yerine 24 üst-mum bekleme, 96 x 15m ChoCh penceresi, 1 boy iptal,
ChoCh ve BOS), her kurulum için özellikler ve farklı çıkışların sonucu yazılır. Böylece
kural seçimi pandas ile yapılır; seçim 2020-2023'e göre, 2024-2026 dokunulmadan sınanır.

Çıkışlar (R, %0.1 komisyon düşülmüş):
  b1/b2/b3 : hedef girişten 1x/2x/3x formasyon boyu
  r2/r3    : hedef 2R / 3R
  kay      : kaydırmalı stop (+1R'de girişe, her +1R'de 1R)
  yb       : 1x boyda yarısı, stop girişe, kalanı 2x boyda
  my       : Mustafa yönetimi: 1R'de yarısı, stop girişe, kalanı kaydırmalı stop
Her kurulum için aynı risk ve boyla rastgele bir karşılaştırma satırı (form=rastgele).

Kullanım: python kutu_arastirma.py VERI cikti.csv [--htf 4h]
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pattern import Candle, detect, detect_nal, nal_box
from strateji_tarama import atr, ema
from structure import structure_events

FEE = 0.001
UFUK = 1000


def yukle(path, tf):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close", "volume"]).set_index("date").sort_index()
    if tf != "15m":
        df = df.resample(tf).agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                  "volume": "sum"}).dropna()
    t = (df.index.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11:
        t = (df.index.astype("int64") // 10**3).to_numpy()
    return (t, *(df[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close", "volume")))


def ilk(mask):
    return int(np.argmax(mask)) if mask.any() else len(mask)


def cikislar(d, e, stop, s, h, l, c, boy):
    risk = abs(e - stop)
    end = min(s + UFUK, len(c))
    H, L = h[s:end], l[s:end]
    if len(H) < 2:
        return None
    cost = FEE * e / risk
    fav = d * ((H if d > 0 else L) - e) / risk  # lehte en uç (R)
    adv = d * ((L if d > 0 else H) - e) / risk  # aleyhte en uç (R)
    son = d * (c[end - 1] - e) / risk
    js = ilk(adv <= -1)

    def hedef(r):
        jt = ilk(fav >= r)
        if jt < js:
            return r, jt
        return (-1.0 if js < len(H) else son), None

    out = {}
    for ad, r in (("b1", boy / risk), ("b2", 2 * boy / risk), ("b3", 3 * boy / risk), ("r2", 2.0), ("r3", 3.0)):
        out[ad] = round(hedef(r)[0] - cost, 3)
    # 1x boyda yarı, stop girişe, kalan 2x boyda
    r1, j1 = hedef(boy / risk)
    if j1 is None:
        yb = r1
    else:
        fav2, adv2 = fav[j1 + 1:], adv[j1 + 1:]
        j0 = ilk(adv2 <= 0)
        jt = ilk(fav2 >= 2 * boy / risk)
        kalan = 2 * boy / risk if jt < j0 else (0.0 if j0 < len(fav2) else son)
        yb = 0.5 * r1 + 0.5 * kalan
    out["yb"] = round(yb - cost, 3)
    # kaydırmalı stop: önceki mumlara kadar görülen en iyi R'ye göre seviye
    best = np.maximum.accumulate(fav)
    lvl = np.r_[-1.0, np.where(best[:-1] >= 1, np.floor(best[:-1]) - 1, -1.0)]
    jk = ilk(adv <= lvl)
    out["kay"] = round((lvl[jk] if jk < len(H) else son) - cost, 3)
    # Mustafa yönetimi: 1R'de yarısı kapanır, stop girişe, kalanı kaydırmalı stopla
    kay = lvl[jk] if jk < len(H) else son
    out["my"] = round((0.5 + 0.5 * kay if ilk(fav >= 1) < js else kay) - cost, 3)
    # Mustafa hedefleri: 1R / 2R / 3R'de üçte bir, 1R'den sonra stop girişe
    j1 = ilk(fav >= 1)
    if j1 >= js:
        m123 = -1.0 if js < len(H) else son
    else:
        a2, f2 = adv[j1:], fav[j1:]
        jb = ilk(a2 <= 0)  # (aynı mumda temkinli değil: 1R mumunda girişe dönüş sayılmaz)
        jb = jb if jb > 0 else 1 + ilk(a2[1:] <= 0)
        k = 1 + sum(ilk(f2 >= r) < jb for r in (2.0, 3.0))
        m123 = (1 + (2 if k >= 2 else 0) + (3 if k >= 3 else 0)) / 3
    out["m123"] = round(m123 - cost, 3)
    out["mfe"] = round(float(best[js - 1]) if js > 0 else 0.0, 2)
    return out


def coin(args):
    path, htf = args
    t, o, h, l, c, v = yukle(path, "15m")
    T, O, Hh, Ll, C, V = yukle(path, htf)
    t4, o4, h4, l4, c4, v4 = yukle(path, "4h")
    bt4, _, _, _, bc4, _ = yukle(path.parent / "BTC.parquet", "4h")
    n = len(c)
    if n < 5000 or len(C) < 300:
        return []
    e50, A4, be = ema(c4, 50), atr(h4, l4, c4, 14), ema(bc4, 200)
    e200 = ema(c4, 200)
    Ah = atr(Hh, Ll, C, 14)
    per = int(np.median(np.diff(T[:100])))
    cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i]) for i in range(n)]
    ev = structure_events(cs, 5, 5, "close")
    ev_idx = np.array([e.index for e in ev])
    hc = [Candle(int(T[i]), O[i], Hh[i], Ll[i], C[i], V[i]) for i in range(len(C))]
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    rows = []
    for i in range(30, len(hc) - 1):
        w = hc[i - 3:i + 1]
        for form, sig in (("durbun", detect(w)), ("nal", detect_nal(w))):
            if not sig:
                continue
            d = 1 if sig.direction == "UP" else -1
            kap = T[i] + per
            q = int(np.searchsorted(t4, kap - 4 * 3_600_000, side="right")) - 1
            qb = int(np.searchsorted(bt4, t4[q], side="right")) - 1 if q >= 0 else -1
            if q < 210 or qb < 210:
                continue
            hi, lo = max(x.high for x in w), min(x.low for x in w)
            boy = hi - lo
            alt, ust = nal_box(sig) if form == "nal" else ((lo, sig.line) if d > 0 else (sig.line, hi))
            if ust <= alt or boy <= 0:
                continue
            k0 = int(np.searchsorted(t, kap))
            k1 = min(int(np.searchsorted(t, T[i] + per * 25)), n)
            if k0 >= n - 2:
                continue
            cizgi = ust if d > 0 else alt
            k = k0 + ilk((l[k0:k1] <= cizgi) if d > 0 else (h[k0:k1] >= cizgi))
            if k >= k1:
                continue
            p = int(np.searchsorted(ev_idx, k))
            ch = None
            while p < len(ev) and ev[p].index <= k + 96:
                if ev[p].direction == ("UP" if d > 0 else "DOWN"):
                    ch = ev[p]
                    break
                p += 1
            if ch is None:
                continue
            j = ch.index
            ara = l[k:j + 1].min() if d > 0 else h[k:j + 1].max()
            derin = d * ((alt if d > 0 else ust) - ara) / boy  # kutu dibinin ne kadar ötesine gitti (boy)
            if derin > 1.0:
                continue
            pay = 0.001 * c[j]
            stop = (min(alt, ara) - pay) if d > 0 else (max(ust, ara) + pay)
            e = c[j]
            risk = abs(e - stop)
            if d * (e - stop) <= 0 or risk < 0.003 * e:
                continue
            res = cikislar(d, e, stop, j + 1, h, l, c, boy)
            if res is None:
                continue
            vol20 = V[i - 23:i - 3].mean()
            # Mustafa: kutu içi confirme (kırılan seviye ve ChoCh kapanışı kutunun içinde)
            kh = ust - alt
            seviye_ic = int(alt - 0.1 * kh <= ch.level <= ust + 0.1 * kh)
            kap_konum = d * (c[j] - (ust if d > 0 else alt)) / kh  # <=0: kapanış kutunun içinde
            # fib 0.5: formasyonun ucu önceki 50 üst-mum dalgasının 0.4-0.6 geri çekilmesinde
            w50 = slice(max(0, i - 53), i - 3)
            fhi, flo = Hh[w50].max(), Ll[w50].min()
            fib05 = 0
            if fhi > flo:
                ih, il = int(np.argmax(Hh[w50])), int(np.argmin(Ll[w50]))
                if d > 0 and il < ih:
                    fib05 = int(0.4 <= (fhi - lo) / (fhi - flo) <= 0.6)
                elif d < 0 and ih < il:
                    fib05 = int(0.4 <= (hi - flo) / (fhi - flo) <= 0.6)
            # Mustafa: "kapanış ve testinden basacağız" -> kırılan seviyeye geri testte limit giriş
            tres = None
            lv = ch.level
            if d * (lv - stop) > 0:
                trisk = abs(lv - stop)
                m1 = min(j + 21, n)
                dol = (l[j + 1:m1] <= lv) if d > 0 else (h[j + 1:m1] >= lv)
                kac = (h[j + 1:m1] >= lv + trisk) if d > 0 else (l[j + 1:m1] <= lv - trisk)
                jd, jk = ilk(dol), ilk(kac)
                if jd < len(dol) and jd <= jk and trisk >= 0.003 * lv:
                    mm = j + 1 + jd
                    if (l[mm] <= stop) if d > 0 else (h[mm] >= stop):
                        tres = {k_: -1.0 - FEE * lv / trisk for k_ in ("m123", "b2", "r2")}
                    else:
                        r_ = cikislar(d, lv, stop, mm + 1, h, l, c, boy)
                        if r_:
                            tres = {k_: r_[k_] for k_ in ("m123", "b2", "r2")}
            test = {f"t_{k_}": (tres[k_] if tres else np.nan) for k_ in ("m123", "b2", "r2")}
            ozellik = dict(
                coin=path.stem, yon=d, t=int(t[j]), yil=datetime.fromtimestamp(t[j] / 1000, tz=timezone.utc).year,
                T=int(d * (c4[q] - e50[q]) > 0 and d * (e50[q] - e50[q - 10]) > 0),
                B=int(d * (bc4[qb] - be[qb]) > 0),
                P=int(-1 <= d * (c4[q - 4] - c4[q - 24]) / A4[q] <= 2),
                H=int(vol20 > 0 and V[i] >= vol20),
                E200=int(d * (c4[q] - e200[q]) > 0),
                bekle=int((t[k] - kap) // per), choch_gec=j - k, tur=ch.kind,
                derin=round(derin, 2), risk_pct=round(100 * risk / e, 2),
                boy_atr=round(boy / Ah[i], 2), boy_R=round(boy / risk, 2),
                kutu_boy=round((ust - alt) / boy, 2),
                seviye_ic=seviye_ic, kap_konum=round(kap_konum, 2), fib05=fib05,
            )
            rows.append(dict(form=form, **ozellik, **res, **test))
            rr = int(rng.integers(1000, n - 10))
            rd = 1 if rng.random() < 0.5 else -1
            re_ = o[rr]
            rres = cikislar(rd, re_, re_ - rd * risk / e * re_, rr, h, l, c, boy / e * re_)
            if rres:
                rows.append(dict(form="rastgele", **{**ozellik, "yon": rd,
                                 "yil": datetime.fromtimestamp(t[rr] / 1000, tz=timezone.utc).year}, **rres))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("veri")
    ap.add_argument("cikti")
    ap.add_argument("--htf", default="4h")
    a = ap.parse_args()
    files = sorted((Path(a.veri) / "15m").glob("*.parquet"))
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, [(f, a.htf) for f in files]):
            rows += r
    with open(a.cikti, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"{len(rows)} satır -> {a.cikti}")


if __name__ == "__main__":
    main()
