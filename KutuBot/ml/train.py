"""Zaman sirali, bosluklu (embargo) ileri-yuruyus egitimi. Sizinti engellenir.
Cikti: model.pkl + oof_predictions.csv + konsol raporu."""
from __future__ import annotations
import csv, numpy as np, joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV
from .features import FEATURES
from .dataset import load


def _xy(rows):
    X = np.array([[float(r[k]) for k in FEATURES] for r in rows], dtype=float)
    y = np.array([int(float(r["label"])) for r in rows], dtype=int)
    rr = np.array([float(r["r"]) for r in rows], dtype=float)
    return X, y, rr


def walk_forward(rows, folds=5, embargo=20):
    rows = sorted(rows, key=lambda r: int(r["opened_at"]))
    n = len(rows); fold = n // (folds + 1)
    oof = []
    for i in range(1, folds + 1):
        tr = rows[: i * fold - embargo]
        te = rows[i * fold: (i + 1) * fold]
        if len(tr) < 150 or not te:
            continue
        Xtr, ytr, _ = _xy(tr); Xte, yte, rte = _xy(te)
        if len(set(ytr)) < 2:
            continue
        base = HistGradientBoostingClassifier(max_depth=4, max_iter=250,
                                              learning_rate=0.06, l2_regularization=1.0,
                                              min_samples_leaf=25, random_state=42)
        clf = CalibratedClassifierCV(base, method="isotonic", cv=3)
        clf.fit(Xtr, ytr)
        p = clf.predict_proba(Xte)[:, 1]
        for r0, pi in zip(te, p):
            oof.append({"setup_id": r0["setup_id"], "opened_at": r0["opened_at"],
                        "p": float(pi), "r": float(r0["r"])})
    return oof


def pick_threshold(oof, min_trades=60):
    best = (0.0, -9e9, 0)
    for t in np.arange(0.30, 0.86, 0.01):
        sel = [o for o in oof if o["p"] >= t]
        if len(sel) < min_trades:
            continue
        exp = sum(o["r"] for o in sel) / len(sel)
        if exp > best[1]:
            best = (round(float(t), 2), exp, len(sel))
    return best


def main(s):
    rows = load(s.ds_path)
    if len(rows) < s.ml_min_train:
        print(f"Yetersiz veri: {len(rows)}/{s.ml_min_train}. Once 'collect' modunda backtest calistirin.")
        return
    oof = walk_forward(rows)
    if not oof:
        print("Ileri-yuruyus icin yeterli bolum olusmadi."); return
    base_exp = sum(float(r["r"]) for r in rows) / len(rows)
    thr, exp, cnt = pick_threshold(oof)
    print(f"Filtresiz ortalama: {base_exp:+.3f}R ({len(rows)} islem)")
    print(f"ML esigi {thr}: {exp:+.3f}R ({cnt} islem)  |  fark {exp-base_exp:+.3f}R")
    with open(s.ds_path.replace("ml_dataset.csv", "oof_predictions.csv"), "w",
              newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["setup_id", "opened_at", "p", "r"]); w.writeheader()
        w.writerows(oof)
    X, y, _ = _xy(sorted(rows, key=lambda r: int(r["opened_at"])))
    base = HistGradientBoostingClassifier(max_depth=4, max_iter=250, learning_rate=0.06,
                                          l2_regularization=1.0, min_samples_leaf=25,
                                          random_state=42)
    clf = CalibratedClassifierCV(base, method="isotonic", cv=3).fit(X, y)
    joblib.dump({"model": clf, "features": FEATURES, "threshold": thr}, s.model_path)
    print(f"Model kaydedildi: {s.model_path}")
    if exp - base_exp < 0.05:
        print("UYARI: Kazanim 0.05R altinda. ML_MODE=gate yapmayin, veri toplamaya devam edin.")
