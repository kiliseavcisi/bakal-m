"""Islem istatistikleri: kar/zarar (R ve USDT), dususler, donem ve kirilim raporlari."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta

TR = timedelta(hours=3)


def _closed(rows):
    return [r for r in rows if r.get("status") == "kapali" and r.get("closed_at")]


def filter_period(rows, period, now_ms=None):
    """period: bugun | 7g | 30g | tumu"""
    if period in (None, "tumu"):
        return rows
    now = datetime.now(timezone.utc) + TR
    if period == "bugun":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0) - TR
    else:
        start = (now - timedelta(days=int(period.rstrip("g")))) - TR
    ms = int(start.timestamp() * 1000)
    return [r for r in rows if (r.get("closed_at") or 0) >= ms]


def _dd(series):
    peak = cur = worst = 0.0
    for v in series:
        cur += v; peak = max(peak, cur); worst = min(worst, cur - peak)
    return round(worst, 3)


def summary(rows):
    cl = sorted(_closed(rows), key=lambda r: r["closed_at"])
    n = len(cl)
    rs = [r.get("r_result") or 0.0 for r in cl]
    us = [r.get("net_usdt") or 0.0 for r in cl]
    wins = [x for x in rs if x > 0]; loss = [x for x in rs if x <= 0]
    pf = (sum(wins) / abs(sum(loss))) if loss and sum(loss) != 0 else (float("inf") if wins else 0.0)
    streak = cur = 0
    for x in rs:
        cur = cur + 1 if x <= 0 else 0; streak = max(streak, cur)
    hold = [(r["closed_at"] - r["opened_at"]) / 3600_000 for r in cl if r.get("opened_at")]
    eq_r, eq_u, a, b = [], [], 0.0, 0.0
    for r, u, c in zip(rs, us, cl):
        a += r; b += u; eq_r.append((c["closed_at"], round(a, 3))); eq_u.append((c["closed_at"], round(b, 2)))
    return {"islem": n, "kazanc": len(wins), "kayip": len(loss),
            "kazanc_%": round(100 * len(wins) / n, 1) if n else 0.0,
            "toplam_R": round(sum(rs), 2), "ort_R": round(sum(rs) / n, 3) if n else 0.0,
            "net_usdt": round(sum(us), 2), "profit_factor": round(pf, 2) if pf != float("inf") else 999,
            "max_dd_R": _dd(rs), "max_dd_usdt": _dd(us), "en_uzun_kayip": streak,
            "en_iyi_R": round(max(rs), 2) if rs else 0.0, "en_kotu_R": round(min(rs), 2) if rs else 0.0,
            "ort_sure_saat": round(sum(hold) / len(hold), 1) if hold else 0.0,
            "egri_R": eq_r, "egri_usdt": eq_u}


def breakdown(rows, key):
    """key: symbol | box_tf | pattern | direction | exit_reason"""
    groups = {}
    for r in _closed(rows):
        groups.setdefault(r.get(key) or "-", []).append(r)
    out = []
    for k, g in groups.items():
        s = summary(g)
        out.append({"anahtar": k, "islem": s["islem"], "kazanc_%": s["kazanc_%"],
                    "toplam_R": s["toplam_R"], "net_usdt": s["net_usdt"]})
    return sorted(out, key=lambda x: x["toplam_R"], reverse=True)


def by_period(rows, unit="gun"):
    """unit: gun | hafta | ay -> [(etiket, islem, R, usdt)]"""
    agg = {}
    for r in _closed(rows):
        d = datetime.fromtimestamp(r["closed_at"] / 1000, timezone.utc) + TR
        if unit == "gun":
            k = d.strftime("%Y-%m-%d")
        elif unit == "hafta":
            y, w, _ = d.isocalendar(); k = f"{y}-H{w:02d}"
        else:
            k = d.strftime("%Y-%m")
        a = agg.setdefault(k, [0, 0.0, 0.0])
        a[0] += 1; a[1] += r.get("r_result") or 0.0; a[2] += r.get("net_usdt") or 0.0
    return [(k, v[0], round(v[1], 2), round(v[2], 2)) for k, v in sorted(agg.items())]


def to_csv(rows):
    import csv, io
    cols = ["setup_id", "symbol", "box_tf", "direction", "pattern", "entry", "stop0", "exit_price",
            "exit_reason", "r_result", "net_usdt", "opened_at", "closed_at", "status"]
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([r.get(c, "") for c in cols])
    return buf.getvalue()
