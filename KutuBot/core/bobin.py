"""Bobin (kume): fiyat ayni bolgede bir yukari bir asagi gidip gelir (karar bolgesi); cogu zaman
HACIMLI, guclu bir mumla cozulur (kaynak: Price Action TR / TradingView 'Bobbin Detector').
Kaynakta sayisal kural YOK; asagidaki sayilar test edilip secilmis varsayimlardir (config: bobin_*).
Kume = K ardisik mum, renkleri sik sik degisir, govdeleri dar bolgede; K+1. mum kumenin govde
araligindan HACIMLI ve guclu kapanisla cikar -> yon = cikis yonu. Kutu = kumenin govdeleri."""
from __future__ import annotations
from dataclasses import replace
from .candles import Candle, body, body_high, body_low
from .boxes import build_box
from .indicators import atr


def detect_bobin(cs: list[Candle], i: int, s):
    """i. mum cikis mumu olabilir mi? (direction, kume_mumlari) ya da None."""
    brk = cs[i]
    for k in range(s.bobin_max, s.bobin_min - 1, -1):       # en genis gecerli kume
        if i - k < 14:
            continue
        cl = cs[i - k:i]
        flips = sum(1 for a, b in zip(cl, cl[1:]) if (a.c > a.o) != (b.c > b.o))
        if flips < s.bobin_alt * (k - 1):
            continue
        hi = max(body_high(m) for m in cl); lo = min(body_low(m) for m in cl)
        a = atr(cs[:i], 14)
        if not a or (hi - lo) > s.bobin_max_atr * a:
            continue
        avg_body = sum(body(m) for m in cl) / k
        avg_vol = sum(m.v for m in cl) / k
        if body(brk) < s.bobin_thrust * avg_body or avg_vol <= 0 or brk.v < s.bobin_vol * avg_vol:
            continue
        if brk.c > hi and brk.c > brk.o:
            return "long", cl
        if brk.c < lo and brk.c < brk.o:
            return "short", cl
    return None


def bobin_box(symbol, tf, cs, i, s):
    r = detect_bobin(cs, i, s)
    if not r:
        return None
    direction, cl = r
    b = build_box(symbol, tf, direction, "bobin", cl, s)
    if b is None:
        return None
    return replace(b, formed_at=cs[i].close_time,
                   mid_bodies=tuple((body_low(m), body_high(m)) for m in cl))
