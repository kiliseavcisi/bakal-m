from __future__ import annotations
from .candles import Candle


def find_swings(cs: list[Candle], k: int):
    out = []
    for i in range(k, len(cs) - k):
        if all(cs[i].h > cs[i - j].h and cs[i].h > cs[i + j].h for j in range(1, k + 1)):
            out.append((i, "high", cs[i].h))
        if all(cs[i].l < cs[i - j].l and cs[i].l < cs[i + j].l for j in range(1, k + 1)):
            out.append((i, "low", cs[i].l))
    return out


def last_swing_before(cs, extreme_idx, direction, k):
    want = "high" if direction == "long" else "low"
    lvl = None
    for idx, typ, price in find_swings(cs, k):
        if idx < extreme_idx and typ == want:
            lvl = price
    return lvl


def is_choch(direction, close, swing_level) -> bool:
    return close > swing_level if direction == "long" else close < swing_level
