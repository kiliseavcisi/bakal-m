"""Karar aninda (ChoCh kapanisi) hesaplanan ozellikler. Gelecege bakis YOK."""
from __future__ import annotations
from datetime import datetime, timezone
from core.indicators import ema, atr_at, rsi, pct_rank

FEATURES = ["box_h_pct", "box_tf_i", "pattern_i", "dir_i", "bars_to_return", "bars_in_box",
            "touch_count", "impulse_atr", "swing_dist_r", "stop_pct", "vol_ratio",
            "ema50_dist_atr", "btc_dist_ema200", "btc_ret24", "atr_pct", "atr_rank",
            "rsi_confirm", "taker_ratio", "funding", "hour", "dow"]
_TF = {"1h": 0, "4h": 1, "1d": 2, "1w": 3}


def build(box, confirm_slice, coin4h, btc4h, ts, entry, stop, vol_ratio,
          taker_ratio, funding, bars_to_return, touch_count, s) -> dict:
    atr_c = atr_at(confirm_slice, ts, s.atr_period) or 0.0
    price = confirm_slice[-1].c
    cl4 = [m.c for m in coin4h if m.close_time <= ts]
    e50 = ema(cl4, 50)[-1] if len(cl4) >= 50 else price
    btc_cl = [m.c for m in btc4h if m.close_time <= ts]
    btc_e = ema(btc_cl, 200)[-1] if len(btc_cl) >= 200 else (btc_cl[-1] if btc_cl else 0)
    btc_now = btc_cl[-1] if btc_cl else 0
    btc_ret24 = (btc_now / btc_cl[-7] - 1) if len(btc_cl) > 7 else 0.0
    atrs = [atr_at(confirm_slice[:i], ts, s.atr_period) or 0
            for i in range(max(20, len(confirm_slice) - 200), len(confirm_slice), 5)]
    d = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
    imp = abs(confirm_slice[-1].c - confirm_slice[-1].o)
    return {
        "box_h_pct": box.height_pct, "box_tf_i": _TF.get(box.tf, 0),
        "pattern_i": 0 if box.pattern == "durbun" else 1,
        "dir_i": 1 if box.direction == "long" else 0,
        "bars_to_return": bars_to_return, "bars_in_box": len(confirm_slice),
        "touch_count": touch_count,
        "impulse_atr": imp / atr_c if atr_c else 0.0,
        "swing_dist_r": abs(entry - price) / max(abs(entry - stop), 1e-9),
        "stop_pct": abs(entry - stop) / entry,
        "vol_ratio": vol_ratio,
        "ema50_dist_atr": (price - e50) / atr_c if atr_c else 0.0,
        "btc_dist_ema200": (btc_now - btc_e) / btc_e if btc_e else 0.0,
        "btc_ret24": btc_ret24,
        "atr_pct": atr_c / price if price else 0.0,
        "atr_rank": pct_rank([a for a in atrs if a], atr_c),
        "rsi_confirm": rsi(confirm_slice[-60:]) or 50.0,
        "taker_ratio": taker_ratio if taker_ratio is not None else 0.5,
        "funding": funding if funding is not None else 0.0,
        "hour": d.hour, "dow": d.weekday(),
    }


def vectorize(row: dict):
    return [float(row.get(k, 0.0)) for k in FEATURES]
