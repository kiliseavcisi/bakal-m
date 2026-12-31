"""Geçmiş test (sade.py'den bağımsız yazılmış ikinci kod; kurallar SADE_ALGORITMA.md).

  python gecmis_test.py indir            15m ve 5m mumlar: Binance spot, hacme göre ilk 200 coin, 2020'den bugüne (~1 saat)
  python gecmis_test.py                  kuralı ölçer, tabloyu yazar (~4 dk)
  python gecmis_test.py esit             bot kodu (sade.py) ile bu kod aynı sinyalleri mi veriyor

Veri klasörü: GECMIS_VERI (varsayılan ./gecmis_veri, git'e girmez). Gerekenler: pip install pandas pyarrow numba
Sınırlar: spot fiyat, bugün listede olan coinler (batıp silinenler yok), aynı 15m mumda önce stop sayılır.
5m mumlar VERI/5m klasöründedir (GECMIS_VERI5 ile başka yer gösterilebilir); 5m dosyası olmayan coinde 15m kutu ve 5 dakikanın katları ölçülmez.
"""
from __future__ import annotations

import os
import sys
import time
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

VERI = Path(os.getenv("GECMIS_VERI") or Path(__file__).parent / "gecmis_veri")
VERI5 = Path(os.getenv("GECMIS_VERI5") or VERI / "5m")
DK5, DK15, SAAT, GUN = 300_000, 900_000, 3_600_000, 86_400_000
D4 = 4 * SAAT
KUCUK = {(f"{k * 15 // 60}h" if k in (4, 8, 12) else f"{k * 15}m"): k * DK15 for k in range(1, 16)}                  # A2: 15m - 225m
BUYUK = {**{f"{h}h": h * SAAT for h in (4, 5, 6, 8, 9, 10, 12, 16, 18, 36)}, **{f"{d}d": d * GUN for d in (1, 2, 3, 4, 5, 6, 10)}, "1w": 7 * GUN, "2w": 14 * GUN}
ARA = {**{f"{h}h": h * SAAT for h in (7, 11, 13, 14, 15, 17, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 32, 33, 34, 38, 40, 42, 44, 46, 52, 56, 60, 64, 68)},
       **{f"{d}d": d * GUN for d in (8, 9, 11, 12, 13)}}
BES = {f"{k * 5}m": k * DK5 for k in range(4, 48) if k % 3}               # 5 dakikanın katları: 20m - 235m, 5m mumdan
TF = {**KUCUK, **BUYUK, **ARA, **BES}
GENIS_TF = {*BUYUK, "45m", "90m", "1h", "2h", "3h"}                       # G1
KAYMA = {3 * GUN: GUN, 7 * GUN: 4 * GUN, 14 * GUN: 4 * GUN}               # Binance: 3 günlük mum 2 Ocak 1970'ten sayılır, haftalık pazartesi başlar
AD = ("durbun", "nal", "doji", "engulf", "doji+engulf")
KIRILIM = lambda ms: (DK5, 9) if ms < 2 * DK15 else (DK15, 9) if ms < D4 else (GUN, 3) if ms >= 7 * GUN else (D4, 3) if ms >= 3 * GUN else (SAAT, 9)      # noqa: E731  (ChoCh/BoS dilimi, tepenin iki yanında kaç mum)
HACIM, OMUR, ONCE, UZAK, NEFES = 1.5, 16, 60, 3.0, 1.0
SURE, MASRAF, FONLAMA, SAKIN = 14, 0.0015, 0.0003, 0.5
YERLER = "ana", "genis", "kucuk", "her", "kirik", "emirli"
YER = 10, 5, 5, 5, 5, 10    # A8
KUCUK_NEFES, DAR_NEFES, UZUN = 2.0, 4.0, (16.0, 30)                  # A5, A5b
DENGE = 0.06                                        # A4b
GENIS_STOP, GENIS_OMUR = 0.12, 9 * GUN              # G5, G1
GERI_PV, GERI_PAY, GERI_NEFES = 5, 0.25, 0.25        # A4d: 1h kırılımda tepenin iki yanı (4h ve 1d'de 3); ChoCh ve geri dönüşün kenara uzaklığı; stop
GUCLU, ZAYIF, RISK_SINIR = 1.45, 0.48, 10.0          # A7c, A8
DESTEK_GUN, HEDEF_HACIM, HEDEF_AZ, HEDEF_ON, HEDEF_COK = 70 * GUN, 3.0, 1.5, 0.1, 16.0      # A2b, A5d
IKI_R, BTC_PV = 2.0, 5                               # A10b
EMIR_PV, EMIR_ONCE, EMIR_GERI, EMIR_TEPE = 5, 80, 10, 60                      # E2: tepenin iki yanı, yapı kaç mum önceden okunur; E3
EMIR_YER, EMIR_STOP = 1.0, -0.07                                              # E4: Fibonacci seviyeleri
EMIR_HEDEF_OMUR, PAY_EMIR, PAY_EMIR_KUCUK, EMIR_KUCUK_YER, EMIR_TERS = 60 * GUN, 0.24, 0.12, 5, 0.5      # E5, E6, E6b
KIRILIM_EMIR = lambda ms: DK5 if ms < 2 * DK15 else DK15 if ms < 12 * SAAT else SAAT if ms < 3 * GUN else D4      # noqa: E731  (E2)
KARSI_HEDEF = True                                  # A5d; False: ölçüm için kaldırılır
KASA_RISK = 10.0                                    # 1000 USDT kasa, %1: risk payı bununla çarpılır
H0 = pd.Timestamp("2020-01-01").value // 10**6      # piyasa ölçülerinin saat dizisi buradan başlar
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
def giris_bul(T, H, L, C, X, ta, son, A, U, pv, kir, esik):
    """Çıkış → dönüş → ChoCh → BoS → X > esik olan ilk kapanış (BoS mumu dahil): (giriş mumu, ChoCh mumunun dibi); yoksa (-1, 0)."""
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
        if adim == 2 and C[j] > tepe:
            adim, tepe, dip = 3, np.nan, L[j]
        elif adim == 4 or (adim == 3 and C[j] > tepe):
            if X[j] > esik:
                return j, dip
            adim = 4
    return -1, 0.0


@njit(cache=True)
def geri_bul(T, H, L, C, X, ta, son, A, U, pv, kir, esik):
    """A4d. Dönüş → en derin dip → kutunun içinde ChoCh → kutuya geri dönüş → BoS → X > esik: (giriş mumu, geri dönüşün dibi); yoksa (-1, 0)."""
    j0 = np.searchsorted(T, ta)
    a, tepe, adim, derin, zirve, dip, dondu = max(0, j0 - ONCE), np.nan, 0, np.inf, -np.inf, np.inf, False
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
        if adim == 2:
            derin = min(derin, L[j])
            if C[j] > tepe:
                if tepe <= U + GERI_PAY * (U - A):
                    adim, zirve, dip, dondu = 3, H[j], np.inf, False
                tepe = np.nan
        elif adim == 3:
            if L[j] < derin:
                adim, derin = 2, L[j]
                continue
            if dondu:
                dip = min(dip, L[j])
                if C[j] > zirve:
                    if X[j] > esik:
                        return j, dip
                    adim = 4
            else:
                zirve = max(zirve, H[j])
                if L[j] <= U + GERI_PAY * (U - A):
                    dondu, dip = True, L[j]
        elif adim == 4:
            if L[j] < dip:
                break
            if X[j] > esik:
                return j, dip
    return -1, 0.0


@njit(cache=True)
def emir_bul(T, H, L, C, ta, ms, son, A, U, kir):
    """E2: ChoCh (yapı aşağı ya da belirsizken son tepenin üstünde kapanış) → BoS (yeni tepenin ve kutunun üstünde kapanış): BoS mumu; yoksa -1."""
    j0 = np.searchsorted(T, ta - 2 * ms)
    a, tepe, taban, yon, choch, pv = max(0, j0 - EMIR_ONCE), np.nan, np.nan, 0, False, EMIR_PV
    for j in range(a, len(T)):
        if T[j] + kir > son:
            break
        k = j - pv
        if k - pv >= a:
            if H[k] >= H[k - pv:k].max() and H[k] > H[k + 1:j + 1].max():
                tepe = H[k]
            if L[k] <= L[k - pv:k].min() and L[k] < L[k + 1:j + 1].min():
                taban = L[k]
        if C[j] < A and T[j] + kir > ta:
            break
        if C[j] > tepe:
            if yon > 0 and choch:
                if C[j] > U:
                    return j
                continue                                   # tepe geçildi, kutu henüz geçilmedi: BoS beklenir
            if yon <= 0:
                yon, choch = 1, j >= j0
            tepe = np.nan
        elif C[j] < taban:
            yon, taban, choch = -1, np.nan, False
    return -1


@njit(cache=True)
def aralik(T, H, L, bas, son, A, U):
    """E3: Fibonacci'nin (0, 1) uçları. 0 = [bas, son) arasında açılan mumların en derin dibi, 1 = o dipten önceki son tepe; ikisi de kutuyu içine alır.
    Tepe bulunamazsa 1 = nan."""
    j0, j1 = np.searchsorted(T, bas), np.searchsorted(T, son)
    if j1 <= j0 or j0 <= EMIR_TEPE:
        return A, np.nan
    j = j0 + np.argmin(L[j0:j1])
    m = H[j]
    for q in range(j - 1, j - EMIR_TEPE, -1):
        if H[q] >= m:
            m = H[q]
            if m >= H[q - 1]:
                return min(L[j], A), max(m, U)
    return A, np.nan


@njit(cache=True)
def dolma(t, h, l, i0, son, e, hedef, y):
    """E7: (emrin dolduğu mum ya da -1, emrin bittiği an). Aynı mumda emir ve hedef görülürse dolmuş sayılır."""
    for i in range(i0, len(t)):
        if t[i] >= son:
            return -1, son
        kotu, iyi = (l[i], h[i]) if y > 0 else (h[i], l[i])
        if y * (kotu - e) <= 0:
            return i, t[i]
        if y * (iyi - hedef) >= 0:
            return -1, t[i] + DK15
    return -1, t[-1] + DK15


@njit(cache=True)
def oyna(t, h, l, c, adim, dur, i0, T, e, s, y, tp, gun, masraf, btc, bekler):
    """`T` anında girilen işlem, i0. mumdan `dur` anına kadar. Aynı mumda önce stop, sonra 2R, sonra hedef. (R, bitiş, bekler); bitmediyse R=nan.
    btc: H0'dan beri her saat başında BTC'nin kapanmış son 1h mumdaki yönü. bekler: 2R daha görülmedi, görülünce BTC'ye bakılacak (A10b)."""
    r = abs(e - s)
    for i in range(i0, len(t)):
        if t[i] >= dur:
            break
        kotu, iyi = (l[i], h[i]) if y > 0 else (h[i], l[i])
        fon = FONLAMA * (t[i] + adim - T) / GUN if y > 0 else 0.0
        m = (masraf + fon) * e / r
        if y * (kotu - s) <= 0:
            return -1 - m, t[i] + adim, bekler
        if bekler and y * (iyi - e) >= IKI_R * r:
            bekler = False
            if y * btc[min(max((t[i] - H0) // SAAT, 0), len(btc) - 1)] < 0:
                return IKI_R - m, t[i] + adim, bekler
        if y * (iyi - e) >= tp * r:
            return tp - m, t[i] + adim, bekler
        if t[i] + adim >= T + gun * GUN:
            return y * (c[i] - e) / r - m, t[i] + adim, bekler
    return np.nan, t[-1] + adim, bekler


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


# ---------------------------------------------------------------- piyasa ölçüleri
@njit(cache=True)
def yapi(h, l, c, pv):
    """A7b: her mumda son kırılan yapının yönü."""
    d, tp, dp, s = np.zeros(len(c), np.int8), np.nan, np.nan, 0
    for j in range(len(c)):
        k = j - pv
        if k - pv >= 0:
            if h[k] >= h[k - pv:k].max() and h[k] > h[k + 1:j + 1].max():
                tp = h[k]
            if l[k] <= l[k - pv:k].min() and l[k] < l[k + 1:j + 1].min():
                dp = l[k]
        if c[j] > tp:
            s, tp = 1, np.nan
        elif c[j] < dp:
            s, dp = -1, np.nan
        d[j] = s
    return d


@njit(cache=True)
def sanal(t, h, l, c):
    """G4: 4 saatte bir iki yöne sanal giriş: (R, kapandığı mum)."""
    n = len(c)
    R, E = np.full((n, 2), np.nan), np.zeros((n, 2), np.int64)
    for i in range(200, n - 1):
        if t[i] // SAAT % 4:
            continue
        for q in range(2):
            y = 1 if q == 0 else -1
            e, r, k = c[i], np.nan, i
            s, tp = e * (1 - y * .12), e * (1 + y * .12 * .35)
            for j in range(i + 1, min(n, i + 337)):
                k = j
                if (l[j] <= s if y > 0 else h[j] >= s):
                    r = -1.
                    break
                if (h[j] >= tp if y > 0 else l[j] <= tp):
                    r = .35
                    break
            if np.isnan(r) and k == i + 336:
                r = y * (c[k] / e - 1) / .12
            R[i, q], E[i, q] = r - .0125, k
    return R, E


@njit(cache=True)
def isi_dizi(gi, bi, q, r, n):
    """G4: saat başına ortalama sanal R (long, short); gi, bi: giriş ve kapanış saati (bi sıralı)."""
    o, a, b = np.full((n, 2), np.nan), 0, 0
    for h in range(n):
        while b < len(bi) and bi[b] <= h:
            b += 1
        while a < len(bi) and bi[a] <= h - 168:
            a += 1
        if h % 2:
            o[h] = o[h - 1]
            continue
        s, k = np.zeros(2), np.zeros(2)
        for x in range(a, b):
            if gi[x] >= h - 336:
                s[int(q[x])] += r[x]
                k[int(q[x])] += 1
        for z in range(2):
            if k[z] >= 500:
                o[h, z] = s[z] / k[z]
    return o


def _piyasa_coin(a):
    """Bir coinin piyasa ölçülerine katkısı: (saat başına 1h EMA200'ün üstünde mi, sanal işlemler, oynaklık)."""
    s, n = a
    b = tuple(x[:-1] for x in topla(*oku(s), SAAT))
    c, ix = b[4], (b[0] + SAAT - H0) // SAAT
    e = pd.Series(c).ewm(span=200, adjust=False).mean().to_numpy()
    ust, ok = np.full(n, np.nan, np.float32), (ix >= 0) & (ix < n) & (np.arange(len(c)) > 200)
    ust[ix[ok]] = (c >= e)[ok]
    R, E = sanal(b[0], b[2], b[3], c)
    i, q = np.nonzero(~np.isnan(R))
    return ust, np.c_[ix[i], ix[E[i, q]], q, R[i, q]].astype(np.float32), oynaklik(s)


def piyasa(p):
    """Saat dizileri: genişlik (EMA200 üstü pay), ısı (long, short), BTC'nin 4h EMA200 uzaklığı ve 1h yapısı; ayrıca oynaklık sırası."""
    B = topla(*oku("BTCUSDT"), SAAT)
    n = int((B[0][-1] - H0) // SAAT) + 2
    Q = p.map(_piyasa_coin, [(s, n) for s in liste()], chunksize=2)
    Y = np.array([q[0] for q in Q])
    adet = (~np.isnan(Y)).sum(0)
    gen = np.where(adet >= 50, np.nansum(Y, 0) / np.maximum(adet, 1), np.nan)
    S = np.vstack([q[1] for q in Q])
    S = S[np.argsort(S[:, 1], kind="stable")]
    saat = H0 + np.arange(n) * SAAT
    b4 = tuple(x[:-1] for x in topla(*oku("BTCUSDT"), D4))
    b1 = tuple(x[:-1] for x in B)
    P = {"gen": gen, "isi": isi_dizi(*S.T, n), "btc4": zamanda(ema_uzak(b4[0], b4[4], D4, 200, 200), saat, D4),
         "btc1": zamanda((b1[0] + SAAT, yapi(b1[2], b1[3], b1[4], 9).astype(float)), saat, SAAT)}
    return P, pd.concat([q[2] for q in Q], axis=1).sort_index().rank(axis=1, pct=True)


# ---------------------------------------------------------------- coin
def oku(s, yer=None):
    d = pd.read_parquet((yer or VERI) / f"{s}.parquet")
    return tuple(d[k].to_numpy(np.int64 if k == "t" else float) for k in ("t", "o", "h", "l", "c", "v"))


@lru_cache(1)
def btc_saat():
    """A10b: H0'dan beri her saat başında BTC'nin o ana kadar kapanmış son 1h mumundaki yapı yönü."""
    b = tuple(x[:-1] for x in topla(*oku("BTCUSDT"), SAAT))
    yon = yapi(b[2], b[3], b[4], BTC_PV)
    i = np.searchsorted(b[0] + SAAT, np.arange(H0, b[0][-1] + 2 * SAAT, SAAT), "right") - 1
    return np.where(i >= 0, yon[np.maximum(i, 0)], 0).astype(np.int8)


def denge(s, X):
    """A4b: (1h kapanış zamanları, son 4 saatin alıcı payı eksi son 720 saatinki)."""
    b = pd.read_parquet(VERI / f"{s}.parquet", columns=["b"]).b.to_numpy(float)
    q = topla(*X[:5], X[5], SAAT)
    al = topla(*X[:5], b, SAAT)[5]
    pay = lambda n: 2 * pd.Series(al).rolling(n).sum() / pd.Series(q[5]).rolling(n).sum().clip(lower=1e-12) - 1      # noqa: E731
    return q[0] + SAAT, (pay(4) - pay(720)).to_numpy()


def taze(dz, dx, an, adim):
    """`an`lara kadar kapanmış son saatin dengesi; o saat `adim`dan eskiyse (borsa durmuş) nan: bot da bayat dengeyle girmez (katalog 160)."""
    i = np.searchsorted(dz, an, "right") - 1
    return np.where((i >= 0) & (an - dz[np.maximum(i, 0)] < adim), dx[np.maximum(i, 0)], np.nan)


@njit(cache=True)
def bozulma(T, C, ta, A, kir, son):
    """A4c, A5b: `son`a kadar uzak kenarın ötesinde ilk kapanışın anı (short'ta fiyatlar eksiyle)."""
    for j in range(np.searchsorted(T, ta), len(T)):
        if T[j] + kir > son:
            break
        if C[j] < A:
            return T[j] + kir
    return 1 << 62


@njit(cache=True)
def karsi_bul(S, y, ms, T, g, r):
    """A5c: S satırları (yön, dilim, yakın kenar, doğuş, bitiş). En az 1R ötedeki en yakın karşı kutu, R cinsinden; yoksa sonsuz."""
    en = np.inf
    for j in range(len(S)):
        if S[j, 0] == -y and S[j, 1] >= ms and S[j, 3] <= T < S[j, 4] and r > 0:
            uzak = np.floor(y * (S[j, 2] - g) / r * 1e6 + 0.5) / 1e6      # tam 1R'deki kutu ondalık hatasıyla kaybolmasın
            if 1 <= uzak < en:
                en = uzak
    return en


@njit(cache=True)
def destek_var(D, y, ms, lo, hi, ta, T):
    """A2b: engulf kutusunu destekleyen dürbün ya da at nalı var mı. D: (yön, dilim, ad, alt, üst, doğuş)."""
    for j in range(len(D)):
        d = D[j, 1]
        if D[j, 0] != y or D[j, 2] >= 3 or d * 8 < ms or d > 1.5 * ms:
            continue
        if d % SAAT and ms >= 8 * SAAT or not max(ta - 4 * ms, T - DESTEK_GUN) <= D[j, 5] <= T:
            continue
        if min(D[j, 4], hi) - max(D[j, 3], lo) >= .5 * min(hi - lo, D[j, 4] - D[j, 3]):
            return True
    return False


@njit(cache=True)
def hedef_bul(Q, y, T, g, r, eskir):
    """A5d, E5: önündeki en yakın baskın karşı kutunun kenarı; yoksa nan. Q: (yön, kenar, doğuş, 16 mumluk ömrün sonu, uzun ömrün sonu)."""
    en, kenar = np.inf, np.nan
    for j in range(len(Q)):
        if Q[j, 0] == -y and Q[j, 2] <= T < Q[j, 3 if eskir else 4] and r > 0:
            u = np.floor(y * (Q[j, 1] - g) / r * 1e6 + 0.5) / 1e6
            if HEDEF_AZ <= u < en:
                en, kenar = u, Q[j, 1]
    return kenar


SUTUN = "coin kurgu tf ad yon T hacim giris dip stop risk yas ic karsi e200 e50 ed R bitis geri destek hedef dolum".split()


def coin(s, masraf=MASRAF):
    """Bir coinin bütün girişleri, elemelerden önce. kurgu: 8r (ana, küçük, her), genis, kirik. ic: içinde olduğu en büyük kutunun boyu.
    karsi: önündeki en yakın karşı kutu (R; yoksa sonsuz, bakılmadıysa nan). Stop yoksa nan.
    geri: A4d yolundan mı. destek: A2b (engulf değilse hep var). hedef: R cinsinden (A5d, A5b). dolum: giriş anı; emirli yolda dolmayan emirde 0 (E7)."""
    X = oku(s)
    t, o, h, l, c, _ = X
    X5 = oku(s, VERI5) if (VERI5 / f"{s}.parquet").exists() else None
    YOL, dz, dx = {}, *denge(s, X)
    for kir in (DK5, DK15, SAAT, D4, GUN)[X5 is None:]:
        b = X5 if kir == DK5 else tuple(x[:-1] for x in topla(*X, kir))
        kap = np.r_[b[4][0], b[4][:-1]]
        YOL[kir] = (b, (b[0], -b[3], -b[2], -b[4]), pd.Series(np.maximum(b[2], kap) - np.minimum(b[3], kap)).rolling(14, min_periods=1).mean().to_numpy(),
                    taze(dz, dx, b[0] + kir, max(SAAT, min(kir, D4))))
    IKI = {}                                               # E3: kırılım mumunun iki katı
    for kir in (DK5, DK15, SAAT, D4)[X5 is None:]:
        b = tuple(x[:-1] for x in topla(*(X5 if kir == DK5 else X), 2 * kir))
        IKI[kir] = b, (b[0], -b[3], -b[2], -b[4])
    uzak = lambda ms, n, k: (lambda q: ema_uzak(q[0], q[4], ms, n, k))(topla(*X, ms))      # noqa: E731
    E = (uzak(D4, 200, 200), D4), (uzak(D4, 50, 50), D4), (uzak(GUN, 50, 32), GUN)
    out, K, B, S, D, Q, btc = [], [], [], [], [], [], btc_saat()
    s1, n1 = YOL[SAAT][:2]
    for tf, ms in TF.items():
        if X5 is None and (tf in BES or KIRILIM(ms)[0] == DK5):
            continue
        U = tuple(x[:-1] for x in topla(*(X5 if tf in BES else X), ms))
        if len(U[0]) < 9:                                  # hacim ortalaması için öncesinde 8 mum gerekir
            continue
        ort = pd.Series(U[5]).rolling(20, min_periods=8).mean().shift(1).to_numpy()
        F = np.vstack([formlar(*U[1:5]), yutan(*U[1:5])])
        F, gor = F[np.lexsort((F[:, 1], F[:, 0]))], set()
        for i, ad, y, lo, hi in F:
            i, ad, y = int(i), int(ad), int(y)
            if ad == 2 or not hi > lo or not ort[i] > 0:
                continue
            v = U[5][i - 1:i + 1].max() / ort[i]
            if v <= HACIM:
                continue
            ta = int(U[0][i]) + ms
            if tf not in BES:
                D.append((y, ms, ad, lo, hi, ta))
            if v >= HEDEF_HACIM and SAAT <= ms <= 7 * GUN and ms % SAAT == 0:      # A5d
                bz = bozulma(s1[0], s1[4] if y > 0 else n1[3], ta, lo if y > 0 else -hi, SAAT, ta + max(OMUR * ms, EMIR_HEDEF_OMUR))
                Q.append((y, lo if y < 0 else hi, ta, min(ta + OMUR * ms, bz), min(ta + max(OMUR * ms, EMIR_HEDEF_OMUR), bz)))
            if ad > 2 and ms < GUN or (i, y, lo, hi) in gor:
                continue
            gor.add((i, y, lo, hi))
            kir = KIRILIM(ms)[0]
            b, N, *_ = YOL[kir]
            bz = bozulma(b[0], b[4] if y > 0 else N[3], ta, lo if y > 0 else -hi, kir, ta + OMUR * ms)
            K.append((tf, ms, ad, y, lo, hi, v, ta, ta, False))
            if bz < 1 << 62 and tf not in BES:
                K.append((tf, ms, ad, -y, lo, hi, v, bz - kir, ta, True))            # A4c: kırılım mumunun kapanışı yeni kutunun çıkışı
            if ms >= D4:
                B.append((y, ms, lo, hi, ta, min(ta + OMUR * ms + 1, bz)))
            if SAAT <= ms <= 7 * GUN and tf not in BES:                          # A5c: her dilimin kutusu 1h mumda kırılmış sayılır
                S.append((y, ms, lo if y < 0 else hi, ta, min(ta + OMUR * ms, bozulma(s1[0], s1[4] if y > 0 else n1[3], ta, lo if y > 0 else -hi, SAAT, ta + OMUR * ms))))
    B, S, D, Q = (np.array(x, float).reshape(-1, n) for x, n in ((B, 6), (S, 5), (D, 6), (Q, 5)))
    olc = lambda y, T: (y * zamanda(e, np.array([T]), z)[0] for e, z in E)      # noqa: E731
    for tf, ms, ad, y, lo, hi, v, ta, dogus, kirik in K:
        q, kucuk = (lo, hi) if y > 0 else (-hi, -lo), ms < D4
        for kurgu, (kir, pv), omur, geri in (("kirik" if kirik else "8r", KIRILIM(ms), OMUR * ms, False), ("genis", (DK15, 9), min(OMUR * ms, GENIS_OMUR), False),
                                             ("8r", KIRILIM(ms), OMUR * ms, True)):
            genis = kurgu == "genis"
            if genis and (kirik or tf not in GENIS_TF) or geri and (kirik or kucuk):
                continue
            b, N, atr, x = YOL[kir]
            x = np.zeros(len(x)) if genis else y * x
            j, dip = (geri_bul if geri else giris_bul)(*((b[0], b[2], b[3], b[4]) if y > 0 else N), x, ta, ta + omur, *q, min(pv, GERI_PV) if geri else pv, kir, -9.0 if genis else DENGE)
            if j < 0:
                continue
            g, T, ic = b[4][j], b[0][j] + kir, 0.0
            r = GENIS_STOP * g if genis else y * g - dip + (GERI_NEFES if geri else DAR_NEFES if kir == DK5 else KUCUK_NEFES if kucuk else NEFES) * atr[j]
            if kucuk and not genis and len(B):
                m = (B[:, 0] == y) & (B[:, 1] >= 4 * ms) & (B[:, 4] <= T) & (B[:, 5] > T) & (np.minimum(B[:, 3], hi) - np.maximum(B[:, 2], lo) >= .5 * (hi - lo))
                ic = B[m, 1].max() if m.any() else 0.0
            tp, gun = (.5, SURE) if genis else UZUN if ic else (8., SURE)
            ok = genis or (y * g > dip and .003 * g <= r <= .15 * g)
            R, son, gecerli, karsi, kenar, girdi, bekler = np.nan, T, ok, np.nan, np.nan, 0, None
            if ok and not genis:
                karsi, kenar = karsi_bul(S, y, ms, T, g, r), hedef_bul(Q, y, T, g, r, True) if KARSI_HEDEF else np.nan
                kenar -= y * HEDEF_ON * r                                             # hedef kenardan biraz önce
                if kenar == kenar and y * (kenar - g) > HEDEF_COK * r:
                    tp, kenar = HEDEF_COK, np.nan
            for M, adim in ((X5, DK5), (X, DK15)) if T % DK15 else ((X, DK15),):      # 5m kırılımda çeyrek saate kadar 5m mumla
                if M is X5:
                    i0, dur = int(np.searchsorted(M[0], T)), -(-T // DK15) * DK15
                    ok = ok and i0 < len(M[0]) and M[0][i0] == T
                else:
                    i0, dur = int(np.searchsorted(t, T)), 1 << 62
                    ok = ok and i0 < len(t) and t[i0] - T <= SAAT
                if not ok or not np.isnan(R):
                    break
                if M is X5 or T % DK15 == 0:
                    T0, e = int(M[0][i0]), M[1][i0]
                    stop = e * (1 - y * GENIS_STOP) if genis else g - y * r
                    ok, girdi = y * (e - stop) > 0, T0
                    if kenar == kenar:                                                # hedefin yeri fiyat olarak bellidir
                        tp = y * (kenar - e) / abs(e - stop)
                    bekler = not genis and tp > IKI_R
                if ok:
                    R, son, bekler = oyna(*M[:1], *M[2:5], adim, dur, i0, T0, e, stop, y, tp, gun, masraf, btc, bekler)
            out.append((s, kurgu, tf, ad, y, T, v, g, y * dip, g - y * r if gecerli else np.nan, r / g, T - ta, ic, karsi, *olc(y, T), R, son, geri,
                        ad < 3 or destek_var(D, -y if kirik else y, ms, lo, hi, dogus, T), tp, girdi))      # destek kırılan kutuda da kutunun kendi kapanışından sayılır
        if kirik or ad > 2:
            continue
        kir = KIRILIM_EMIR(ms)                                                        # E1-E8
        b, N, *_ = YOL[kir]
        A, adim = (X5, DK5) if kir == DK5 or tf in BES else (X, DK15)                 # katalog 187
        At, Ao, Ah, Al, Ac = A[:5]
        j = emir_bul(*((b[0], b[2], b[3], b[4]) if y > 0 else N), ta, ms, ta + OMUR * ms, *q, kir)
        if j < 0:
            continue
        T = max(ta, int(b[0][j]) + kir)
        b, N = IKI[kir]
        f0, f1 = aralik(*((b[0], b[2], b[3]) if y > 0 else N[:3]), ta - EMIR_GERI * ms, T - 2 * kir + 1, *q)
        e, stop, i0 = y * (f0 + EMIR_YER * (f1 - f0)), y * (f0 + EMIR_STOP * (f1 - f0)), int(np.searchsorted(At, T))
        r = y * (e - stop)
        if not .003 * e <= r <= .15 * e or not 0 < i0 < len(At) or At[i0] - T > SAAT or y * (Ac[i0 - 1] - e) <= 0 or y * (Ao[i0] - e) <= 0:
            continue
        kenar = hedef_bul(Q, y, T, e, r, False)
        tp = 8. if kenar != kenar else min(HEDEF_COK, y * (kenar - y * HEDEF_ON * r - e) / r)
        if y * (Ao[i0] - e) >= tp * r or y * (Ac[i0 - 1] - e) >= tp * r:                # bot son kapanışa bakar
            continue
        i, son = dolma(At, Ah, Al, i0, ta + OMUR * ms, e, e + y * tp * r, y)
        R, girdi = np.nan, 0
        if i >= 0:
            girdi = int(At[i])
            R, son, _ = oyna(At, Ah, Al, Ac, adim, girdi + adim, i, girdi, e, stop, y, 1e9, SURE, masraf, btc, False)          # dolduğu mumda yalnız stop (E8)
            if np.isnan(R):
                R, son, _ = oyna(At, Ah, Al, Ac, adim, 1 << 62, i + 1, girdi, e, stop, y, tp, SURE, masraf, btc, tp > IKI_R)
        out.append((s, "emirli", tf, ad, y, T, v, e, y * f0, stop, r / e, T - ta, 0., np.nan, *olc(y, T), R, son, False, True, tp, girdi))
    return pd.DataFrame(out, columns=SUTUN)


def oynaklik(s):
    """1h mum boyunun 168 saatlik ortalaması; dizin = saatin kapanışı."""
    b = topla(*oku(s), SAAT)
    return pd.Series(pd.Series((b[2] - b[3]) / b[4]).rolling(168, min_periods=100).mean().to_numpy(), index=b[0] + SAAT, name=s)


def liste():
    from data import hisse_mi
    return [s for s in (VERI / "liste.txt").read_text().split() if (VERI / f"{s}.parquet").exists() and not hisse_mi(s[:-4])]


def kurulumlar():
    """Bütün coinlerin girişleri, piyasa ölçüleri ve risk payıyla birlikte."""
    with Pool(os.cpu_count()) as p:
        P, v = piyasa(p)
        d = pd.concat([x for x in p.imap_unordered(coin, liste(), chunksize=2) if len(x)], ignore_index=True)
    T, y = d["T"].to_numpy(), d.yon.to_numpy()
    k = np.clip((T - H0) // SAAT, 0, len(P["gen"]) - 1)
    d["sakin"] = v.to_numpy()[np.searchsorted(v.index.to_numpy(), T, "right") - 1, v.columns.get_indexer(d.coin)]
    d["gen"] = np.where(y > 0, P["gen"][k], 1 - P["gen"][k])
    d["isi"], d["btc4"], d["btc1"] = P["isi"][k, np.where(y > 0, 0, 1)], y * P["btc4"][k], y * P["btc1"][k]
    iyi, d["kaynak"] = (d.sakin <= .25) & (d.btc1 > 0), d.kurgu
    d["kurgu"] = np.where(d.kurgu.isin(["genis", "kirik", "emirli"]), d.kurgu, np.where(d.tf.isin(list(BUYUK)) & (d.sakin <= SAKIN), "ana", np.where(d.tf.isin(list(KUCUK)) & iyi, "kucuk", "her")))      # A7b
    d["puan"] = np.where(d.kurgu.isin(["genis", "emirli"]), -1, (d.ic > 0).astype(int) + (d.karsi >= 2) + (d.btc1 > 0) + (d.sakin <= SAKIN))      # A7c
    d["temel"] = np.where(d.kurgu == "genis", .8, np.where(d.kurgu == "emirli", np.where(d.tf.map(TF) < D4, PAY_EMIR_KUCUK, PAY_EMIR), np.where((d.kurgu == "ana") & iyi, .5, .25)))
    d["pay"] = d.temel * np.where(d.puan < 0, 1, np.where(d.puan >= 3, GUCLU, ZAYIF))
    return d[T >= H0 + 30 * GUN].reset_index(drop=True)


def sart(d, cikar=""):
    """Elemelerden geçenler. cikar: ölçüm için kaldırılan şart."""
    A = {"trend": d.e200 > 0}
    G = {"trend": d.e200 > 0, "btc": d.btc4 > 0, "genişlik": d.gen >= .6, "yürüyor": d.e50 >= .04, "kaçmış": d.ed <= .20, "ısı": d.isi < .22}
    g = lambda S: np.logical_and.reduce([np.ones(len(d), bool), *(m for k, m in S.items() if k != cikar)])      # noqa: E731
    e = d.kurgu == "emirli"
    return d[((d.kurgu != "genis") & ~e & d.stop.notna() & d.sakin.notna() & g(A) | (d.kurgu == "genis") & g(G)) & (d.destek | (cikar == "destek")) | e & (cikar != "emirli")]


def sec(d, yer=YER, sinir=RISK_SINIR, yol_ver=True, kucuk=EMIR_KUCUK_YER, ters=EMIR_TERS):
    """A8: her yerde en çok yer[q] işlem, coinde altısı birlikte 1, açık payların toplamı en çok `sinir`; aynı anda önce sıradaki yer, sonra en
    hacimli kutu. Emirli yolda emir yazıldığı andan bitene kadar yer ve risk tutar, dolana kadar aynı coindeki öteki girişe yol verir; en çok
    `kucuk` yeri 4 saatten küçük kutuya gider (E6). Açık payların toplamı ters yöne ağır basıyorsa emrin payı `ters` ile çarpılır (E6b)."""
    d = d[d.R.notna() | (d.kurgu == "emirli")]
    d = d.assign(s=d.kurgu.map({k: i for i, k in enumerate(YERLER)})).sort_values(["T", "s", "hacim"], ascending=[True, True, False], kind="stable")
    acik, al, emir = {}, {}, YERLER.index("emirli")                              # acik: coin → (bitiş, yer, pay, dolum, satır, küçük kutulu emir mi, yön)
    for i, s, q, T, b, p, g, az, y in zip(d.index, d.coin, d.s, d["T"], d.bitis, d.pay, d.dolum, (d.kurgu == "emirli") & (d.tf.map(TF) < D4), d.yon):
        acik = {k: v for k, v in acik.items() if v[0] > T}
        eski = acik.get(s)
        if eski and (not yol_ver or q == emir or eski[1] != emir or 0 < eski[3] < T):
            continue
        if az and sum(v[5] for v in acik.values()) >= kucuk:
            continue
        if q == emir and sum(v[2] * v[6] * y for v in acik.values()) < -1e-9:
            p *= ters
        if sum(v[1] == q for v in acik.values()) < yer[q] and sum(v[2] for k, v in acik.items() if k != s) + p <= sinir + 1e-9:
            if eski:
                del al[eski[4]]
            acik[s], al[i] = (b, q, p, g, i, az, y), p
    d = d.loc[list(al)].assign(pay=list(al.values()))
    return d[d.R.notna()]


def ozet(d):
    """n, kârlı, işlem başı R, haftaya göre kümelenmiş t, dolar (1000 USDT kasa, risk %1), en derin düşüş."""
    d = d.sort_values("bitis", kind="stable")
    if len(d) < 5:
        return f"n{len(d)}"
    u = d.R * d.pay * KASA_RISK
    k = (u - u.mean()).groupby(d["T"] // (7 * GUN)).sum()
    e = np.r_[0, u.cumsum()]
    return f"n{len(d):5d} %{100 * (d.R > 0).mean():.0f} {d.R.mean():+.3f}R t{u.sum() / np.sqrt((k**2).sum()):+4.1f} {u.sum():+6.0f}$ düşüş {(np.maximum.accumulate(e) - e).max():.0f}$"


def tablo(d):
    def yaz(ad, x):
        print(f"{ad:34s} 2020-23  {ozet(x[x['T'] < BOL])}   | 2024-26  {ozet(x[x['T'] >= BOL])}   | hepsi {ozet(x)}")
    x = sec(sart(d))
    yaz("KURAL (altı yer birlikte)", x)
    for k in YERLER:
        yaz(f"  içinde {k}", x[x.kurgu == k])
    for ad, m in (("long", x.yon > 0), ("short", x.yon < 0), ("16R (iç içe)", (x.kurgu != "genis") & (x.ic > 0)), ("oynak coin", (x.kurgu != "genis") & (x.sakin > SAKIN)), ("geri dönüşlü yol", x.geri), ("4h+ ilk yol", ~x.geri & (x.kurgu != "genis") & (x.kurgu != "kirik") & (x.tf.map(TF) >= D4))):
        yaz(f"  {ad}", x[m])
    boy = x.tf.map(TF)
    for ad, az, cok in (("15m-25m", 3 * DK5, 6 * DK5), ("30m-55m", 6 * DK5, SAAT), ("1h-3h55", SAAT, D4), ("4h-19h", D4, 20 * SAAT),
                        ("20h-68h", 20 * SAAT, 3 * GUN), ("3d-6d", 3 * GUN, 7 * GUN), ("1w ve üstü", 7 * GUN, 99 * GUN)):
        yaz(f"  kutu {ad}", x[(x.kurgu != "genis") & (boy >= az) & (boy < cok)])
    yaz("  5 dakikanın katları", x[x.tf.isin(list(BES))])
    for ad, yer in (("emirli yol yok", (10, 5, 5, 5, 5, 0)), ("yalnız emirli yol", (0, 0, 0, 0, 0, 10)), ("kırılan kutu yeri yok", (10, 5, 5, 5, 0, 10)), ("yalnız 8R ve geniş stop", (10, 5, 0, 0, 0, 0)), ("küçük kutu yeri yok", (10, 5, 0, 5, 5, 10)),
                    ("her coin yeri yok", (10, 5, 5, 0, 5, 10)), ("her coine 10 yer", (10, 5, 5, 10, 5, 10))):
        yaz(ad, sec(sart(d), yer))
    yaz("toplam risk sınırı yok", sec(sart(d), sinir=1e9))
    yaz("bekleyen emir yol vermez", sec(sart(d), yol_ver=False))
    yaz("emirli yol 4h ve üstünde", sec(sart(d), kucuk=0))
    yaz("emirli yolda küçük kutu sınırsız", sec(sart(d), kucuk=99))
    yaz("emirli yolda hep tam risk", sec(sart(d), ters=1.))
    yaz("engulf tek başına da kutu", sec(sart(d, "destek")))
    yaz("geri dönüşlü yol yok", sec(sart(d[~d.geri])))
    for ad, m in (("  0-2 puan", x.puan.between(0, 2)), ("  3-4 puan", x.puan >= 3)):
        yaz(ad, x[m])
    for k in ("trend", "btc", "genişlik", "yürüyor", "kaçmış", "ısı"):
        yaz(f"{k} şartı yok", sec(sart(d, k)))
    u = x.R * x.pay * KASA_RISK
    yil = pd.to_datetime(x.bitis, unit="ms").dt
    print(u.groupby([yil.year, x.kurgu]).sum().unstack().round().T.to_string())
    ay, gun = u.groupby(yil.to_period("M")).sum(), u.groupby(yil.date).sum()
    seri = m = 0
    for r in x.sort_values("bitis", kind="stable").R:
        seri = seri + 1 if r <= 0 else 0
        m = max(m, seri)
    son = x["T"] >= BOL
    print(f"art arda kayıp {m} · artı ay %{100 * (ay > 0).mean():.0f} · en kötü ay {ay.min():.0f}$ · en kötü gün {gun.min():.0f}$ · "
          f"günde {son.sum() / ((x['T'].max() - BOL) / GUN):.2f} işlem · 8R stop ortancası %{100 * x.risk[x.kurgu == 'ana'].median():.1f}, küçük %{100 * x.risk[x.kurgu == 'kucuk'].median():.1f}")


# ---------------------------------------------------------------- bot koduyla eşitlik
def _mumlar(A, ms, T, n, al=None):
    """`T`ye kadar kapanmış son n mum, botun gördüğü biçimde."""
    from pattern import Candle
    j = int(np.searchsorted(A[0], T - ms, "right"))
    return [Candle(int(A[0][i]), *(float(A[z][i]) for z in range(1, 6)), -1.0 if al is None else float(al[i])) for i in range(max(0, j - n), j)]


def _esit(s):
    """Bot kodu rastgele anlarda ve giriş anlarında, canlıdaki kadar geçmişle çalıştırılır."""
    import random
    from types import SimpleNamespace
    from unittest.mock import patch

    import sade
    X, rnd, r = oku(s), random.Random(s), dict.fromkeys("iki_r an kurulum ayni eksik fazla olcu olcu_ayni sonuc sonuc_ayni ic_ice kirik geri bes_dakika karsi karsi_ayni karsi_var hedef hedef_ayni hedef_kutu emir emir_ayni emir_doldu".split(), 0)
    d, oy = coin(s), oynaklik(s)
    d["sinif"] = np.where(d.kurgu.isin(["genis", "kirik", "emirli"]), d.kurgu, np.where(d.tf.isin(list(KUCUK)), "kucuk", np.where(d.tf.isin(list(BUYUK)), "ana", "her")))
    b = pd.read_parquet(VERI / f"{s}.parquet", columns=["b"]).b.to_numpy(float)
    MS = {"5m": DK5, "15m": DK15, "1h": SAAT, "4h": D4, "1d": GUN}
    X5 = oku(s, VERI5)
    M = {k: X5 if ms == DK5 else X if ms == DK15 else topla(*X, ms) for k, ms in MS.items()}
    AL = {k: topla(*X[:5], b, MS[k])[5] for k in ("1h", "4h")}
    B1 = topla(*oku("BTCUSDT"), SAAT)

    def btc(an):
        """A10b: botun `an`da takipte kullanacağı yön, canlıdaki kadar geçmişle."""
        with patch.object(sade, "temel_mumlar", lambda sym, t, an: _mumlar(B1, SAAT, an, sade.TEMEL[t][0])):
            return sade.Bot._btc_yonu(SimpleNamespace(btc=(0, [], [])), int(an))
    bas = X[0][0] + 60 * GUN
    z = d[(d["T"] > bas) & (d["T"] < X[0][-1]) & d.destek]
    sag = [x for x in range(int(bas // DK15 + 1) * DK15, int(X[0][-1]), 7 * DK15)]
    anlar = set(rnd.sample(sag, min(10, len(sag))))
    for m, n in ((z.sinif == "ana", 15), (z.sinif == "genis", 10), (z.sinif == "her", 10), (z.sinif == "kucuk", 10), ((z.sinif == "kucuk") & (z.ic > 0), 10), (z.geri, 15), (z.sinif == "kirik", 15), (z.tf == "15m", 10), (z.sinif == "emirli", 15)):
        L = sorted(z["T"][m].unique())
        anlar |= {*rnd.sample(L, min(n, len(L)))}
    for T in sorted(map(int, anlar)):
        c = {k: _mumlar(M[k], MS[k], T, n, AL.get(k)) for k, (n, _) in sade.TEMEL.items()}
        if not c["1d"] or any(m[-1].time + MS[k] != T // MS[k] * MS[k] for k, m in c.items() if m):
            continue                                                        # borsanın mum vermediği saat
        canli = {tf: sade.canli_kutular(sade.dilim(c[k], tf, T), tf, T) for k, (_, L) in sade.TEMEL.items() for tf in L}
        g, _ = sade.kurulumlar(canli, c, T)
        q = z[z["T"] == T].assign(v=lambda x: x.stop.notna()).sort_values(["v", "hacim"], ascending=False, kind="stable").drop_duplicates(["sinif", "yon"])
        r["an"] += 1
        r["kurulum"] += len(q)
        r["fazla"] += max(0, len(g) - len(q))
        for x in q.itertuples():
            k = next((k for k in g if (k["kurgu"], k["yon"]) == (x.sinif, x.yon)), None)
            ayni = k and k["tf"] == x.tf and k["ad"].startswith("geri ") == x.geri and abs(k["hacim"] - x.hacim) < 1e-6 and k["giris"] == x.giris and abs(k["dip"] - x.dip) < 1e-9 * x.giris \
                and (k["stop"] is None) == np.isnan(x.stop) and (k["stop"] is None or abs(k["stop"] / x.stop - 1) < 1e-9) and TF.get(k["ic"], 0) == x.ic
            r["ayni"] += bool(ayni)
            r["eksik"] += not k
            r["ic_ice"] += bool(ayni and x.ic)
            if ayni and not np.isnan(x.karsi):
                r["karsi"] += 1
                r["karsi_ayni"] += k["karsi"] == x.karsi or k["karsi"] is not None and abs(k["karsi"] - x.karsi) < 1e-5
                r["karsi_var"] += x.karsi < 1e9
            r["kirik"] += bool(ayni and x.sinif == "kirik")
            r["geri"] += bool(ayni and x.geri)
            r["bes_dakika"] += bool(ayni and k["kir"] == "5m")
            for v, w, pay in ((sade.ema_uzaklik(c["4h"], T, D4, 200, 200), x.e200, .003), (sade.ema_uzaklik(c["4h"], T, D4, 50, 50), x.e50, 1e-6),
                              (sade.ema_uzaklik(c["1d"], T, GUN, 50, 32), x.ed, 1e-6), (sade.oynaklik(c["1h"]), x.yon * oy.get(T // SAAT * SAAT, np.nan), 1e-9)):
                r["olcu"] += 1
                r["olcu_ayni"] += np.isnan(w) if v is None else abs(x.yon * v - w) < pay
            if ayni and k["stop"] is not None and x.dolum + (x.sinif == "emirli"):
                i = int(np.searchsorted((A := X5 if T % DK15 else X)[0], T))
                e = x.giris if x.sinif == "emirli" else float(A[1][i])
                hedef = k["hedef"] if k["hedef_yer"] is None else x.yon * (k["hedef_yer"] - e) / abs(e - k["stop"])
                r["hedef"] += 1
                r["hedef_ayni"] += abs(hedef - x.hedef) < 1e-6
                r["hedef_kutu"] += k["hedef_kutu"]
            if ayni and x.sinif == "emirli":
                S = {"direction": "UP" if x.yon > 0 else "DOWN", "stage": sade.EMIR, "H": k["giris"], "stop": k["stop"], "son": T, "entry_time": 0,
                     "extra": {"gun": k["gun"], "biter": k["biter"], "tps_r": [k["hedef"]], "tps": [0], "tp_n": 0, "iki_bekler": k["hedef"] > sade.IKI_R}}
                A, adim = (X5, DK5) if k["kir"] == "5m" or x.tf in BES else (X, DK15)
                n = (k["biter"] - T) // adim + 15 * GUN // adim
                sade.ilerlet(S, _mumlar(A, adim, min(int(A[0][-1]), T + n * adim), n), adim, btc(max(T, x.bitis) + SAAT))
                r["emir"] += 1
                r["emir_doldu"] += x.dolum > 0
                r["emir_ayni"] += S["entry_time"] == x.dolum and (S["stage"] == "bitti" and abs(S["r"] - x.R) < 2e-4 and S["exit_time"] == x.bitis if x.R == x.R else S["stage"] != "bitti")
            elif ayni and not np.isnan(x.R):
                i0, genis, A = int(np.searchsorted(X[0], T)), x.sinif == "genis", X5 if T % DK15 else X
                i = int(np.searchsorted(A[0], T))
                e = float(A[1][i])
                S = {"direction": "UP" if x.yon > 0 else "DOWN", "stage": sade.ACIK, "H": e, "stop": e * (1 - x.yon * sade.GENIS_STOP) if genis else k["stop"],
                     "son": T, "entry_time": int(A[0][i]), "extra": {"gun": k["gun"], "tps_r": [x.hedef], "tps": [0], "tp_n": 0, "iki_bekler": not genis and x.hedef > sade.IKI_R}}
                yon = btc(x.bitis + SAAT)
                if T % DK15:
                    sade.ilerlet(S, _mumlar(X5, DK5, -(-T // DK15) * DK15, 2), DK5, yon)
                if S["stage"] != "bitti":
                    sade.ilerlet(S, _mumlar(X, DK15, int(X[0][min(len(X[0]) - 1, i0 + 31 * 96)]), 31 * 96 + 5), DK15, yon)
                r["sonuc"] += 1
                r["iki_r"] += S.get("sonuc") == "BTC TERS 2R"
                r["sonuc_ayni"] += S["stage"] == "bitti" and abs(S["r"] - x.R) < 2e-4 and S["exit_time"] == x.bitis
    return r


def _esit_piyasa(a):
    """Bir coinin genişlik ve ısı katkısı, bot koduyla."""
    import sade
    s, anlar = a
    M, out = topla(*oku(s), SAAT), []
    for T in anlar:
        m = _mumlar(M, SAAT, T, sade.TEMEL["1h"][0])
        out.append((sade.ema_uzaklik(m, T, SAAT, 200, 202), sade.isi_payi(m, T)) if m and m[-1].time + SAAT == T else (None, [[0, 0], [0, 0]]))
    return out


def esit():
    import sade
    with Pool(os.cpu_count()) as p:
        print(pd.DataFrame(p.map(_esit, liste()[::int(os.getenv("ESIT_ADIM", "3"))], chunksize=1)).sum().to_dict())
        P, _ = piyasa(p)
        k = np.arange(0, len(P["gen"]) - 60, 2)
        k = np.random.default_rng(0).choice(k[~np.isnan(P["gen"][k])], 24, replace=False)
        anlar = [int(H0 + x * SAAT) for x in k]
        Z = p.map(_esit_piyasa, [(s, anlar) for s in liste()], chunksize=2)
    B1, B4 = (topla(*oku("BTCUSDT"), ms) for ms in (SAAT, D4))
    fark, olculemeyen = np.zeros(4), 0
    for i, (x, T) in enumerate(zip(k, anlar)):
        u = [z[i][0] >= 0 for z in Z if z[i][0] is not None]
        isi = [t / n if (n := sum(z[i][1][q][1] for z in Z)) >= sade.ISI_AZ else np.nan for q in (0, 1) for t in [sum(z[i][1][q][0] for z in Z)]]
        olculemeyen += (np.isnan(isi) != np.isnan(P["isi"][x])).sum()
        fark = np.maximum(fark, [abs(np.mean(u) - P["gen"][x]), np.nan_to_num(np.abs(np.array(isi) - P["isi"][x])).max(),
                                 abs(sade.yapi_yonu(_mumlar(B1, SAAT, T, 1600)) - P["btc1"][x]), abs(sade.ema_uzaklik(_mumlar(B4, D4, T, 1600), T, D4, 200, 200) - P["btc4"][x])])
    print("piyasa ölçüleri, en büyük fark:", dict(zip(("genişlik", "ısı", "BTC yapısı", "BTC trendi"), fark.round(6).tolist())), "yalnız birinde ölçülemeyen ısı:", int(olculemeyen))


def main():
    if "indir" in sys.argv:
        return indir()
    if "esit" in sys.argv:
        return esit()
    d = kurulumlar()
    d.to_pickle(VERI / "kurulumlar.pkl")
    print(f"{d.coin.nunique()} coin, {len(d)} giriş")
    tablo(d)


def indir():
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import requests
    U, yerel, dur = "https://data-api.binance.vision/api/v3/", threading.local(), [0.0]
    VERI.mkdir(exist_ok=True)
    VERI5.mkdir(exist_ok=True)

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

    def bir(a):
        s, yer, tf, adim = a
        if (yer / f"{s}.parquet").exists():
            return
        t, son, P = pd.Timestamp("2020-01-01").value // 10**6, int(time.time() * 1000), []
        while t < son:
            k = al("klines", symbol=s, interval=tf, startTime=t, limit=1000)
            P += [(int(x[0]), *map(float, x[1:6]), float(x[9])) for x in k]
            if len(k) < 1000:
                break
            t = P[-1][0] + adim
        pd.DataFrame([x for x in P if x[0] + adim <= son], columns=list("tohlcvb")).to_parquet(yer / f"{s}.parquet")

    from data import STABLES
    ok = {x["symbol"] for x in al("exchangeInfo")["symbols"] if x["quoteAsset"] == "USDT" and x["status"] == "TRADING"}
    L = sorted((x for x in al("ticker/24hr") if x["symbol"] in ok and x["symbol"][:-4] not in STABLES and not x["symbol"][:-4].endswith("USD")),
               key=lambda x: -float(x["quoteVolume"]))
    L = [x["symbol"] for x in L][:200]
    (VERI / "liste.txt").write_text("\n".join(L))
    with ThreadPoolExecutor(12) as h:
        isler = [(s, *x) for x in ((VERI, "15m", DK15), (VERI5, "5m", DK5)) for s in L]
        for i, _ in enumerate(h.map(bir, isler)):
            print(f"\r{i + 1}/{len(isler)}", end="", flush=True)


if __name__ == "__main__":
    main()
