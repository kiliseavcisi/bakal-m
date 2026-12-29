"""Güçlü 4h mumu girişi (ALGORITMA.md G1-G8, katalog 50-59)."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import (GERI_TEST_BEKLENIYOR, GERI_TEST_YOK, POZISYONDA, RISK_BUYUK, STOP, Params, Setup,  # noqa: E402
                      ema_trend, guclu_entry, guclu_mum)

H4 = 4 * 3_600_000
M5 = 5 * 60_000


def _seri(n=80, guclu=True, yon=1, hacim=10.0):
    """n mum, düzenli trend (her mum %0.2), son mum güçlü (gövde ~10x, hacim 10x, 20 mum kırılımı)."""
    c, fiyat = [], 100.0
    for i in range(n - 1):
        o = fiyat
        fiyat = fiyat * (1 + 0.002 * yon)
        c.append(Candle(i * H4, o, max(o, fiyat) * 1.001, min(o, fiyat) * 0.999, fiyat, 1.0))
    o = fiyat
    k = o * (1 + (0.02 if guclu else 0.002) * yon)
    c.append(Candle((n - 1) * H4, o, max(o, k) * 1.001, min(o, k) * 0.999, k, hacim if guclu else 1.0))
    return c


def test_guclu_mum_long_short_ve_zayif():
    assert guclu_mum(_seri(), 79) == "UP"
    assert guclu_mum(_seri(yon=-1), 79) == "DOWN"
    assert guclu_mum(_seri(guclu=False), 79) is None
    assert guclu_mum(_seri(hacim=2.0), 79) is None            # hacim 3x değil


def test_az_veri_sinyal_yok():
    assert guclu_mum(_seri(), 10) is None                     # < 21 mum
    assert ema_trend([1.0] * 30) is None                      # < 61 kapanış
    duz = [Candle(i * H4, 1, 1, 1, 1, 0.0) for i in range(30)]
    assert guclu_mum(duz, 25) is None                         # ortalama gövde/hacim 0


def test_ema_trend_yon():
    assert ema_trend([100 * 1.002 ** i for i in range(80)]) == 1
    assert ema_trend([100 * 0.998 ** i for i in range(80)]) == -1
    assert ema_trend([100.0] * 80) == 0


def _p():
    p = Params()
    p.max_risk = 0.12
    return p


def _kur(up=True, giris=100.0, stop=98.0, start=0):
    return Setup(direction="UP" if up else "DOWN", htf_step=H4, start=start, invalid=stop, height=4.0, line=giris)


def _m(*hl, t0=0):
    return [Candle(t0 + i * M5, (h + l) / 2, h, l, (h + l) / 2, 1.0) for i, (h, l) in enumerate(hl)]


def test_limit_dolar():
    s = guclu_entry(_kur(), _m((101, 100.5), (100.8, 99.9)), _p())
    assert s.stage == POZISYONDA and s.entry == 100.0 and s.stop == 98.0 and s.H == 100.0


def test_short_ayna():
    s = guclu_entry(_kur(up=False, stop=102.0), _m((99.5, 99), (100.1, 99.2)), _p())
    assert s.stage == POZISYONDA and s.entry == 100.0


def test_kacarsa_iptal():
    s = guclu_entry(_kur(), _m((101, 100.5), (102.1, 101)), _p())     # dolmadan 1R (2.0) kaçtı
    assert s.stage == GERI_TEST_YOK and s.extra["iptal_neden"] == "kacti"


def test_sure_dolarsa_iptal():
    s = guclu_entry(_kur(), _m(*[(101, 100.5)] * 6), _p(), test_mum=4)
    assert s.stage == GERI_TEST_YOK and s.extra["iptal_neden"] == "sure"


def test_bekliyor():
    assert guclu_entry(_kur(), _m((101, 100.5)), _p()).stage == GERI_TEST_BEKLENIYOR


def test_dolum_mumunda_stop():
    s = guclu_entry(_kur(), _m((101, 100.5), (100.5, 97.5)), _p())
    assert s.stage == STOP


def test_risk_buyukse_islem_yok():
    assert guclu_entry(_kur(stop=85.0), _m((101, 100.5)), _p()).stage == RISK_BUYUK
    assert guclu_entry(_kur(stop=100.5), _m((101, 100.5)), _p()).stage == RISK_BUYUK   # ters stop


def test_veri_kapsamazsa_iptal():
    s = guclu_entry(_kur(start=0), _m((101, 100.5), t0=10 * M5), _p())
    assert s.stage == GERI_TEST_YOK and s.extra["iptal_neden"] == "veri"


def test_ayar_varsayilan(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_GUCLU", raising=False)
    monkeypatch.setenv("MUSTAFA_GUCLU_GOVDE", "abc")
    monkeypatch.setenv("MUSTAFA_GUCLU_HACIM", "99")
    c = ct.Cfg()
    assert c.mus_guclu is False and c.mus_guclu_govde == 2.0 and c.mus_guclu_hacim == 3.0


# ---------------------------------------------------------------- tarayıcı
def _canli(monkeypatch, coin, btc, simdi=None, hata=False):
    def fetch(sym, tf, n):
        if hata:
            raise TimeoutError("ağ")
        return btc if sym == "BTCUSDT" else coin
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    monkeypatch.setattr(ct, "now_ms", lambda: simdi if simdi is not None else len(coin) * H4 + 60_000)
    return NS(cfg=NS(mus_guclu=True, mus_guclu_govde=2.0, mus_guclu_hacim=3.0, directions=["UP", "DOWN"]),
              st={"seen": {}, "setups": {}}, _lock=threading.Lock(), _errors=[])


def test_tarama_tek_sefer(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(guclu=False))
    assert ct.Live._scan_guclu(self, "XUSDT") == 1
    rec = next(iter(self.st["setups"].values()))
    x = _seri()[-1]
    assert rec["tur"] == "guclu" and rec["ltf"] == "5m"
    assert rec["setup"]["line"] == (x.high + x.low) / 2 and abs(rec["setup"]["invalid"] - x.low * 0.999) < 1e-9
    assert rec["setup"]["start"] == x.time + H4
    assert ct.Live._scan_guclu(self, "XUSDT") == 0            # aynı mum ikinci kez açılmaz


def test_btc_ters_kurulum_yok(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(guclu=False, yon=-1))
    assert ct.Live._scan_guclu(self, "XUSDT") == 0 and not self.st["setups"]
    self = _canli(monkeypatch, _seri(), [])                   # BTC verisi yok
    assert ct.Live._scan_guclu(self, "XUSDT") == 0 and not self.st["setups"]


def test_tarama_veri_yoksa_kurulum_yok(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(), hata=True)
    assert ct.Live._scan_guclu(self, "XUSDT") == 0 and self._errors and not self.st["setups"]


def test_kapanmamis_mum_sayilmaz(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(guclu=False), simdi=79 * H4 + 60_000)   # son mum henüz açık
    assert ct.Live._scan_guclu(self, "XUSDT") == 0


def test_eski_mum_alinmaz(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(guclu=False), simdi=80 * H4 + 13 * 3_600_000)
    assert ct.Live._scan_guclu(self, "XUSDT") == 0


def test_kapaliyken_tarama_yok(monkeypatch):
    self = _canli(monkeypatch, _seri(), _seri(guclu=False))
    self.cfg.mus_guclu = False
    assert ct.Live._scan_guclu(self, "XUSDT") == 0


def test_etiket():
    assert ct.label({"tur": "guclu"}) == "güçlü 4h mumu"
