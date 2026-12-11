"""Halka acik piyasa uclari. Anahtar/token YOK."""
from __future__ import annotations
import time, threading, httpx
from core.candles import Candle


class RateLimited(RuntimeError):
    """Binance istek sinirina takildik / IP gecici engellendi."""
    def __init__(self, until):
        self.until = until
        super().__init__(f"Binance engeli: {max(0, int(until - time.time()))} sn bekleniyor")


class SymbolUnavailable(RuntimeError):
    """Sembol bu piyasada yok (-1121 Invalid symbol / delist): tarama o coini sessizce atlar."""


BUDGET_PER_MIN = 900        # Binance limiti: futures 2400, spot 6000 agirlik/dk; biz cok altinda kaliriz


def _weight(path, params):
    if path.endswith("/klines"):
        n = int(params.get("limit", 500))
        return 1 if n < 100 else 2 if n < 500 else 5 if n <= 1000 else 10
    if "exchangeInfo" in path:
        return 20
    if "ticker/24hr" in path and not params.get("symbol"):
        return 80
    return 1


class BinanceData:
    def __init__(self, primary, fallback):
        self.primary = primary.rstrip("/"); self.fallback = fallback.rstrip("/")
        self.mode = "futures"; self.client = httpx.Client(timeout=20)
        self._cache = {}
        self._src = None                          # son veri kaynagi (futures/spot)
        self._down_until = 0                      # futures erisilemezse bir sure atla
        self.banned_until = 0                     # 418/429: bu zamana kadar istek ATMA
        self._used = []                           # (zaman, agirlik) son 60 sn
        self._lock = threading.Lock()
        self.requests = 0

    def _throttle(self, w):
        """Dakikalik agirlik butcesini asmadan bekle."""
        while True:
            with self._lock:
                now = time.time()
                self._used = [(ts, x) for ts, x in self._used if now - ts < 60]
                if sum(x for _, x in self._used) + w <= BUDGET_PER_MIN:
                    self._used.append((now, w)); return
                wait = 60 - (now - self._used[0][0]) + 0.05
            time.sleep(max(wait, 0.05))

    def _get(self, base, path, params):
        w = _weight(path, params); last = None
        for attempt in range(3):
            if time.time() < self.banned_until:
                raise RateLimited(self.banned_until)
            self._throttle(w)
            try:
                self.requests += 1
                r = self.client.get(base + path, params=params)
            except Exception as e:
                last = e; time.sleep(1); continue
            if r.status_code in (418, 429):                      # engel / asiri istek
                wait = int(r.headers.get("Retry-After", 60 if r.status_code == 429 else 300))
                self.banned_until = time.time() + wait
                raise RateLimited(self.banned_until)
            if 400 <= r.status_code < 500:                       # gecersiz sembol vb: tekrar deneme
                if "-1121" in r.text:
                    raise SymbolUnavailable(f"{params.get('symbol')} bu piyasada yok")
                raise RuntimeError(f"Binance {r.status_code}: {r.text[:120]}")
            if r.status_code >= 500:
                last = RuntimeError(f"HTTP {r.status_code}"); time.sleep(1); continue
            return r.json()
        raise RuntimeError(f"Binance istek basarisiz: {last}")

    def klines(self, symbol, tf, start_ms=None, limit=1000):
        p = {"symbol": symbol, "interval": tf, "limit": limit}
        if start_ms:
            p["startTime"] = start_ms
        data = None
        if time.time() > self._down_until:
            try:
                data = self._get(self.primary, "/fapi/v1/klines", p); self.mode = "futures"
            except (RateLimited, SymbolUnavailable):
                raise                                   # tek coin sorunu futures'i "kapali" saymaz
            except Exception:
                self._down_until = time.time() + 120
        if data is None:
            if symbol.startswith("1000"):               # spot'ta yok ve fiyat olcegi farkli: atla
                raise SymbolUnavailable(f"{symbol} spot yedekte yok")
            data = self._get(self.fallback, "/api/v3/klines", p); self.mode = "spot_fallback"
        if self._src is not None and self._src != self.mode:
            self._cache.clear()                        # kaynak degisti: spot ve vadeli mumlari KARISMASIN
        self._src = self.mode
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
            if time.time() * 1000 < c[-1].close_time + ms:       # yeni mum henuz kapanmadi: ISTEK YOK
                return list(c[-max(limit, 1):])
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
            except RateLimited:
                raise
            except Exception:
                self._down_until = time.time() + 120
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
