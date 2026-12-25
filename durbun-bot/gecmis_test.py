"""Geçmiş test (sade.py'den bağımsız yazılmış ikinci kod; kurallar SADE_ALGORITMA.md).

  python gecmis_test.py indir            15m mumlar: Binance spot, hacme göre ilk 200 coin, 2020'den bugüne (~15 dk)
  python gecmis_test.py                  kuralları ölçer, tabloyu yazar (~2 dk)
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
TF = {"1w": (7 * GUN, 4 * SAAT), "1d": (GUN, SAAT), "12h": (12 * SAAT, SAAT), "6h": (6 * SAAT, SAAT), "4h": (4 * SAAT, DK15), "1h": (SAAT, DK15)}
AD = ("durbun", "nal", "doji")
KAP, EMIR_MUM, NEFES = 6, 10, 0.5
BOL = pd.Timestamp("2024-01-01").value // 10**6     # öncesi: kuralın arandığı dönem, sonrası: sınandığı dönem


# ---------------------------------------------------------------- mumlar ve formasyonlar
def topla(t, o, h, l, c, v, ms):
    """15m mumlardan ms'lik mumlar (haftalık mum pazartesi başlar)."""
    k = (t - (4 * GUN if ms == 7 * GUN else 0)) // ms
    b = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    s = np.r_[b[1:], len(t)] - 1
    return (k[b] * ms + (4 * GUN if ms == 7 * GUN else 0), o[b], np.maximum.reduceat(h, b), np.minimum.reduceat(l, b), c[s],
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


# ---------------------------------------------------------------- giriş kuralları (short: fiyatlar eksiyle çarpılıp long gibi çözülür)
@njit(cache=True)
def ilk_asagi(T, C, a, son, A):
    """Uzak kenarın ötesinde ilk kapanış."""
    for j in range(a, len(T)):
        if T[j] > son:
            break
        if C[j] < A:
            return j
    return -1


@njit(cache=True)
def kenar_kirilim(T, C, lms, ta, bas, son, lo, hi, yon):
    """Formasyondan sonraki ilk kutu dışı kapanış → (yön, mum)."""
    for j in range(np.searchsorted(T, bas), len(T)):
        if T[j] > son:
            break
        y = 1 if C[j] > hi and yon >= 0 else -1 if C[j] < lo and yon <= 0 else 0
        if y:
            return y, j
        if T[j] + lms > ta and ((yon > 0 and C[j] < lo) or (yon < 0 and C[j] > hi)):
            break
    return 0, -1


@njit(cache=True)
def kapanis_onayi(T, H, L, C, ms, bas, son, A, U):
    """Kırılımdan sonra kutuya iğne atıp yeniden kutunun dışında kapanan ilk mum: (mum, iğne); yoksa -1."""
    dip = np.inf
    for j in range(np.searchsorted(T, bas), len(T)):
        if T[j] + ms > son:
            break
        if C[j] < A:
            break
        dip = min(dip, L[j])
        if dip <= U and C[j] > U:
            return j, dip
    return -1, 0.0


@njit(cache=True)
def donus_kirilimi(T, H, L, C, ta, son, A, U):
    """Grup kurgusu: kutudan çıkış → kutuya dönüş → son küçük tepenin üstünde kapanış: (mum, iğne); yoksa -1."""
    j, n = np.searchsorted(T, ta), len(T)
    while j < n and T[j] <= son and A <= C[j] <= U:
        j += 1
    if j >= n or T[j] > son or C[j] < A:
        return -1, 0.0
    dip, piv, ilk = np.inf, np.nan, -1
    for j in range(j + 1, n):
        if T[j] > son or C[j] < A:
            break
        if L[j] <= U:
            ilk = j if ilk < 0 else ilk
            dip = min(dip, L[j])
        k = j - 2
        if ilk >= 0 and k - 2 >= max(0, ilk - 8) and H[k] >= max(H[k - 1], H[k - 2]) and H[k] > max(H[k + 1], H[k + 2]):
            piv = H[k] if H[k] > A else np.nan
        if ilk >= 0 and C[j] > piv:
            return j, dip
    return -1, 0.0


@njit(cache=True)
def oyna(t, h, l, c, bas, biter, e, stop, y, tp1, tp2, tp3, be, piyasa=False):
    """15m mumlarla: (dolum zamanı, bitiş zamanı, R). Dolmazsa dolum=0, veri biterse R=nan. piyasa: bas anında e'den girilir."""
    risk, tp, n, r, dolum, s = abs(e - stop), (tp1, tp2, tp3), 0, 0.0, 0, stop
    for i in range(np.searchsorted(t, bas), len(t)):
        kotu, iyi = (l[i], h[i]) if y > 0 else (h[i], l[i])
        yeni = False
        if not dolum:
            if t[i] >= biter:
                return 0, t[i], np.nan
            if not piyasa and y * (kotu - e) > -0.0005 * e:
                continue
            dolum, yeni = t[i], not piyasa
        if y * (kotu - s) <= 0:
            return dolum, t[i] + DK15, r + (3 - n) / 3 * y * (s - e) / risk - 0.001 * e / risk
        while not yeni and n < 3 and y * (iyi - e) >= tp[n] * risk:
            r += tp[n] / 3
            n += 1
            if be:
                s = e
        if n == 3:
            return dolum, t[i] + DK15, r - 0.001 * e / risk
        if t[i] + DK15 >= dolum + 20 * GUN:
            return dolum, t[i] + DK15, r + (3 - n) / 3 * y * (c[i] - e) / risk - 0.001 * e / risk
    return dolum, t[-1] + DK15, np.nan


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


@njit(cache=True)
def _sanal(T, O, H, L, up, B, S, N):
    """Isı: 1h mumlarda 4 saatte bir sanal giriş; sonucu hangi saatlerin ortalamasına giriyorsa oraya eklenir (fark dizisi)."""
    d = 1 if up else -1
    for i in range(len(T)):
        if T[i] // SAAT % 4 or O[i] <= 0:
            continue
        s, hd = O[i] * (1 - d * .12), O[i] * (1 + d * .12 * .35)
        for j in range(i, min(i + 336, len(T))):
            r = -1.0 if (L[j] <= s if up else H[j] >= s) else .35 if (H[j] >= hd if up else L[j] <= hd) else 0.0
            if r:
                q0, q1 = (T[j] + SAAT) // SAAT - B, min((T[j] + SAAT) // SAAT + 168, T[i] // SAAT + 336) - B
                if q1 > q0:
                    S[q0] += r
                    S[q1] -= r
                    N[q0] += 1
                    N[q1] -= 1
                break


# ---------------------------------------------------------------- coin
def oku(s):
    d = pd.read_parquet(VERI / f"{s}.parquet")
    return tuple(d[k].to_numpy(np.int64 if k == "t" else float) for k in ("t", "o", "h", "l", "c", "v"))


def oran(v, i, n, m):
    """v[i-n+1..i] ortalaması / ondan önceki m mumun ortalaması."""
    if i + 1 - n - m < 0:
        return 0.0
    o = v[i + 1 - n - m:i + 1 - n].mean()
    return v[i + 1 - n:i + 1].mean() / o if o > 0 else 0.0


SUTUN = ["kural", "tf", "ad", "yon", "form_t", "T", "giris", "stop", "kh", "bh", "buyuk", "dolum", "bitis", "R", "R_be", "R_tek3"]


def coin(s, sim=True):
    """Coinin bütün kurulumları (büyük kutunun yönü 'buyuk' sütununda: nan yok, 0 yön vermedi, ±1)."""
    X = oku(s)
    t, h, l, c = X[0], X[2], X[3], X[4]
    kutular, out = {}, []
    for tf, (ms, lms) in TF.items():
        U = topla(*X, ms)
        bitti = U[0] + ms <= t[-1] + DK15
        U = tuple(x[bitti] for x in U)
        B = topla(*X, lms)
        B = tuple(x[B[0] + lms <= t[-1] + DK15] for x in B)
        if len(U[0]) < 5:
            continue
        kap = np.r_[B[4][0], B[4][:-1]]
        ar = pd.Series(np.maximum(B[2], kap) - np.minimum(B[3], kap)).rolling(14, min_periods=1).mean().to_numpy()
        kut = []
        for i, ad, yon, lo, hi in formlar(*U[1:5]):
            i, ad, yon = int(i), int(ad), int(yon)
            ta = U[0][i] + ms
            a, son = int(np.searchsorted(B[0], ta)), ta + KAP * ms
            kh = oran(U[5], i, 1 if ad == 2 else 4, 20)
            for y in ((1, -1) if yon == 0 else (yon,)):
                M = (B[0], B[2], B[3], B[4], ta, ta + (KAP + EMIR_MUM) * ms, lo, hi) if y > 0 else (
                    B[0], -B[3], -B[2], -B[4], ta, ta + (KAP + EMIR_MUM) * ms, -hi, -lo)
                q, dip = donus_kirilimi(*M)
                if q >= 0:
                    g = B[4][q]
                    r = max(y * g - dip + NEFES * ar[q], .01 * g)
                    if r <= .12 * g:
                        out.append(["grup", tf, ad, y, U[0][i], B[0][q] + lms, g, g - y * r, kh, oran(B[5], q, 1, 20)])
            bas = ta if yon == 0 else ta - ms
            y, j = kenar_kirilim(B[0], B[4], lms, ta, bas, bas + KAP * ms, lo, hi, yon)
            T = max(B[0][j] + lms, ta) if y else np.inf
            bozuk, z = np.inf, yon or y                     # bozulma: yönün tersindeki kenarın ötesinde kapanış
            if z:
                q = ilk_asagi(B[0], z * B[4], a if yon else j + 1, t[-1], z * (lo if z > 0 else hi))
                bozuk = B[0][q] + lms if q >= 0 else np.inf
            kut.append((ta, ta + KAP * ms, lo, hi, bozuk, T, y, i, abs(yon)))
            e = hi if y > 0 else lo
            if not y or e <= 0 or tf == "1h":                # 1h kutu yalnız grup kurgusunda
                continue
            bh = oran(B[5], j, 1, 20)
            uc = U[3][i - 3:i + 1].min() if y > 0 else U[2][i - 3:i + 1].max()
            r = max(y * (e - uc) + .005 * e, .02 * e)
            k = np.searchsorted(B[0] + lms, T, "right") - 1
            if r <= .12 * e and y * (B[4][k] - e) > 0:
                out.append(["kenar", tf, ad, y, U[0][i], T, e, e - y * r, kh, bh])
            M = (U[0], U[2], U[3], U[4], ms, T, T + EMIR_MUM * ms, lo, hi) if y > 0 else (U[0], -U[3], -U[2], -U[4], ms, T, T + EMIR_MUM * ms, -hi, -lo)
            q, dip = kapanis_onayi(*M)
            if q >= 0:
                g, n = U[4][q], int(np.searchsorted(B[0] + lms, U[0][q] + ms, "right")) - 1
                r = max(y * (g - y * dip) + NEFES * ar[n], .01 * g)
                if r <= .12 * g:
                    out.append(["kapanis", tf, ad, y, U[0][i], U[0][q] + ms, g, g - y * r, kh, bh])
        kutular[tf] = np.array(sorted(kut, key=lambda x: (-x[7], -x[8]))) if kut else np.empty((0, 9))
    sira = list(TF)
    son = []
    for x in out:
        T, e, b = x[5], x[6], np.nan
        for tf in sira[:sira.index(x[1])]:
            k = kutular.get(tf)
            if k is None or not len(k):
                continue
            g = k[(k[:, 0] <= T) & (k[:, 1] > T) & (k[:, 2] <= e) & (e <= k[:, 3]) & (k[:, 4] > T)]
            if len(g):
                b = g[0, 6] if g[0, 5] <= T else 0
                break
        biter, pi = T + EMIR_MUM * TF[x[1]][0], x[0] != "kenar"
        z = oyna(t, h, l, c, T, biter, e, x[7], x[3], 1., 2., 3., False, pi) if sim else (0, 0, np.nan)
        zb = oyna(t, h, l, c, T, biter, e, x[7], x[3], 1., 2., 3., True, pi)[2] if sim else np.nan
        z3 = oyna(t, h, l, c, T, biter, e, x[7], x[3], 3., 3., 3., False, pi)[2] if sim else np.nan
        son.append([*x, b, *z, zb, z3])
    d = pd.DataFrame(son, columns=SUTUN)
    d.insert(0, "coin", s)
    T = d["T"].to_numpy(np.int64)
    dort, gun = topla(*X, 4 * SAAT), topla(*X, GUN)
    for ad, (q, ms, n, az) in {"e200": (dort, 4 * SAAT, 200, 200), "e50": (dort, 4 * SAAT, 50, 200), "g50": (gun, GUN, 50, 32)}.items():
        d[ad] = zamanda(ema_uzak(q[0], q[4], ms, n, az), T, ms) * d.yon
    return d


def isi_parca(s):
    """Coinin piyasa ısısına katkısı: (saat ekseni, toplam, adet) her yön için."""
    X = topla(*oku(s), SAAT)
    B = pd.Timestamp("2020-01-01").value // 10**6 // SAAT
    n = int(time.time() * 1000) // SAAT - B + 400
    out = []
    for up in (True, False):
        S, N = np.zeros(n), np.zeros(n)
        _sanal(X[0], X[1], X[2], X[3], up, B, S, N)
        out += [S, N]
    return np.array(out)


def _is(s):
    return coin(s), isi_parca(s)


def liste():
    return [s for s in (VERI / "liste.txt").read_text().split() if (VERI / f"{s}.parquet").exists()]


def kurulumlar():
    with Pool(os.cpu_count()) as p:
        R = p.map(_is, liste(), chunksize=2)
    d = pd.concat([r[0] for r in R], ignore_index=True)
    K = np.sum([r[1] for r in R], axis=0).cumsum(axis=1)
    B = pd.Timestamp("2020-01-01").value // 10**6 // SAAT
    q = d["T"].to_numpy(np.int64) // SAAT - B
    with np.errstate(invalid="ignore", divide="ignore"):
        isi = np.where(d.yon > 0, np.where(K[1][q] >= 499.5, K[0][q] / K[1][q], np.nan), np.where(K[3][q] >= 499.5, K[2][q] / K[3][q], np.nan))
    d["isi"] = isi
    b = topla(*oku("BTCUSDT"), 4 * SAAT)
    d["btc"] = zamanda(ema_uzak(b[0], b[4], 4 * SAAT, 200, 200), d["T"].to_numpy(np.int64), 4 * SAAT) * d.yon
    d["yildiz"] = (d.e200 > 0) & (d.btc > 0) & (d.e50 >= .04) & (d.g50 < .20) & (d.isi < .22) & (d.kh >= 1.5) & (d.bh >= 1.5)
    return d.sort_values(["T", "coin"], kind="stable").reset_index(drop=True)


def sec(d, en_cok=20):
    """A8: aynı anda coin başına 1, toplam en çok 20 kayıt (bekleyen emir de yer tutar)."""
    acik, al = {}, []
    for i, s, T, b in zip(d.index, d.coin, d["T"], d.bitis):
        acik = {k: v for k, v in acik.items() if v > T}
        if s not in acik and len(acik) < en_cok:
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
    B = {"büyük kutu kuralı var": d.buyuk.isna() | (d.buyuk == d.yon), "yok": pd.Series(True, d.index)}
    for kural in d.kural.unique():
        for ad, m in B.items():
            for g, yl in (("⭐", d.yildiz), ("hepsi", ~d.yildiz | True)):
                x = sec(d[(d.kural == kural) & m & yl])
                for donem, y in (("2020-23", x[x["T"] < BOL]), ("2024-26", x[x["T"] >= BOL])):
                    print(f"{kural:7s} {ad:22s} {g:5s} {donem}  {ozet(y)}   | tek 3R {y.R_tek3.mean():+.3f} · TP1'de girişe {y.R_be.mean():+.3f}")
        print()


# ---------------------------------------------------------------- bot koduyla eşitlik
def _esit(s):
    import random

    import sade
    from pattern import Candle
    X, rnd, r = oku(s), random.Random(s), dict.fromkeys("kurulum ayni an fazla buyuk buyuk_ayni trend trend_ayni sonuc sonuc_ayni".split(), 0)
    d = coin(s)
    mum = lambda A, i0, i1: [Candle(int(A[0][i]), *(float(A[z][i]) for z in range(1, 6)), -1.0) for i in range(max(0, i0), i1)]  # noqa: E731
    M = {ms: topla(*X, ms) for ms in {q for v in TF.values() for q in v} | {DK15 * 16, DK15 * 96}}
    pen = lambda ms, T, n: mum(M[ms], (j := int(np.searchsorted(M[ms][0], T - ms, "right"))) - n, j)   # noqa: E731
    bek = lambda ms, lms: (sade.KAP + sade.EMIR_MUM + 3) * ms // lms + 25                               # noqa: E731
    for tf, (ms, lms) in TF.items():
        bas = X[0][0] + 60 * ms
        z = d[(d.tf == tf) & (d["T"] > bas)]
        rast = [int(t) for t in rnd.sample(list(M[lms][0]), 40) if t > bas]
        for T in rnd.sample(sorted(z["T"].unique()), min(30, z["T"].nunique())) + rast:
            T = int(T)
            g = sade.sinyaller(pen(ms, T, 50), pen(lms, T, bek(ms, lms)), ms, lms, T + 3000)
            g = [k for k in g if not k["neden"]]
            b = z[z["T"] == T]
            r["an"] += 1
            r["kurulum"] += len(b)
            r["fazla"] += len(g) > len(b)
            for x in b.itertuples():
                k = next((k for k in g if (k["tip"], k["ad"], k["yon"]) == (x.kural, AD[x.ad], x.yon) and abs(k["giris"] / x.giris - 1) < 1e-9
                          and abs(k["stop"] / x.stop - 1) < 1e-9 and abs(k["kutu_hacim"] - x.kh) < .006 and abs(k["kir_hacim"] - x.bh) < .006), None)
                r["ayni"] += k is not None
                if not k:
                    continue
                y = None
                for b_ in list(TF)[:list(TF).index(tf)]:
                    u, a = TF[b_]
                    y = sade.buyuk_yon(pen(u, T, 50), pen(a, T, bek(u, a)), u, a, T + 3000, k["giris"])
                    if y is not None:
                        break
                r["buyuk"] += 1
                r["buyuk_ayni"] += (y is None) == np.isnan(x.buyuk) and (y is None or y == x.buyuk)
                for ad, adim, n, az, son in (("e200", DK15 * 16, 200, 200, 600), ("e50", DK15 * 16, 50, 200, 600), ("g50", DK15 * 96, 50, 32, 300)):
                    v, w = sade.ema_uzaklik(pen(adim, T, son), T + 3000, adim, n, az), getattr(x, ad)
                    r["trend"] += 1
                    r["trend_ayni"] += np.isnan(w) if v is None else abs(x.yon * v - w) < .003
                if r["sonuc"] < 80 and not np.isnan(x.R):
                    risk, limit = abs(k["giris"] - k["stop"]), x.kural == "kenar"
                    S = {"direction": "UP" if x.yon > 0 else "DOWN", "stage": sade.EMIR if limit else sade.ACIK, "H": k["giris"], "stop": k["stop"],
                         "son": T, "entry_time": 0 if limit else T,
                         "extra": {"biter": T + 10 * ms, "tps_r": [1, 2, 3], "tps": [k["giris"] + x.yon * q * risk for q in (1, 2, 3)], "tp_n": 0}}
                    i0 = int(np.searchsorted(X[0], T))
                    sade.ilerlet(S, mum(X, i0, min(len(X[0]), i0 + (30 if tf != "1w" else 100) * 96)), DK15)
                    r["sonuc"] += 1
                    r["sonuc_ayni"] += S["stage"] == "bitti" and abs(S["r"] - x.R) < 2e-4
    return r


def main():
    if "indir" in sys.argv:
        return indir()
    if "esit" in sys.argv:
        with Pool(os.cpu_count()) as p:
            print(pd.DataFrame(p.map(_esit, liste()[::7], chunksize=1)).sum().to_dict())
        return
    d = kurulumlar()
    d.to_pickle(VERI / "kurulumlar.pkl")
    print(f"{d.coin.nunique()} coin, {len(d)} kurulum")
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
