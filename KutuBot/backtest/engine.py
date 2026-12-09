"""core'u mum-mum besleyen simulator. Canli tarayici ayni fonksiyonlari cagirir."""
from __future__ import annotations
from dataclasses import dataclass, field
from core.candles import TF_MIN, CONFIRM_TF
from core.patterns import detect_pattern
from core.boxes import build_box, touches_box, test_hit, far_edge_broken
from core.confirmation import last_swing_before, is_choch
from core.entry_stop import fib_entry, compute_stop, leverage_and_liq, tp_levels
from core.exits import ExitManager
from core.indicators import atr_at
from core.filters import (f_btc_regime, f_btc_crash, f_coin_ema50, f_volume, f_taker, f_funding)
from ml import model as mlmodel
from ml import dataset as mlds
from ml import features as mlfeat


@dataclass
class Trade:
    setup_id: str; symbol: str; box_tf: str; confirm_tf: str; direction: str
    pattern: str; entry: float; stop0: float; opened_at: int
    closed_at: int = 0; exit_price: float = 0.0; exit_reason: str = ""
    r_result: float = 0.0; max_r: float = 0.0; leverage: float = 0.0
    ml_p: float | None = None; filters: dict = field(default_factory=dict)


def _ttl_ms(ctf, s):
    base = s.entry_order_ttl_hours * 3600_000
    return max(base, 24 * TF_MIN[ctf] * 60_000) if s.entry_ttl_scale else base


def _filters(direction, choch, seen, j, btc4h, coin4h, ts, funding, s):
    res, ok = {}, True
    if s.filter_btc_regime:
        ok, d = f_btc_regime(direction, btc4h, ts); res["btc"] = d
        if not ok: return False, res
    if s.filter_btc_crash:
        ok, d = f_btc_crash(btc4h, ts, s.btc_crash_pct); res["crash"] = d
        if not ok: return False, res
    if s.filter_coin_ema50:
        ok, d = f_coin_ema50(direction, coin4h, ts, s.ema_slope_bars); res["ema50"] = d
        if not ok: return False, res
    if s.filter_volume:
        prior = [m.v for m in seen[max(0, j - s.volume_lookback):j]]
        ok, d = f_volume(choch.v, prior, s.volume_mult); res["hacim"] = d
        if not ok: return False, res
    if s.filter_taker_balance:
        step = (seen[1].open_time - seen[0].open_time) // 60000 if len(seen) > 1 else 5
        bars = max(1, 1440 // max(step, 1))          # son 24 saat
        ok, d = f_taker(direction, seen[-bars:], s.taker_missing_policy); res["taker"] = d
        if not ok: return False, res
    if s.filter_funding:
        ok, d = f_funding(direction, funding, s.funding_max_abs); res["funding"] = d
        if not ok: return False, res
    return True, res


CONFIRM_TF_INV = {}


def _simulate_box(box, confirm, btc4h, coin4h, funding, s, collect):
    ctf = CONFIRM_TF[box.tf]
    win = s.return_window_hours(box.tf) * 3600_000
    start = next((i for i, m in enumerate(confirm) if m.open_time > box.formed_at), None)
    if start is None:
        return None
    phase, extreme, seen, touches, bars_to_return = "await", None, [], 0, 0
    for i in range(start, len(confirm)):
        m = confirm[i]
        if phase == "await":
            bars_to_return += 1
            if m.open_time - box.formed_at > win:
                return None
            if far_edge_broken(box, m.c):
                return None
            if test_hit(box, m, s):
                phase, seen = "in_box", [m]
                extreme = (0, m.l if box.direction == "long" else m.h)
                touches = 1
            continue
        seen.append(m); rel = len(seen) - 1
        if touches_box(box, m):
            touches += 1
        if far_edge_broken(box, m.c):
            return None
        if box.direction == "long" and m.l < extreme[1]:
            extreme = (rel, m.l)
        if box.direction == "short" and m.h > extreme[1]:
            extreme = (rel, m.h)
        swing = last_swing_before(seen, extreme[0], box.direction, s.swing_lookback)
        if swing is None or not is_choch(box.direction, m.c, swing):
            continue
        mlow, mhigh = (extreme[1], m.h) if box.direction == "long" else (m.l, extreme[1])
        entry = fib_entry(box.direction, mlow, mhigh, s.fib_entry)
        atr_v = atr_at(seen, m.close_time, s.atr_period)
        stop, why = compute_stop(box, entry, atr_v, s)
        if stop is None:
            return None
        lev, safe, ldesc = leverage_and_liq(entry, stop, s.start_balance,
                                            s.risk_pct_per_trade, s)
        if not safe:
            return None
        ok, fdet = _filters(box.direction, m, seen, len(seen) - 1, btc4h, coin4h,
                            m.close_time, funding, s)
        prior = [x.v for x in seen[max(0, len(seen) - 1 - s.volume_lookback):len(seen) - 1]]
        vratio = m.v / (sum(prior) / len(prior)) if prior and sum(prior) > 0 else 0
        nb = max(1, 1440 // max((seen[1].open_time - seen[0].open_time) // 60000, 1)) if len(seen) > 1 else 288
        tk = sum(x.taker_buy_v for x in seen[-nb:]) / max(sum(x.v for x in seen[-nb:]), 1e-9)
        feat = mlfeat.build(box, seen, coin4h, btc4h, m.close_time, entry, stop,
                            vratio, tk, funding, bars_to_return, touches, s)
        if not ok:
            return None
        passed, p, mdesc = mlmodel.gate(s, feat)
        fdet["ml"] = mdesc
        if not passed:
            return None
        t = _manage(box, confirm, i, entry, stop, ctf, fdet, lev, p, s)
        if t and collect is not None:
            row = dict(feat)
            row.update({"setup_id": t.setup_id, "symbol": t.symbol, "opened_at": t.opened_at,
                        "box_tf": t.box_tf, "direction": t.direction,
                        "label": 1 if t.r_result > 0 else 0, "r": round(t.r_result, 4)})
            collect.append(row)
        return t
    return None


def _manage(box, confirm, ci, entry, stop, ctf, fdet, lev, ml_p, s):
    r = abs(entry - stop); long = box.direction == "long"
    ttl = _ttl_ms(ctf, s); t0 = confirm[ci].close_time
    fill = None
    for i in range(ci + 1, len(confirm)):
        m = confirm[i]
        if m.open_time - t0 > ttl:
            return None
        if s.cancel_on_1r_away and ((long and m.h >= entry + r) or ((not long) and m.l <= entry - r)):
            return None
        if (long and m.l <= entry) or ((not long) and m.h >= entry):
            fill = i; break
    if fill is None:
        return None
    sid = f"{box.symbol}-{box.tf}-{confirm[fill].open_time}"
    t = Trade(sid, box.symbol, box.tf, ctf, box.direction, box.pattern, entry, stop,
              confirm[fill].open_time, leverage=lev, ml_p=ml_p, filters=fdet)
    em = ExitManager(box.direction, entry, stop, t.opened_at, s)
    for i in range(fill, len(confirm)):
        m = confirm[i]
        em.on_candle(m, atr_at(confirm[max(0, i - 200):i + 1], m.close_time, s.atr_period))
        if em.st.closed:
            break
    st = em.st
    if not st.closed:
        em._close(confirm[-1].c, "veri_sonu", confirm[-1].close_time)
    t.r_result = round(st.realized_r, 4); t.max_r = round(st.max_r, 2)
    t.exit_reason = st.exit_reason; t.closed_at = st.closed_at; t.exit_price = st.stop
    return t


def run_symbol(symbol, box_tf, box_c, confirm_c, coin4h, btc4h, s, funding=None, collect=None):
    trades = []
    for i in range(3, len(box_c)):
        res = detect_pattern(box_c[i - 3:i + 1], s)
        if not res:
            continue
        direction, pattern = res
        box = build_box(symbol, box_tf, direction, pattern, box_c[i - 3:i + 1], s)
        if box is None:
            continue
        t = _simulate_box(box, confirm_c, btc4h, coin4h, funding, s, collect)
        if t:
            trades.append(t)
    if collect is not None and s.ml_mode in ("collect", "gate"):
        for row in collect:
            mlds.append(s.ds_path, row)
        collect.clear()
    return trades
