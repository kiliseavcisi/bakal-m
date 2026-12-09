from __future__ import annotations
from .candles import Candle


def ema(vals, period):
    if not vals:
        return []
    k = 2 / (period + 1); out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def ema_at(cs, ts, period):
    cl = [m.c for m in cs if m.close_time <= ts]
    return ema(cl, period)[-1] if len(cl) >= period else None


def atr(cs: list[Candle], period: int):
    if len(cs) < period + 1:
        return None
    trs = []
    for i in range(1, len(cs)):
        p = cs[i - 1].c
        trs.append(max(cs[i].h - cs[i].l, abs(cs[i].h - p), abs(cs[i].l - p)))
    return sum(trs[-period:]) / period


def atr_at(cs, ts, period):
    sub = [m for m in cs if m.close_time <= ts]
    return atr(sub, period)


def rsi(cs, period=14):
    cl = [m.c for m in cs]
    if len(cl) < period + 1:
        return None
    g = l = 0.0
    for i in range(-period, 0):
        d = cl[i] - cl[i - 1]
        g += max(d, 0); l += max(-d, 0)
    if l == 0:
        return 100.0
    rs = (g / period) / (l / period)
    return 100 - 100 / (1 + rs)


def pct_rank(vals, x):
    if not vals:
        return 0.5
    return sum(1 for v in vals if v <= x) / len(vals)
