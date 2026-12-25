import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data  # noqa: E402
from pattern import Candle  # noqa: E402


class Yanit:
    def __init__(self, kod=200, govde=None, baslik=None):
        self.status_code, self._g, self.headers = kod, govde if govde is not None else [], baslik or {}

    def json(self):
        return self._g

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"{self.status_code}", response=self)


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    data._FREN[0] = data._YASAK[0] = 0.0
    data._GECMIS.clear()
    data._MUM_OB.clear()
    yield
    data._FREN[0] = data._YASAK[0] = 0.0
    data._GECMIS.clear()
    data._MUM_OB.clear()


def test_418_ip_yasagi_tum_istekleri_durdurur(monkeypatch):
    istek = []
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: istek.append(1) or Yanit(418, baslik={"Retry-After": "600"}))
    with pytest.raises(data.HizSiniri):
        data._get("https://fapi.binance.com/fapi/v1/klines", {"limit": 10})
    assert len(istek) == 1                       # yasaklıyken tekrar denenmedi
    assert data.yasak_kalan() > 590 and data.ip_kalan() > 590
    with pytest.raises(data.HizSiniri):          # sonraki istek hiç gönderilmez
        data._get("https://fapi.binance.com/fapi/v1/klines", {"limit": 10})
    assert len(istek) == 1


def test_429_kisa_bekleme_sonra_devam(monkeypatch):
    yanitlar = [Yanit(429, baslik={"Retry-After": "2"}), Yanit(200, [1])]
    uyku = []
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: yanitlar.pop(0))
    monkeypatch.setattr(data.time, "sleep", lambda s: uyku.append(s))
    assert data._get("https://fapi.binance.com/fapi/v1/time") == [1]
    assert uyku and 0 < uyku[0] <= 2.1


def test_agirlik_butcesi(monkeypatch):
    saat = [1000.0]
    monkeypatch.setattr(data.time, "time", lambda: saat[0])
    monkeypatch.setattr(data.time, "sleep", lambda s: saat.__setitem__(0, saat[0] + s))
    monkeypatch.setenv("BINANCE_AGIRLIK_DK", "20")
    for _ in range(4):
        data._butce(5)                           # 20 ağırlık: beklemeden
    assert saat[0] == 1000.0
    data._butce(5)                               # 21.: bir dakika dolana kadar bekler
    assert saat[0] >= 1060.0
    assert data._agirlik("https://fapi.binance.com/fapi/v1/klines", {"limit": 1000}) == 5
    assert data._agirlik("https://fapi.binance.com/fapi/v1/klines", {"limit": 99}) == 1


def test_mum_onbellegi_artimli(monkeypatch):
    adim = 900_000
    simdi = [100 * adim + 5]
    cagri = []

    def sahte(symbol, interval, limit, end=None):
        cagri.append(limit)
        son = simdi[0] // adim                   # açık mum hariç
        return [Candle(i * adim, 1, 2, 0.5, 1.5, 10) for i in range(max(0, son - limit), son)]
    monkeypatch.setattr(data, "fetch_binance", sahte)
    monkeypatch.setattr(data, "_now_ms", lambda: simdi[0])
    a = data.fetch_artimli("XUSDT", "15m", 50)
    assert cagri == [50] and len(a) == 50 and a[-1].time == 99 * adim
    data.fetch_artimli("XUSDT", "15m", 50)
    assert cagri == [50]                         # aynı mum aralığı: istek yok
    simdi[0] += adim                             # yeni mum kapandı
    b = data.fetch_artimli("XUSDT", "15m", 50)
    assert cagri == [50, 99] and b[-1].time == 100 * adim and len(b) == 50
    assert [c.time for c in b] == [i * adim for i in range(51, 101)]   # boşluksuz, sıralı
    data.fetch_artimli("XUSDT", "15m", 200)      # daha uzun istenirse tam çekilir
    assert cagri[-1] == 200


def test_spota_gecmez(monkeypatch):
    """Katalog 38: kopma ne kadar sürerse sürsün veri vadeliden istenir, kopma bitince de vadeliden gelir."""
    adres, kopuk = [], [True]

    def get(url, **k):
        adres.append(url)
        if kopuk[0]:
            raise data.requests.ConnectionError("koptu")
        return Yanit(200, {"price": "5"})
    monkeypatch.setattr(data.requests, "get", get)
    for _ in range(20):
        with pytest.raises(data.requests.ConnectionError):
            data.son_fiyat("1000PEPEUSDT")
    kopuk[0] = False
    assert data.son_fiyat("1000PEPEUSDT") == 5.0
    assert all("fapi" in u for u in adres) and data.piyasa() == "futures"


def test_spot_ayari(monkeypatch):
    """Ayar, modül yüklendikten sonra gelen .env değerinden okunur (exe'de yakalandı: hiç çalışmıyordu)."""
    adres = []
    monkeypatch.setattr(data.requests, "get", lambda url, **k: adres.append(url) or Yanit(200, {"price": "5"}))
    monkeypatch.setenv("BINANCE_PIYASA", "spot")
    data.son_fiyat("BTCUSDT")
    monkeypatch.setenv("BINANCE_PIYASA", "")
    data.son_fiyat("BTCUSDT")
    assert "api/v3" in adres[0] and "fapi" in adres[1]
