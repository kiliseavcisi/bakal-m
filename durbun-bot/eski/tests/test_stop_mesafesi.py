"""Stop en az %2 (ALGORITMA.md H8, katalog 99-100)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import canli_test as ct  # noqa: E402
from strategy import Params, _genislet  # noqa: E402


@pytest.mark.parametrize("txt,beklenen", [(None, 0.02), ("0.015", 0.015), ("2", 0.02), ("abc", 0.02), ("-1", 0.02)])
def test_ayar(monkeypatch, txt, beklenen):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_STOP_GENISLET", raising=False)
    monkeypatch.delenv("MUSTAFA_MIN_RISK", raising=False) if txt is None else monkeypatch.setenv("MUSTAFA_MIN_RISK", txt)
    c = ct.Cfg()
    assert c.min_risk == c.params("15m", "1h").min_stop == beklenen


def test_genisletme():
    p = Params(min_stop=0.02)
    for up, dar, genis in ((True, 99.5, 95.0), (False, 100.5, 105.0)):
        st, r = _genislet(p, 100.0, dar, up)
        assert r == pytest.approx(2.0002) and st == pytest.approx(100 - r if up else 100 + r)
        assert _genislet(p, 100.0, genis, up) == (genis, 5.0)                    # zaten uzak stop aynen


def _sabit(rec):
    p = Params(min_stop=0.02)
    ct.Live._kural_sabitle(rec, p)
    return p


def test_verilmis_emrin_stopu_degismez():
    k = {"mus_fib": 0.5, "fib_ici": True, "kirilim": "ikisi"}
    temel = {"notified": ["tetik", "emir"], "kural": k}
    assert _sabit({**temel, "kural": {**k, "min_stop": 0.01}, "setup": {}}).min_stop == 0.01
    p1 = Params(min_stop=0.01)                                                   # eski sürüm: %1'e genişletilmiş emir
    for up, uc in ((True, 99.7), (False, 100.3)):
        eski = _genislet(p1, 100.0, uc, up)[0]
        p = _sabit({**temel, "setup": {"H": 100.0, "stop": eski, "extra": {"genis": 1}}})
        assert _genislet(p, 100.0, uc, up)[0] == pytest.approx(eski, abs=1e-9)
        p = _sabit({**temel, "setup": {"H": 100.0, "stop": 98.5, "extra": {"genis": 0}}})
        assert _genislet(p, 100.0, 98.5, True)[0] == 98.5                        # genişletilmemiş %1.5 stop %2 olmaz
    assert _sabit({"notified": [], "setup": {}}).min_stop == 0.02                # kırılım yok: güncel ayar


def test_yeni_kurulum_kurali_saklar(monkeypatch):
    from test_doji_kutu import DUZ_UC, _adim
    s, _ = _adim(monkeypatch, "isaret", DUZ_UC)
    assert s["k"]["kural"]["min_stop"] == 0.001


def test_goc(tmp_path, monkeypatch):
    from test_ayar_goc import _calistir
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_MIN_RISK=0.01\nAYAR_GOC=20261222b\n", once="20261222b")
    assert s["MUSTAFA_MIN_RISK"] == "0.02"
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_MIN_RISK=0.015\nAYAR_GOC=20261222b\n", once="20261222b")
    assert s["MUSTAFA_MIN_RISK"] == "0.015"
