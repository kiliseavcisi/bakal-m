"""0.618 giris, ATR tabanli stop sinirlari, likidasyon guvenligi, TP merdiveni."""
from __future__ import annotations
from .boxes import Box


def fib_entry(direction, move_low, move_high, fib):
    if direction == "long":
        return move_high - fib * (move_high - move_low)
    return move_low + fib * (move_high - move_low)


def compute_stop(box: Box, entry: float, atr_val: float | None, s):
    """Donus: (stop, sebep). stop None ise kurulum atlanir."""
    buf = s.stop_wick_buffer
    long = box.direction == "long"
    raw = box.wick_low * (1 - buf) if long else box.wick_high * (1 + buf)
    dist = (entry - raw) if long else (raw - entry)
    if atr_val:                                    # ATR tabani: cok dar stopu genislet
        dist = max(dist, s.atr_stop_mult * atr_val)
    dist = max(dist, entry * s.min_stop_pct)       # mutlak %1 tabani
    if dist / entry > s.max_stop_pct:
        return None, f"stop_cok_genis=%{dist/entry*100:.1f}"
    stop = entry - dist if long else entry + dist
    return stop, "ok"


def leverage_and_liq(entry, stop, balance, risk_pct, s):
    """Gerekli kaldirac ve likidasyon guvenligi. (kaldirac, guvenli_mi, aciklama)"""
    r = abs(entry - stop)
    if r <= 0:
        return 0, False, "r_sifir"
    qty = (balance * risk_pct) / r
    notional = qty * entry
    lev = min(max(notional / balance, 1.0), s.max_leverage)
    liq_dist_pct = (1 / lev) - s.maint_margin_rate      # kaba izole marjin yaklasimi
    stop_pct = r / entry
    safe = liq_dist_pct > stop_pct * s.liq_buffer_mult
    return lev, safe, f"kaldirac={lev:.1f}x stop=%{stop_pct*100:.2f} liq=%{liq_dist_pct*100:.2f}"


def tp_levels(direction, entry, r, s):
    if not s.partial_tp_enabled:
        return []
    sign = 1 if direction == "long" else -1
    return [(entry + sign * s.tp1_r * r, s.tp1_frac, "TP1"),
            (entry + sign * s.tp2_r * r, s.tp2_frac, "TP2")]
