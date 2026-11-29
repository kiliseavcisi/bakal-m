"""Dürbün için ek filtreler: hacim, RSI ve önemli seviyeler.

Önemli seviyeler TradingView'daki "Key Levels SpacemanBTC IDWM" göstergesinin
çizdiği seviyelerle aynı mantıkta hesaplanır (UTC; hafta Pazartesi başlar):
  DO  = günlük açılış          PDH/PDL/PDM = önceki günün tepe/dip/orta
  WO  = haftalık açılış        PWH/PWL/PWM = önceki haftanın tepe/dip/orta
  MO  = aylık açılış           PMH/PML     = önceki ayın tepe/dip
Bir mumdaki seviyeler yalnızca o ana kadar bilinen bilgiden hesaplanır.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Sequence

from pattern import Candle, Signal

DAY = 86_400_000


def rsi(candles: Sequence[Candle], n: int = 14) -> List[float]:
    """Wilder RSI (TradingView ta.rsi ile aynı yöntem). İlk n mum için 50."""
    out = [50.0] * len(candles)
    if len(candles) <= n:
        return out
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = candles[i].close - candles[i - 1].close
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / n, losses / n
    for i in range(n, len(candles)):
        if i > n:
            d = candles[i].close - candles[i - 1].close
            ag = (ag * (n - 1) + max(d, 0)) / n
            al = (al * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def _month(t: int) -> int:
    d = datetime.fromtimestamp(t / 1000, tz=timezone.utc)
    return d.year * 12 + d.month - 1


def key_levels(candles: Sequence[Candle]) -> List[Dict[str, float]]:
    """Her mum için o anda geçerli önemli seviyeler."""
    keys = {
        "gun": lambda t: t // DAY,
        "hafta": lambda t: (t // DAY + 3) // 7,  # 1970-01-01 Perşembe -> Pazartesi başlangıç
        "ay": _month,
    }
    agg: Dict[str, Dict[int, list]] = {k: {} for k in keys}  # [open, high, low]
    out: List[Dict[str, float]] = []
    for c in candles:
        lv: Dict[str, float] = {}
        for name, f in keys.items():
            pid = f(c.time)
            cur = agg[name].get(pid)
            if cur is None:
                cur = agg[name][pid] = [c.open, c.high, c.low]
            else:
                cur[1], cur[2] = max(cur[1], c.high), min(cur[2], c.low)
            prev = agg[name].get(pid - 1)
            tag = {"gun": "D", "hafta": "W", "ay": "M"}[name]
            lv[f"{tag}O"] = cur[0]
            if prev:
                lv[f"P{tag}H"], lv[f"P{tag}L"] = prev[1], prev[2]
                lv[f"P{tag}M"] = (prev[1] + prev[2]) / 2
        out.append(lv)
    return out


def near_level(sig: Signal, levels: Dict[str, float], tol: float = 0.005) -> str:
    """Dürbünün iğne bölgesi bir önemli seviyeye değdi mi? Değdiyse seviye adı.

    Yükselişte: 4 mumun en düşük iğnesi ile en düşük gövde altı arası
    (± tol) bir seviyeyi içeriyorsa. Düşüşte tam tersi (tepe tarafı).
    """
    cs = sig.candles
    if sig.direction == "UP":
        low = min(c.low for c in cs)
        lo, hi = low * (1 - tol), max(low * (1 + tol), min(c.body_bottom for c in cs))
    else:
        high = max(c.high for c in cs)
        lo, hi = min(high * (1 - tol), max(c.body_top for c in cs)), high * (1 + tol)
    for name, v in levels.items():
        if lo <= v <= hi:
            return name
    return ""


def volume_ratio(candles: Sequence[Candle], i: int, n: int = 20) -> float:
    """i. mumun hacmi / dürbünden önceki n mumun ortalama hacmi."""
    prev = candles[max(0, i - 3 - n):i - 3]
    if not prev:
        return 0.0
    avg = sum(c.volume for c in prev) / len(prev)
    return candles[i].volume / avg if avg > 0 else 0.0


def cmf(candles: Sequence[Candle], n: int = 20) -> List[float]:
    """Chaikin Money Flow: alıcı/satıcı dengesi (-1..+1).
    Kapanış mumun tepesine yakınsa hacim alıcıya, dibine yakınsa satıcıya yazılır;
    son n mumun toplamı / toplam hacim. >0 alıcılar, <0 satıcılar baskın."""
    mfv, vol = [], []
    out = [0.0] * len(candles)
    for i, c in enumerate(candles):
        rng = c.high - c.low
        clv = ((c.close - c.low) - (c.high - c.close)) / rng if rng > 0 else 0.0
        mfv.append(clv * c.volume)
        vol.append(c.volume)
        if i >= n - 1:
            v = sum(vol[i - n + 1:i + 1])
            out[i] = sum(mfv[i - n + 1:i + 1]) / v if v > 0 else 0.0
    return out
