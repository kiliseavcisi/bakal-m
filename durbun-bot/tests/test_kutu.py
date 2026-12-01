"""Kutu modeli: üst TF dürbün -> kutuya dönüş -> alt TF ChoCh -> giriş (ağ yok)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pattern import Candle, detect  # noqa: E402
from strategy import (KUTU_BEKLENIYOR, KUTU_YOK, POZISYONDA, Params,  # noqa: E402
                      kutu_entry, kutu_kenarlari, new_setup)
from structure import structure_events  # noqa: E402
from test_structure import leg  # noqa: E402

H4, M15 = 14_400_000, 900_000
T0 = 1_700_000_000_000 // H4 * H4


def dürbün():
    return [Candle(T0, 10, 10.5, 8, 8.5), Candle(T0 + H4, 8.6, 8.8, 7.5, 7.8),
            Candle(T0 + 2 * H4, 7.8, 8.4, 7.0, 8.3), Candle(T0 + 3 * H4, 8.3, 10, 8.2, 9.8)]


def ltf(start, pts):
    closes = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        closes += leg(a, b, 6)
    out, prev = [], closes[0]
    for i, c in enumerate(closes):
        out.append(Candle(start + i * M15, prev, max(prev, c) + 0.02, min(prev, c) - 0.02, c))
        prev = c
    return out


def kur(pts):
    sig = detect(dürbün())
    s = new_setup(sig, H4)
    m = ltf(s.start, pts)
    p = Params()
    p.max_risk = 0.5
    return kutu_entry(s, m, structure_events(m, 5, 5, "close"), p), m


def test_kutu_kenarlari():
    s = new_setup(detect(dürbün()), H4)
    assert kutu_kenarlari(s) == (7.0, 9.8)


def test_kutuya_donmedi():
    s, _ = kur([10.5, 11.5, 11.0, 12.0])
    assert s.stage == KUTU_BEKLENIYOR


def test_dokunus_sonra_choch_giris():
    # kutuya iner (9.8 altı), daha düşük dip (düşüş yapısı), sonra son tepeyi kapanışla kırar -> ChoCh yukarı
    s, m = kur([11.0, 10.6, 11.2, 9.5, 10.2, 9.2, 9.9, 9.4, 10.8, 10.5])
    assert s.extra.get("dokunus") is not None
    assert s.stage == POZISYONDA
    assert s.choch.direction == "UP" and s.choch.kind == "CHOCH"
    assert s.stop < 7.0  # kutunun dibinin altı
    assert s.entry == m[s.entry_index].close


def test_sure_doldu():
    pts = [11.0, 11.5] * 40  # 12 adet 4h mumundan uzun süre kutuya dönmez
    s, _ = kur(pts)
    assert s.stage == KUTU_YOK
