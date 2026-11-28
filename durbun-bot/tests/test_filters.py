import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from filters import DAY, key_levels, rsi  # noqa: E402
from pattern import Candle  # noqa: E402

H4 = DAY // 6
MON = 4 * DAY  # 1970-01-05 Pazartesi


def test_key_levels_day_and_week():
    cs = []
    for d in range(9):  # Pazartesi'den 9 gün, günde 6 mum
        for k in range(6):
            base = 100 + d
            cs.append(Candle(MON + d * DAY + k * H4, base, base + 1 + k * 0.1, base - 1 - k * 0.1, base))
    lv = key_levels(cs)
    tue = lv[6]  # 2. günün ilk mumu
    assert tue["DO"] == 101 and tue["PDH"] == 101.5 and tue["PDL"] == 98.5
    next_mon = lv[7 * 6]  # sonraki Pazartesi
    assert next_mon["WO"] == 107
    assert next_mon["PWH"] == 106 + 1.5 and next_mon["PWL"] == 100 - 1.5
    assert "PWH" not in lv[0]  # ilk haftada önceki hafta yok


def test_rsi_bounds():
    up = [Candle(i, i, i + 1, i - 1, i + 0.5) for i in range(30)]
    assert rsi(up)[-1] == 100.0
    zig = [Candle(i, 10, 11, 9, 10 + (1 if i % 2 else -1)) for i in range(40)]
    assert 40 < rsi(zig)[-1] < 60
