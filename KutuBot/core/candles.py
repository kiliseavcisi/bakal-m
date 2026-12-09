from __future__ import annotations
from dataclasses import dataclass

TF_MIN = {"1w": 10080, "1d": 1440, "4h": 240, "1h": 60, "15m": 15, "5m": 5}
CONFIRM_TF = {"1w": "1d", "1d": "1h", "4h": "1h", "1h": "15m", "15m": "5m"}   # kutu TF -> CHoCH TF


@dataclass
class Candle:
    open_time: int; o: float; h: float; l: float; c: float; v: float
    close_time: int; quote_v: float = 0.0; taker_buy_v: float = 0.0

    @classmethod
    def from_binance(cls, k):
        return cls(int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]),
                   float(k[5]), int(k[6]), float(k[7]), float(k[9]))


def is_green(m): return m.c > m.o
def is_red(m): return m.c < m.o
def body(m): return abs(m.c - m.o)
def rng(m): return m.h - m.l
def body_high(m): return max(m.o, m.c)
def body_low(m): return min(m.o, m.c)
