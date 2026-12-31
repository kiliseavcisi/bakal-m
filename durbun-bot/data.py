"""Mum verisi kaynakları: Binance (kripto) ve Yahoo Finance (BIST vb.)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import List

import requests

from pattern import Candle

def _base() -> str:
    return os.getenv("BINANCE_BASE", "https://api.binance.com").rstrip("/")


def _fbase() -> str:
    return os.getenv("BINANCE_FUTURES_BASE", "https://fapi.binance.com").rstrip("/")


# Sinyaller vadeli (.P) paritelere göre yazılır; veri de vadeliden alınır.
# Vadeli API'ye ulaşılamazsa spota GEÇİLMEZ (borsadaki pozisyon vadelidir): hata verilir, o tur işlem olmaz.
# Spot veri yalnız elle, BINANCE_PIYASA=spot ile kullanılır.


def piyasa() -> str:
    """Her çağrıda okunur: .env, bu modülden sonra yüklenir."""
    return "spot" if os.getenv("BINANCE_PIYASA", "").strip().lower() == "spot" else "futures"


import threading
_KILIT = threading.Lock()
_FREN = [0.0]  # bu zamana kadar yeni istek gönderme (Binance ağırlık sınırına yaklaşınca)


class HizSiniri(RuntimeError):
    """Binance hız sınırı / IP yasağı süresince istek gönderilmiyor (yasak uzamasın diye)."""


_YASAK = [0.0]  # 429/418 alındı: bu zamana kadar cüzdan dahil bu IP'den hiç istek yok
_YASAK_DOSYA: list = [None]  # yasağın bitişi burada saklanır: bot kapanıp açılınca da beklenir (katalog 51)


def yasak_dosyasi(yol: Path) -> float:
    """Yasak dosyasını tanıt ve oku; süren yasak varsa kalan saniyesi döner."""
    _YASAK_DOSYA[0] = Path(yol)
    try:
        t = float(json.loads(Path(yol).read_text(encoding="utf-8"))["bitis"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0
    if not 0 < t - time.time() < 4 * 86_400:      # Binance yasağı en çok 3 gün sürer; ötesi bozuk kayıttır
        return 0.0
    with _KILIT:
        _FREN[0], _YASAK[0] = max(_FREN[0], t), max(_YASAK[0], t)
    return t - time.time()


def ip_bekle(sn: float, neden: str = "", yasak: bool = False) -> None:
    """Aynı IP'den (veri + cüzdan) sn saniye hiç istek gönderme. 429'dan sonra istek atmaya devam eden IP'ye
    Binance 418 (IP yasağı) verir ve her ihlalde yasağı uzatır (2 dk -> 3 gün); bu yüzden tüm iş parçacıkları durur."""
    import logging
    with _KILIT:
        once = _FREN[0]
        _FREN[0] = max(_FREN[0], time.time() + sn)
        if yasak:
            _YASAK[0] = max(_YASAK[0], time.time() + sn)
        yeni, bitis = _FREN[0] > once + 1, _YASAK[0]
    if yasak and _YASAK_DOSYA[0]:
        try:
            _YASAK_DOSYA[0].write_text(json.dumps({"bitis": bitis}), encoding="utf-8")
        except OSError as e:
            logging.getLogger("data").warning("Yasak süresi dosyaya yazılamadı: %s", e)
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
            _GECMIS[:] = [x for x in _GECMIS if t - 60 <= x[0] <= t]      # saat geri alındıysa eski kayıt bekletmesin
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


def _kaynak(f_fut, f_spot):
    return f_fut() if piyasa() == "futures" else f_spot()


STABLES = {"RLUSD", "U", "USDC", "FDUSD", "TUSD", "BUSD", "USDP", "DAI", "EUR", "EURI", "AEUR",
           "USDE", "XUSD", "USD1", "BFUSD", "PAXG", "WBTC", "WBETH"}

# Hisse/endeks token'ları (Binance TradFi vadelileri ve spottaki ...B hisse token'ları). HISSE_HARIC=1 (varsayılan)
# ile taranmaz: 2-5 Aralık tekrar oynatmasında bu coinlerdeki işlemler kripto kurulumlarından kötüydü.
HISSELER = {"NVDA", "TSLA", "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "NFLX", "AMD", "INTC", "PLTR", "MSTR",
            "COIN", "HOOD", "CRCL", "SPY", "QQQ", "TQQQ", "SQQQ", "SOXL", "SOXS", "BMNR", "SNDK", "NBIS", "CRWV",
            "CBRS", "CYPH", "LITE", "SNXX", "IBM", "ORCL", "AVGO", "TSM", "MU", "BABA", "UBER", "DIS", "JPM",
            "GME", "AMC", "ARM", "SMCI", "RDDT", "IWM", "GLXY", "SBET", "BTGO", "QCOM", "ASML", "CRM",
            "SPCX", "SKHY", "IREN", "USAR", "KORU", "BNC"}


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
    "1m": 60_000, "5m": 300_000, "10m": 600_000, "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000, "3d": 259_200_000,
    "1w": 604_800_000,
    # Binance'te olmayanlar: sade.birlestir temel mumlardan toplar
    **{f"{m}m": m * 60_000 for m in range(20, 240, 5) if m not in (30, 60, 120, 180)},
    **{f"{h}h": h * 3_600_000 for h in (3, 5, 7, *range(9, 12), *range(13, 24), *range(25, 31), 32, 33, 34, *range(36, 48, 2), *range(52, 72, 4))},
    **{f"{g}d": g * 86_400_000 for g in (2, 4, 5, 6, *range(8, 14))}, "2w": 1_209_600_000,
}

# Yahoo'nun interval adları
YF_INTERVAL = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
               "1h": "60m", "1d": "1d", "1w": "1wk"}
YF_PERIOD = {"1m": "5d", "5m": "5d", "15m": "1mo", "30m": "1mo",
             "1h": "3mo", "1d": "1y", "1w": "5y"}


_SAAT = [0]  # Binance saati - bu bilgisayarın saati (ms)


def saat_esitle() -> int:
    """Bilgisayarın saati yanlışsa kapanmamış mum kapanmış sanılır (katalog 63): fark ölçülür, hep eklenir."""
    t0 = time.time()
    r = _kaynak(lambda: _get(f"{_fbase()}/fapi/v1/time"), lambda: _get(f"{_base()}/api/v3/time"))
    _SAAT[0] = int(r["serverTime"] - (t0 + time.time()) * 500)
    return _SAAT[0]


_SAAT_KONTROL = [0.0, None]      # son ölçüm (monotonic), o andaki time() - monotonic()


def saat_kontrol() -> None:
    """Farkı saatte bir ve bilgisayarın saati değiştiği anda yeniden ölçer (Windows saati düzeltince eski fark yanlış olur)."""
    mono, fark = time.monotonic(), time.time() - time.monotonic()
    kayma = 0.0 if _SAAT_KONTROL[1] is None else fark - _SAAT_KONTROL[1]
    if _SAAT_KONTROL[1] is not None and abs(kayma) <= 2 and mono - _SAAT_KONTROL[0] < 3600:
        return
    if kayma < -2:                   # saat geri alındı: bekleme süreleri de aynı kadar geri
        with _KILIT:
            _FREN[0], _YASAK[0] = _FREN[0] + kayma, _YASAK[0] + kayma
        _SAAT_KONTROL[1] = fark
        _SAAT_KONTROL[0] = -1e9      # ölçüm başarısız olursa sonraki turda yeniden denenir
    saat_esitle()
    _SAAT_KONTROL[:] = [mono, fark]


def _now_ms() -> int:
    return int(time.time() * 1000) + _SAAT[0]


def _only_closed(candles: List[Candle], interval: str) -> List[Candle]:
    """Henüz kapanmamış son mumu at."""
    step = INTERVAL_MS[interval]
    now = _now_ms()
    return [c for c in candles if c.time + step <= now]


def binance_universe(quote: str = "USDT", top_n: int = 100) -> List[str]:
    """İşlem gören QUOTE paritelerini 24s hacme göre sırala, ilk top_n'i al
    (vadelide: süresiz USDT kontratları)."""
    return _kaynak(lambda: _universe_fut(quote, top_n), lambda: _universe_spot(quote, top_n))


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
    info = _get(f"{_base()}/api/v3/exchangeInfo", {"permissions": "SPOT"}, timeout=30)
    ok = set()
    for s in info["symbols"]:
        base = s["baseAsset"]
        if (s["status"] == "TRADING" and s["quoteAsset"] == quote
                and base not in STABLES
                and not base.endswith(("UP", "DOWN", "BULL", "BEAR")) and not hisse_mi(base)):
            ok.add(s["symbol"])
    tickers = _get(f"{_base()}/api/v3/ticker/24hr", timeout=30)
    vols = sorted(((float(t["quoteVolume"]), t["symbol"]) for t in tickers
                   if t["symbol"] in ok), reverse=True)
    return [s for _, s in vols[:top_n]]


def binance_ticks() -> dict:
    """Her parite için en küçük fiyat adımı (PRICE_FILTER tickSize)."""
    info = _kaynak(lambda: _get(f"{_fbase()}/fapi/v1/exchangeInfo", timeout=30),
                        lambda: _get(f"{_base()}/api/v3/exchangeInfo", timeout=30))
    out = {}
    for s in info.get("symbols", []):
        for f in s.get("filters", []):
            if f.get("filterType") == "PRICE_FILTER" and float(f.get("tickSize", 0)) > 0:
                out[s["symbol"]] = float(f["tickSize"])
    return out


def fetch_binance(symbol: str, interval: str, limit: int = 20, end: int | None = None, start: int | None = None) -> List[Candle]:
    params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
    if end is not None:
        params["endTime"] = int(end)  # bu zamana kadar açılmış son `limit` mum
    if start is not None:
        params["startTime"] = int(start)  # bu zamandan başlayan ilk `limit` mum
    rows = _kaynak(lambda: _get(f"{_fbase()}/fapi/v1/klines", params),
                        lambda: _get(f"{_base()}/api/v3/klines", params))
    candles = [
        Candle(int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]),
               float(k[9]) if len(k) > 9 else -1.0)
        for k in rows
    ]
    return _only_closed(candles, interval)


def fetch_beri(symbol: str, interval: str, bas: int) -> List[Candle]:
    """`bas` anından bugüne kapanmış bütün mumlar, 1000'erlik parçalarla (katalog 57, 58)."""
    step, out = INTERVAL_MS[interval], []
    while bas < _now_ms():
        m = fetch_binance(symbol, interval, min(1000, int((_now_ms() - bas) // step) + 2), start=bas)
        out += m
        if not m or m[-1].time + 2 * step > _now_ms():
            break
        bas = m[-1].time + step
    return out


def son_fiyat(symbol: str) -> float:
    """Anlık son işlem fiyatı."""
    p = {"symbol": symbol.upper()}
    return float(_kaynak(lambda: _get(f"{_fbase()}/fapi/v1/ticker/price", p), lambda: _get(f"{_base()}/api/v3/ticker/price", p))["price"])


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


def fetch_artimli(symbol: str, interval: str, limit: int, taze: int | None = None) -> List[Candle]:
    """Kapanmış son `limit` mum, hafızadan: yeni mum kapanmadıysa istek yok, kapandıysa yalnız son 99 mum (ağırlık 1)
    çekilip eklenir; boşluk ya da eksik varsa baştan çekilir. `taze`: bu ana kadar kapanmış mumlar yetiyorsa istek yok."""
    step, k = INTERVAL_MS[interval], (symbol.upper(), interval)
    with _MUM_KILIT:
        eski, adet = _MUM_OB.get(k, ([], 0))      # (mumlar, kaç mum istenmişti)
    if eski and limit <= adet:
        if _now_ms() < eski[-1].time + 2 * step or (taze is not None and eski[-1].time + step >= taze):    # son mumdan sonra kapanan yok (haftalık mum pazartesi kapanır)
            return eski[-limit:]
        if (_now_ms() - eski[-1].time) // step < 95:
            yeni = fetch_binance(symbol, interval, 99)
            if yeni and yeni[0].time <= eski[-1].time + step:
                m = ([c for c in eski if c.time < yeni[0].time] + yeni)[-adet:]
                with _MUM_KILIT:
                    _MUM_OB[k] = (m, adet)
                return m[-limit:]
    adet = max(limit, adet)
    m = fetch_beri(symbol, interval, _now_ms() - (adet + 1) * step) if adet > 1000 else fetch_binance(symbol, interval, adet)
    with _MUM_KILIT:
        _MUM_OB[k] = (m, adet)
    return m[-limit:]


def unut(kalan: set) -> None:
    """Katalog 137: listede olmayan coinlerin mumlarını bellekten sil."""
    with _MUM_KILIT:
        for k in [k for k in _MUM_OB if k[0] not in kalan]:
            del _MUM_OB[k]


def fetch(source: str, symbol: str, interval: str, limit: int = 20) -> List[Candle]:
    if source == "binance":
        return fetch_binance(symbol, interval, limit)
    if source == "yahoo":
        return fetch_yahoo(symbol, interval, limit)
    raise ValueError(f"Bilinmeyen kaynak: {source}")
