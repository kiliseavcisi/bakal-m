"""Formasyon kutusu + geri dönüş + alt zaman dilimi ChoCh testi.

Akış (kullanıcının anlattığı grup mantığı):
  1. Üst zaman diliminde (1h / 4h) dürbün veya at nalı oluşur -> kutu.
       dürbün UP : [4 mumun en düşük iğnesi, dürbün çizgisi]   (DOWN tersi)
       at nalı   : nal_box()
     Formasyon boyu = 4 mumun en yüksek iğnesi - en düşük iğnesi.
  2. Fiyat kutuya geri döner (test / "backtest"), en fazla BEKLE üst-mum içinde.
  3. Dokunuştan sonra 15m'de formasyon yönünde ChoCh (lb=5, rb=5, kapanış onayı).
  4. Giriş: kapanis = ChoCh mum kapanışı | limit = kırılan seviyeye geri çekilmede limit.
  5. Stop : choch = ChoCh mumunun iğnesi | kutu = kutu dibi ile dokunuş sonrası en dip iğnenin küçüğü.
  6. Hedef: giriş + 1x / 2x formasyon boyu, ayrıca 1R / 2R / 3R.
Karşılaştırma: aynı stop mesafesi ve hedeflerle rastgele zaman + rastgele yön.

Kullanım: python formasyon_kutu_test.py VERI_KLASORU [--htf 4h] [--giris kapanis|limit] [--stop choch|kutu]
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pattern import Candle, detect, detect_nal, nal_box
from structure import structure_events

FEE = 0.001
UFUK = 1000  # 15m mum (~10 gün)
M15 = 900_000


def yukle(path, htf):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close"]).set_index("date").sort_index()
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    out = []
    for x in (df, df.resample(htf).agg(agg).dropna()):
        t = (x.index.astype("int64") // 10**6).to_numpy()
        if t[0] < 10**11:
            t = (x.index.astype("int64") // 10**3).to_numpy()
        out.append((t, *(x[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close"))))
    return out


def ilk(mask):
    return int(np.argmax(mask)) if mask.any() else len(mask)


def sonuc(d, e, stop, s, h, l, c, boy, dolum_mumu=False):
    risk = abs(e - stop)
    end = min(s + UFUK, len(c))
    H, L = h[s:end], l[s:end]
    if len(H) < 2:
        return None
    js = ilk(L <= stop) if d > 0 else ilk(H >= stop)
    cost = FEE * e / risk
    out = {}
    for ad, r in (("1R", 1.0), ("2R", 2.0), ("3R", 3.0), ("1boy", boy / risk), ("2boy", 2 * boy / risk)):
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
    out["boy_R"] = boy / risk
    return out


def coin(args):
    path, htf, giris, stop_tipi, bekle, kind, kalite = args
    (t, o, h, l, c), (T, O, Hh, Ll, C) = yukle(path, htf)
    if kalite:  # T: coin EMA50(4h) tarafı+eğimi, B: BTC EMA200(4h) tarafı, P: önceki 20 üst-mum hareketi
        from strateji_tarama import atr, ema
        (_, _, _, _, _), (t4, o4, h4, l4, c4) = yukle(path, "4h")
        e50, A4 = ema(c4, 50), atr(h4, l4, c4, 14)
        (_, _, _, _, _), (bt4, _, _, _, bc4) = yukle(path.parent / "BTC.parquet", "4h")
        be = ema(bc4, 200)
    n = len(c)
    if n < 5000:
        return []
    per = int(T[1] - T[0]) if len(T) > 1 else 0
    per = int(np.median(np.diff(T[:100])))
    cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i]) for i in range(n)]
    ev = structure_events(cs, 5, 5, "close")
    ev_idx = np.array([e.index for e in ev])
    hc = [Candle(int(T[i]), O[i], Hh[i], Ll[i], C[i]) for i in range(len(C))]
    rng = np.random.default_rng(abs(hash(path.stem)) % 2**32)
    rows = []
    mesgul = -1  # bir işlem bitmeden aynı coinde yenisine girme
    for i in range(30, len(hc) - 1):
        w = hc[i - 3:i + 1]
        for form, sig in (("durbun", detect(w)), ("nal", detect_nal(w))):
            if not sig:
                continue
            d = 1 if sig.direction == "UP" else -1
            if kalite:
                q = int(np.searchsorted(t4, T[i] + per - 4 * 3_600_000, side="right")) - 1  # son kapanmış 4h
                qb = int(np.searchsorted(bt4, t4[q], side="right")) - 1 if q >= 0 else -1
                if q < 210 or qb < 210:
                    continue
                if d * (c4[q] - e50[q]) <= 0 or d * (e50[q] - e50[q - 10]) <= 0:
                    continue
                if d * (bc4[qb] - be[qb]) <= 0:
                    continue
                if not (-1 <= d * (c4[q - 4] - c4[q - 24]) / A4[q] <= 2):
                    continue
            hi, lo = max(x.high for x in w), min(x.low for x in w)
            boy = hi - lo
            if form == "nal":
                alt, ust = nal_box(sig)
            else:
                alt, ust = (lo, sig.line) if d > 0 else (sig.line, hi)
            if ust <= alt:
                continue
            # formasyon kapanışından sonraki ilk 15m mum
            k0 = int(np.searchsorted(t, T[i] + per))
            k1 = min(int(np.searchsorted(t, T[i] + per * (bekle + 1))), n)
            if k0 >= n - 2 or k0 <= mesgul:
                continue
            giris_cizgi = ust if d > 0 else alt
            seg = (l[k0:k1] <= giris_cizgi) if d > 0 else (h[k0:k1] >= giris_cizgi)
            k = k0 + ilk(seg)
            if k >= k1:
                continue
            # dokunuştan sonra ilk ChoCh (formasyon yönünde), en fazla 48 x 15m
            p = int(np.searchsorted(ev_idx, k))
            ch = None
            gecersiz = (alt - 0.5 * boy) if d > 0 else (ust + 0.5 * boy)
            while p < len(ev):
                e_ = ev[p]
                if e_.index > k + 48:
                    break
                if e_.direction == ("UP" if d > 0 else "DOWN") and (kind == "any" or e_.kind == "CHOCH"):
                    ch = e_
                    break
                p += 1
            if ch is None:
                continue
            j = ch.index
            # ChoCh'a kadar kutu çok aşılmışsa iptal
            ara_ekstrem = l[k:j + 1].min() if d > 0 else h[k:j + 1].max()
            if (ara_ekstrem < gecersiz) if d > 0 else (ara_ekstrem > gecersiz):
                continue
            a_pay = 0.001 * c[j]
            if stop_tipi == "choch":
                stop = (l[j] - a_pay) if d > 0 else (h[j] + a_pay)
            elif stop_tipi == "dip":  # dokunuştan ChoCh'a kadarki en dip iğne (ChoCh hareketinin başladığı dip)
                stop = (ara_ekstrem - a_pay) if d > 0 else (ara_ekstrem + a_pay)
            else:
                stop = (min(alt, ara_ekstrem) - a_pay) if d > 0 else (max(ust, ara_ekstrem) + a_pay)
            if giris == "kapanis":
                e, s, dolum = c[j], j + 1, False
            else:
                lv = ch.level
                if d * (lv - stop) <= 0:
                    continue
                m1 = min(j + 21, n)
                seg2 = (l[j + 1:m1] <= lv) if d > 0 else (h[j + 1:m1] >= lv)
                m = j + 1 + ilk(seg2)
                if m >= m1:
                    continue
                e, s, dolum = (min(o[m], lv) if d > 0 else max(o[m], lv)), m, True
            if d * (e - stop) <= 0:
                continue
            risk = abs(e - stop)
            if risk < 0.003 * e:
                continue
            res = sonuc(d, e, stop, s, h, l, c, boy, dolum)
            if res is None:
                continue
            mesgul = s + 96
            yil = datetime.fromtimestamp(t[s] / 1000, tz=timezone.utc).year
            rows.append(dict(coin=path.stem, form=form, yon=d, yil=yil, risk_pct=risk / e,
                             t_form=int(T[i]), t_giris=int(t[j]), giris=e, stop=stop, **res))
            rr = int(rng.integers(1000, n - 10))
            rd = 1 if rng.random() < 0.5 else -1
            re_ = o[rr]
            rres = sonuc(rd, re_, re_ - rd * risk / e * re_, rr, h, l, c, boy / e * re_)
            if rres:
                ryil = datetime.fromtimestamp(t[rr] / 1000, tz=timezone.utc).year
                rows.append(dict(coin=path.stem, form="rastgele", yon=rd, yil=ryil, risk_pct=risk / e, **rres))
    return rows


def ozet(rows, baslik):
    import pandas as pd
    df = pd.DataFrame(rows)
    print(f"\n=== {baslik} ===")
    if df.empty:
        print("işlem yok")
        return
    for form in ("durbun", "nal", "rastgele"):
        x = df[df.form == form]
        if x.empty:
            continue
        print(f"[{form}] n={len(x)}  risk %{100 * x.risk_pct.mean():.2f}  boy/risk medyan {x.boy_R.median():.2f}")
        print("  hedef  ort.R   kazanma%   IS(2020-23)  OOS(2024-26)")
        for hd in ("1R", "2R", "3R", "1boy", "2boy"):
            v = x[hd]
            print(f"  {hd:5s} {v.mean():+.3f}   {100 * (v > 0).mean():5.1f}      "
                  f"{x[x.yil <= 2023][hd].mean():+.3f}       {x[x.yil >= 2024][hd].mean():+.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("veri")
    ap.add_argument("--htf", default="4h")
    ap.add_argument("--giris", default="kapanis", choices=["kapanis", "limit"])
    ap.add_argument("--stop", default="choch", choices=["choch", "dip", "kutu"])
    ap.add_argument("--bekle", type=int, default=12, help="kutuya dönüş için en fazla kaç üst-mum")
    ap.add_argument("--olay", default="choch", choices=["choch", "any"], help="yalnız ChoCh mu, BOS da olur mu")
    ap.add_argument("--kalite", action="store_true", help="T+B+P kalite filtresi")
    ap.add_argument("--coins", type=int, default=0)
    a = ap.parse_args()
    files = sorted((Path(a.veri) / "15m").glob("*.parquet"))
    if a.coins:
        files = files[:a.coins]
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, [(f, a.htf, a.giris, a.stop, a.bekle, a.olay, a.kalite) for f in files]):
            rows += r
    ozet(rows, f"htf={a.htf} giriş={a.giris} stop={a.stop} bekle={a.bekle} olay={a.olay} kalite={a.kalite}")


if __name__ == "__main__":
    main()
