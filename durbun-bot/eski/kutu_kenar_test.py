"""Mustafa kutu kenarı: HTF formasyon kutusu -> fiyat kutuya döner -> 15m kapanış kutunun YAKIN kenarının
ötesinde (kırılım, onay) -> kırılan kenara limit -> stop kutu içindeki ekstrem (+%0.1) -> TP.
Varyantlar argv ile. Gerçek zamanlı sıra (gelecek bilgisi yok), coin başına aynı anda tek işlem."""
import sys, numpy as np, pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from pattern import Candle, detect, detect_nal, nal_box
FEE = 0.001

def yukle(p):
    d = pd.read_parquet(p).sort_values("date"); d["date"] = d.date.dt.as_unit("ns")
    t = (d.date.astype("int64") // 10**6).to_numpy()
    if t[0] < 10**11: t = (d.date.astype("int64") // 10**3).to_numpy()
    return t, *(d[c].to_numpy(float) for c in ("open", "high", "low", "close", "volume"))

def coin(arg):
    path, htf_ms, V = arg
    t, o, h, l, c, v = yukle(path)
    n = len(c)
    if n < 20000: return []
    # HTF mumları (15m'den)
    b = t // htf_ms
    sinir = np.flatnonzero(np.diff(b)) + 1
    bas = np.r_[0, sinir]; son = np.r_[sinir, n]
    tam = (son - bas) == htf_ms // 900_000
    hc = [Candle(int(b[s] * htf_ms), o[s], h[s:e].max(), l[s:e].min(), c[e - 1]) for s, e, ok in zip(bas, son, tam) if ok]
    vort = pd.Series(v).rolling(96).mean().shift(1).to_numpy()
    rows = []; mesgul = -1
    for i in range(3, len(hc)):
        w = hc[i - 3:i + 1]
        for ad, sig in (("durbun", detect(w)), ("nal", detect_nal(w))):
            if not sig or ad not in V["form"]: continue
            d = 1 if sig.direction == "UP" else -1
            if V["yon"] != "ikisi" and (d > 0) != (V["yon"] == "long"): continue
            hi, lo = max(x.high for x in w), min(x.low for x in w)
            if ad == "nal": a, u = nal_box(sig)
            else: a, u = (lo, sig.line) if d > 0 else (sig.line, hi)
            if u <= a: continue
            yakin, uzak = (u, a) if d > 0 else (a, u)   # long: yakın = üst kenar (çizgi), uzak = dip
            T = w[-1].time + htf_ms
            k0 = int(np.searchsorted(t, T))
            if k0 <= mesgul or k0 >= n - 10: continue
            k1 = min(n, k0 + V["donus"])
            # 1) kutuya dönüş
            ic = (l[k0:k1] <= yakin) if d > 0 else (h[k0:k1] >= yakin)
            if not ic.any(): continue
            k = k0 + int(np.argmax(ic))
            # 2) kutu içinde ekstrem + yakın kenarın ötesinde kapanış (onay); uzak kenar kapanışla kırılırsa iptal
            ext = l[k] if d > 0 else h[k]; j = None; icerde = False
            for q in range(k, min(n - 2, k + V["tetik"])):
                if (c[q] < uzak) if d > 0 else (c[q] > uzak): break      # uzak kenar kapanışla kırıldı: iptal
                if (l[q] <= yakin) if d > 0 else (h[q] >= yakin):        # kutunun içinde
                    icerde = True
                    ext = min(ext, l[q]) if d > 0 else max(ext, h[q])
                if icerde and ((c[q] > yakin) if d > 0 else (c[q] < yakin)):  # yakın kenarın ötesinde kapanış = onay
                    stop = (ext * (1 - 0.001)) if d > 0 else (ext * (1 + 0.001))
                    if V["stop"] == "uzak": stop = uzak * (1 - 0.001) if d > 0 else uzak * (1 + 0.001)
                    risk = abs(yakin - stop)
                    hv = v[q] / vort[q] if vort[q] > 0 else 0
                    if risk >= V["minrisk"] * yakin and risk <= 0.1 * yakin and hv >= V["hacim"]:
                        j = q; break
                    icerde = False  # zayıf onay: fiyat kutuya yeniden girip tekrar kırmalı
            if j is None: continue
            giris = yakin
            # 3) limit dolumu (dolum mumunda sadece stop sayılır)
            f = None
            for q in range(j + 1, min(n - 1, j + 1 + V["bekle"])):
                if V["kac"] and ((h[q] >= giris + d * V["kac"] * risk) if d > 0 else (l[q] <= giris + d * V["kac"] * risk)):
                    break  # fiyat dolmadan 'kac' R kaçtı -> iptal
                if (l[q] <= giris) if d > 0 else (h[q] >= giris): f = q; break
            if f is None: continue
            # 4) yönetim
            tps = [giris + d * r * risk for r in V["tp"]]
            pay = 1 / len(tps); sl = stop; kalan = 1.0; R = 0.0; al = 0; cik = None
            if (l[f] <= stop) if d > 0 else (h[f] >= stop):
                R, cik = -1.0, f
            else:
                for q in range(f + 1, min(n, f + 960)):
                    if (l[q] <= sl) if d > 0 else (h[q] >= sl):
                        R += kalan * (d * (sl - giris) / risk); kalan = 0; cik = q; break
                    while al < len(tps) and ((h[q] >= tps[al]) if d > 0 else (l[q] <= tps[al])):
                        R += pay * V["tp"][al]; kalan -= pay; al += 1
                        if al == 1 and V["be"]: sl = giris
                    if kalan <= 1e-9: cik = q; break
                if cik is None:
                    q = min(n - 1, f + 959); R += kalan * d * (c[q] - giris) / risk; cik = q
            R -= FEE * giris / risk
            mesgul = cik
            yil = pd.Timestamp(int(t[f]), unit="ms").year
            rows.append(dict(coin=path.stem, yon=d, form=ad, yil=yil, R=R, risk=risk / giris, hv=hv, tf=int(T), tt=int(t[j]), tdol=int(t[f]), giris=giris, stop=stop, kutu=(a, u)))
    return rows

def calis(V, kaynaklar, htf):
    files = [f for k in kaynaklar for f in sorted(Path(k).glob("*.parquet"))]
    with ProcessPoolExecutor() as ex:
        rows = [r for rr in ex.map(coin, [(f, htf, V) for f in files]) for r in rr]
    return pd.DataFrame(rows)

if __name__ == "__main__":
    SP = sys.argv[2] if len(sys.argv) > 2 else "veri"  # içinde top/15m ve yeni/15m
    TABAN = dict(form=("durbun", "nal"), yon="ikisi", donus=192, tetik=96, ayni=True, hacim=0.0, stop="ext",
                 minrisk=0.003, bekle=48, kac=0, tp=(1, 2, 3), be=True)
    deney = {
        "4h taban (Mustafa OP kurgusu)": {},
        "4h hacim>=1.5": dict(hacim=1.5),
        "4h stop=uzak kenar": dict(stop="uzak"),
        "4h tek hedef 2R": dict(tp=(2,), be=False),
        "4h 1R kaçınca iptal": dict(kac=1),
        "4h sadece dürbün": dict(form=("durbun",)),
    }
    htf = {"1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000}[sys.argv[1] if len(sys.argv) > 1 else "4h"]
    for ad, deg in deney.items():
        V = {**TABAN, **deg}
        for etiket, kay in (("ilk100", [f"{SP}/top/15m"]), ("yeni100", [f"{SP}/yeni/15m"])):
            D = calis(V, kay, htf)
            if D.empty: print(ad, etiket, "işlem yok"); continue
            yil = D.groupby("yil").R.mean().round(2).to_dict()
            print(f"{ad:32s} {etiket:7s} n={len(D):5d} ort {D.R.mean():+.3f}R  kâr% {100*(D.R>0).mean():.0f}  "
                  f"LONG {D[D.yon>0].R.mean():+.3f} SHORT {D[D.yon<0].R.mean():+.3f}  risk %{100*D.risk.median():.2f}  yıllar {yil}", flush=True)
