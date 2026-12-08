"""Mustafa modeli (BCH örneği): çok zaman dilimli formasyon kutusu çakışması -> bölgeye dokunuş ->
aralık dibinin/tepesinin 15m kapanışla kırılması -> kırılan seviyeye pullback'te limit giriş.
  Kurulum: aynı yönde, farklı TF'lerde (1h,2h,4h,6h,12h,1d) 72 saat içinde oluşmuş iki formasyonun kutuları kesişir.
  Dokunuş: kesişim bölgesine 48 saat içinde ilk dönüş (short: fiyat bölgenin altından gelip alt kenara değer).
  Aralık seviyesi: dokunuştan önceki 24 saatin en düşük iğnesi (short) / en yüksek iğnesi (long).
  Tetik: dokunuştan sonra 24 saat içinde 15m kapanış aralık seviyesinin ötesinde (bu arada bölgenin üstü kırılırsa iptal).
  Giriş: 24 mum içinde kırılan seviyeye geri test (limit). Kaçarsa (1R) iptal.
  Stop: A = bölge üstü (+%0.1), B = dokunuştan tetiğe kadarki en yüksek iğne (+%0.1).
  Çıkış: r1/r2/r3 ve m123 (1/2/3R üçte bir, TP1'de stop girişe)."""
import sys, numpy as np, pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from pattern import Candle, detect, detect_nal, nal_box
FEE = 0.001; M = 900_000
AGG = dict(open="first", high="max", low="min", close="last")
import os
GIRIS = os.getenv("GIRIS", "aralik")   # aralik = eski giriş (24 saatlik dip/tepe kırılımı), kenar = Mustafa girişi
TFS = {"1h": 3600_000, "2h": 7200_000, "4h": 14400_000, "6h": 21600_000, "12h": 43200_000, "1D": 86400_000}
_MS = {"15min": 900_000, "30min": 1800_000, "45min": 2700_000, "1h": 3600_000, "2h": 7200_000, "4h": 14400_000, "6h": 21600_000,
       "12h": 43200_000, "1D": 86400_000}
if os.getenv("TFS"): TFS = {k: _MS[k] for k in os.getenv("TFS").split(",")}
TEK = os.getenv("TEK", "0") == "1"
FLIP = os.getenv("FLIP", "0") == "1"   # kutu uzak kenardan kapanışla kırılırsa ters yönde aynı bölgeden kurulum (kenar)   # 1 = tek formasyon kutusu yeter (çakışma şartı yok)
YAS = int(os.getenv("YAS", "192"))   # formasyondan sonra dokunuş için beklenen 15m mum (192 = 2 gün, 576 = 6 gün)
TOL = float(os.getenv("TOL", "0"))
ONAY_TF = os.getenv("ONAY_TF", "15m")   # orantili: canlı bot gibi (büyük formasyon 6h-1d ise 1h, değilse 15m)
ONAY_MS = {"15m": 900_000, "30m": 1800_000, "1h": 3600_000, "orantili": 900_000}[ONAY_TF]   # onay kapanışının zaman dilimi
GFIB = float(os.getenv("GFIB", "0"))   # >0: limit onay bacağının (bölge içi uç -> tetik mumu ucu) bu oranında geri çekilmede
GSTOP = float(os.getenv("GSTOP", "0"))   # >0 (ic/ic2): stop, onay bacağının bu Fibonacci seviyesinin ötesinde (ör. 0.5)
KARSI_TF = int(os.getenv("KARSI_TF", "0"))   # karşı bölge en küçük zaman dilimi (ms), 14400000 = 4h
KARSI_GUN = float(os.getenv("KARSI_GUN", "7"))   # karşı bölge için geriye bakılan gün
STOPMIN = float(os.getenv("STOPMIN", "0"))   # >0: stop bundan darsa atlanmaz, bu mesafeye genişletilir   # giriş limiti çizginin bu oran ötesine (short: altına) kadar kabul
def ilk(m): return int(np.argmax(m)) if m.any() else len(m)
def cik(d, e, stop, s, h, l, c, dolum=True):
    risk = abs(e - stop); end = min(s + 960, len(c)); H, L = h[s:end], l[s:end]
    if len(H) < 2: return None
    fav = d * ((H if d > 0 else L) - e) / risk; adv = d * ((L if d > 0 else H) - e) / risk
    if dolum: fav = fav.copy(); fav[0] = -np.inf
    son = d * (c[end-1] - e) / risk; js = ilk(adv <= -1); cost = FEE * e / risk; out = {}
    for r in (0.5, 1.0, 2.0, 3.0):
        jt = ilk(fav >= r); out[f"r{r:g}"] = (r if jt < js else (-1 if js < len(H) else son)) - cost
    kar, k, st, res = 0.0, 0, -1.0, None
    for j in range(len(H)):
        if adv[j] <= st: res = kar + (3 - k) / 3 * st; break
        while k < 3 and fav[j] >= k + 1: k += 1; kar += k / 3; st = 0.0
        if k == 3: res = kar; break
    out["m123"] = (res if res is not None else kar + (3 - k) / 3 * son) - cost
    # kademeli iz süren stop (her tam R'de stop bir R arkaya: 1R'de giriş, 2R'de +1R...), hedef yok, 10 gün
    M = np.maximum.accumulate(np.where(np.isfinite(fav), fav, -np.inf))
    st_ = np.concatenate(([-1.0], np.maximum(np.floor(M[:-1]) - 1, -1.0)))
    st_[st_ == 0] = 0.0
    jx = ilk(adv <= st_)
    out["iz"] = (st_[jx] if jx < len(H) else son) - cost
    # 1/3 1R'de, 1/3 2R'de, son 1/3 iz süren stopla (Mustafa: TP sonrası pozisyonun bir kısmı kalır)
    j1, j2 = ilk(fav >= 1), ilk(fav >= 2)
    if js < j1: out["m12iz"] = -1 - cost
    else:
        a2 = (2 if j2 < len(H) and j2 < ilk(adv[j1:] <= 0) + j1 else (0 if ilk(adv[j1:] <= 0) + j1 < len(H) else son))
        out["m12iz"] = 1 / 3 + a2 / 3 + (out["iz"] + cost) / 3 - cost
    # zaman stopu: 48 mumda (12 saat) 0.5R görülmediyse 48. mum kapanışında çık (m123 aksi halde)
    if len(H) > 48 and np.nanmax(fav[:48]) < 0.5 and ilk(adv[:48] <= -1) >= 48:
        out["m123_zs"] = d * (c[s + 47] - e) / risk - cost
    else: out["m123_zs"] = out["m123"]
    return out
_btc = None
def coin(path):
    global _btc
    df = pd.read_parquet(path).set_index("date").sort_index()
    if len(df) < 20000: return []
    if _btc is None:
        b = pd.read_parquet(path.parent / "BTC.parquet").set_index("date").sort_index().resample("4h").agg(AGG).dropna()
        _btc = (b.close > b.close.ewm(span=200, adjust=False).mean()).shift(1)
        global _btc_yas, _btc_g, _btc_atr, _btc_konum
        tr = pd.concat([b.high - b.low, (b.high - b.close.shift()).abs(), (b.low - b.close.shift()).abs()], axis=1).max(axis=1)
        _btc_atr = (tr.rolling(14).mean() / tr.rolling(100).mean()).shift(1)   # < 0.7: sıkışma
        lo18, hi18 = b.low.rolling(18).min(), b.high.rolling(18).max()
        _btc_konum = ((b.close - lo18) / (hi18 - lo18)).shift(1)   # 72 saatlik aralıkta BTC'nin yeri
        bt = _btc.astype(float); _btc_yas = bt.groupby((bt != bt.shift()).cumsum()).cumcount() * 4.0  # saat
        bd = b.close.resample("1D").last().dropna()
        _btc_g = (bd > bd.ewm(span=50, adjust=False).mean()).shift(1)   # günlük trend (yavaş)
    c4 = df.resample("4h").agg(AGG).dropna()
    e50 = c4.close.ewm(span=50, adjust=False).mean()
    coin_up = ((c4.close > e50) & (e50 > e50.shift(10))).shift(1)
    coin_dn = ((c4.close < e50) & (e50 < e50.shift(10))).shift(1)
    cst = (coin_up.astype(float) - coin_dn.astype(float))
    coin_yas = cst.groupby((cst != cst.shift()).cumsum()).cumcount() * 4.0
    cdd = df.close.resample("1D").last().dropna(); cg = (cdd > cdd.ewm(span=50, adjust=False).mean()).shift(1)
    uzak4 = ((c4.close - e50) / e50).shift(1)
    t = (df.index.astype("int64") // 10**6).values
    o, h, l, c = (df[k].values for k in ("open", "high", "low", "close"))
    v = df["volume"].values if "volume" in df else np.ones(len(c))
    # alıcı/satıcı dengesi: TAKER=<klasör> ile taker alış hacmi (Binance kline alan 9); delta = alış - satış
    dl = vv = None
    if os.getenv("TAKER") and (Path(os.getenv("TAKER")) / path.name).exists():
        tk_ = pd.read_parquet(Path(os.getenv("TAKER")) / path.name).set_index("date").sort_index()
        tk_ = tk_[~tk_.index.duplicated()].reindex(df.index)
        vv = tk_.volume.values; dl = (2 * tk_.taker - tk_.volume).values
    n = len(c)
    forms = []
    for tf, step in TFS.items():
        x = df.resample(tf).agg(AGG).dropna()
        T = (x.index.astype("int64") // 10**6).values
        cs = [Candle(int(T[i]), r.open, r.high, r.low, r.close) for i, (_, r) in enumerate(x.iterrows())]
        for i in range(3, len(cs)):
            w = cs[i-3:i+1]
            for sig in (detect(w), detect_nal(w)):
                if not sig: continue
                lo, hi = min(q.low for q in w), max(q.high for q in w)
                if sig in (detect_nal(w),) and detect_nal(w): a_, u_ = nal_box(sig)
                else: a_, u_ = (lo, sig.line) if sig.direction == "UP" else (sig.line, hi)
                forms.append((int(T[i]) + step, tf, 1 if sig.direction == "UP" else -1, a_, u_))
    forms.sort()
    rows = []; rng = np.random.default_rng(abs(hash(path.stem)) % 2**32); son_kur = -1

    def kenar_bul(d, k0, zl, zu, onay_ms):
        """kenar girişi: dokunuş + bölge içi uç + yakın kenarın dışında onay kapanışı. (k, j, ekst, yakin, uzak, kirilma)"""
        k1 = min(k0 + YAS, n); yakin = zl if d < 0 else zu; uzak = zu if d < 0 else zl
        tk = ilk((h[k0:k1] >= yakin) if d < 0 else (l[k0:k1] <= yakin))
        if tk >= k1 - k0: return None
        k = k0 + tk; ekst = h[k] if d < 0 else l[k]; icerde = False
        for q in range(k, min(k + 96, n - 30)):
            if (c[q] > uzak) if d < 0 else (c[q] < uzak): return (k, None, ekst, yakin, uzak, q)
            if (h[q] >= yakin) if d < 0 else (l[q] <= yakin):
                icerde = True; ekst = max(ekst, h[q]) if d < 0 else min(ekst, l[q])
            if icerde and (t[q] + M) % onay_ms == 0 and ((c[q] < yakin) if d < 0 else (c[q] > yakin)):
                if abs(ekst * (1.001 if d < 0 else 0.999) - yakin) >= 0.003 * yakin: return (k, q, ekst, yakin, uzak, None)
                icerde = False
        return (k, None, ekst, yakin, uzak, None)
    for a in range(len(forms)):
        ta, tfa, da, la, ua = forms[a]
        for b in ([a] if TEK else range(a + 1, len(forms))):
            tb, tfb, db, lb, ub = forms[b]
            if not TEK and tb - ta > 72 * 3600_000: break
            if not TEK and (tfb == tfa or db != da): continue
            zl, zu = max(la, lb), min(ua, ub)
            if zu <= zl: continue
            d = da
            onay_ms = (3600_000 if max(TFS[tfa], TFS[tfb]) > 14400_000 else 900_000) if ONAY_TF == "orantili" else ONAY_MS
            k0 = int(np.searchsorted(t, tb)); k1 = min(k0 + YAS, n)
            if k0 <= son_kur or k0 >= n - 300: continue
            # dokunuş: short -> bölgenin alt kenarına (zl) yukarı doğru değme; long -> üst kenara (zu)
            yakin = zl if d < 0 else zu
            tk = ilk((h[k0:k1] >= yakin) if d < 0 else (l[k0:k1] <= yakin))
            if tk >= k1 - k0: continue
            k = k0 + tk
            if k < 100: continue
            uzak = zu if d < 0 else zl
            j = None; ekst = h[k] if d < 0 else l[k]
            if GIRIS == "kenar":
                # Mustafa girişi (strategy._kenar_entry): bölge içi uç izlenir, yakın kenarın dışında kapanış = tetik,
                # yakın kenara limit, stop bölge içi uç ±%0.1; risk < %0.3 ise yeniden giriş beklenir
                seviye = yakin; icerde = False; kirilma = None
                for q in range(k, min(k + 96, n - 30)):
                    if (c[q] > uzak) if d < 0 else (c[q] < uzak): kirilma = q; break
                    if (h[q] >= yakin) if d < 0 else (l[q] <= yakin):
                        icerde = True; ekst = max(ekst, h[q]) if d < 0 else min(ekst, l[q])
                    if icerde and (t[q] + M) % onay_ms == 0 and ((c[q] < yakin) if d < 0 else (c[q] > yakin)):
                        if abs(ekst * (1.001 if d < 0 else 0.999) - yakin) >= 0.003 * yakin: j = q; break
                        icerde = False
            elif GIRIS in ("ic", "ic2"):
                # kırılım kutu içinde: dokunuştan sonra bölgedeki uç (short: tepe) izlenir; uçtan önceki son
                # pivot dip (2+2 mum) 15m kapanışla kırılınca (ChoCh) o seviyeye limit, stop uç ±%0.1.
                # ic: kırılan pivot bölgenin içinde olmalı; ic2: şart yok
                iext = k; seviye = None
                for q in range(k, min(k + 96, n - 30)):
                    if (c[q] > uzak) if d < 0 else (c[q] < uzak): break
                    if (h[q] > ekst) if d < 0 else (l[q] < ekst): ekst = h[q] if d < 0 else l[q]; iext = q
                    piv = None
                    for pp in range(iext - 1, k + 1, -1):
                        if pp + 2 > q: continue
                        w = l[pp-2:pp+3] if d < 0 else h[pp-2:pp+3]
                        if (l[pp] <= w.min()) if d < 0 else (h[pp] >= w.max()): piv = l[pp] if d < 0 else h[pp]; break
                    if piv is None: continue
                    if GIRIS == "ic" and ((piv < yakin) if d < 0 else (piv > yakin)): continue
                    if (c[q] < piv) if d < 0 else (c[q] > piv):
                        if abs(ekst * (1.001 if d < 0 else 0.999) - piv) >= 0.003 * piv: seviye = piv; j = q; break
                if j is None: continue
            else:
                seviye = l[k-96:k].min() if d < 0 else h[k-96:k].max()
                if (seviye >= yakin) if d < 0 else (seviye <= yakin): continue
                for q in range(k, min(k + 96, n - 30)):
                    ekst = max(ekst, h[q]) if d < 0 else min(ekst, l[q])
                    if (c[q] > uzak) if d < 0 else (c[q] < uzak): break   # bölge kırıldı: iptal
                    if (c[q] < seviye) if d < 0 else (c[q] > seviye): j = q; break
            flip = 0
            if j is None and FLIP and GIRIS == "kenar" and kirilma is not None:
                r_ = kenar_bul(-d, kirilma + 1, zl, zu, onay_ms)
                if r_ and r_[1] is not None:
                    k, j, ekst, yakin, uzak, _ = r_; d = -d; seviye = yakin; flip = 1
            if j is None: continue
            son_kur = j
            if TOL: seviye = seviye * (1 - TOL) if d < 0 else seviye * (1 + TOL)
            if GFIB and GIRIS == "kenar":
                uc = (l[j - onay_ms // M + 1:j + 1].min() if d < 0 else h[j - onay_ms // M + 1:j + 1].max())
                seviye = uc + GFIB * (ekst - uc)   # long: tepe - f*(tepe - dip)
            fib_st = None
            if (GFIB or GSTOP) and GIRIS in ("ic", "ic2"):
                # onay bacağı: bölgedeki uç (fib 1) -> kırılım mumuna kadarki karşı uç (fib 0)
                uc = l[iext:j + 1].min() if d < 0 else h[iext:j + 1].max()
                if GFIB: seviye = uc + GFIB * (ekst - uc)
                if GSTOP:
                    fs = uc + GSTOP * (ekst - uc)
                    fib_st = fs * (1.001 if d < 0 else 0.999)
                    if (fib_st <= seviye) if d < 0 else (fib_st >= seviye): continue
            sA, sB = uzak * (1.001 if d < 0 else 0.999), ekst * (1.001 if d < 0 else 0.999)
            if fib_st is not None: sB = fib_st
            sC = min(sA, sB) if d < 0 else max(sA, sB)   # C: ikisinden yakın olanı (Mustafa'nın stopları)
            for st_ad, stop in (("A", sA), ("B", sB), ("C", sC)):
                if STOPMIN and abs(seviye - stop) < STOPMIN * seviye:
                    stop = seviye * (1 + STOPMIN) if d < 0 else seviye * (1 - STOPMIN)
                risk = abs(seviye - stop)
                if risk < 0.003 * seviye or risk > 0.12 * seviye: continue
                seg = slice(j + 1, min(j + 25, n))
                dol = (h[seg] >= seviye) if d < 0 else (l[seg] <= seviye)
                kac = (l[seg] <= seviye - risk) if d < 0 else (h[seg] >= seviye + risk)
                jd, jk = ilk(dol), ilk(kac)
                if jd >= len(dol) or jk < jd: continue
                mm = j + 1 + jd
                if (h[mm] >= stop) if d < 0 else (l[mm] <= stop): res = {k_: -1 - FEE * seviye / risk for k_ in ("r0.5","r1","r2","r3","m123","iz","m12iz","m123_zs")}
                else: res = cik(d, seviye, stop, mm, h, l, c)
                if not res: continue
                ts_ = pd.Timestamp(t[j], unit="ms", tz="UTC")
                bu = _btc.asof(ts_); cu = coin_up.asof(ts_); cd = coin_dn.asof(ts_)
                bolge_boy = max(zu - zl, 1e-12)
                giris_t = pd.Timestamp(t[j], unit="ms", tz="UTC")
                ek_m = dict(flip=flip, tt=int(t[j]), gun=giris_t.weekday(), saat=giris_t.hour,
                            pen=float((zu - ekst) / bolge_boy if d > 0 else (ekst - zl) / bolge_boy),   # bölgeye ne kadar girdi (0 kenar, 1 öbür uç)
                            sweep=int((ekst < l[max(0, k - 96):k].min()) if d > 0 else (ekst > h[max(0, k - 96):k].max())),  # 24 saatlik dip/tepe alındı mı
                            sure_tetik=(j - k) / 4.0)
                # karşı bölge: işlem yönünde önümüzdeki en yakın ters yönlü taze kutu (short için altta alıcılı/yeşil bölge)
                kr = np.nan; kmax = int(np.searchsorted([f_[0] for f_ in forms], t[j], side="right"))
                for f_ in forms[max(0, kmax - 400):kmax]:
                    if f_[2] == d or t[j] - f_[0] > KARSI_GUN * 86400_000 or TFS[f_[1]] < KARSI_TF: continue
                    kf = int(np.searchsorted(t, f_[0]))
                    if d < 0:
                        if f_[3] >= seviye or (kf < j and c[kf:j].min() < f_[3]): continue   # giriş kutunun içindeyse eksi
                        x_ = (seviye - f_[4]) / risk
                    else:
                        if f_[4] <= seviye or (kf < j and c[kf:j].max() > f_[4]): continue
                        x_ = (f_[3] - seviye) / risk
                    kr = x_ if np.isnan(kr) else min(kr, x_)
                ek_m.update(karsi=float(kr))
                ek_m.update(btc_atr=float(_btc_atr.asof(ts_)), btc_konum=float(_btc_konum.asof(ts_)))
                ek = dict(**ek_m, btc_yas=float(_btc_yas.asof(ts_)), coin_yas=float(coin_yas.asof(ts_)),
                          btc_g=int(bool(_btc_g.asof(ts_)) == (d > 0)), coin_g=int(bool(cg.asof(ts_)) == (d > 0)),
                          uzak=float(d * uzak4.asof(ts_)))
                ozel = dict(btc_ayni=int(bool(bu) == (d > 0)), coin_ayni=int(bool(cu) if d > 0 else bool(cd)),
                            coin=path.stem, yon=d, stop_tipi=st_ad, hv=float(v[j] / v[j-96:j].mean()) if j >= 96 and v[j-96:j].mean() > 0 else np.nan, tfler=f"{tfa}+{tfb}", yil=int(pd.Timestamp(t[mm], unit="ms").year), risk=risk / seviye)
                if dl is not None:
                    def _o(a_, b_):
                        sv = np.nansum(vv[a_:b_]); return float(d * np.nansum(dl[a_:b_]) / sv) if sv > 0 and not np.isnan(vv[a_:b_]).all() else np.nan
                    ek.update(d_tetik=_o(j, j + 1), d_bolge=_o(k, j + 1), d_24=_o(max(0, j - 96), j + 1),
                              d_once=_o(max(0, k - 96), k), d_4=_o(max(0, j - 16), j + 1))
                rows.append(dict(form="mustafa", **ozel, **ek, **res))
                rr = int(rng.integers(500, n - 1000)); rd = 1 if rng.random() < 0.5 else -1; re_ = o[rr]
                rres = cik(rd, re_, re_ * (1 - rd * risk / seviye), rr, h, l, c, dolum=False)
                if rres: rows.append(dict(form="rastgele", **ek, **{**ozel, "yon": rd, "yil": int(pd.Timestamp(t[rr], unit="ms").year)}, **rres))
            break
    return rows
if __name__ == "__main__":
    rows = []
    with ProcessPoolExecutor() as ex:
        for r in ex.map(coin, sorted((Path(sys.argv[1]) / "15m").glob("*.parquet"))): rows += r
    D = pd.DataFrame(rows); D.to_csv(sys.argv[2], index=False)
    for st in ("A", "B", "C"):
        for f in ("mustafa", "rastgele"):
            x = D[(D.stop_tipi == st) & (D.form == f)]
            print(f"stop {st} {f:8s} n={len(x):5d} risk %{100*x.risk.median():.2f} | " + " ".join(
                f"{k} {x[k].mean():+.3f}({x[x.yil<=2023][k].mean():+.2f}/{x[x.yil>=2024][k].mean():+.2f})" for k in ("r0.5","r1","r3","m123","iz","m12iz","m123_zs")))
