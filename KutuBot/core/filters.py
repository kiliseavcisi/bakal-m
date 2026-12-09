"""Her filtre (gecti_mi, aciklama) dondurur. Hepsi .env'den kapatilabilir."""
from __future__ import annotations
from .indicators import ema, ema_at, atr_at


def f_btc_regime(direction, btc4h, ts):
    e = ema_at(btc4h, ts, 200)
    c = next((m.c for m in reversed(btc4h) if m.close_time <= ts), None)
    if e is None or c is None:
        return False, "btc_veri_yok"
    want = "long" if c > e else "short"
    return direction == want, f"rejim={want}"


def f_btc_crash(btc4h, ts, crash_pct):
    e = ema_at(btc4h, ts, 200)
    c = next((m.c for m in reversed(btc4h) if m.close_time <= ts), None)
    if e is None or c is None:
        return False, "btc_veri_yok"
    below = (e - c) / e
    return below <= crash_pct, f"ema200_alti=%{below*100:.1f}"


def f_coin_ema50(direction, coin4h, ts, slope_bars):
    cl = [m.c for m in coin4h if m.close_time <= ts]
    if len(cl) < 50 + slope_bars:
        return False, "ema50_veri_yok"
    e = ema(cl, 50); rising = e[-1] > e[-1 - slope_bars]; p = cl[-1]
    if direction == "long":
        return (p > e[-1] and rising), "ema50_long"
    return (p < e[-1] and not rising), "ema50_short"


def f_volume(choch_vol, prior_vols, mult):
    if not prior_vols:
        return False, "hacim_veri_yok"
    avg = sum(prior_vols) / len(prior_vols)
    ratio = choch_vol / avg if avg > 0 else 0
    return ratio >= mult, f"hacim={ratio:.2f}x"


def f_taker(direction, candles24h, policy):
    """Taker alis orani = taker_buy_v / v. 0.5 ustu alici baskisi."""
    vol = sum(m.v for m in candles24h); buy = sum(m.taker_buy_v for m in candles24h)
    if vol <= 0 or buy <= 0:
        return (policy != "fail"), "taker_veri_yok"
    ratio = buy / vol
    ok = ratio > 0.5 if direction == "long" else ratio < 0.5
    return ok, f"taker={ratio:.3f}"


def f_funding(direction, funding_rate, max_abs):
    if funding_rate is None:
        return True, "funding_yok"
    if abs(funding_rate) > max_abs:
        crowded = "long" if funding_rate > 0 else "short"
        return direction != crowded, f"funding={funding_rate:.4%}"
    return True, f"funding={funding_rate:.4%}"
