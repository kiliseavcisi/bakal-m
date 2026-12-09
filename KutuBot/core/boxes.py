from __future__ import annotations
from dataclasses import dataclass
from .candles import Candle, body_high, body_low


@dataclass
class Box:
    symbol: str; tf: str; direction: str; pattern: str
    box_high: float; box_low: float; wick_high: float; wick_low: float
    formed_at: int; height_pct: float


def build_box(symbol, tf, direction, pattern, w: list[Candle], s) -> Box | None:
    if s.box_use_wicks:
        hi, lo = max(m.h for m in w), min(m.l for m in w)
    else:
        hi, lo = max(body_high(m) for m in w), min(body_low(m) for m in w)   # R5
    hp = (hi - lo) / lo if lo > 0 else 0
    if not (s.box_min_height_pct <= hp <= s.box_max_height_pct):
        return None
    return Box(symbol, tf, direction, pattern, hi, lo,
               max(m.h for m in w), min(m.l for m in w), w[-1].close_time, hp)


def touches_box(b: Box, m: Candle) -> bool:
    return m.l <= b.box_high and m.h >= b.box_low


def far_edge_broken(b: Box, close: float) -> bool:        # R10
    return close < b.box_low if b.direction == "long" else close > b.box_high
