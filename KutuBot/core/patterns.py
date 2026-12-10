"""Durbun ve At nali. Kurallar dokumanin 1. bolumundeki R1-R8 ile birebir."""
from __future__ import annotations
from .candles import Candle, is_green, is_red, body, rng, body_high, body_low


def _solid(m: Candle, s) -> bool:
    if s.allow_doji_in_pattern:
        return body(m) > 0
    r = rng(m)
    return r > 0 and body(m) / r >= s.min_body_ratio       # R3


def detect_durbun(w: list[Candle], s) -> str | None:
    if len(w) != 4:                                        # R1
        return None
    a, b, c, d = w
    if not all(_solid(m, s) for m in w):
        return None
    bull = is_red(a) and is_red(b) and is_green(c) and is_green(d)   # R2
    bear = is_green(a) and is_green(b) and is_red(c) and is_red(d)
    if not (bull or bear):
        return None
    tol = s.durbun_body_tol                                # R4
    if s.durbun_body_ref == "min":                          # daha siki: dis mumlarin DUSUK ucu referans
        oh = min(body_high(a), body_high(d)); ol = max(body_low(a), body_low(d))
    else:
        oh = max(body_high(a), body_high(d)); ol = min(body_low(a), body_low(d))
    ih = max(body_high(b), body_high(c)); il = min(body_low(b), body_low(c))
    if s.durbun_body_mode == "both":                      # iki yonde de ihlal yasak
        if ih > oh * (1 + tol) or il < ol * (1 - tol):
            return None
    elif bull:                                             # yukselis: govde YUKARI tasmaz
        if ih > oh * (1 + tol):
            return None
    else:                                                  # dusus: govde ASAGI tasmaz
        if il < ol * (1 - tol):
            return None
    if s.durbun_thrust > 0:                                # R8
        if (body(c) + body(d)) < s.durbun_thrust * (body(a) + body(b)):
            return None
    return "long" if bull else "short"                     # R6


def detect_atnali(w: list[Candle], s) -> str | None:
    if len(w) != 4:
        return None
    a, b, c, d = w
    if not all(_solid(m, s) for m in w):
        return None
    bull = is_red(a) and is_green(b) and is_red(c) and is_green(d)
    bear = is_green(a) and is_red(b) and is_green(c) and is_red(d)
    if not (bull or bear):
        return None
    # Kaynak (Studocu "At Nali Konsepti"): 4 mum, zit renkler, igneler yok sayilir,
    # son mumlar engulf olusturur. 1-4 > 2-3 ve 4 > 1 KURAL DEGIL, kalite unsurudur.
    if s.horseshoe_engulf:                                 # 4. mum 3. mumu yutar
        if body_high(d) < body_high(c) or body_low(d) > body_low(c):
            return None
    ba, bb, bc, bd = body(a), body(b), body(c), body(d)
    if s.horseshoe_strict and not (ba > max(bb, bc) and bd > max(bb, bc)):
        return None
    if s.horseshoe_4gt1 and not bd > ba:
        return None
    return "long" if bull else "short"


def detect_pattern(w: list[Candle], s):
    d = detect_durbun(w, s)
    if d:
        return d, "durbun"
    h = detect_atnali(w, s)
    if h:
        return h, "atnali"
    return None
