"""Cikis motoru: stop onceligi, kademeli TP, BE, R-adimi + chandelier hibrit trail,
zaman stopu ve maliyetler. Canli bot ve backtest AYNI sinifi kullanir."""
from __future__ import annotations
from dataclasses import dataclass, field
from .entry_stop import tp_levels


@dataclass
class ExitState:
    direction: str; entry: float; stop: float; r: float; opened_at: int
    remaining: float = 1.0
    realized_r: float = 0.0
    max_r: float = 0.0
    stop0: float = 0.0
    tps: list = field(default_factory=list)
    events: list = field(default_factory=list)
    closed: bool = False
    exit_reason: str = ""
    closed_at: int = 0


class ExitManager:
    def __init__(self, direction, entry, stop, opened_at, s):
        r = abs(entry - stop)
        self.s = s
        self.st = ExitState(direction, entry, stop, r, opened_at, stop0=stop,
                            tps=tp_levels(direction, entry, r, s))

    def _fav_r(self, price):
        st = self.st
        return (price - st.entry) / st.r if st.direction == "long" else (st.entry - price) / st.r

    def _tighten(self, new_stop):
        st = self.st
        if st.direction == "long":
            if new_stop > st.stop:
                st.stop = new_stop; return True
        else:
            if new_stop < st.stop:
                st.stop = new_stop; return True
        return False

    def on_candle(self, m, atr_val=None):
        """Bir onay mumu isler. Olay listesi doner. Kotumser sira: once stop."""
        st = self.st; s = self.s
        if st.closed:
            return []
        out = []
        long = st.direction == "long"
        hit_stop = (m.l <= st.stop) if long else (m.h >= st.stop)
        if hit_stop:
            self._close(st.stop, "stop" if st.stop == st.stop0 else "iz_suren_stop", m.close_time)
            return [("kapandi", st.exit_reason, st.stop)]
        # kademeli TP (stop vurmadiysa)
        for lvl, frac, name in list(st.tps):
            reached = (m.h >= lvl) if long else (m.l <= lvl)
            if reached:
                take = min(frac, st.remaining)
                st.realized_r += take * self._fav_r(lvl)
                st.remaining -= take
                st.tps.remove((lvl, frac, name))
                out.append((name, f"%{take*100:.0f} kapatildi", lvl))
                if st.remaining <= 1e-9:
                    self._close(lvl, name.lower(), m.close_time)
                    return out + [("kapandi", name, lvl)]
                if self._tighten(st.entry + (1 if long else -1) * s.be_buffer_r * st.r):
                    out.append(("stop_kaydi", "girise_cekildi", st.stop))
        # zaman stopu
        if m.open_time - st.opened_at > s.max_hold_days * 86400_000:
            self._close(m.c, "zaman_asimi", m.close_time)
            return out + [("kapandi", "zaman_asimi", m.c)]
        # trail guncelle
        price = m.c if s.trail_trigger_mode == "close" else (m.h if long else m.l)
        st.max_r = max(st.max_r, self._fav_r(price))
        cands = []
        if s.trail_mode in ("r_step", "hybrid"):
            locked = int(st.max_r / s.trail_step_r) - 1
            if locked >= 0:
                cands.append(st.entry + (1 if long else -1) * locked * s.trail_step_r * st.r)
        if s.trail_mode in ("chandelier", "hybrid") and atr_val and st.max_r >= 1:
            cands.append(price - s.chandelier_mult * atr_val if long
                         else price + s.chandelier_mult * atr_val)
        if cands:
            best = max(cands) if long else min(cands)
            if self._tighten(best):
                out.append(("stop_kaydi", f"{s.trail_mode}", st.stop))
        return out

    def _close(self, price, reason, ts):
        st = self.st; s = self.s
        st.realized_r += st.remaining * self._fav_r(price)
        hours = max((ts - st.opened_at) / 3600_000, 0)
        cost = (2 * s.fee_bps + s.slippage_bps) / 10000 * st.entry / st.r
        cost += s.funding_bps_per_8h / 10000 * (hours / 8) * st.entry / st.r
        st.realized_r -= cost
        st.remaining = 0.0; st.closed = True
        st.exit_reason = reason; st.closed_at = ts
