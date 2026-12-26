"""Formasyon ve strateji taraması: hepsini aynı koşullarda test eder.

Her strateji için aynı kurallar:
  - Sinyal mumun kapanışında oluşur, giriş bir sonraki mumun açılışından.
  - Stop = giriş ± 1.5 × ATR(14).
  - İki çıkış ayrı ölçülür:  "2R" = hedef 2R;  "iz" = izleyen stop (3 × ATR, chandelier).
  - Aynı mumda stop ve hedef varsa stop sayılır. Komisyon+kayma: işlem başı %0.1.
  - Bir coinde pozisyon açıkken aynı stratejinin yeni sinyali alınmaz.
  - Karşılaştırma: her işlem için aynı coinde rastgele 3 mumda, aynı yönde açılan işlemler.

Veri: KLASOR/4h/COIN.parquet (günlük, 4h'den üretilir).
Kullanım:  python strateji_tarama.py KLASOR [--tf 4h|1d] [--csv sonuc.csv]
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import numpy as np

from pattern import Candle, detect, detect_nal
from structure import structure_events

FEE = 0.001
STOP_ATR = 1.5
TRAIL_ATR = 3.0
TP_R = 2.0
MAX_BARS = 200
TP_ADIM = 0.2  # kademeli çıkış: TP1..TP4 = 1..4 × TP_ADIM R (grubun ~%77 başarısı)
SPLIT = np.datetime64("2024-01-01").astype("datetime64[ms]").astype(np.int64)


# ------------------------------------------------------------------ veri
def load(path: Path, tf: str):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close", "volume"])
    df = df.set_index("date").sort_index()
    if tf == "1d":
        df = df.resample("1D").agg({"open": "first", "high": "max", "low": "min",
                                    "close": "last", "volume": "sum"}).dropna()
    t = (df.index.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11:
        t = (df.index.astype("int64") // 10**3).to_numpy()
    return t, *(df[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close", "volume"))


def ema(x, n):
    out = np.empty_like(x)
    a = 2 / (n + 1)
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = out[i - 1] + a * (x[i] - out[i - 1])
    return out


def atr(h, l, c, n=14):
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return ema(tr, 2 * n - 1)  # Wilder RMA


def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up, dn = ema(np.maximum(d, 0), 2 * n - 1), ema(np.maximum(-d, 0), 2 * n - 1)
    return 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))


def roll(x, n, f):
    out = np.full_like(x, np.nan)
    from numpy.lib.stride_tricks import sliding_window_view
    if len(x) >= n:
        out[n - 1:] = f(sliding_window_view(x, n), axis=1)
    return out


def shift(x, k=1, fill=np.nan):
    out = np.full_like(x, fill, dtype=float)
    out[k:] = x[:-k]
    return out


# ------------------------------------------------------------------ stratejiler
def signals(t, o, h, l, c, v):
    """{strateji adı: yön dizisi (+1 long, -1 short, 0 yok)}"""
    n = len(c)
    S = {}
    body = abs(c - o)
    rng = np.maximum(h - l, 1e-12)
    up_w = h - np.maximum(o, c)
    lo_w = np.minimum(o, c) - l
    g, r = c > o, c < o
    o1, c1, h1, l1 = shift(o), shift(c), shift(h), shift(l)
    g1, r1 = c1 > o1, c1 < o1
    b1 = abs(c1 - o1)
    downtrend = c < shift(c, 5)
    uptrend = c > shift(c, 5)
    avg_body = roll(body, 10, np.mean)

    def sig(longc, shortc):
        x = np.zeros(n, dtype=int)
        x[np.nan_to_num(longc).astype(bool)] = 1
        x[np.nan_to_num(shortc).astype(bool)] = -1
        return x

    # --- mum formasyonları (Bullekon tablosu)
    S["Yutan (Engulfing)"] = sig(r1 & g & (o <= c1) & (c >= o1) & (body > b1),
                                 g1 & r & (o >= c1) & (c <= o1) & (body > b1))
    S["Çekiç / Asılı Adam"] = sig(downtrend & (lo_w >= 2 * body) & (up_w <= 0.3 * rng) & (body > 0),
                                  uptrend & (lo_w >= 2 * body) & (up_w <= 0.3 * rng) & (body > 0))
    S["Ters Çekiç / Kayan Yıldız"] = sig(downtrend & (up_w >= 2 * body) & (lo_w <= 0.3 * rng) & (body > 0),
                                         uptrend & (up_w >= 2 * body) & (lo_w <= 0.3 * rng) & (body > 0))
    S["Hamile (Harami)"] = sig(r1 & g & (b1 > avg_body) & (np.maximum(o, c) < o1) & (np.minimum(o, c) > c1),
                               g1 & r & (b1 > avg_body) & (np.maximum(o, c) < c1) & (np.minimum(o, c) > o1))
    mid1 = (o1 + c1) / 2
    S["Delen Mumlar / Kara Bulut"] = sig(r1 & g & (o < c1) & (c > mid1) & (c < o1),
                                         g1 & r & (o > c1) & (c < mid1) & (c > o1))
    o2, c2 = shift(o, 2), shift(c, 2)
    b2 = abs(c2 - o2)
    mid2 = (o2 + c2) / 2
    S["Sabah / Akşam Yıldızı"] = sig((c2 < o2) & (b2 > avg_body) & (b1 < 0.5 * b2) & g & (c > mid2),
                                     (c2 > o2) & (b2 > avg_body) & (b1 < 0.5 * b2) & r & (c < mid2))
    g2, r2 = c2 > o2, c2 < o2
    S["Üç Beyaz Asker / Üç Kara Karga"] = sig(g2 & g1 & g & (c1 > c2) & (c > c1) & (body > 0.5 * rng),
                                              r2 & r1 & r & (c1 < c2) & (c < c1) & (body > 0.5 * rng))
    tol = 0.001 * c
    S["Değen Mumlar (Tweezer)"] = sig(downtrend & r1 & g & (abs(l - l1) <= tol),
                                      uptrend & g1 & r & (abs(h - h1) <= tol))
    # --- grubun formasyonları
    cs = [Candle(int(t[i]), o[i], h[i], l[i], c[i]) for i in range(n)]
    d_ = np.zeros(n, dtype=int)
    a_ = np.zeros(n, dtype=int)
    for i in range(3, n):
        s = detect(cs[i - 3:i + 1])
        if s:
            d_[i] = 1 if s.direction == "UP" else -1
        s = detect_nal(cs[i - 3:i + 1])
        if s:
            a_[i] = 1 if s.direction == "UP" else -1
    S["Dürbün"] = d_
    S["At Nalı"] = a_
    # --- SMC
    ch = np.zeros(n, dtype=int)
    bo = np.zeros(n, dtype=int)
    for e in structure_events(cs, 5, 5, "close"):
        (ch if e.kind == "CHOCH" else bo)[e.index] = 1 if e.direction == "UP" else -1
    S["ChoCh (4h yapı dönüşü)"] = ch
    S["BOS (yapı devamı)"] = bo
    fvg = np.zeros(n, dtype=int)
    gaps = []  # [yön, alt, üst, oluşma]
    for i in range(2, n):
        for gp in gaps[:]:
            d, lo_, hi_, k = gp
            if i - k > 30:
                gaps.remove(gp)
            elif d > 0 and l[i] <= hi_ and c[i] > lo_:
                fvg[i] = 1
                gaps.remove(gp)
            elif d < 0 and h[i] >= lo_ and c[i] < hi_:
                fvg[i] = -1
                gaps.remove(gp)
            elif (d > 0 and c[i] < lo_) or (d < 0 and c[i] > hi_):
                gaps.remove(gp)
        if l[i] > h[i - 2]:
            gaps.append([1, h[i - 2], l[i], i])
        elif h[i] < l[i - 2]:
            gaps.append([-1, h[i], l[i - 2], i])
    S["FVG geri testi"] = fvg
    # --- trend / gösterge
    e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200)
    S["EMA 20/50 kesişimi"] = sig((e20 > e50) & (shift(e20) <= shift(e50)), (e20 < e50) & (shift(e20) >= shift(e50)))
    hh, ll = shift(roll(h, 20, np.max)), shift(roll(l, 20, np.min))
    S["Donchian 20 kırılımı"] = sig((c > hh) & (shift(c) <= shift(hh)), (c < ll) & (shift(c) >= shift(ll)))
    A = atr(h, l, c, 10)
    hl2 = (h + l) / 2
    ub, lb = hl2 + 3 * A, hl2 - 3 * A
    st_dir = np.ones(n)
    fub, flb = ub.copy(), lb.copy()
    for i in range(1, n):
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or c[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or c[i - 1] < flb[i - 1]) else flb[i - 1]
        st_dir[i] = 1 if c[i] > fub[i - 1] else (-1 if c[i] < flb[i - 1] else st_dir[i - 1])
    S["SuperTrend (10,3)"] = sig((st_dir == 1) & (shift(st_dir) == -1), (st_dir == -1) & (shift(st_dir) == 1))
    r2_ = rsi(c, 2)
    S["RSI(2) + EMA200"] = sig((r2_ < 10) & (c > e200), (r2_ > 90) & (c < e200))
    ma, sd = roll(c, 20, np.mean), roll(c, 20, np.std)
    S["Bollinger dönüşü"] = sig((shift(c) < shift(ma - 2 * sd)) & (c > ma - 2 * sd),
                                (shift(c) > shift(ma + 2 * sd)) & (c < ma + 2 * sd))
    macd = ema(c, 12) - ema(c, 26)
    sl_ = ema(macd, 9)
    S["MACD kesişimi"] = sig((macd > sl_) & (shift(macd) <= shift(sl_)), (macd < sl_) & (shift(macd) >= shift(sl_)))
    for k in S:
        S[k][:210] = 0  # göstergelerin ısınma süresi
    return S


# ------------------------------------------------------------------ işlem simülasyonu
def trade(i, d, o, h, l, c, A):
    """i. mumda sinyal, i+1 açılışından giriş. (R_2R, R_iz, çıkış_indexi_2R)"""
    k = i + 1
    e = o[k]
    risk = STOP_ATR * A[i]
    if not np.isfinite(risk) or risk < 0.002 * e:  # stop %0.2'den yakınsa (veri hatası/ölü piyasa) alma
        return None
    end = min(k + MAX_BARS, len(c))
    H, L, C, AT = h[k:end], l[k:end], c[k:end], A[k:end]
    cost = FEE * e / risk
    stop, tp = e - d * risk, e + d * TP_R * risk
    hit_s = (L <= stop) if d > 0 else (H >= stop)
    hit_t = (H >= tp) if d > 0 else (L <= tp)
    js = np.argmax(hit_s) if hit_s.any() else None
    jt = np.argmax(hit_t) if hit_t.any() else None
    if js is not None and (jt is None or js <= jt):
        r2, x2 = -1 - cost, k + js
    elif jt is not None:
        r2, x2 = TP_R - cost, k + jt
    else:
        r2, x2 = d * (C[-1] - e) / risk - cost, end - 1
    # izleyen stop (chandelier): long için max(ilk stop, en yüksek tepe - 3 ATR)
    if d > 0:
        lvl = np.maximum.accumulate(np.maximum(stop, np.maximum.accumulate(H) - TRAIL_ATR * AT))
        lvl = np.r_[stop, lvl[:-1]]  # bir önceki mumda bilinen seviye
        out = L <= lvl
    else:
        lvl = np.minimum.accumulate(np.minimum(stop, np.minimum.accumulate(L) + TRAIL_ATR * AT))
        lvl = np.r_[stop, lvl[:-1]]
        out = H >= lvl
    if out.any():
        j = np.argmax(out)
        ri = d * (lvl[j] - e) / risk - cost
    else:
        ri = d * (C[-1] - e) / risk - cost
    rk, tp1 = kademeli(d, e, risk, H, L, C, cost)
    return r2, ri, x2, rk, tp1


def kademeli(d, e, risk, H, L, C, cost):
    """Grubun yönetimi: TP1-TP4 = 1..4 × TP_ADIM R, her birinde 1/4 kapanır; TP2 gelince
    kalan stop girişe çekilir. Aynı mumda stop önce sayılır. (R, TP1'e ulaştı mı)"""
    first = lambda m: int(np.argmax(m)) if m.any() else None
    lv = [e + d * k * TP_ADIM * risk for k in (1, 2, 3, 4)]
    hit = [first((H >= x) if d > 0 else (L <= x)) for x in lv]
    js0 = first((L <= e - risk) if d > 0 else (H >= e + risk))
    n = len(C)
    if hit[1] is not None and (js0 is None or hit[1] < js0):
        after = (L[hit[1] + 1:] <= e) if d > 0 else (H[hit[1] + 1:] >= e)
        j = first(after)
        exit_i, exit_r = (hit[1] + 1 + j, 0.0) if j is not None else (n, None)
    else:
        exit_i, exit_r = (js0, -1.0) if js0 is not None else (n, None)
    done = [k for k in range(4) if hit[k] is not None and hit[k] < exit_i]
    r = sum(0.25 * TP_ADIM * (k + 1) for k in done)
    rest = (4 - len(done)) / 4
    if rest:
        r += rest * (exit_r if exit_r is not None else d * (C[-1] - e) / risk)
    return r - cost, 0 in done


def run_symbol(t, o, h, l, c, v, rnd):
    A = atr(h, l, c, 14)
    S = signals(t, o, h, l, c, v)
    res = {}
    for name, sg in S.items():
        trades, rtrades, busy = [], [], -1
        idx = [i for i in np.nonzero(sg)[0] if i < len(c) - 2]
        for i in idx:
            if i <= busy:
                continue
            tr = trade(i, sg[i], o, h, l, c, A)
            if tr is None:
                continue
            trades.append((t[i], sg[i], tr[0], tr[1], tr[3], tr[4]))
            busy = tr[2]
            for _ in range(3):  # aynı yönde 3 rastgele işlem
                j = rnd.randint(210, len(c) - 3)
                rt = trade(j, sg[i], o, h, l, c, A)
                if rt:
                    rtrades.append((t[j], sg[i], rt[0], rt[1], rt[3], rt[4]))
        res[name] = (trades, rtrades)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--tf", default="4h", choices=["4h", "1d"])
    ap.add_argument("--csv")
    args = ap.parse_args()
    files = sorted((Path(args.data_dir) / "4h").glob("*.parquet"))
    rnd = random.Random(1)
    agg: dict = {}
    for f in files:
        t, o, h, l, c, v = load(f, args.tf)
        if len(c) < 400:
            continue
        for name, (tr, rt) in run_symbol(t, o, h, l, c, v, rnd).items():
            a = agg.setdefault(name, ([], []))
            a[0].extend(tr)
            a[1].extend(rt)
        print(f"{f.stem} tamam", file=sys.stderr)

    def st(rows, j):
        if not rows:
            return 0, 0, 0
        x = np.array([r[j] for r in rows])
        return len(x), 100 * (x > 0).mean(), x.mean()

    def tval(a_rows, b_rows, j):
        x = np.array([r[j] for r in a_rows]); y = np.array([r[j] for r in b_rows])
        if len(x) < 2 or len(y) < 2:
            return 0.0
        return (x.mean() - y.mean()) / np.sqrt(x.var(ddof=1) / len(x) + y.var(ddof=1) / len(y))

    out = []
    for name, (tr, rt) in agg.items():
        n, w2, m2 = st(tr, 2)
        _, wi, mi = st(tr, 3)
        _, _, rm2 = st(rt, 2)
        _, _, rmi = st(rt, 3)
        ins = [r for r in tr if r[0] < SPLIT]
        oos = [r for r in tr if r[0] >= SPLIT]
        out.append(dict(strateji=name, islem=n, basari_2R=round(w2, 1), R_2R=round(m2, 3),
                        rastgele_2R=round(rm2, 3), R_iz=round(mi, 3), rastgele_iz=round(rmi, 3),
                        iz_2020_23=round(st(ins, 3)[2], 3), iz_2024_26=round(st(oos, 3)[2], 3),
                        r2_2020_23=round(st(ins, 2)[2], 3), r2_2024_26=round(st(oos, 2)[2], 3),
                        t_2R=round(tval(tr, rt, 2), 1), t_iz=round(tval(tr, rt, 3), 1)))
    for r, (name, (tr, rt)) in zip(out, agg.items()):
        r["tp1_basari"] = round(100 * np.mean([x[5] for x in tr]), 1) if tr else 0
        r["tp1_rastgele"] = round(100 * np.mean([x[5] for x in rt]), 1) if rt else 0
        r["R_kademeli"] = round(st(tr, 4)[2], 3)
        r["rastgele_kademeli"] = round(st(rt, 4)[2], 3)
        r["t_kademeli"] = round(tval(tr, rt, 4), 1)
    out.sort(key=lambda r: -max(r["R_2R"] - r["rastgele_2R"], r["R_iz"] - r["rastgele_iz"]))
    print(f"\n{args.tf} · {len(files)} coin · stop {STOP_ATR} ATR · komisyon %{FEE * 100:.1f}")
    print(f"{'Strateji':32s} {'işlem':>6} | {'2R: başarı':>10} {'işlem başı':>10} {'rastgele':>9} | "
          f"{'iz: işlem başı':>14} {'rastgele':>9} | {'iz 20-23':>8} {'iz 24-26':>8} | {'t 2R':>5} {'t iz':>5}")
    for r in out:
        print(f"{r['strateji']:32s} {r['islem']:6d} | %{r['basari_2R']:9.1f} {r['R_2R']:+10.3f} {r['rastgele_2R']:+9.3f} | "
              f"{r['R_iz']:+14.3f} {r['rastgele_iz']:+9.3f} | {r['iz_2020_23']:+8.3f} {r['iz_2024_26']:+8.3f} | "
              f"{r['t_2R']:+5.1f} {r['t_iz']:+5.1f}")
    print(f"\nGRUBUN YÖNETİMİYLE (TP1-TP4 = {TP_ADIM:g}/{2*TP_ADIM:g}/{3*TP_ADIM:g}/{4*TP_ADIM:g}R, "
          "her birinde 1/4, TP2'de stop girişe)")
    print(f"{'Strateji':32s} {'başarı (TP1)':>12} {'rastgele':>9} | {'işlem başı':>10} {'rastgele':>9} {'t':>5}")
    for r in sorted(out, key=lambda r: -r["R_kademeli"]):
        print(f"{r['strateji']:32s} %{r['tp1_basari']:11.1f} %{r['tp1_rastgele']:8.1f} | "
              f"{r['R_kademeli']:+10.3f} {r['rastgele_kademeli']:+9.3f} {r['t_kademeli']:+5.1f}")
    if args.csv:
        import csv
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
            w.writeheader()
            w.writerows(out)


if __name__ == "__main__":
    main()
