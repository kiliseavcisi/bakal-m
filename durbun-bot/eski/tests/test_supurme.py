"""Likidite süpürme girişi: eşit dip/tepe süpürülür, seviyenin berisinde kapanış, seviyeye limit."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import CHOCH_YOK, POZISYONDA, RISK_BUYUK, Params, Setup, supurme_entry  # noqa: E402

M5 = 5 * 60_000
M15 = 15 * 60_000


def _c(i, o, h, l, c, adim=M5):
    return Candle(i * adim, o, h, l, c, 1.0)


def _p():
    p = Params()
    p.min_stop = 0.0
    return p


def _kurulum(up=True, sev=100.0):
    return Setup(direction="UP" if up else "DOWN", htf_step=M15, start=0, invalid=sev + (0.1 if up else -0.1),
                 height=0.1, line=sev)


def test_long_supurme_geri_alma_geri_test_girer():
    m = [_c(0, 101, 101.5, 100.5, 101), _c(1, 101, 101, 98.9, 100.3),    # süpürme + aynı mumda geri alma
         _c(2, 100.3, 101.0, 100.6, 101), _c(3, 101, 101.1, 99.95, 100.4)]  # seviyeye geri test
    s = supurme_entry(_kurulum(), m, _p(), tetik_mum=10)
    assert s.stage == POZISYONDA and s.entry == 100.0
    assert abs(s.stop - 98.9 * 0.999) < 1e-9 and s.height >= s.entry - s.stop


def test_short_ayna():
    m = [_c(0, 99, 99.5, 98.5, 99), _c(1, 99, 101.1, 99, 99.7), _c(2, 99.7, 99.4, 98.8, 99), _c(3, 99, 100.05, 98.9, 99.6)]
    s = supurme_entry(_kurulum(up=False), m, _p(), tetik_mum=10)
    assert s.stage == POZISYONDA and s.entry == 100.0 and abs(s.stop - 101.1 * 1.001) < 1e-9


def test_geri_alma_yoksa_islem_yok():
    m = [_c(0, 101, 101.5, 100.5, 101), _c(1, 101, 101, 98, 98.5)] + [_c(i, 98.5, 99.5, 97.5, 98.6) for i in range(2, 8)]
    s = supurme_entry(_kurulum(), m, _p(), tetik_mum=4)
    assert s.stage == CHOCH_YOK and s.entry is None or s.stage == CHOCH_YOK


def test_risk_kucukse_islem_yok():
    m = [_c(0, 101, 101.5, 100.5, 101), _c(1, 101, 101, 99.9, 100.2), _c(2, 100.2, 100.5, 100.1, 100.3)]
    assert supurme_entry(_kurulum(), m, _p(), tetik_mum=10).stage == RISK_BUYUK


def test_sup_tfleri_hatali_parca():
    assert ct.sup_tfleri("15m:5m, xx ,1h:15m,5m:15m,4h") == {"15m": "5m", "1h": "15m"}
    assert ct.sup_tfleri("") == {}


def test_sayi_aralik():
    assert ct.sayi("6", 12.0, 0.25, 96) == 6.0
    assert ct.sayi("abc", 12.0, 0.25, 96) == 12.0
    assert ct.sayi("500", 12.0, 0.25, 96) == 12.0


def test_varsayilan_kapali(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_SUPURME", raising=False)
    c = ct.Cfg()
    assert c.mus_sup is False and c.mus_sup_tfs == {"15m": "5m", "1h": "15m"}


def _seri(supur=False):
    lows = [102.0 + 0.5 * i for i in range(25)]             # yükselen dipler: başka pivot yok
    lows[5], lows[10] = 100.0, 100.05                       # eşit dipler (bant 99.95-100.1)
    if supur:
        lows[18] = 99.0                                     # oluşumdan sonra süpürülmüş
    return [Candle(i * M15, lo + 1, lo + 3, lo, lo + 1, 1.0) for i, lo in enumerate(lows)]


def _canli(monkeypatch, seri=None, hata=False):
    def fetch(sym, tf, n):
        if hata:
            raise TimeoutError("ağ")
        return seri
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    monkeypatch.setattr(ct, "now_ms", lambda: 26 * M15)
    return NS(cfg=NS(mus_sup=True, mus_sup_tfs={"15m": "5m"}, directions=["UP", "DOWN"]),
              st={"seen": {}, "setups": {}}, _lock=threading.Lock(), _errors=[])


def test_tarama_taze_seviye_alinir_tek_sefer(monkeypatch):
    self = _canli(monkeypatch, _seri())
    assert ct.Live._scan_supurme(self, "XUSDT") == 1
    rec = next(iter(self.st["setups"].values()))
    assert rec["tur"] == "supurme" and rec["ltf"] == "5m" and rec["setup"]["line"] == 99.95
    assert ct.Live._scan_supurme(self, "XUSDT") == 0          # aynı seviye ikinci kez açılmaz


def test_tarama_supurulmus_seviye_alinmaz(monkeypatch):
    self = _canli(monkeypatch, _seri(supur=True))
    assert ct.Live._scan_supurme(self, "XUSDT") == 0 and not self.st["setups"]


def test_tarama_veri_yoksa_kurulum_yok(monkeypatch):
    self = _canli(monkeypatch, hata=True)
    assert ct.Live._scan_supurme(self, "XUSDT") == 0 and self._errors and not self.st["setups"]


def _ct(i, o, h, l, c, tk):
    return Candle(i * M5, o, h, l, c, 1.0, tk)


def test_denge_onayi_bekler():
    m = [_ct(0, 101, 101.5, 100.5, 101, 0.5),
         _ct(1, 101, 101, 98.9, 100.3, 0.3),      # geri alma ama satıcılar baskın: onay yok
         _ct(2, 100.3, 100.8, 100.1, 100.5, 0.8),  # 3 mum oranı (0.5+0.3+0.8)/3 = 0.53 < 0.55
         _ct(3, 100.5, 100.9, 100.2, 100.6, 0.9),  # (0.3+0.8+0.9)/3 = 0.67 -> onay
         _ct(4, 100.6, 100.8, 99.95, 100.4, 0.5)]  # geri test
    s = supurme_entry(_kurulum(), m, _p(), tetik_mum=10, denge=0.55, denge_mum=3)
    assert s.extra["tetik"] == 3 * M5 and s.extra["geri_alma"] == 1 * M5 and s.stage == POZISYONDA


def test_denge_taker_yoksa_onay_yok():
    m = [_ct(0, 101, 101.5, 100.5, 101, -1)] + [_ct(i, 101, 101, 98.9, 100.3, -1) for i in range(1, 6)]
    s = supurme_entry(_kurulum(), m, _p(), tetik_mum=5, denge=0.55, denge_mum=1)
    assert s.stage == CHOCH_YOK and "tetik" not in s.extra


def test_varsayilan_denge(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_SUPURME_DENGE", raising=False)
    assert ct.Cfg().mus_sup_denge == 0.55
