from __future__ import annotations
from dataclasses import dataclass
from .candles import Candle, body_high, body_low


@dataclass
class Box:
    symbol: str; tf: str; direction: str; pattern: str
    box_high: float; box_low: float; wick_high: float; wick_low: float
    formed_at: int; height_pct: float
    mid_bodies: tuple = ()      # 2. ve 3. mumun (govde_alt, govde_ust) araliklari


def build_box(symbol, tf, direction, pattern, w: list[Candle], s) -> Box | None:
    if s.box_use_wicks:
        hi, lo = max(m.h for m in w), min(m.l for m in w)
    else:
        hi, lo = max(body_high(m) for m in w), min(body_low(m) for m in w)   # R5
    hp = (hi - lo) / lo if lo > 0 else 0
    if not (s.box_min_height_pct <= hp <= s.box_max_height_pct):
        return None
    return Box(symbol, tf, direction, pattern, hi, lo,
               max(m.h for m in w), min(m.l for m in w), w[-1].close_time, hp,
               tuple((body_low(m), body_high(m)) for m in w[1:3]))


def touches_box(b: Box, m: Candle) -> bool:
    return m.l <= b.box_high and m.h >= b.box_low


def far_edge_broken(b: Box, close: float) -> bool:        # R10
    return close < b.box_low if b.direction == "long" else close > b.box_high


def test_hit(b: Box, m: Candle, s) -> bool:
    """Test: fiyat ortadaki (2. veya 3.) mumlardan HERHANGI BIRININ govdesine
    (acilis-kapanis araligi) girdi mi? TEST_MODE=box ise kutuya temas yeterli."""
    if s.test_mode == "middle" and b.mid_bodies:
        return any(m.l <= hi and m.h >= lo for lo, hi in b.mid_bodies)
    return touches_box(b, m)


def boxes_at(symbol, tf, cs, i, s):
    """i. mumda olusan kutular (Durbun/At nali: son 4 mum; Bobin: kume + cikis mumu)."""
    from .patterns import detect_pattern
    out = []
    if i >= 3:
        res = detect_pattern(cs[i - 3:i + 1], s)
        if res:
            b = build_box(symbol, tf, res[0], res[1], cs[i - 3:i + 1], s)
            if b:
                out.append(b)
    if getattr(s, "bobin_enabled", False):
        from .bobin import bobin_box
        b = bobin_box(symbol, tf, cs, i, s)
        if b:
            out.append(b)
    return out
