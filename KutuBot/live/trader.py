"""Binance USDT-M Futures GERCEK emir istemcisi (imzali istekler).

Guvenlik: varsayilan TESTNET. Gercek hesap icin BINANCE_TESTNET=false VE LIVE_TRADING=true gerekir.
API anahtarinda 'Para cekme' izni ACIK OLMAMALI. Sadece 'Futures' izni verin."""
from __future__ import annotations
import hashlib, hmac, math, time
from urllib.parse import urlencode
import httpx

MAIN = "https://fapi.binance.com"
TEST = "https://testnet.binancefuture.com"


class TradeError(RuntimeError):
    pass


def _floor(x, step):
    if step <= 0:
        return x
    n = math.floor(round(x / step, 9))
    dec = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0
    return round(n * step, dec)


class Futures:
    def __init__(self, key, secret, testnet=True):
        self.key, self.secret = key.strip(), secret.strip()
        self.base = TEST if testnet else MAIN
        self.testnet = testnet
        self.http = httpx.Client(timeout=20, headers={"X-MBX-APIKEY": self.key})
        self._info = {}

    # ---- temel ----
    def _req(self, method, path, params=None, signed=True):
        p = dict(params or {})
        if signed:
            p["timestamp"] = int(time.time() * 1000); p["recvWindow"] = 10000
            q = urlencode(p)
            p["signature"] = hmac.new(self.secret.encode(), q.encode(), hashlib.sha256).hexdigest()
        r = self.http.request(method, self.base + path, params=p)
        try:
            d = r.json()
        except Exception:
            raise TradeError(f"HTTP {r.status_code}")
        if r.status_code >= 400 or (isinstance(d, dict) and d.get("code", 0) < 0):
            raise TradeError(f"{d.get('code')}: {d.get('msg')}" if isinstance(d, dict) else str(d))
        return d

    def check(self):
        """Anahtar + izin testi. (bakiye_usdt) dondurur, hata verirse TradeError."""
        return self.balance()

    def balance(self):
        for a in self._req("GET", "/fapi/v2/balance"):
            if a["asset"] == "USDT":
                return float(a["availableBalance"])
        return 0.0

    def filters(self, symbol):
        if symbol not in self._info:
            info = self._req("GET", "/fapi/v1/exchangeInfo", signed=False)
            for x in info["symbols"]:
                f = {z["filterType"]: z for z in x["filters"]}
                self._info[x["symbol"]] = (float(f["LOT_SIZE"]["stepSize"]),
                                           float(f["LOT_SIZE"]["minQty"]),
                                           float(f["PRICE_FILTER"]["tickSize"]),
                                           float(f.get("MIN_NOTIONAL", {}).get("notional", 5)))
        if symbol not in self._info:
            raise TradeError(f"{symbol} vadeli islemde yok")
        return self._info[symbol]

    # ---- emirler ----
    def place_entry(self, symbol, side, qty, price, leverage):
        step, minq, tick, minnot = self.filters(symbol)
        qty = _floor(qty, step); price = _floor(price, tick)
        if qty < minq or qty * price < minnot:
            raise TradeError(f"miktar cok kucuk ({qty} x {price}); bakiye/risk artirin")
        try:
            self._req("POST", "/fapi/v1/marginType", {"symbol": symbol, "marginType": "ISOLATED"})
        except TradeError as e:
            if "-4046" not in str(e):
                raise
        self._req("POST", "/fapi/v1/leverage", {"symbol": symbol, "leverage": int(max(1, round(leverage)))})
        d = self._req("POST", "/fapi/v1/order", {
            "symbol": symbol, "side": side, "type": "LIMIT", "timeInForce": "GTC",
            "quantity": qty, "price": price})
        return d["orderId"], qty

    def order(self, symbol, order_id):
        return self._req("GET", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id})

    def cancel(self, symbol, order_id):
        try:
            self._req("DELETE", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id})
        except TradeError:
            pass

    def place_stop(self, symbol, side_close, stop_price):
        _, _, tick, _ = self.filters(symbol)
        d = self._req("POST", "/fapi/v1/order", {
            "symbol": symbol, "side": side_close, "type": "STOP_MARKET",
            "stopPrice": _floor(stop_price, tick), "closePosition": "true",
            "workingType": "MARK_PRICE"})
        return d["orderId"]

    def position_amt(self, symbol):
        for p in self._req("GET", "/fapi/v2/positionRisk", {"symbol": symbol}):
            if p["symbol"] == symbol:
                return float(p["positionAmt"])
        return 0.0

    def close_market(self, symbol, side_close):
        amt = abs(self.position_amt(symbol))
        if amt > 0:
            self._req("POST", "/fapi/v1/order", {"symbol": symbol, "side": side_close,
                                                  "type": "MARKET", "quantity": amt,
                                                  "reduceOnly": "true"})
        return amt
