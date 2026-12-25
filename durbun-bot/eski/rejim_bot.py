"""Piyasa rejimi + trend devamı (BOS) botu: geri test.

Grubun kripto botunun anlatılan yapısından ("piyasa düşecekse shortları artırır,
piyasa stabilse dengeler", aynı anda en fazla 25 pozisyon, yüksek işlem sıklığı)
ve kendi taramamızda rastgeleden anlamlı şekilde iyi çıkan trend devamı
sinyalinden kurulmuştur.

Kurallar:
  1) Genel piyasa (her saat): 100 coinin kaçı EMA200'ün (1h) altında = "düşüş genişliği".
     genişlik >= ESIK  -> SHORT rejimi;  genişlik <= 1-ESIK -> LONG rejimi; arası: işlem yok
     (ya da --notr ile iki yön de serbest). İsteğe bağlı: BTC de aynı yönde olmalı (--btc).
  2) Sinyal: coinin 1 saatliğinde rejim yönünde BOS (pivot 5/5, kapanışla kırılım).
  3) Giriş bir sonraki mum açılışında. Stop = 1.5 × ATR(14).
     Çıkış: --tp R (sabit hedef) ya da --tp 0 ile izleyen stop (3 × ATR).
  4) Portföy: aynı anda en fazla --maxpoz pozisyon; bir coinde aynı anda tek pozisyon.
  5) Komisyon+kayma işlem başı %0.1.
Karşılaştırma: aynı saatlerde, aynı rejim yönünde, rastgele coinlerde açılan işlemler.

Kullanım: python rejim_bot.py VERI_KLASORU [--tp 0.5] [--esik 0.6] [--maxpoz 25]
Veri: VERI_KLASORU/15m/COIN.parquet (1 saatlik mumlar bundan üretilir).
"""
from __future__ import annotations

import argparse
import heapq
import random
from pathlib import Path

import numpy as np

from pattern import Candle
from structure import structure_events

H = 3_600_000


def load_1h(path: Path, tf: str = "1h"):
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "open", "high", "low", "close"]).set_index("date").sort_index()
    df = df.resample(tf).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    t = (df.index.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11:
        t = (df.index.astype("int64") // 10**3).to_numpy()
    return t, *(df[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close"))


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
    return ema(tr, 2 * n - 1)


def simulate(k, d, o, h, l, c, A, tp, fee, stop_atr=1.5, trail_atr=3.0, max_bars=500):
    """k: giriş mumu (açılış). (R, çıkış_mumu) ya da None."""
    e = o[k]
    risk = stop_atr * A[k - 1]
    if not np.isfinite(risk) or risk < 0.002 * e:
        return None
    end = min(k + max_bars, len(c))
    Hh, Ll, Cc, At = h[k:end], l[k:end], c[k:end], A[k:end]
    stop = e - d * risk
    cost = fee * e / risk
    if tp > 0:
        tpp = e + d * tp * risk
        hs = (Ll <= stop) if d > 0 else (Hh >= stop)
        ht = (Hh >= tpp) if d > 0 else (Ll <= tpp)
        js = int(np.argmax(hs)) if hs.any() else None
        jt = int(np.argmax(ht)) if ht.any() else None
        if js is not None and (jt is None or js <= jt):
            return -1 - cost, k + js
        if jt is not None:
            return tp - cost, k + jt
        return d * (Cc[-1] - e) / risk - cost, end - 1
    if d > 0:
        lvl = np.maximum.accumulate(np.maximum(stop, np.maximum.accumulate(Hh) - trail_atr * At))
        lvl = np.r_[stop, lvl[:-1]]
        out = Ll <= lvl
    else:
        lvl = np.minimum.accumulate(np.minimum(stop, np.minimum.accumulate(Ll) + trail_atr * At))
        lvl = np.r_[stop, lvl[:-1]]
        out = Hh >= lvl
    if out.any():
        j = int(np.argmax(out))
        return d * (lvl[j] - e) / risk - cost, k + j
    return d * (Cc[-1] - e) / risk - cost, end - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--tp", type=float, default=0.5, help="hedef R; 0 = izleyen stop")
    ap.add_argument("--esik", type=float, default=0.6, help="rejim için genişlik eşiği")
    ap.add_argument("--notr", action="store_true", help="nötr piyasada iki yöne de izin ver")
    ap.add_argument("--btc", action="store_true", help="BTC de EMA200'e göre aynı yönde olmalı")
    ap.add_argument("--maxpoz", type=int, default=25)
    ap.add_argument("--fee", type=float, default=0.001)
    ap.add_argument("--sinyal", default="bos", choices=["bos", "choch", "hepsi"])
    ap.add_argument("--baslangic", default="2020-06-01")
    ap.add_argument("--tf", default="1h", help="sinyal zaman dilimi (1h, 4h ...)")
    args = ap.parse_args()

    files = sorted((Path(args.data_dir) / "15m").glob("*.parquet"))
    coins = {}
    for f in files:
        t, o, h, l, c = load_1h(f, args.tf)
        if len(c) < 500:
            continue
        coins[f.stem] = dict(t=t, o=o, h=h, l=l, c=c, A=atr(h, l, c), below=(c < ema(c, 200)))
    # saatlik ortak zaman ekseni ve düşüş genişliği
    t_all = np.unique(np.concatenate([v["t"] for v in coins.values()]))
    idx = {tt: i for i, tt in enumerate(t_all)}
    cnt = np.zeros(len(t_all))
    bel = np.zeros(len(t_all))
    for v in coins.values():
        pos = np.searchsorted(t_all, v["t"])
        ok = np.arange(len(v["t"])) >= 200  # EMA ısınması
        cnt[pos[ok]] += 1
        bel[pos[ok]] += v["below"][ok]
    breadth = np.where(cnt >= 10, bel / np.maximum(cnt, 1), np.nan)
    btc = coins.get("BTC")
    btc_below = np.full(len(t_all), np.nan)
    if btc is not None:
        btc_below[np.searchsorted(t_all, btc["t"])] = btc["below"]

    def regime(ti):
        b = breadth[ti]
        if not np.isfinite(b):
            return 0
        r = -1 if b >= args.esik else (1 if b <= 1 - args.esik else (2 if args.notr else 0))
        if args.btc and r in (1, -1) and np.isfinite(btc_below[ti]):
            if (r == -1 and not btc_below[ti]) or (r == 1 and btc_below[ti]):
                return 0
        return r

    start = int(np.datetime64(args.baslangic, "ms").astype(np.int64))
    # sinyalleri topla (sinyal mumu kapanışında; giriş sonraki mum)
    events = []
    for name, v in coins.items():
        cs = [Candle(int(v["t"][i]), v["o"][i], v["h"][i], v["l"][i], v["c"][i]) for i in range(len(v["t"]))]
        for e in structure_events(cs, 5, 5, "close"):
            if args.sinyal != "hepsi" and e.kind != args.sinyal.upper():
                continue
            i = e.index
            if i + 1 >= len(v["t"]) or v["t"][i] < start:
                continue
            events.append((int(v["t"][i]), name, i, 1 if e.direction == "UP" else -1))
    events.sort()
    rnd = random.Random(3)
    names = list(coins)
    open_heap: list = []  # (çıkış zamanı, coin)
    busy: dict = {}
    trades, rtrades = [], []
    for tt, name, i, d in events:
        while open_heap and open_heap[0][0] <= tt:
            _, nm = heapq.heappop(open_heap)
            busy.pop(nm, None)
        r = regime(idx[tt])
        if r == 0 or (r in (1, -1) and d != r):
            continue
        if len(busy) >= args.maxpoz or name in busy:
            continue
        v = coins[name]
        res = simulate(i + 1, d, v["o"], v["h"], v["l"], v["c"], v["A"], args.tp, args.fee)
        if res is None:
            continue
        R, xk = res
        trades.append((tt, d, R, name))
        busy[name] = True
        heapq.heappush(open_heap, (int(v["t"][xk]), name))
        # rastgele karşılaştırma: aynı saat, aynı yön, rastgele coin
        for _ in range(2):
            nm = rnd.choice(names)
            w = coins[nm]
            k = np.searchsorted(w["t"], tt) + 1
            if 210 < k < len(w["t"]) - 2:
                rr = simulate(k, d, w["o"], w["h"], w["l"], w["c"], w["A"], args.tp, args.fee)
                if rr:
                    rtrades.append((tt, d, rr[0]))

    def report(rows, title):
        if not rows:
            print(f"{title}: işlem yok")
            return
        x = np.array([r[2] for r in rows])
        eq = np.cumsum(x)
        dd = (eq - np.maximum.accumulate(eq)).min()
        print(f"{title}: {len(x)} işlem · başarı %{100 * (x > 0).mean():.1f} · işlem başı {x.mean():+.3f}R · "
              f"toplam {x.sum():+.0f}R · en büyük düşüş {dd:.0f}R · long {sum(r[1] > 0 for r in rows)} short {sum(r[1] < 0 for r in rows)}")

    from datetime import datetime, timezone
    yr = lambda ms: datetime.fromtimestamp(ms / 1000, tz=timezone.utc).year
    print(f"Ayar: tp={args.tp or 'izleyen stop'} eşik={args.esik} nötr={args.notr} btc={args.btc} "
          f"maxpoz={args.maxpoz} sinyal={args.sinyal} tf={args.tf} komisyon=%{args.fee * 100:.2f}")
    report(trades, "BOT       ")
    report(rtrades, "RASTGELE  ")
    print("Yıllara göre (bot / rastgele, işlem başı R):")
    for y in sorted({yr(r[0]) for r in trades}):
        a = [r[2] for r in trades if yr(r[0]) == y]
        b = [r[2] for r in rtrades if yr(r[0]) == y]
        print(f"  {y}: {len(a):5d} işlem  bot {np.mean(a):+.3f}R (başarı %{100 * np.mean(np.array(a) > 0):.0f})  "
              f"rastgele {np.mean(b) if b else 0:+.3f}R  toplam {sum(a):+.0f}R")
    w0 = int(np.datetime64("2026-11-09", "ms").astype(np.int64))
    w1 = int(np.datetime64("2026-11-25", "ms").astype(np.int64))
    report([r for r in trades if w0 <= r[0] < w1], "9-25 Kasım 2026 (DRACO kartı dönemi) BOT")
    report([r for r in rtrades if w0 <= r[0] < w1], "9-25 Kasım 2026 RASTGELE")


if __name__ == "__main__":
    main()
