"""Kutudan kutuya kolunun saf kuralları (KAGIT_KOLLAR.md B1-B7). Ağ, dosya ve cüzdan yok; ölçümdeki karşılığı arastirma/kume19.py."""
from __future__ import annotations

import numpy as np

DK5, DK15, SAAT, GUN = 300_000, 900_000, 3_600_000, 86_400_000
DILIMLER = {"2s": 2 * SAAT, "4s": 4 * SAAT, "6s": 6 * SAAT, "8s": 8 * SAAT, "12s": 12 * SAAT, "1g": GUN}
DILIM_AD = {v: k for k, v in DILIMLER.items()}
AD = ("dürbün", "at nalı", "doji", "engulf", "doji+engulf")
OMUR, EN_AZ, PAY = 60 * GUN, 4, 0.001              # B3, B4, B5
KUME_AD, ENGULF, DOJILER = (2, 3, 4), 3, (2, 4)      # B4: paylaşılan işlemdeki formasyonlar (AD sırası)
RISK_AZ, RISK_COK, HEDEF_AZ, HEDEF_COK = 0.005, 0.12, 1.5, 8.0    # B5, B6
ASMA, EMIR_OMUR = 0.0005, 4 * SAAT                 # B7, M9
ETH_GOVDE, ETH_HACIM, ETH_PAY, ETH_OLCEK = 2.0, 2.0, 0.54, 12 * SAAT      # M5b: kutudan ayrılış gücü ve en küçük ölçek
PIVOT, HEDEF_YAKIN, EN_COK_KUTU, UZAK_COK = 9, 0.0045, 12, 0.35     # M4, M6; fiyattan %35 öteye bakılmaz


def dizi(m) -> np.ndarray:
    """Mum listesi → (n, 5): açılış anı, açılış, tepe, dip, kapanış."""
    return np.array([(x.time, x.open, x.high, x.low, x.close) for x in m], float).reshape(-1, 5)


def topla(a: np.ndarray, ms: int, an: int) -> np.ndarray:
    """B1: ms'lik kapanmış mumlar. Baştaki yarım grup atılır."""
    a = a[a[:, 0] >= -(-a[0, 0] // ms) * ms] if len(a) else a
    if not len(a):
        return a
    k = a[:, 0] // ms
    b = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    s = np.r_[b[1:], len(a)] - 1
    x = np.c_[k[b] * ms, a[b, 1], np.maximum.reduceat(a[:, 2], b), np.minimum.reduceat(a[:, 3], b), a[s, 4]]
    return x[x[:, 0] + ms <= an]


def formlar(a: np.ndarray) -> np.ndarray:
    """B2: her satır (son mum, ad no, yön, alt, üst); dojide yön 0."""
    n = len(a)
    if n < 5:
        return np.zeros((0, 5))
    o, h, l, c = a[:, 1:5].T
    P = lambda x, k: np.r_[np.full(k, np.nan), x[:n - k]]                  # noqa: E731  k mum önceki
    u, d, g, boy = np.maximum(o, c), np.minimum(o, c), np.sign(c - o), h - l
    dolu = u - d >= .15 * np.maximum(boy, 1e-12)
    doji = (boy > 0) & (u - d <= .1 * boy)
    doji[:3] = False
    renk = lambda *r: np.logical_and.reduce([P(g, 3 - i) == y for i, y in enumerate(r)])      # noqa: E731
    lo, hi = np.fmin.reduce([P(l, k) for k in range(4)]), np.fmax.reduce([P(h, k) for k in range(4)])
    with np.errstate(invalid="ignore"):
        uc, ac = np.minimum(P(u, 3), u), np.maximum(P(d, 3), d)
        db_l = renk(-1, -1, 1, 1) & (P(u, 2) <= uc) & (P(u, 1) <= uc)
        db_s = renk(1, 1, -1, -1) & (P(d, 2) >= ac) & (P(d, 1) >= ac)
        nal = np.logical_and.reduce([P(dolu, k) == 1 for k in range(4)]) & (u >= P(u, 1)) & (d <= P(d, 1))
        nal_l, nal_s = nal & renk(-1, 1, -1, 1), nal & renk(1, -1, 1, -1)
        eng = dolu & (P(dolu, 1) == 1) & (g * P(g, 1) < 0) & (u >= P(u, 1)) & (d <= P(d, 1))
        deng = (P(doji, 1) == 1) & (g != 0) & (u - d >= .5 * boy) & np.where(g > 0, c > P(h, 1), c < P(l, 1))
    alt2, ust2 = np.fmin(l, P(l, 1)), np.fmax(h, P(h, 1))
    R = []
    for m, ad, y, x, z in ((db_l, 0, 1, lo, uc), (db_s, 0, -1, ac, hi), (nal_l, 1, 1, lo, np.maximum(P(u, 2), P(u, 1))),
                           (nal_s, 1, -1, np.minimum(P(d, 2), P(d, 1)), hi), (doji, 2, 0, l, h),
                           (eng, 3, g, np.where(g > 0, alt2, P(d, 1)), np.where(g > 0, P(u, 1), ust2)),
                           (deng, 4, g, np.where(g > 0, alt2, P(l, 1)), np.where(g > 0, P(h, 1), ust2))):
        i = np.flatnonzero(m)
        R.append(np.c_[i, np.full(len(i), ad), np.broadcast_to(y, n)[i], x[i], z[i]])
    return np.vstack(R)


def kutular(saatlik: np.ndarray, an: int) -> np.ndarray:
    """B1-B2: `an`a kadar kapanan mumlardan her satır (bilindiği an, yön, alt, üst, dilim ms, ad no)."""
    out = []
    for ms in DILIMLER.values():
        a = topla(saatlik, ms, an)
        f = formlar(a)
        if len(f):
            out.append(np.c_[a[f[:, 0].astype(int), 0] + ms, f[:, 2:5], np.full(len(f), ms), f[:, 1]])
    k = np.vstack(out) if out else np.zeros((0, 6))
    return k[(k[:, 0] > an - OMUR - 10 * GUN) & (k[:, 3] > k[:, 2])]


def seri(saatlik: np.ndarray, m15: np.ndarray, an: int) -> tuple | None:
    """(mumlar, adım): 15 dakikalıkların yettiği yere kadar 15m, öncesi 1h; `an`da biter. Boşluk ya da bayat mum varsa None (K26)."""
    m15 = m15[m15[:, 0] + DK15 <= an]
    if not len(m15) or not len(saatlik):
        return None
    son = saatlik[saatlik[:, 0] > an - OMUR - 15 * GUN, 0]
    if (np.diff(son) != SAAT).any() or not len(son) or son[son + SAAT <= an][-1:].sum() + SAAT != an // SAAT * SAAT:       # kutular da bu mumlardan toplanır
        return None
    kes = -(-m15[0, 0] // SAAT) * SAAT
    a, b = saatlik[(saatlik[:, 0] + SAAT <= an) & (saatlik[:, 0] < kes)], m15[m15[:, 0] >= kes]
    if not len(b) or b[-1, 0] + DK15 != an // DK15 * DK15 or (len(a) and a[-1, 0] + SAAT != kes):
        return None
    adim = np.r_[np.full(len(a), SAAT), np.full(len(b), DK15)]
    x = np.vstack([a, b])
    return (x, adim) if (np.diff(x[:, 0]) == adim[:-1]).all() and (x[:, 1:] > 0).all() else None


def tazeler(k: np.ndarray, x: np.ndarray, adim: np.ndarray) -> np.ndarray:
    """B3: x'in sonuna kadar hiç değilmemiş kutular; dojinin yönü ve bilindiği an kırılan mumun kapanışıdır."""
    t, h, l, c = x[:, 0], x[:, 2], x[:, 3], x[:, 4]
    dip, tepe = np.minimum.accumulate(l[::-1])[::-1], np.maximum.accumulate(h[::-1])[::-1]
    dip, tepe = np.r_[dip, np.inf], np.r_[tepe, -np.inf]                   # i'den sona kadar en dip, en tepe
    k, I = k.copy(), np.searchsorted(t, k[:, 0])
    al = k[:, 0] >= t[0]                       # öncesi görülmüyor: taze olduğu bilinemez
    for j in np.flatnonzero(al & (k[:, 1] == 0)):
        i = I[j]
        q = (c[i:] > k[j, 3]) | (c[i:] < k[j, 2])
        n = q.argmax() if len(q) else 0
        if not len(q) or not q[n]:
            al[j] = False                      # yönü daha belli değil
            continue
        i += n
        k[j, 0], k[j, 1], I[j] = t[i] + adim[i], 1 if c[i] > k[j, 3] else -1, i + 1
    al &= np.where(k[:, 1] > 0, dip[I] > k[:, 3], tepe[I] < k[:, 2])
    return k[al]


def dizilim(dl: np.ndarray, ad: np.ndarray) -> bool:
    """B4: en az dört dilim, 8 saat ve üstünde engulf, 4 saat ve altında doji ya da doji+engulf."""
    return bool(len(set(dl)) >= EN_AZ and ((dl >= 8 * SAAT) & (ad == ENGULF)).any() and ((dl <= 4 * SAAT) & np.isin(ad, DOJILER)).any())


def kurulum(k: np.ndarray, j: int, T: int, acilis: float, dokunulmayan: np.ndarray) -> dict | None:
    """B4-B6: j kutusunun kenarındaki limit. k: T'de taze kutular; dokunulmayan: hedef olabilecek (şu ana kadar değilmemiş) kutular."""
    y, a, u = int(k[j, 1]), k[:, 2], k[:, 3]
    yas = (k[:, 0] <= T) & (T - k[:, 0] <= OMUR)
    q = yas & np.isin(k[:, 5], KUME_AD) & (k[:, 1] == y) & (a <= u[j]) & (u >= a[j])
    n, dl, ad = len(set(k[q, 4])), k[q, 4], k[q, 5]
    if not q[j] or not dizilim(dl, ad):
        return None
    e, s = (u[j], a[q].min() * (1 - PAY)) if y > 0 else (a[j], u[q].max() * (1 + PAY))
    r = y * (e - s)
    if not RISK_AZ <= r / e <= RISK_COK or y * (acilis - s) <= 0:
        return None
    p = np.flatnonzero(yas & (k[:, 1] == -y) & dokunulmayan & ((a > e) if y > 0 else (u < e)))
    kenar, karsi = a if y > 0 else -u, None
    hd = HEDEF_COK
    if len(p):
        i = p[kenar[p].argmin()]
        hd = (kenar[i] - y * e) / r
        if hd <= HEDEF_COK:
            karsi = [AD[int(k[i, 5])], DILIM_AD[int(k[i, 4])], float(a[i]), float(u[i])]
    if hd < HEDEF_AZ:
        return None
    dayanak = sorted({(int(ms), AD[int(ad)]) for ms, ad in zip(dl, ad)}, reverse=True)
    return {"y": y, "e": float(e), "stop": float(s), "u": float(r / e), "hd": float(min(hd, HEDEF_COK)), "n": n, "T": int(T),
            "alt": float(a[q].min()), "ust": float(u[q].max()), "dayanak": [f"{DILIM_AD[ms]} {ad}" for ms, ad in dayanak], "karsi": karsi}


def dokunus(k: np.ndarray, m5: np.ndarray, bas: int) -> list[dict]:
    """B4: k, T'de (15m mumun açılışı) taze kutular; m5: o 15m mumun şimdiye kadarki 5m mumları. İlk kez `bas`tan sonra değilen kenarlar.
    Yön başına fiyata en yakın kurulum."""
    if not len(k) or not len(m5):
        return []
    T, acilis = int(m5[0, 0]), m5[0, 1]
    once = m5[m5[:, 0] < bas]
    degdi = lambda m: np.where(k[:, 1] > 0, m[:, 3].min() <= k[:, 3], m[:, 2].max() >= k[:, 2]) if len(m) else np.zeros(len(k), bool)      # noqa: E731
    simdi, eski = degdi(m5), degdi(once)
    out = {}
    for j in np.flatnonzero(simdi & ~eski):
        z = kurulum(k, j, T, acilis, ~simdi)
        if z and (z["y"] not in out or z["y"] * (z["e"] - out[z["y"]]["e"]) > 0):
            out[z["y"]] = z
    return [out[y] for y in sorted(out)]


def yaklasan(k: np.ndarray, T: int, fiyat: float, pay: float) -> list[dict]:
    """B10: fiyatın `pay` R yakınındaki limit yerleri; yön başına en yakını."""
    out = {}
    for j in range(len(k)):
        y = int(k[j, 1])
        e = k[j, 3] if y > 0 else k[j, 2]
        if not 0 < y * (fiyat / e - 1) <= pay * RISK_COK or (y in out and y * (e - out[y]["e"]) <= 0):
            continue
        z = kurulum(k, j, T, fiyat, np.ones(len(k), bool))
        if z and y * (fiyat - e) <= pay * y * (e - z["stop"]):
            out[y] = z
    return [out[y] for y in sorted(out)]


def dolum(p: dict, m5: np.ndarray) -> tuple:
    """B7: (durum, 5m mumun açılışı); durum "doldu", "düştü" ya da "bekliyor". `p["son"]` bakılan son mumdur."""
    y, e, r = p["y"], p["e"], p["u"]
    for t, _, h, l, _ in m5[m5[:, 0] > p["son"]]:
        if t >= p["T"] + EMIR_OMUR:
            return "düştü", int(t)
        if y * ((l if y > 0 else h) - e * (1 - y * ASMA)) <= 0:
            return "doldu", int(t)
        if y * ((h if y > 0 else l) - e * (1 + y * r)) >= 0:
            return "düştü", int(t)
        p["son"] = int(t)
    return "bekliyor", p["son"]


# ---------------------------------------------------------------- asıl model (KUTUDAN_KUTUYA.md)
def choch(m15: np.ndarray, pv: int = PIVOT) -> tuple:
    """M4: (yön, kırılan mumun kapandığı an, kök); kırılım yoksa (0, 0, 0). Kök: kıran hareketin başladığı uç, yani son belirgin dipten
    (aşağı kırılımda tepeden) kırılıma kadarki en uç fiyat. Ölçümdeki karşılığı arastirma/model23.py yapi, model24.py kokler."""
    n = len(m15)
    if n < 2 * pv + 1:
        return 0, 0, 0.0
    h, l, c = m15[:, 2], m15[:, 3], m15[:, 4]
    pencere = np.lib.stride_tricks.sliding_window_view
    H, L = pencere(h, pv), pencere(l, pv)
    k = np.arange(pv, n - pv)                                            # iki yanı tamam olan mumlar
    tepe = (h[k] >= H[k - pv].max(1)) & (h[k] > H[k + 1].max(1))
    dip = (l[k] <= L[k - pv].min(1)) & (l[k] < L[k + 1].min(1))
    yon, an, kok, tp, tb, it, ib = 0, 0, 0.0, np.inf, -np.inf, 0, 0
    for j in range(2 * pv, n):
        i = j - 2 * pv
        if tepe[i]:
            tp, it = h[j - pv], j - pv
        if dip[i]:
            tb, ib = l[j - pv], j - pv
        if c[j] > tp:
            yon, an, kok, tp = 1, int(m15[j, 0]) + DK15, float(l[ib:j + 1].min()), np.inf
        elif c[j] < tb:
            yon, an, kok, tb = -1, int(m15[j, 0]) + DK15, float(h[it:j + 1].max()), -np.inf
    return yon, an, kok


def destek(k: np.ndarray, x: np.ndarray, y: int, lo: float, hi: float, kendi: tuple | None = None) -> str:
    """FIB_YONTEMI.md D1: [lo, hi] aralığına denk gelen, y yönünde kırılmamış engulf ve at nalı kutuları. x: tazeler()'deki mumlar; kendi: (dilim, alt, üst)."""
    nal = {(b[0], b[4]) for b in k if b[5] == 1}
    var = set()
    for b in k:
        t, yon, alt, ust, ms, ad = b
        if ad not in (1, 3) or yon != y or alt > hi or ust < lo or t < x[0, 0] or x[-1, 0] - t > OMUR or (ad == 3 and (t, ms) in nal):
            continue
        if kendi and ms == kendi[0] and np.isclose([alt, ust], kendi[1:], rtol=1e-9).all():
            continue
        c = x[x[:, 0] >= t, 4]
        if not ((c < alt) if y > 0 else (c > ust)).any():
            var.add("engulf" if ad == 3 else "at nalı")
    return "engulf + at nalı" if len(var) == 2 else var.pop() if var else "yok"


def oku(a: np.ndarray, ms: int, an: int, kay: int = 0) -> np.ndarray:
    """M3: bir dilimin `an`a kadar kapanan mumlarından kutular (kutular() satırları gibi). kay: haftalık mum pazartesi başlar."""
    a = a.copy()
    a[:, 0] -= kay
    a = topla(a, ms, an - kay)
    f = formlar(a)
    k = np.c_[a[f[:, 0].astype(int), 0] + ms + kay, f[:, 2:5], np.full(len(f), ms), f[:, 1]] if len(f) else np.zeros((0, 6))
    return k[(k[:, 0] > an - OMUR - 10 * GUN) & (k[:, 3] > k[:, 2])]


def olcekler(dilimler) -> list[int]:
    """M5: örnekteki 2s-12s bandının büyüğü S; bandın küçüğü S/6, o da en az 15 dakika."""
    return sorted((ms for ms in dilimler if ms >= 6 * DK15), reverse=True)


def bant(dl: np.ndarray, ad: np.ndarray, S: int) -> bool:
    """M5: S ölçeğinde örneğin dizilimi. En az dört farklı boyda dilim (biri ötekinin en az 1,3 katı), S'nin üçte ikisi ve üstünde engulf, üçte biri ve altında doji ya da doji+engulf."""
    if not ((3 * dl >= 2 * S) & (ad == ENGULF)).any() or not ((3 * dl <= S) & np.isin(ad, DOJILER)).any():
        return False
    n = son = 0
    for ms in sorted(set(dl)):
        if ms >= 1.3 * son:
            n, son = n + 1, ms
    return n >= EN_AZ


def ayrilis(s: np.ndarray, en: int, P: int, y: int) -> tuple:
    """M5b: [en, P] içinde kapanan, yöndeki en güçlü 1s mum: (gövde / önceki 14 mumun ATR'si, hacim / önceki 30 günün ortancası, yöndeki tarafın payı, açılışı).
    s satırı: an, açılış, tepe, dip, kapanış, hacim, taker alış. Bilinmeyen değer nan'dır ve şartı geçmez. Ölçümdeki karşılığı arastirma/neden25.py."""
    en_g, ix = -np.inf, -1
    for i in range(max(15, int(np.searchsorted(s[:, 0], en))), len(s)):
        if s[i, 0] + SAAT > P:
            break
        once, onceki = s[i - 14:i], s[i - 15:i - 1, 4]
        atr = (np.maximum(once[:, 2], onceki) - np.minimum(once[:, 3], onceki)).mean()
        g = y * (s[i, 4] - s[i, 1]) / atr if atr > 0 else -np.inf
        if g > en_g:
            en_g, ix = g, i
    if ix < 720 or not s[ix, 5] > 0 or s[ix, 6] < 0 or s[ix, 6] > 1.001 * s[ix, 5]:
        return float(en_g), np.nan, np.nan, 0
    orta, pay = np.median(s[ix - 720:ix, 5]), s[ix, 6] / s[ix, 5]
    return float(en_g), float(s[ix, 5] / orta) if orta > 0 else np.nan, float(pay if y > 0 else 1 - pay), int(s[ix, 0])


def planlar(k: np.ndarray, T: int, fiyat: float, kirilim: tuple, S_ler, degdi: np.ndarray | None = None, saatlik: np.ndarray | None = None) -> list[dict]:
    """M5-M6: her ölçekte fiyata en yakın limit yeri, büyük ölçek önce. k: T'de taze kutular; degdi: T'den sonra değilenler (giriş ve hedef olamaz).
    saatlik verilirse M5b de aranır: yapıyı kıran hareketin kökü kutuda, kutudan çıkış güçlü."""
    y, ta, kok = kirilim
    if not y or not len(k):
        return []
    serbest = np.ones(len(k), bool) if degdi is None else ~degdi
    yas = (k[:, 0] <= T) & (T - k[:, 0] <= OMUR)
    karsi, k_serbest = k[yas & serbest & (k[:, 1] == -y)], serbest[yas & np.isin(k[:, 5], KUME_AD) & (k[:, 1] == y)]
    aday, out, gor = k[yas & np.isin(k[:, 5], KUME_AD) & (k[:, 1] == y)], [], set()
    if not len(karsi):
        return []
    for S in S_ler:
        b = (aday[:, 4] <= S) & (6 * aday[:, 4] >= S)
        z = _plan(aday[b], k_serbest[b], karsi, T, fiyat, y, ta, kok, S, saatlik)
        if z and (z["e"], z["stop"]) not in gor:
            gor.add((z["e"], z["stop"]))
            out.append(z)
    return out


def _plan(k, serbest, karsi, T: int, fiyat: float, y: int, ta: int, kok: float, S: int, saatlik) -> dict | None:
    if not bant(k[:, 4], k[:, 5], S):
        return None
    a, u = k[:, 2], k[:, 3]
    kenar = u if y > 0 else a
    for j in sorted(np.flatnonzero(serbest & (y * (fiyat - kenar) > 0)), key=lambda i: -y * kenar[i]):
        if y * (fiyat - kenar[j]) > UZAK_COK * fiyat:
            return None
        q = np.flatnonzero((a <= u[j]) & (u >= a[j]))
        if len(q) < EN_AZ or ta < (k[q, 0] - k[q, 4]).min() or not bant(k[q, 4], k[q, 5], S):
            continue
        q = q[np.argsort(k[q, 0], kind="stable")]
        tamam = next(k[q[m - 1], 0] for m in range(EN_AZ, len(q) + 1) if bant(k[q[:m], 4], k[q[:m], 5], S))
        P = max(ta, tamam, k[j, 0])                                       # emir anı
        e = float(kenar[j])
        s = float(a[q].min() * (1 - PAY) if y > 0 else u[q].max() * (1 + PAY))
        r = y * (e - s)
        if not RISK_AZ <= r / e <= RISK_COK:
            continue
        guc = None
        if saatlik is not None:
            guc = ayrilis(saatlik, int((k[q, 0] - k[q, 4]).min()), P, y)
            if not (y * (e - kok) >= 0 and y * (kok - s) >= 0 and guc[0] >= ETH_GOVDE and guc[1] >= ETH_HACIM and guc[2] >= ETH_PAY):
                continue
        uzak = karsi[:, 2] - e if y > 0 else e - karsi[:, 3]
        p = np.flatnonzero((karsi[:, 0] <= P) & (6 * karsi[:, 4] >= S) & (uzak >= HEDEF_YAKIN * e))
        if not len(p):
            continue
        p = p[np.argsort(uzak[p], kind="stable")][:EN_COK_KUTU]
        dayanak = sorted({(int(k[i, 4]), AD[int(k[i, 5])]) for i in q}, reverse=True)
        return {"y": int(y), "e": e, "stop": s, "u": r / e, "hd": float(uzak[p[0]] / r), "T": int(T), "P": int(P), "choch": int(ta), "kok": float(kok), "guc": guc, "n": len({ms for ms, _ in dayanak}), "S": int(S),
                "alt": float(a[q].min()), "ust": float(u[q].max()), "ms": int(k[j, 4]), "ad": AD[int(k[j, 5])], "bilindi": int(k[j, 0]),
                "dayanak": [[ms, ad] for ms, ad in dayanak],
                "karsi": [[float(karsi[i, 2]), float(karsi[i, 3]), int(karsi[i, 4]), AD[int(karsi[i, 5])]] for i in p]}
    return None


def kirilan(karsi: list, y: int, kapanis: float, stop: float) -> tuple | None:
    """M11: kapanışın ötesinde kaldığı karşı kutulardan en ileridekinin arkası (stop, kutu); şimdiki stoptan iyi değilse None."""
    en = None
    for b in karsi:
        yakin, uzak = (b[0], b[1]) if y > 0 else (b[1], b[0])
        yeni = yakin * (1 - y * PAY)
        if y * (kapanis - uzak) > 0 and y * (yeni - (en[0] if en else stop)) > 0:
            en = yeni, b
    return en
