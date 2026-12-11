"""Mum verisi kaynakları: Binance (kripto) ve Yahoo Finance (BIST vb.)."""
from __future__ import annotations

import time
from typing import List

import os

import requests

from pattern import Candle

def _base() -> str:
    return os.getenv("BINANCE_BASE", "https://api.binance.com").rstrip("/")


def _fbase() -> str:
    return os.getenv("BINANCE_FUTURES_BASE", "https://fapi.binance.com").rstrip("/")


# Sinyaller vadeli (.P) paritelere göre yazılır; veri de vadeliden alınır.
# BINANCE_PIYASA=spot ile spot veriye dönülür. Vadeli API'ye arka arkaya ulaşılamazsa
# otomatik olarak spot veriye geçilir (log'a yazılır).
_PIYASA = [os.getenv("BINANCE_PIYASA", "futures").strip().lower()]
_FUT_HATA = [0]


def piyasa() -> str:
    return _PIYASA[0]


import threading
_KILIT = threading.Lock()
_FREN = [0.0]  # bu zamana kadar yeni istek gönderme (Binance ağırlık sınırına yaklaşınca)


def _get(url: str, params: dict | None = None, timeout: int = 15):
    """İstek + Binance hız sınırı: kullanılan dakikalık ağırlık (X-MBX-USED-WEIGHT-1M) sınıra yaklaşınca
    bir sonraki dakikaya kadar beklenir; 429/418 gelirse Retry-After kadar beklenip tekrar denenir."""
    for deneme in range(3):
        with _KILIT:
            bekle = _FREN[0] - time.time()
        if bekle > 0:
            time.sleep(bekle)
        r = requests.get(url, params=params, timeout=timeout)
        kullanilan = int(r.headers.get("X-MBX-USED-WEIGHT-1M", "0") or 0)
        sinir = 1800 if "fapi" in url else 4500  # vadeli 2400/dk, spot 6000/dk (pay bırakıldı)
        if kullanilan >= sinir:
            with _KILIT:
                _FREN[0] = max(_FREN[0], time.time() + (61 - time.time() % 60))
        if r.status_code in (429, 418) and deneme < 2:
            time.sleep(min(60, int(r.headers.get("Retry-After", "5") or 5)))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def _vadeli_dene(f_fut, f_spot):
    """Vadeli kaynağı dene; ulaşılamazsa (3 hata üst üste) spota geç."""
    if _PIYASA[0] != "futures":
        return f_spot()
    try:
        out = f_fut()
        _FUT_HATA[0] = 0
        return out
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (400, 418, 429):
            raise  # parite vadelide yok / hız sınırı: spota düşme (geçici)
        hata = e
    except requests.RequestException as e:
        hata = e
    _FUT_HATA[0] += 1
    if _FUT_HATA[0] >= 3:
        import logging
        logging.getLogger("data").warning("Vadeli API'ye ulaşılamıyor (%s); SPOT veriye geçildi.", hata)
        _PIYASA[0] = "spot"
    return f_spot()

STABLES = {"USDC", "FDUSD", "TUSD", "BUSD", "USDP", "DAI", "EUR", "EURI", "AEUR",
           "USDE", "XUSD", "USD1", "BFUSD", "PAXG", "WBTC", "WBETH"}

# Hisse/endeks token'ları (Binance TradFi vadelileri ve spottaki ...B hisse token'ları). HISSE_HARIC=1 (varsayılan)
# ile taranmaz: 2-5 Aralık tekrar oynatmasında bu coinlerdeki işlemler kripto kurulumlarından kötüydü.
HISSELER = {"NVDA", "TSLA", "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "NFLX", "AMD", "INTC", "PLTR", "MSTR",
            "COIN", "HOOD", "CRCL", "SPY", "QQQ", "TQQQ", "SQQQ", "SOXL", "SOXS", "BMNR", "SNDK", "NBIS", "CRWV",
            "CBRS", "CYPH", "LITE", "SNXX", "IBM", "ORCL", "AVGO", "TSM", "MU", "BABA", "UBER", "DIS", "JPM",
            "GME", "AMC", "ARM", "SMCI", "RDDT", "IWM", "GLXY", "SBET", "BTGO", "QCOM", "ASML", "CRM"}


def hisse_mi(base: str, meta: dict | None = None) -> bool:
    """Hisse/endeks kontratı mı? Vadelide borsanın tür alanlarına, spotta isim listesine bakılır."""
    if os.getenv("HISSE_HARIC", "1") != "1":
        return False
    if meta:
        tur = " ".join(str(meta.get(k, "")) for k in ("contractType", "underlyingType", "underlyingSubType")).upper()
        if any(x in tur for x in ("STOCK", "EQUITY", "TRADIFI", "TRADFI", "INDEX")):
            return True
    b = base.upper()
    return b in HISSELER or (b.endswith(("B", "X")) and b[:-1] in HISSELER)


INTERVAL_MS = {
    "1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000, "3d": 259_200_000,
    "1w": 604_800_000,
}

# Yahoo'nun interval adları
YF_INTERVAL = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
               "1h": "60m", "1d": "1d", "1w": "1wk"}
YF_PERIOD = {"1m": "5d", "5m": "5d", "15m": "1mo", "30m": "1mo",
             "1h": "3mo", "1d": "1y", "1w": "5y"}


def _now_ms() -> int:
    return int(time.time() * 1000)


def _only_closed(candles: List[Candle], interval: str) -> List[Candle]:
    """Henüz kapanmamış son mumu at."""
    step = INTERVAL_MS[interval]
    now = _now_ms()
    return [c for c in candles if c.time + step <= now]


def binance_universe(quote: str = "USDT", top_n: int = 100) -> List[str]:
    """İşlem gören QUOTE paritelerini 24s hacme göre sırala, ilk top_n'i al
    (vadelide: süresiz USDT kontratları)."""
    return _vadeli_dene(lambda: _universe_fut(quote, top_n), lambda: _universe_spot(quote, top_n))


def _universe_fut(quote: str, top_n: int) -> List[str]:
    info = _get(f"{_fbase()}/fapi/v1/exchangeInfo", timeout=30)
    ok = {s["symbol"] for s in info["symbols"]
          if s.get("contractType") == "PERPETUAL" and s.get("status") == "TRADING"
          and s.get("quoteAsset") == quote and s.get("baseAsset") not in STABLES
          and not hisse_mi(s.get("baseAsset", ""), s)}
    tickers = _get(f"{_fbase()}/fapi/v1/ticker/24hr", timeout=30)
    vols = sorted(((float(t["quoteVolume"]), t["symbol"]) for t in tickers if t["symbol"] in ok), reverse=True)
    return [s for _, s in vols[:top_n]]


def _universe_spot(quote: str, top_n: int) -> List[str]:
    info = requests.get(f"{_base()}/api/v3/exchangeInfo",
                        params={"permissions": "SPOT"}, timeout=30).json()
    ok = set()
    for s in info["symbols"]:
        base = s["baseAsset"]
        if (s["status"] == "TRADING" and s["quoteAsset"] == quote
                and base not in STABLES
                and not base.endswith(("UP", "DOWN", "BULL", "BEAR")) and not hisse_mi(base)):
            ok.add(s["symbol"])
    tickers = requests.get(f"{_base()}/api/v3/ticker/24hr", timeout=30).json()
    vols = sorted(((float(t["quoteVolume"]), t["symbol"]) for t in tickers
                   if t["symbol"] in ok), reverse=True)
    return [s for _, s in vols[:top_n]]


def binance_ticks() -> dict:
    """Her parite için en küçük fiyat adımı (PRICE_FILTER tickSize)."""
    info = _vadeli_dene(lambda: _get(f"{_fbase()}/fapi/v1/exchangeInfo", timeout=30),
                        lambda: requests.get(f"{_base()}/api/v3/exchangeInfo", timeout=30).json())
    out = {}
    for s in info.get("symbols", []):
        for f in s.get("filters", []):
            if f.get("filterType") == "PRICE_FILTER" and float(f.get("tickSize", 0)) > 0:
                out[s["symbol"]] = float(f["tickSize"])
    return out


def fetch_binance(symbol: str, interval: str, limit: int = 20, end: int | None = None) -> List[Candle]:
    params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
    if end is not None:
        params["endTime"] = int(end)  # bu zamana kadar açılmış son `limit` mum
    rows = _vadeli_dene(lambda: _get(f"{_fbase()}/fapi/v1/klines", params),
                        lambda: _get(f"{_base()}/api/v3/klines", params))
    candles = [
        Candle(int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]),
               float(k[9]) if len(k) > 9 else -1.0)
        for k in rows
    ]
    return _only_closed(candles, interval)


def fetch_yahoo(symbol: str, interval: str, limit: int = 20) -> List[Candle]:
    try:
        import yfinance as yf
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Yahoo kaynağı için: pip install yfinance") from e
    if interval not in YF_INTERVAL:
        raise ValueError(f"Yahoo bu periyodu desteklemiyor: {interval}")
    df = yf.Ticker(symbol).history(
        period=YF_PERIOD[interval], interval=YF_INTERVAL[interval], auto_adjust=False
    )
    candles = [
        Candle(int(ts.timestamp() * 1000), float(row.Open), float(row.High),
               float(row.Low), float(row.Close), float(row.Volume))
        for ts, row in df.tail(limit).iterrows()
    ]
    return _only_closed(candles, interval)


def fetch(source: str, symbol: str, interval: str, limit: int = 20) -> List[Candle]:
    if source == "binance":
        return fetch_binance(symbol, interval, limit)
    if source == "yahoo":
        return fetch_yahoo(symbol, interval, limit)
    raise ValueError(f"Bilinmeyen kaynak: {source}")
