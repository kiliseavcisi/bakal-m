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
    """Sondan geriye tarar (ilk bulunan = en son swing). find_swings ile ayni sonuc, ~O(k) hizli."""
    hi = direction == "long"
    key = (lambda m: m.h) if hi else (lambda m: m.l)
    better = (lambda a, b: a > b) if hi else (lambda a, b: a < b)
    for i in range(min(extreme_idx - 1, len(cs) - k - 1), k - 1, -1):
        v = key(cs[i])
        if all(better(v, key(cs[i - j])) and better(v, key(cs[i + j])) for j in range(1, k + 1)):
            return v
    return None


def is_choch(direction, close, swing_level) -> bool:
    return close > swing_level if direction == "long" else close < swing_level
