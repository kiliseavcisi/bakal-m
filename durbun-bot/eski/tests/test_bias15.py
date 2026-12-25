"""Bias = 15m piyasa yapısı (Mustafa'nın yönü): son kırılan pivot yönünde işlem."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle, yapi_yonu  # noqa: E402

M = 15 * 60_000


def _seri(fiyatlar):
    return [Candle(i * M, p, p + 0.2, p - 0.2, p) for i, p in enumerate(fiyatlar)]


YUKARI = [10, 11, 12, 11, 10, 11, 12, 13, 12, 11, 12, 13, 14, 15, 16]   # tepe 12.2 kapanışla kırılır
ASAGI = [20, 19, 18, 19, 20, 19, 18, 17, 18, 19, 18, 17, 16, 15, 14]


def test_yapi_yonu_15m_yukari_asagi():
    assert yapi_yonu(_seri(YUKARI), 2) == 1
    assert yapi_yonu(_seri(ASAGI), 2) == -1
    assert yapi_yonu(_seri([10] * 3), 2) == 0                      # kırılım yok -> yön yok


def test_bias_yapi15_15m_mumdan(monkeypatch):
    istenen = []
    def fetch(sym, tf, n):
        istenen.append(tf); return _seri(ASAGI)
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    s = NS(cfg=NS(mus_bias="yapi15", mus_bos_k=1.25, mus_bos_gun=60))
    assert ct.Live._bias(s, "APTUSDT") == (-1, "yapi15")
    assert istenen == ["15m"]                                       # günlük/4h'ye bakılmaz


def test_bias_veri_yoksa_none_emir_yok(monkeypatch):
    def fetch(sym, tf, n):
        raise TimeoutError("ağ")
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    s = NS(cfg=NS(mus_bias="yapi15", mus_bos_k=1.25, mus_bos_gun=60))
    assert ct.Live._bias(s, "APTUSDT") is None                     # fail-closed: çağıran emir vermez


def test_varsayilan_bias_yapi15(monkeypatch):
    monkeypatch.delenv("MUSTAFA_BIAS", raising=False)
    monkeypatch.setenv("MODEL", "mustafa")
    assert ct.Cfg().mus_bias == "yapi15"
