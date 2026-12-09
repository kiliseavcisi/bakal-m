from __future__ import annotations


def r_value(entry, stop): return abs(entry - stop)


def position_size(balance, risk_pct, entry, stop, step=0.0):
    r = r_value(entry, stop)
    if r <= 0:
        return 0.0
    qty = (balance * risk_pct) / r
    return (qty // step) * step if step > 0 else qty


def kelly_fraction(win_rate, avg_win_r, avg_loss_r):
    if avg_loss_r <= 0 or avg_win_r <= 0:
        return 0.0
    b = avg_win_r / avg_loss_r
    return max(0.0, (win_rate * (b + 1) - 1) / b)


def effective_risk_pct(s, stats: dict, day_r: float, ml_prob: float | None = None):
    """Sabit % + Kelly tavani + drawdown kisici + ML olasilik olcegi."""
    risk = s.risk_pct_per_trade
    if stats and stats.get("islem", 0) >= 50:
        k = kelly_fraction(stats["kazanc_%"] / 100, stats.get("ort_kazanc_R", 1),
                           abs(stats.get("ort_kayip_R", 1)))
        risk = min(risk, max(k * s.kelly_cap, 0.002))
    if day_r <= s.dd_throttle_r:
        risk *= s.dd_throttle_mult
    if s.ml_size_scaling and ml_prob is not None:
        mult = min(max(ml_prob / max(s.ml_threshold, 1e-6), 0.5), s.ml_max_size_mult)
        risk *= mult
    return round(risk, 5)


def can_open(open_trades, pending, same_dir, day_r, s):
    if day_r <= s.daily_loss_stop_r:
        return False, "gunluk_zarar_freni"
    if open_trades >= s.max_open_trades:
        return False, "max_acik_islem"
    if pending >= s.max_pending_orders:
        return False, "max_bekleyen_emir"
    if same_dir >= s.max_same_direction:
        return False, "max_ayni_yon"
    return True, "ok"
