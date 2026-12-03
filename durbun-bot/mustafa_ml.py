"""Mustafa modeli için makine öğrenmesi filtresi (LightGBM).

Her kurulum tetiklendiğinde (15m/1h kapanış aralık seviyesinin ötesinde) şu özelliklerden
işlemin beklenen R'si tahmin edilir; sadece yüksek puanlılar için emir verilir.
  yon, tf_kucuk, tf_buyuk, cf1h, risk, btc_ayni, coin_ayni, yas, ara, saat, gun, hv_form, hv_tetik
Eğitim verisi: cakisma_aday.py çıktısı (her tetik olayı bir kez, gerçek zamanlı sayım).

Kullanım:
  python mustafa_ml.py egit aday1.csv [aday2.csv ...]      -> mustafa_ml_model.txt + mustafa_ml_meta.json
  python mustafa_ml.py sina aday1.csv [aday2.csv ...]      -> her yıl önceki yıllarla eğitip o yılda sınar
"""
from __future__ import annotations

import json
import sys
import os
from pathlib import Path

import numpy as np

HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)  # exe: kendi klasörü
MODEL = HERE / "mustafa_ml_model.txt"
META = HERE / "mustafa_ml_meta.json"
TFK = {"30min": 1, "30m": 1, "45min": 2, "45m": 2, "1h": 3, "2h": 4, "4h": 5, "6h": 6, "12h": 7,
       "1D": 8, "1d": 8, "1w": 9}
OZ = ["yon", "tf_kucuk", "tf_buyuk", "cf1h", "risk", "btc_ayni", "coin_ayni", "yas", "ara", "saat", "gun",
      "hv_form", "hv_tetik"]
PARAM = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=400, subsample=0.8,
             subsample_freq=1, colsample_bytree=0.8, verbose=-1)


def tablo(dosyalar):
    import pandas as pd
    parca = []
    for f in dosyalar:
        D = pd.read_csv(f, usecols=["coin", "yon", "tfler", "cf", "tb", "ta", "tetik", "yil", "risk", "btc_ayni",
                                     "coin_ayni", "hv_a", "hv_b", "hv_tetik", "m123"])
        D["kaynak"] = Path(f).stem
        parca.append(D)
    D = pd.concat(parca)
    D = D.sort_values("tb").drop_duplicates(["kaynak", "coin", "tetik", "yon"], keep="first")
    a = D.tfler.str.split("+")
    D["tf_kucuk"] = a.apply(lambda p: min(TFK[x] for x in p))
    D["tf_buyuk"] = a.apply(lambda p: max(TFK[x] for x in p))
    D["cf1h"] = (D.cf != "15min").astype(int)
    D["yas"] = (D.tetik - D.tb) / 3.6e6
    D["ara"] = (D.tb - D.ta) / 3.6e6
    t = pd.to_datetime(D.tetik, unit="ms")
    D["saat"], D["gun"] = t.dt.hour, t.dt.dayofweek
    D["hv_form"] = D[["hv_a", "hv_b"]].max(axis=1)
    return D


def egit(dosyalar, ust_oran=0.3):
    import lightgbm as lgb
    D = tablo(dosyalar)
    m = lgb.LGBMRegressor(**PARAM).fit(D[OZ], D.m123.clip(-1.2, 3))
    p = m.predict(D[OZ])
    m.booster_.save_model(str(MODEL))
    meta = {"esik": float(np.quantile(p, 1 - ust_oran)), "dagilim": [float(x) for x in np.quantile(p, np.linspace(0, 1, 101))],
            "ust_oran": ust_oran, "n": int(len(D)), "ozellikler": OZ}
    META.write_text(json.dumps(meta))
    sec = D[p >= meta["esik"]]
    print(f"eğitildi: {len(D)} kurulum, eşik (üst %{100*ust_oran:.0f}) {meta['esik']:.3f}; "
          f"tümü {D.m123.mean():+.3f}R, seçilen {sec.m123.mean():+.3f}R (eğitim içi, iyimser)")


def sina(dosyalar):
    import lightgbm as lgb
    D = tablo(dosyalar)
    for y in sorted(D.yil.unique())[2:]:
        tr, te = D[D.yil < y], D[D.yil == y]
        m = lgb.LGBMRegressor(**PARAM).fit(tr[OZ], tr.m123.clip(-1.2, 3))
        ptr, pte = m.predict(tr[OZ]), m.predict(te[OZ])
        s = f"{y}: tümü n={len(te):6d} {te.m123.mean():+.3f}"
        for q in (0.5, 0.3, 0.2):
            x = te[pte >= np.quantile(ptr, 1 - q)]
            s += f" | üst %{int(q*100)} n={len(x):5d} {x.m123.mean():+.3f} (SHORT {x[x.yon < 0].m123.mean():+.3f})"
        print(s)


class Puanlayici:
    """Canlı bot için: model yoksa ya da lightgbm kurulu değilse devre dışı."""

    def __init__(self):
        self.hazir = False
        try:
            import lightgbm as lgb
            self.b = lgb.Booster(model_file=str(MODEL))
            self.meta = json.loads(META.read_text())
            self.hazir = True
        except Exception as e:  # noqa: BLE001
            self.hata = str(e)

    def puan(self, oz: dict) -> tuple[float, int]:
        """(tahmini R, 0-100 yüzdelik puan)"""
        x = np.array([[oz.get(k, np.nan) for k in OZ]], dtype=float)
        r = float(self.b.predict(x)[0])
        yuzde = int(np.searchsorted(self.meta["dagilim"], r))
        return r, max(0, min(100, yuzde - 1))


if __name__ == "__main__":
    {"egit": egit, "sina": sina}[sys.argv[1]](sys.argv[2:])
