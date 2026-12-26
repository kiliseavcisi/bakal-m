"""Geçmiş test (sade.py'den bağımsız yazılmış ikinci kod; kurallar SADE_ALGORITMA.md).

  python gecmis_test.py indir            15m mumlar: Binance spot, hacme göre ilk 200 coin, 2020'den bugüne (~15 dk)
  python gecmis_test.py                  kuralı ölçer, tabloyu yazar (~2 dk)
  python gecmis_test.py esit             bot kodu (sade.py) ile bu kod aynı sinyalleri mi veriyor

Veri klasörü: GECMIS_VERI (varsayılan ./gecmis_veri, git'e girmez). Gerekenler: pip install pandas pyarrow numba
Sınırlar: spot fiyat, bugün listede olan coinler (batıp silinenler yok), aynı 15m mumda önce stop sayılır.
"""
from __future__ import annotations

import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

VERI = Path(os.getenv("GECMIS_VERI") or Path(__file__).parent / "gecmis_veri")
DK15, SAAT, GUN = 900_000, 3_600_000, 86_400_000
TF = {**{f"{d}m": d * 60_000 for d in (45, 90)}, **{f"{h}h": h * SAAT for h in (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 16, 18, 36)},
      **{f"{d}d": d * GUN for d in (1, 2, 3, 4, 5, 6, 10)}, "1w": 7 * GUN, "2w": 14 * GUN}
KIRILIM = {"45m": 45 * 60_000}                      # ChoCh ve BoS dilimi; yazmayanlarda 1h
KAYMA = {3 * GUN: GUN, 7 * GUN: 4 * GUN, 14 * GUN: 4 * GUN}               # Binance: 3 günlük mum 2 Ocak 1970'ten sayılır, haftalık pazartesi başlar
AD = ("durbun", "nal", "doji", "engulf", "doji+engulf")
PV = int(os.getenv("PV", "9"))                      # belirgin tepe: solunda ve sağında kaç mum
HACIM, OMUR, ONCE, UZAK, NEFES = 1.5, 16, 60, 3.0, 1.0
HEDEF, SURE, MASRAF, FONLAMA, SAKIN, YER = 8.0, 14, 0.0015, 0.0003, 0.5, 5
BOL = pd.Timestamp("2024-01-01").value // 10**6


# ---------------------------------------------------------------- mumlar ve formasyonlar
def topla(t, o, h, l, c, v, ms):
    """15m mumlardan ms'lik mumlar."""
    k = (t - KAYMA.get(ms, 0)) // ms
    b = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    s = np.r_[b[1:], len(t)] - 1
    return (k[b] * ms + KAYMA.get(ms, 0), o[b], np.maximum.reduceat(h, b), np.minimum.reduceat(l, b), c[s],
            np.add.reduceat(v, b))


def formlar(o, h, l, c):
    """Her satır: (son mum, ad no, yön, alt, üst)."""
    ust, alt_ = np.maximum(o, c), np.minimum(o, c)
    g = np.sign(c - o)
    P = lambda x, k: np.r_[np.full(k, np.nan), x[:len(x) - k]]         # noqa: E731  k mum önceki
    G = [P(g, 3), P(g, 2), P(g, 1), g]
    lo = np.minimum.reduce([P(l, k) for k in range(4)])
    hi = np.maximum.reduce([P(h, k) for k in range(4)])
    u4, a4 = np.minimum(P(ust, 3), ust), np.maximum(P(alt_, 3), alt_)
    renk = lambda *r: np.logical_and.reduce([x == y for x, y in zip(G, r)])   # noqa: E731
    with np.errstate(invalid="ignore"):
        dl = renk(-1, -1, 1, 1) & (P(ust, 2) <= u4) & (P(ust, 1) <= u4)
        ds = renk(1, 1, -1, -1) & (P(alt_, 2) >= a4) & (P(alt_, 1) >= a4)
        dolu = np.logical_and.reduce([P(ust - alt_, k) >= 0.15 * np.maximum(P(h - l, k), 1e-12) for k in range(4)])
        yut = dolu & (ust >= P(ust, 1)) & (alt_ <= P(alt_, 1))
        nl, ns = yut & renk(-1, 1, -1, 1), yut & renk(1, -1, 1, -1)
        dj = (h > l) & (ust - alt_ <= 0.1 * (h - l))
    dj[:3] = False
    R = []
    for m, ad, y, a, b in ((dl, 0, 1, lo, u4), (ds, 0, -1, a4, hi), (nl, 1, 1, lo, np.maximum(P(ust, 2), P(ust, 1))),
                           (ns, 1, -1, np.minimum(P(alt_, 2), P(alt_, 1)), hi), (dj, 2, 0, l, h)):
        i = np.flatnonzero(m)
        R.append(np.c_[i, np.full(len(i), ad), np.full(len(i), y), a[i], b[i]])
    R = np.vstack(R)
    return R[np.lexsort((R[:, 1], R[:, 0]))]


def yutan(o, h, l, c):
    """formlar ile aynı biçimde engulf (3) ve doji+engulf (4) satırları."""
    u, a, g, b = np.maximum(o, c), np.minimum(o, c), np.sign(c - o), h - l
    dj = (b > 0) & (u - a <= .1 * b)
    dj[:3] = False
    o1 = lambda x: np.r_[np.nan, x[:-1]]                                   # noqa: E731  bir önceki mum
    dolu = u - a >= .15 * np.maximum(b, 1e-12)
    m = dolu & (o1(dolu) == 1) & (g * o1(g) < 0) & (u >= o1(u)) & (a <= o1(a))
    d = (o1(dj) == 1) & (g != 0) & (u - a >= .5 * b) & np.where(g > 0, c > o1(h), c < o1(l))
    R = []
    for k, ad, alt_, ust in ((m, 3, np.where(g > 0, np.fmin(l, o1(l)), o1(a)), np.where(g > 0, o1(u), np.fmax(h, o1(h)))),
                             (d, 4, np.where(g > 0, np.fmin(l, o1(l)), o1(l)), np.where(g > 0, o1(h), np.fmax(h, o1(h))))):
        i = np.flatnonzero(k)
        R.append(np.c_[i, np.full(len(i), ad), g[i], alt_[i], ust[i]])
    return np.vstack(R)


# ---------------------------------------------------------------- giriş ve çıkış (short: fiyatlar eksiyle çarpılıp long gibi çözülür)
@njit(cache=True)
def giris_bul(T, H, L, C, ta, son, A, U, pv, kir):
    """Çıkış → dönüş → ChoCh → BoS: (BoS mumu, ChoCh mumunun dibi); yoksa (-1, 0)."""
    j0 = np.searchsorted(T, ta)
    a, tepe, adim, dip = max(0, j0 - ONCE), np.nan, 0, np.inf
    for j in range(a, len(T)):
        if T[j] + kir > son:
            break
        k = j - pv
        if k - pv >= a and H[k] >= H[k - pv:k].max() and H[k] > H[k + 1:j + 1].max():
            tepe = H[k]
        if j < j0:
            continue
        if C[j] < A:
            break
        if adim == 0:
            adim = 1 if C[j] > U else 0
            continue
        if adim == 1:
            if H[j] - U > UZAK * (U - A):
                break
            if L[j] > U:
                continue
            adim = 2
        if C[j] > tepe:
            if adim == 3:
                return j, dip
            adim, tepe, dip = 3, np.nan, L[j]
    return -1, 0.0


@njit(cache=True)
def oyna(t, h, l, c, i0, e, s, y, tp, gun, masraf):
    """Aynı mumda önce stop. (R, bitiş); veri biterse R=nan."""
    r = abs(e - s)
    for i in range(i0, len(t)):
        kotu, iyi = (l[i], h[i]) if y > 0 else (h[i], l[i])
        fon = FONLAMA * (t[i] + DK15 - t[i0]) / GUN if y > 0 else 0.0
        m = (masraf + fon) * e / r
        if y * (kotu - s) <= 0:
            return -1 - m, t[i] + DK15
        if y * (iyi - e) >= tp * r:
            return tp - m, t[i] + DK15
        if t[i] + DK15 >= t[i0] + gun * GUN:
            return y * (c[i] - e) / r - m, t[i] + DK15
    return np.nan, t[-1] + DK15


def ema_uzak(t, c, ms, n, en_az):
    """(kapanış zamanı, kapanış/EMA - 1); ilk en_az mumda nan."""
    e = pd.Series(c).ewm(span=n, adjust=False).mean().to_numpy()
    u = c / e - 1
    u[:en_az - 1] = np.nan
    return t + ms, u


def zamanda(x, T, ms):
    """x=(kapanış zamanları, değerler): T anındaki son değer; 2 mumdan bayatsa nan."""
    i = np.searchsorted(x[0], T, "right") - 1
    return np.where((i >= 0) & (T - x[0][np.maximum(i, 0)] <= 2 * ms), x[1][np.maximum(i, 0)], np.nan)


# ---------------------------------------------------------------- coin
def oku(s):
    d = pd.read_parquet(VERI / f"{s}.parquet")
    return tuple(d[k].to_numpy(np.int64 if k == "t" else float) for k in ("t", "o", "h", "l", "c", "v"))


SUTUN = "coin tf ad yon T hacim giris dip stop risk e200 R bitis".split()


def coin(s, tp=HEDEF, gun=SURE, masraf=MASRAF):
    """Bir coinin bütün BoS'ları (stop sınırı dışında elenmemiş hali; stop yoksa nan)."""
    X = oku(s)
    t, o, h, l, c, _ = X
    YOL = {}
    for kir in {SAAT, *KIRILIM.values()}:
        b = tuple(x[:-1] for x in topla(*X, kir))
        kap = np.r_[b[4][0], b[4][:-1]]
        YOL[kir] = b, (b[0], -b[3], -b[2], -b[4]), pd.Series(np.maximum(b[2], kap) - np.minimum(b[3], kap)).rolling(14, min_periods=1).mean().to_numpy()
    q = topla(*X, 4 * SAAT)
    em, out = ema_uzak(q[0], q[4], 4 * SAAT, 200, 200), []
    for tf, ms in TF.items():
        kir = KIRILIM.get(tf, SAAT)
        b, N, atr = YOL[kir]
        U = tuple(x[:-1] for x in topla(*X, ms))
        if len(U[0]) < 9:                                  # hacim ortalaması için öncesinde 8 mum gerekir
            continue
        ort = pd.Series(U[5]).rolling(20, min_periods=8).mean().shift(1).to_numpy()
        F = np.vstack([formlar(*U[1:5]), yutan(*U[1:5])])
        F, gor = F[np.lexsort((F[:, 1], F[:, 0]))], set()
        for i, ad, y, lo, hi in F:
            i, ad, y = int(i), int(ad), int(y)
            if ad == 2 or (ad > 2 and ms < GUN) or not hi > lo or not ort[i] > 0 or (i, y, lo, hi) in gor:
                continue
            gor.add((i, y, lo, hi))
            v = U[5][i - 1:i + 1].max() / ort[i]
            if v <= HACIM:
                continue
            ta = U[0][i] + ms
            j, dip = giris_bul(*((b[0], b[2], b[3], b[4]) if y > 0 else N), ta, ta + OMUR * ms, *((lo, hi) if y > 0 else (-hi, -lo)), PV, kir)
            if j < 0:
                continue
            g, T = b[4][j], b[0][j] + kir
            r = y * g - dip + NEFES * atr[j]
            ok, i0 = y * g > dip and .003 * g <= r <= .15 * g, int(np.searchsorted(t, T))
            R, son = np.nan, T
            if ok and i0 < len(t):
                R, son = oyna(t, h, l, c, i0, o[i0], g - y * r, y, tp, gun, masraf) if y * (o[i0] - (g - y * r)) > 0 else (np.nan, T)
            out.append((s, tf, ad, y, T, v, g, y * dip, g - y * r if ok else np.nan, r / g, y * zamanda(em, np.array([T]), 4 * SAAT)[0], R, son))
    return pd.DataFrame(out, columns=SUTUN)


def oynaklik(s):
    """1h mum boyunun 168 saatlik ortalaması; dizin = saatin kapanışı."""
    b = topla(*oku(s), SAAT)
    return pd.Series(pd.Series((b[2] - b[3]) / b[4]).rolling(168, min_periods=100).mean().to_numpy(), index=b[0] + SAAT, name=s)


def liste():
    return [s for s in (VERI / "liste.txt").read_text().split() if (VERI / f"{s}.parquet").exists()]


def kurulumlar():
    """Bütün coinlerin BoS'ları, oynaklık sırasıyla birlikte."""
    with Pool(os.cpu_count()) as p:
        d = pd.concat([x for x in p.map(coin, liste(), chunksize=2) if len(x)], ignore_index=True)
        v = pd.concat(p.map(oynaklik, liste(), chunksize=2), axis=1).sort_index().rank(axis=1, pct=True)
    d["sakin"] = v.to_numpy()[np.searchsorted(v.index.to_numpy(), d["T"].to_numpy(), "right") - 1, v.columns.get_indexer(d.coin)]
    return d


def gecen(d):
    return d[d.stop.notna() & (d.e200 > 0) & (d.sakin <= SAKIN)]


def sec(d, yer=YER):
    """A8: aynı anda en çok `yer` işlem, coinde 1; aynı saatte en hacimli kutu önce."""
    d, acik, al = d[d.R.notna()].sort_values(["T", "hacim"], ascending=[True, False], kind="stable"), {}, []
    for i, s, T, b in zip(d.index, d.coin, d["T"], d.bitis):
        acik = {k: v for k, v in acik.items() if v > T}
        if s not in acik and len(acik) < yer:
            acik[s] = b
            al.append(i)
    return d.loc[al]


def ozet(d, R="R"):
    """n, işlem başı R, haftaya göre kümelenmiş t, toplam, en büyük düşüş."""
    d = d[d[R].notna()].sort_values("bitis")
    if len(d) < 5:
        return f"n{len(d)}"
    x = d[R] - d[R].mean()
    k = x.groupby(d["T"] // (7 * GUN)).sum()
    se = np.sqrt((k**2).sum()) / len(d)
    e = d[R].cumsum()
    return f"n{len(d):5d}  {d[R].mean():+.3f}R  t{d[R].mean() / se:+5.1f}  %{100 * (d[R] > 0).mean():.0f} kârda  toplam {d[R].sum():+6.0f}R  düşüş {(e.cummax() - e).max():.0f}R"


def tablo(d):
    g = gecen(d)
    for ad, x in (("KURAL (5 yer)", g), ("trend şartı yok", d[d.stop.notna() & (d.sakin <= SAKIN)]), ("sakin şartı yok", d[d.stop.notna() & (d.e200 > 0)]),
                  ("oynak yarı", d[d.stop.notna() & (d.e200 > 0) & (d.sakin > SAKIN)]), ("yalnız dürbün/at nalı", g[g.ad < 2]), ("yalnız engulf'lar", g[g.ad > 2]),
                  *((tf, g[g.tf == tf]) for tf in TF), ("long", g[g.yon > 0]), ("short", g[g.yon < 0])):
        x = sec(x)
        print(f"{ad:22s} 2020-23  {ozet(x[x['T'] < BOL])}   | 2024-26  {ozet(x[x['T'] >= BOL])}")
    x = sec(g)
    yil = x.groupby(pd.to_datetime(x.bitis, unit="ms").dt.year).R.agg(["size", "sum"]).round(1)
    print(yil.T.to_string(), "\nstop medyanı %", round(100 * x.risk.median(), 1), " ortalama süre", round(((x.bitis - x["T"]) / GUN).mean(), 1), "gün")


# ---------------------------------------------------------------- bot koduyla eşitlik
def _esit(s):
    """Bot kodu rastgele saatlerde ve bütün BoS saatlerinde, canlıdaki kadar geçmişle çalıştırılır."""
    import random

    import sade
    from pattern import Candle
    X, rnd, r = oku(s), random.Random(s), dict.fromkeys("an kurulum ayni eksik fazla trend trend_ayni oynak oynak_ayni sonuc sonuc_ayni".split(), 0)
    d, o = coin(s), oynaklik(s)
    M = {ms: topla(*X, ms) for ms in (SAAT, 4 * SAAT, GUN)} | {DK15: X}
    mum = lambda A, i0, i1: [Candle(int(A[0][i]), *(float(A[z][i]) for z in range(1, 6)), -1.0) for i in range(max(0, i0), i1)]  # noqa: E731
    HEP = {ms: mum(M[ms], 0, len(M[ms][0])) for ms in (SAAT, 4 * SAAT, GUN)}
    pen = lambda ms, T, n: (lambda j: HEP[ms][max(0, j - n):j] if ms in HEP else mum(X, j - n, j))(int(np.searchsorted(M[ms][0], T - ms, "right")))   # noqa: E731
    bas = X[0][0] + 60 * GUN
    z = d[d["T"] > bas]
    saatler = [x for x in M[SAAT][0][:-1] + SAAT if x > bas]
    anlar = set(rnd.sample(sorted(z["T"].unique()), min(60, z["T"].nunique()))) | set(rnd.sample(saatler, min(20, len(saatler))))
    for T in sorted(map(int, anlar)):
        temel = {t: pen({"15m": DK15, "1h": SAAT, "1d": GUN}[t], T, n) for t, (n, _) in sade.TEMEL.items()}
        canli = {tf: sade.canli_kutular(sade.dilim(temel[sade.temel_dilim(tf)], tf, T), tf, T) for tf in TF}
        m, kisa = pen(SAAT, T, 6000), sade.birlestir(temel["15m"], "45m", T)
        if max(m[-1].time + SAAT, kisa[-1].time + 45 * 60_000) != T:
            continue
        g, _ = sade.kurulumlar(canli, m, kisa)
        b = z[z["T"] == T].sort_values("hacim", ascending=False, kind="stable").drop_duplicates("yon")     # bot da yön başına en hacimliyi alır
        r["an"] += 1
        r["kurulum"] += len(b)
        r["fazla"] += len(g) > len(b)
        for x in b.itertuples():
            k = next((k for k in g if k["yon"] == x.yon), None)
            ayni = k and k["tf"] == x.tf and abs(k["hacim"] - x.hacim) < 1e-6 and k["giris"] == x.giris and abs(k["dip"] - x.dip) < 1e-9 * x.giris \
                and (k["stop"] is None) == np.isnan(x.stop) and (k["stop"] is None or abs(k["stop"] / x.stop - 1) < 1e-9)
            r["ayni"] += bool(ayni)
            r["eksik"] += not k
            v = sade.ema_uzaklik(pen(4 * SAAT, T, 1000), T, 4 * SAAT, 200, 200)
            r["trend"] += 1
            r["trend_ayni"] += np.isnan(x.e200) if v is None else abs(x.yon * v - x.e200) < .003
            w, w2 = sade.oynaklik(m), o.get(T // SAAT * SAAT, np.nan)
            r["oynak"] += 1
            r["oynak_ayni"] += np.isnan(w2) if w is None else abs(w - w2) < 1e-9
            if ayni and not np.isnan(x.R):
                i0 = int(np.searchsorted(X[0], T))
                e = float(X[1][i0])
                S = {"direction": "UP" if x.yon > 0 else "DOWN", "stage": sade.ACIK, "H": e, "stop": k["stop"], "son": T, "entry_time": int(X[0][i0]),
                     "extra": {"gun": sade.GUN, "tps_r": [sade.HEDEF], "tps": [0], "tp_n": 0}}
                sade.ilerlet(S, mum(X, i0, min(len(X[0]), i0 + 15 * 96)), DK15)
                r["sonuc"] += 1
                r["sonuc_ayni"] += S["stage"] == "bitti" and abs(S["r"] - x.R) < 2e-4 and S["exit_time"] == x.bitis
    return r


def main():
    if "indir" in sys.argv:
        return indir()
    if "esit" in sys.argv:
        with Pool(os.cpu_count()) as p:
            print(pd.DataFrame(p.map(_esit, liste()[::int(os.getenv("ESIT_ADIM", "3"))], chunksize=1)).sum().to_dict())
        return
    d = kurulumlar()
    d.to_pickle(VERI / "kurulumlar.pkl")
    print(f"{d.coin.nunique()} coin, {len(d)} BoS")
    tablo(d)


def indir():
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import requests
    U, yerel, dur = "https://data-api.binance.vision/api/v3/", threading.local(), [0.0]
    VERI.mkdir(exist_ok=True)

    def al(yol, **p):
        for d in range(8):
            while time.time() < dur[0]:
                time.sleep(1)
            try:
                if not hasattr(yerel, "s"):
                    yerel.s = requests.Session()
                r = yerel.s.get(U + yol, params=p, timeout=20)
                if r.status_code in (418, 429):
                    dur[0] = time.time() + int(r.headers.get("Retry-After", 30)) + 1
                    continue
                if int(r.headers.get("x-mbx-used-weight-1m", 0)) > 5200:
                    dur[0] = time.time() + 61 - time.time() % 60
                r.raise_for_status()
                return r.json()
            except requests.RequestException:
                time.sleep(1 + d)
        raise RuntimeError(f"{yol} alınamadı")

    def bir(s):
        if (VERI / f"{s}.parquet").exists():
            return
        t, son, P = pd.Timestamp("2020-01-01").value // 10**6, int(time.time() * 1000), []
        while t < son:
            k = al("klines", symbol=s, interval="15m", startTime=t, limit=1000)
            P += [(int(x[0]), *map(float, x[1:6])) for x in k]
            if len(k) < 1000:
                break
            t = P[-1][0] + DK15
        pd.DataFrame([x for x in P if x[0] + DK15 <= son], columns=list("tohlcv")).to_parquet(VERI / f"{s}.parquet")

    from data import STABLES
    ok = {x["symbol"] for x in al("exchangeInfo")["symbols"] if x["quoteAsset"] == "USDT" and x["status"] == "TRADING"}
    L = sorted((x for x in al("ticker/24hr") if x["symbol"] in ok and x["symbol"][:-4] not in STABLES and not x["symbol"][:-4].endswith("USD")),
               key=lambda x: -float(x["quoteVolume"]))
    L = [x["symbol"] for x in L][:200]
    (VERI / "liste.txt").write_text("\n".join(L))
    with ThreadPoolExecutor(12) as h:
        for i, _ in enumerate(h.map(bir, L)):
            print(f"\r{i + 1}/{len(L)}", end="", flush=True)


if __name__ == "__main__":
    main()
