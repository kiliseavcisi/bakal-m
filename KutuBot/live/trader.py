"""Binance USDT-M Futures GERCEK emir istemcisi (imzali istekler).

Guvenlik: varsayilan TESTNET. Gercek hesap icin BINANCE_TESTNET=false VE LIVE_TRADING=true gerekir.
API anahtarinda 'Para cekme' izni ACIK OLMAMALI. Sadece 'Futures' izni verin."""
from __future__ import annotations
import hashlib, hmac, math, time
from decimal import Decimal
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


def _plain(v):
    """Binance bilimsel gosterimi (1e-05) REDDEDER: float'lari duz ondalik yaz."""
    if isinstance(v, float):
        s = format(Decimal(repr(v)), "f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    return v


class Futures:
    def __init__(self, key, secret, testnet=True):
        self.key, self.secret = key.strip(), secret.strip()
        self.base = TEST if testnet else MAIN
        self.testnet = testnet
        self.http = httpx.Client(timeout=20, headers={"X-MBX-APIKEY": self.key})
        self._info = {}
        self._offset = 0                          # sunucu - yerel saat (ms)

    # ---- temel ----
    def _sync_time(self):
        try:
            d = self.http.get(self.base + "/fapi/v1/time").json()
            self._offset = int(d["serverTime"]) - int(time.time() * 1000)
        except Exception:
            pass

    def _req(self, method, path, params=None, signed=True, _retry=True):
        p = {k: _plain(v) for k, v in (params or {}).items()}
        if signed:
            p["timestamp"] = int(time.time() * 1000) + self._offset; p["recvWindow"] = 10000
            q = urlencode(p)
            p["signature"] = hmac.new(self.secret.encode(), q.encode(), hashlib.sha256).hexdigest()
        r = self.http.request(method, self.base + path, params=p)
        try:
            d = r.json()
        except Exception:
            raise TradeError(f"HTTP {r.status_code}")
        if r.status_code >= 400 or (isinstance(d, dict) and d.get("code", 0) < 0):
            code = d.get("code") if isinstance(d, dict) else None
            if code == -1021 and _retry and signed:        # saat farki: senkronla ve bir kez daha dene
                self._sync_time()
                return self._req(method, path, params, signed, _retry=False)
            raise TradeError(f"{code}: {d.get('msg')}" if isinstance(d, dict) else str(d))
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
        lev = int(max(1, round(leverage)))
        while True:                                       # coin kaldirac siniri: asagi dene
            try:
                self._req("POST", "/fapi/v1/leverage", {"symbol": symbol, "leverage": lev}); break
            except TradeError as e:
                if lev <= 1 or "-4028" not in str(e):
                    raise
                lev = max(1, lev // 2)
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
        """Koruyucu stop. 2025-12'den beri kosullu emirler ALGO ucundan verilir (eski /order ucu -4120 verir)."""
        _, _, tick, _ = self.filters(symbol)
        sp = _floor(stop_price, tick)
        try:
            d = self._req("POST", "/fapi/v1/algoOrder", {
                "algoType": "CONDITIONAL", "symbol": symbol, "side": side_close, "type": "STOP_MARKET",
                "triggerPrice": sp, "closePosition": "true", "workingType": "MARK_PRICE"})
            return int(d["algoId"])
        except TradeError as e:
            if "HTTP 404" not in str(e):                       # uc yok (eski sunucu) degilse hatayi ilet
                raise
        d = self._req("POST", "/fapi/v1/order", {
            "symbol": symbol, "side": side_close, "type": "STOP_MARKET",
            "stopPrice": sp, "closePosition": "true", "workingType": "MARK_PRICE"})
        return d["orderId"]

    def cancel_stop(self, symbol, stop_id):
        try:
            self._req("DELETE", "/fapi/v1/algoOrder", {"symbol": symbol, "algoId": stop_id})
        except TradeError as e:
            if "HTTP 404" in str(e):
                self.cancel(symbol, stop_id)                   # eski sunucu
            # diger hatalar: stop zaten tetiklenmis/iptal -> sorun degil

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

    # ---- hesap / izleme ----
    def account(self):
        a = self._req("GET", "/fapi/v2/account")
        return {"wallet": float(a["totalWalletBalance"]), "margin_balance": float(a["totalMarginBalance"]),
                "unrealized": float(a["totalUnrealizedProfit"]), "available": float(a["availableBalance"]),
                "used_margin": float(a["totalPositionInitialMargin"])}

    def positions(self):
        out = []
        for p in self._req("GET", "/fapi/v2/positionRisk"):
            amt = float(p["positionAmt"])
            if amt != 0:
                out.append({"symbol": p["symbol"], "amt": amt, "entry": float(p["entryPrice"]),
                            "mark": float(p["markPrice"]), "pnl": float(p["unRealizedProfit"]),
                            "lev": p.get("leverage", ""), "liq": float(p.get("liquidationPrice") or 0)})
        return out

    def open_orders(self, symbol=None):
        out = list(self._req("GET", "/fapi/v1/openOrders", {"symbol": symbol} if symbol else {}))
        try:                                                  # kosullu (stop) emirler ayri listede
            for a in self._req("GET", "/fapi/v1/openAlgoOrders", {"symbol": symbol} if symbol else {}):
                out.append({"symbol": a.get("symbol"), "type": a.get("orderType", a.get("type", "STOP")),
                            "side": a.get("side"), "price": a.get("price"),
                            "stopPrice": a.get("triggerPrice"), "origQty": a.get("quantity")})
        except TradeError:
            pass
        return out

    def cancel_all(self, symbol):
        for path in ("/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"):
            try:
                self._req("DELETE", path, {"symbol": symbol})
            except TradeError:
                pass

    def position_mode_dual(self):
        return bool(self._req("GET", "/fapi/v1/positionSide/dual").get("dualSidePosition"))

    def net_pnl(self, symbol, start_ms, end_ms):
        """Gercek net sonuc: realizedPnl - komisyon + funding. Binance en cok 7 gunluk aralik verir: parcala."""
        realized = comm = funding = 0.0
        step = 6 * 86_400_000
        cur = int(start_ms)
        while cur < end_ms:
            nxt = min(cur + step, int(end_ms))
            for tr_ in self._req("GET", "/fapi/v1/userTrades", {"symbol": symbol, "startTime": cur,
                                                                "endTime": nxt, "limit": 1000}):
                realized += float(tr_["realizedPnl"]); comm += float(tr_["commission"])
            for i in self._req("GET", "/fapi/v1/income", {"symbol": symbol, "incomeType": "FUNDING_FEE",
                                                           "startTime": cur, "endTime": nxt, "limit": 1000}):
                funding += float(i["income"])
            cur = nxt + 1
        return round(realized - comm + funding, 4)

    def positions_price(self, symbol):
        return float(self._req("GET", "/fapi/v1/premiumIndex", {"symbol": symbol}, signed=False)["markPrice"])
