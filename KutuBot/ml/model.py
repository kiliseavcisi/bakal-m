from __future__ import annotations
import os, joblib
from .features import vectorize

_cache = {}


def load_model(path):
    if path in _cache:
        return _cache[path]
    if not os.path.exists(path):
        return None
    _cache[path] = joblib.load(path)
    return _cache[path]


def predict(path, feat_row) -> float | None:
    b = load_model(path)
    if not b:
        return None
    try:
        return float(b["model"].predict_proba([vectorize(feat_row)])[0][1])
    except Exception:
        return None


def gate(s, feat_row):
    """(gecti_mi, olasilik, aciklama)"""
    if s.ml_mode != "gate":
        return True, None, "ml_kapali"
    p = predict(s.model_path, feat_row)
    if p is None:
        return True, None, "model_yok"
    thr = load_model(s.model_path).get("threshold") or s.ml_threshold
    return p >= thr, p, f"ml={p:.2f}/{thr:.2f}"
