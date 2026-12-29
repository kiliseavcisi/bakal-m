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
    monkeypatch.setattr(data, "_YASAK_DOSYA", [None])
    monkeypatch.setattr(data, "_SAAT", [0])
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

    def sahte(symbol, interval, limit, end=None, start=None):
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


def test_yasak_yeniden_baslatmada_surer(monkeypatch, tmp_path):
    """Katalog 51: yasağın bitişi dosyada; bot kapanıp açılınca süre bitmeden tek istek gitmez."""
    istek, yol = [], tmp_path / "canli_yasak.json"
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: istek.append(1) or Yanit(418, baslik={"Retry-After": "600"}))
    assert data.yasak_dosyasi(yol) == 0
    with pytest.raises(data.HizSiniri):
        data._get("https://fapi.binance.com/fapi/v1/klines", {"limit": 10})
    data._FREN[0] = data._YASAK[0] = 0.0                                      # program kapandı, hafıza silindi
    assert data.yasak_dosyasi(yol) > 590 and data.yasak_kalan() > 590
    with pytest.raises(data.HizSiniri):
        data._get("https://fapi.binance.com/fapi/v1/klines", {"limit": 10})
    assert len(istek) == 1
    data._FREN[0] = data._YASAK[0] = 0.0
    for bozuk in ("{yarım", "[]", '{"bitis": 1}', '{"bitis": 9999999999999}'):  # bozuk ya da geçmiş kayıt botu kilitlemez
        yol.write_text(bozuk, encoding="utf-8")
        assert data.yasak_dosyasi(yol) == 0 and data.ip_kalan() == 0


@pytest.mark.parametrize("piyasa", ["", "spot"])
def test_butun_istekler_sinirlayicidan(monkeypatch, piyasa):
    """Katalog 52: piyasa verisinin her isteği `_get` üstünden gider (yasakta hiçbiri gönderilmez)."""
    istek = []
    monkeypatch.setenv("BINANCE_PIYASA", piyasa)
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: istek.append(a))
    data.ip_bekle(1000)
    for f in (data.saat_esitle, data.binance_universe, data.binance_ticks, lambda: data.son_fiyat("A"), lambda: data.fetch_beri("A", "1h", 0),
              lambda: data.fetch_artimli("A", "1h", 50), lambda: data.fetch_binance("A", "1h")):
        with pytest.raises(data.HizSiniri):
            f()
    assert istek == []


def test_saat_farki(monkeypatch):
    """Katalog 63: bilgisayarın saati 10 dakika ileriyse açık mum kapanmış sayılmaz."""
    t = 1_700_000_000.0
    monkeypatch.setattr(data.time, "time", lambda: t + 600)
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: Yanit(200, {"serverTime": int(t * 1000)}))
    assert data.saat_esitle() == -600_000 and data._now_ms() == int(t * 1000)
    acik = Candle(int(t * 1000) - 3_300_000, 1, 1, 1, 1)                      # 5 dakika sonra kapanacak
    assert data._only_closed([acik], "1h") == []


def _borsa(monkeypatch, simdi, adim):
    """Binance gibi davranan klines: startTime ya da son `limit` mum; açık mum dahil."""
    cagri = []

    def get(url, params, **k):
        son = simdi[0] // adim
        bas = -(-params["startTime"] // adim) if "startTime" in params else son - params["limit"] + 1
        cagri.append(params["limit"])
        return Yanit(200, [[i * adim, 1, 2, 0.5, 1.5, 10] for i in range(max(0, bas), min(son + 1, bas + params["limit"]))])
    monkeypatch.setattr(data.requests, "get", get)
    monkeypatch.setattr(data, "_now_ms", lambda: simdi[0])
    return cagri


def test_uzun_gecmis_parcali(monkeypatch):
    """Katalog 57: 1000'den uzun geçmiş parça parça gelir, sonra yalnız yeni mumlar istenir."""
    adim = 3_600_000
    simdi = [5000 * adim + 5]
    cagri = _borsa(monkeypatch, simdi, adim)
    a = data.fetch_artimli("X", "1h", 3000)
    assert [c.time // adim for c in a] == list(range(2000, 5000)) and cagri == [1000] * 3
    simdi[0] += adim
    a = data.fetch_artimli("X", "1h", 3000)
    assert [c.time // adim for c in a] == list(range(2001, 5001)) and cagri[3:] == [99]


def test_uzun_aradan_sonra_takip(monkeypatch):
    """Katalog 58: bot 13 gün kapalı kaldıysa aradaki bütün 15m mumlar gelir."""
    adim = 900_000
    simdi = [5000 * adim + 5]
    _borsa(monkeypatch, simdi, adim)
    a = data.fetch_beri("X", "15m", (5000 - 1300) * adim)
    assert [c.time // adim for c in a] == list(range(3700, 5000))


def test_haftalik_mum_pazartesi_yenilenir(monkeypatch):
    """Katalog 64: haftalık mum pazartesi kapanır; hafızadaki liste perşembeyi beklemeden yenilenir."""
    hafta, pzt = 604_800_000, 4 * 86_400_000
    simdi, cagri = [100 * hafta + pzt - 1000], []

    def sahte(symbol, interval, limit, end=None, start=None):
        cagri.append(limit)
        son = (simdi[0] - pzt) // hafta
        return [Candle(i * hafta + pzt, 1, 2, 0.5, 1.5, 10) for i in range(son - limit, son)]
    monkeypatch.setattr(data, "fetch_binance", sahte)
    monkeypatch.setattr(data, "_now_ms", lambda: simdi[0])
    a = data.fetch_artimli("X", "1w", 50)
    assert data.fetch_artimli("X", "1w", 50) == a and cagri == [50]
    simdi[0] += 2000                                                          # pazartesi 00:00 geçti
    assert data.fetch_artimli("X", "1w", 50)[-1].time == a[-1].time + hafta


def test_saat_degisince_yeniden_olculur(monkeypatch):
    """Katalog 63: Windows saati düzeltirse eski fark kullanılmaz; saat geri alınınca bekleme süreleri uzamaz."""
    duvar, mono, sunucu, olcum = [1000.0], [50.0], [1000.0], []
    monkeypatch.setattr(data.time, "time", lambda: duvar[0])
    monkeypatch.setattr(data.time, "monotonic", lambda: mono[0])
    monkeypatch.setattr(data, "_SAAT_KONTROL", [0.0, None])
    kopuk = [False]

    def get(*a, **k):
        olcum.append(1)
        if kopuk[0]:
            raise data.requests.ConnectionError("koptu")
        return Yanit(200, {"serverTime": int(sunucu[0] * 1000)})
    monkeypatch.setattr(data.requests, "get", get)

    def ilerle(sn, kayma=0.0):
        mono[0] += sn
        sunucu[0] += sn
        duvar[0] += sn + kayma
    data.saat_kontrol()
    ilerle(60)
    data.saat_kontrol()
    assert len(olcum) == 1                                                   # her tur sorulmaz
    ilerle(3600)
    data.saat_kontrol()
    assert len(olcum) == 2                                                   # saatte bir
    data._butce(5)
    data._YASAK[0] = duvar[0] + 80
    ilerle(60, -10_000)
    kopuk[0] = True
    with pytest.raises(data.requests.ConnectionError):
        data.saat_kontrol()
    assert 10 < data.yasak_kalan() < 30
    kopuk[0] = False
    data.saat_kontrol()                                                      # ölçülemeyen fark sonraki turda ölçülür
    assert data._now_ms() == int(sunucu[0] * 1000) and 10 < data.yasak_kalan() < 30
    monkeypatch.setattr(data.time, "sleep", lambda s: pytest.fail(f"{s} sn bekledi"))
    monkeypatch.setenv("BINANCE_AGIRLIK_DK", "6")
    data._GECMIS[:] = [(duvar[0] + 9000, 5)]                                 # saat geri alınmadan önceki kayıt
    data._butce(5)
