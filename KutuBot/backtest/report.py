from __future__ import annotations
from datetime import datetime, timezone
from collections import defaultdict


def _stats(ts):
    n = len(ts)
    if n == 0:
        return {"islem": 0}
    rs = [t.r_result for t in ts]
    w = [r for r in rs if r > 0]; l = [r for r in rs if r <= 0]
    gw, gl = sum(w), abs(sum(l))
    peak = run = dd = 0.0; st = worst = 0
    for r in rs:
        run += r; peak = max(peak, run); dd = min(dd, run - peak)
        st = st + 1 if r <= 0 else 0; worst = max(worst, st)
    return {"islem": n, "kazanc_%": round(100 * len(w) / n, 1),
            "ort_R": round(sum(rs) / n, 3), "toplam_R": round(sum(rs), 2),
            "ort_kazanc_R": round(gw / len(w), 2) if w else 0,
            "ort_kayip_R": round(-gl / len(l), 2) if l else 0,
            "profit_factor": round(gw / gl, 2) if gl else float("inf"),
            "max_dd_R": round(dd, 2), "en_uzun_kayip": worst}


def _q(t):
    d = datetime.fromtimestamp(t.opened_at / 1000, tz=timezone.utc)
    return d.year, (d.month - 1) // 3 + 1


def _g(ts, fn):
    g = defaultdict(list)
    for t in ts:
        g[fn(t)].append(t)
    return {k: _stats(v) for k, v in sorted(g.items(), key=lambda x: str(x[0]))}


def full_report(ts):
    return {"genel": _stats(ts), "yil": _g(ts, lambda t: _q(t)[0]),
            "ceyrek": _g(ts, lambda t: f"{_q(t)[0]}-Q{_q(t)[1]}"),
            "yon": _g(ts, lambda t: t.direction), "kutu_tf": _g(ts, lambda t: t.box_tf),
            "onay_tf": _g(ts, lambda t: t.confirm_tf),
            "formasyon": _g(ts, lambda t: t.pattern), "coin": _g(ts, lambda t: t.symbol),
            "cikis": _g(ts, lambda t: t.exit_reason),
            "ml_dilim": _g(ts, lambda t: "ml_yok" if t.ml_p is None else f"p{int(t.ml_p*10)/10:.1f}")}


def print_report(rep):
    for sec, data in rep.items():
        print(f"\n=== {sec.upper()} ===")
        if "islem" in data:
            for k, v in data.items():
                print(f"  {k}: {v}")
        else:
            for k, st in data.items():
                print(f"  {k}: {st}")
