"""Halka acik piyasa uclari. Anahtar/token YOK."""
from __future__ import annotations
import time, httpx
from core.candles import Candle


class BinanceData:
    def __init__(self, primary, fallback):
        self.primary = primary.rstrip("/"); self.fallback = fallback.rstrip("/")
        self.mode = "futures"; self.client = httpx.Client(timeout=20)
        self._cache = {}
        self._down_until = 0                      # futures erisilemezse bir sure atla

    def _get(self, base, path, params):
        last = None
        for _ in range(4):
            try:
                r = self.client.get(base + path, params=params)
                if r.status_code == 429:
                    time.sleep(int(r.headers.get("Retry-After", 2))); continue
                r.raise_for_status(); return r.json()
            except Exception as e:
                last = e; time.sleep(1)
        raise RuntimeError(f"Binance istek basarisiz: {last}")

    def klines(self, symbol, tf, start_ms=None, limit=1000):
        p = {"symbol": symbol, "interval": tf, "limit": limit}
        if start_ms:
            p["startTime"] = start_ms
        data = None
        if time.time() > self._down_until:
            try:
                data = self._get(self.primary, "/fapi/v1/klines", p); self.mode = "futures"
            except Exception:
                self._down_until = time.time() + 600
        if data is None:
            data = self._get(self.fallback, "/api/v3/klines", p); self.mode = "spot_fallback"
        now = int(time.time() * 1000)
        return [c for c in (Candle.from_binance(k) for k in data) if c.close_time <= now]

    def klines_cached(self, symbol, tf, limit=1000):
        """Ilk cagri tam veriyi ceker; sonrakiler SADECE yeni mumlari ister ve birlestirir."""
        from core.candles import TF_MIN
        key = (symbol, tf); c = self._cache.get(key)
        if not c:
            c = self.klines(symbol, tf, limit=limit)
        else:
            ms = TF_MIN[tf] * 60_000
            while True:
                missing = int((time.time() * 1000 - c[-1].close_time) // ms) + 2
                new = self.klines(symbol, tf, start_ms=c[-1].open_time, limit=max(2, min(1000, missing + 1)))
                if not new:
                    break
                t0 = new[0].open_time
                c = [x for x in c if x.open_time < t0] + new
                if len(new) < max(2, min(1000, missing + 1)) or time.time() * 1000 - c[-1].close_time < ms:
                    break
        c = c[-max(limit, 1):]
        self._cache[key] = c
        return list(c)

    def klines_range(self, symbol, tf, start_ms, end_ms):
        out, cur = [], start_ms
        while cur < end_ms:
            b = self.klines(symbol, tf, cur, 1000)
            if not b:
                break
            out.extend(b); cur = b[-1].close_time + 1
            if len(b) < 1000:
                break
            time.sleep(0.12)
        return [m for m in out if m.open_time <= end_ms]

    def funding_rate(self, symbol):
        try:
            d = self._get(self.primary, "/fapi/v1/premiumIndex", {"symbol": symbol})
            return float(d["lastFundingRate"])
        except Exception:
            return None

    def top_usdt_perps(self, n):
        """Futures listesi; erisilemezse spot USDT paritelerinden hacme gore ilk n."""
        if time.time() > self._down_until:
            try:
                info = self._get(self.primary, "/fapi/v1/exchangeInfo", {})
                syms = [x["symbol"] for x in info["symbols"]
                        if x.get("contractType") == "PERPETUAL" and x.get("quoteAsset") == "USDT"
                        and x.get("status") == "TRADING"]
                tick = self._get(self.primary, "/fapi/v1/ticker/24hr", {})
                vol = {t["symbol"]: float(t["quoteVolume"]) for t in tick}
                syms.sort(key=lambda s: vol.get(s, 0), reverse=True)
                return syms[:n]
            except Exception:
                self._down_until = time.time() + 600
        tick = self._get(self.fallback, "/api/v3/ticker/24hr", {})
        bad = ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT")
        stable = {"USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDPUSDT", "EURUSDT", "DAIUSDT", "BUSDUSDT"}
        rows = [(t["symbol"], float(t["quoteVolume"])) for t in tick
                if t["symbol"].endswith("USDT") and not t["symbol"].endswith(bad)
                and t["symbol"] not in stable
                and not t["symbol"].startswith("USD") and not t["symbol"][:-4].endswith("USD")]
        rows.sort(key=lambda r: r[1], reverse=True)
        self.mode = "spot_fallback"
        return [s for s, _ in rows[:n]]
