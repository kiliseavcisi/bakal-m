import canli_test as ct
import data
from pattern import Candle


def test_denge(monkeypatch):
    ms = [Candle(i * 900_000, 1, 1, 1, 1, 10.0, 7.0) for i in range(120)]   # alış 7, satış 3: +0.4
    monkeypatch.setattr(data, "fetch", lambda *a, **k: ms)
    live = ct.Live.__new__(ct.Live)
    assert abs(live._denge("X", True, ms[-1].time) - 0.4) < 1e-9
    assert abs(live._denge("X", False, ms[-1].time) + 0.4) < 1e-9
    monkeypatch.setattr(data, "fetch", lambda *a, **k: [Candle(c.time, 1, 1, 1, 1, 10.0) for c in ms])
    assert live._denge("X", True, ms[-1].time) is None   # taker bilinmiyor
