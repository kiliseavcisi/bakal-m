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


CANLI_MIN = 300  # canlı veriyle güncelleme için en az kapanan kurulum (işlem + gölge)


def canli_veri() -> list[tuple[dict, float]]:
    """Canlı kâğıt işlemleri + ML'nin elediği gölge kurulumlar: (özellikler, sonuç R), zaman sırasıyla."""
    import csv
    out = []
    for ad in ("canli_islemler_mustafa.csv", "canli_golge_mustafa.csv"):
        try:
            with open(HERE / ad, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    try:
                        oz = json.loads(r.get("ozellik") or "{}")
                        if oz:
                            out.append((r.get("giris_zamani") or "", oz, float(r["r"])))
                    except (ValueError, json.JSONDecodeError):
                        continue
        except FileNotFoundError:
            pass
    out.sort(key=lambda x: x[0])
    return [(oz, r) for _, oz, r in out]


def canli_guncelle(zorla: bool = False) -> str:
    """Mevcut modeli canlı sonuçlarla ek ağaçlarla günceller. Son %30 veride (eğitimde görülmeyen)
    yeni model eskisinden kötü seçim yaparsa KAYDETMEZ. Eski model mustafa_ml_model_yedek.txt olarak saklanır."""
    import lightgbm as lgb
    veri = canli_veri()
    if len(veri) < CANLI_MIN and not zorla:
        return f"Yeterli canlı veri yok: {len(veri)}/{CANLI_MIN} kapanan kurulum (işlem + gölge)."
    X = np.array([[oz.get(k, np.nan) for k in OZ] for oz, _ in veri], dtype=float)
    y = np.clip(np.array([r for _, r in veri]), -1.2, 3)
    b = int(len(y) * 0.7)
    meta = json.loads(META.read_text())
    eski = model_yukle()
    par = {k: v for k, v in PARAM.items() if k not in ("n_estimators",)}
    par.update(objective="regression", min_child_samples=max(20, b // 20))
    yeni = lgb.train(par, lgb.Dataset(X[:b], y[:b]), num_boost_round=60, init_model=eski, keep_training_booster=True)
    te, yte = X[b:], y[b:]

    def sec(m):
        p = m.predict(te)
        x = yte[p >= meta["esik"]]
        return (float(x.mean()) if len(x) else 0.0), len(x)
    (r_eski, n_eski), (r_yeni, n_yeni) = sec(eski), sec(yeni)
    rapor = (f"Canlı veri {len(y)} kurulum (eğitim {b}, sınama {len(y) - b}). Sınama döneminde, tümü "
             f"{yte.mean():+.3f}R · eski model seçimi {r_eski:+.3f}R (n={n_eski}) · yeni model {r_yeni:+.3f}R (n={n_yeni}).")
    if n_yeni < 10 or r_yeni < r_eski:
        return rapor + " → Yeni model daha iyi değil, KAYDEDİLMEDİ (eski model kullanılmaya devam)."
    (HERE / "mustafa_ml_model_yedek.txt").write_bytes(MODEL.read_bytes())
    yeni.save_model(str(MODEL))
    meta["canli_guncelleme"] = {"n": len(y), "r_eski": r_eski, "r_yeni": r_yeni}
    META.write_text(json.dumps(meta))
    return rapor + " → Yeni model kaydedildi (bot yeniden başlayınca kullanılır; eski model yedekte)."


def model_yukle(yol=None):
    """Satır sonları Windows'ta CRLF'ye çevrilmiş olsa da modeli güvenle yükler
    (LightGBM CRLF'li dosyada programı düşürüyordu)."""
    import lightgbm as lgb
    metin = Path(yol or MODEL).read_bytes().decode("utf-8").replace("\r\n", "\n")
    return lgb.Booster(model_str=metin)


class Puanlayici:
    """Canlı bot için: model yoksa ya da lightgbm kurulu değilse devre dışı."""

    def __init__(self):
        self.hazir = False
        try:
            self.b = model_yukle()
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
