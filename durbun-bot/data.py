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


class HizSiniri(RuntimeError):
    """Binance hız sınırı / IP yasağı süresince istek gönderilmiyor (yasak uzamasın diye)."""


_YASAK = [0.0]  # 429/418 alındı: bu zamana kadar cüzdan dahil bu IP'den hiç istek yok


def ip_bekle(sn: float, neden: str = "", yasak: bool = False) -> None:
    """Aynı IP'den (veri + cüzdan) sn saniye hiç istek gönderme. 429'dan sonra istek atmaya devam eden IP'ye
    Binance 418 (IP yasağı) verir ve her ihlalde yasağı uzatır (2 dk -> 3 gün); bu yüzden tüm iş parçacıkları durur."""
    import logging
    with _KILIT:
        once = _FREN[0]
        _FREN[0] = max(_FREN[0], time.time() + sn)
        if yasak:
            _YASAK[0] = max(_YASAK[0], time.time() + sn)
        yeni = _FREN[0] > once + 1
    if yeni and neden:
        logging.getLogger("data").warning("Binance hız sınırı (%s): %d sn hiç istek gönderilmeyecek", neden, int(sn))


def yasak_kalan() -> float:
    """429/418 sonrası bekleme (cüzdan da uyar); normal dakikalık yavaşlama buna dahil değil."""
    with _KILIT:
        return max(0.0, _YASAK[0] - time.time())


def ip_kalan() -> float:
    """Hız sınırı beklemesinin kalan süresi (sn); 0 = istek gönderilebilir."""
    with _KILIT:
        return max(0.0, _FREN[0] - time.time())


_GECMIS: list = []  # (zaman, ağırlık): son 60 sn'de gönderilen isteklerin tahmini ağırlığı


def _agirlik(url: str, params: dict | None) -> int:
    """Binance istek ağırlığı (vadeli tablosu; spot klines 2, yine de vadeli gibi sayılır = güvenli taraf)."""
    if "klines" in url:
        n = int((params or {}).get("limit", 500))
        return 1 if n < 100 else 2 if n < 500 else 5 if n <= 1000 else 10
    if "ticker/24hr" in url:
        return 1 if params and params.get("symbol") else 40
    if "exchangeInfo" in url:
        return 10 if "api/v3" in url else 1
    return 2


def _butce(w: int) -> None:
    """Botun kendi dakikalık ağırlık bütçesi (BINANCE_AGIRLIK_DK, varsayılan 1200 = vadeli sınırının yarısı):
    Binance'in başlığına güvenmeden, paralel istekler sınırı aşmadan önce beklenir."""
    sinir = int(os.getenv("BINANCE_AGIRLIK_DK", "1200"))
    while True:
        with _KILIT:
            t = time.time()
            while _GECMIS and _GECMIS[0][0] < t - 60:
                _GECMIS.pop(0)
            top = sum(x[1] for x in _GECMIS)
            if top + w <= sinir or not _GECMIS:
                _GECMIS.append((t, w))
                return
            bekle = _GECMIS[0][0] + 60.05 - t
        time.sleep(max(0.05, bekle))


def _get(url: str, params: dict | None = None, timeout: int = 15):
    """İstek + Binance hız sınırı: kullanılan dakikalık ağırlık (X-MBX-USED-WEIGHT-1M) sınıra yaklaşınca
    bir sonraki dakikaya kadar beklenir. 429/418 gelirse Retry-After süresince HİÇBİR iş parçacığı istek atmaz
    (yasak uzamasın); bekleme 90 sn'den uzunsa beklenmez, HizSiniri hatası verilir (o tur atlanır)."""
    for deneme in range(3):
        bekle = ip_kalan()
        if bekle > 90:
            raise HizSiniri(f"Binance hız sınırı: {int(bekle)} sn daha istek gönderilmiyor")
        if bekle > 0:
            time.sleep(bekle)
        _butce(_agirlik(url, params))
        r = requests.get(url, params=params, timeout=timeout)
        kullanilan = int(r.headers.get("X-MBX-USED-WEIGHT-1M", "0") or 0)
        sinir = 1500 if "fapi" in url else 4000  # vadeli 2400/dk, spot 6000/dk (paralel istekler için geniş pay)
        if kullanilan >= sinir:
            ip_bekle(61 - time.time() % 60)
        if r.status_code in (429, 418):
            try:
                sn = float(r.headers.get("Retry-After") or 0)
            except ValueError:
                sn = 0
            sn = sn or (300 if r.status_code == 418 else 60)
            ip_bekle(sn, f"HTTP {r.status_code}" + (" IP yasağı" if r.status_code == 418 else ""), yasak=True)
            if sn > 90 or deneme == 2:
                raise HizSiniri(f"Binance HTTP {r.status_code}: {int(sn)} sn bekleniyor")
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

STABLES = {"RLUSD", "U", "USDC", "FDUSD", "TUSD", "BUSD", "USDP", "DAI", "EUR", "EURI", "AEUR",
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


def son_fiyat(symbol: str) -> float:
    """Anlık son işlem fiyatı."""
    p = {"symbol": symbol.upper()}
    return float(_vadeli_dene(lambda: _get(f"{_fbase()}/fapi/v1/ticker/price", p), lambda: _get(f"{_base()}/api/v3/ticker/price", p))["price"])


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


_MUM_OB: dict = {}
_MUM_KILIT = threading.Lock()


def fetch_artimli(symbol: str, interval: str, limit: int) -> List[Candle]:
    """Kapanmış son `limit` mum, hafızadan: aynı mum aralığında tekrar istek yok; yeni mum kapandıysa sadece son
    99 mum (ağırlık 1) çekilip eklenir; boşluk / eksik varsa tam çekilir. Taramada 200 coin x 8 zaman dilimi
    ve kurulum takibinde 1000 mumluk istekler her 15 dk'da baştan çekiliyordu (dakikalık sınıra yaklaşıyordu)."""
    step = INTERVAL_MS[interval]
    k = (symbol.upper(), interval)
    kova = _now_ms() // step
    with _MUM_KILIT:
        eski = _MUM_OB.get(k)                     # (mum aralığı, mumlar, kaç mum tutuluyor)
    if eski and limit <= eski[2] and eski[1]:
        if eski[0] == kova:
            return eski[1][-limit:]
        if (_now_ms() - eski[1][-1].time) // step < 95:
            yeni = fetch_binance(symbol, interval, 99)
            if yeni and yeni[0].time <= eski[1][-1].time + step:
                m = ([c for c in eski[1] if c.time < yeni[0].time] + yeni)[-eski[2]:]
                with _MUM_KILIT:
                    _MUM_OB[k] = (kova, m, eski[2])
                return m[-limit:]
    adet = min(1000, max(limit, eski[2] if eski else 0))
    m = fetch_binance(symbol, interval, adet)
    with _MUM_KILIT:
        _MUM_OB[k] = (kova, m, adet)
    return m[-limit:]


def fetch(source: str, symbol: str, interval: str, limit: int = 20) -> List[Candle]:
    if source == "binance":
        return fetch_binance(symbol, interval, limit)
    if source == "yahoo":
        return fetch_yahoo(symbol, interval, limit)
    raise ValueError(f"Bilinmeyen kaynak: {source}")
