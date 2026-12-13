import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pattern import Candle, detect  # noqa: E402


def c(o, h, l, cl, t=0):
    return Candle(t, o, h, l, cl)


def test_bullish_valid():
    cs = [c(10, 10.5, 8, 8.5), c(8.6, 8.8, 7.5, 7.8), c(7.8, 8.4, 7.0, 8.3), c(8.3, 10, 8.2, 9.8)]
    s = detect(cs)
    assert s and s.direction == "UP" and s.line == 9.8


def test_bullish_middle_body_violates_up():
    # 3. mum gövdesi 4. mumun gövde üstünü aşıyor
    cs = [c(10, 10.5, 8, 8.5), c(8.6, 8.8, 7.5, 7.8), c(7.8, 9.5, 7.0, 9.4), c(8.3, 9.2, 8.2, 9.0)]
    assert detect(cs) is None


def test_bullish_wick_down_ok_strict_wick_up_fails():
    cs = [c(10, 10.5, 8, 8.5), c(8.6, 9.9, 6.0, 7.8), c(7.8, 8.4, 7.0, 8.3), c(8.3, 10, 8.2, 9.8)]
    assert detect(cs).direction == "UP"
    assert detect(cs, strict_wicks=True) is None


def test_wrong_colors():
    cs = [c(10, 10.5, 8, 8.5), c(7.8, 8.8, 7.5, 8.6), c(7.8, 8.4, 7.0, 8.3), c(8.3, 10, 8.2, 9.8)]
    assert detect(cs) is None


def test_bearish_valid():
    cs = [c(8, 10, 7.9, 9.5), c(9.4, 10.6, 9.3, 10.4), c(10.4, 10.8, 9.6, 9.7), c(9.7, 9.8, 7.5, 7.8)]
    s = detect(cs)
    assert s and s.direction == "DOWN" and s.line == 8


def test_bearish_middle_violates_down():
    cs = [c(8, 10, 7.9, 9.5), c(9.4, 10.6, 9.3, 10.4), c(10.4, 10.8, 7.0, 7.5), c(9.7, 9.8, 7.5, 7.8)]
    assert detect(cs) is None


def _trend_down(n=10, start=20.0):
    return [c(start - i * 0.5, start - i * 0.5 + 0.2, start - i * 0.5 - 0.7, start - i * 0.5 - 0.5) for i in range(n)]


def test_morning_star_filter():
    from pattern import is_star
    prev = _trend_down()  # 20 -> 15 düşüş, gövdeler 0.5
    durbun = [c(15, 15.1, 13.4, 13.5), c(13.5, 13.6, 13.0, 13.2), c(13.2, 13.7, 13.1, 13.4), c(13.4, 14.9, 13.3, 14.8)]
    s = detect(durbun)
    assert s and s.direction == "UP"
    assert is_star(prev + durbun, s)
    # 4. mum 1. mumun gövde ortasının (14.25) altında kapanırsa yıldız değil
    weak = durbun[:3] + [c(13.4, 14.2, 13.3, 14.1)]
    s2 = detect(weak)
    assert s2 and not is_star(prev + weak, s2)
    # önceki trend yukarıysa yıldız değil
    up_prev = [c(5 + i * 0.5, 5.7 + i * 0.5, 4.9 + i * 0.5, 5.5 + i * 0.5) for i in range(10)]
    assert not is_star(up_prev + durbun, s)


def test_at_nali():
    from pattern import detect_nal, nal_box
    up = [c(10, 10.1, 8.9, 9.0), c(9.0, 9.4, 8.8, 9.3), c(9.3, 9.35, 8.95, 9.05), c(9.05, 10.6, 9.0, 10.5)]
    s = detect_nal(up)
    assert s and s.direction == "UP"
    assert nal_box(s) == (8.8, 9.3)
    # 4. mum 1. mumdan kısa ise at nalı değil
    weak = up[:3] + [c(9.05, 10.0, 9.0, 9.9)]
    assert detect_nal(weak) is None
    # renk sırası dürbün (K K Y Y) ise at nalı değil
    assert detect_nal([up[0], c(9.3, 9.4, 8.8, 9.0)] + up[2:]) is None
    down = [c(9, 10.1, 8.9, 10), c(10, 10.2, 9.6, 9.7), c(9.7, 10.05, 9.65, 9.95), c(9.95, 10.0, 8.3, 8.4)]
    s2 = detect_nal(down)
    assert s2 and s2.direction == "DOWN" and nal_box(s2) == (9.7, 10.2)


def test_at_nali_kb():
    from pattern import detect_nal
    # K-Y-K-Y, 4. mum 3.'yü yutar -> yükseliş (4. mum 1.'den kısa olsa da)
    up = [c(10, 10.1, 8.9, 9.0), c(9.0, 9.4, 8.8, 9.3), c(9.3, 9.35, 8.95, 9.05), c(9.0, 9.9, 8.95, 9.8)]
    s = detect_nal(up, tanim="kb")
    assert s and s.direction == "UP"
    # 4. mum 3.'nün gövdesini yutmazsa değil
    assert detect_nal(up[:3] + [c(9.1, 9.9, 9.05, 9.8)], tanim="kb") is None
    # doji (gövde menzilin %15'inden küçük) varsa değil
    assert detect_nal(up[:1] + [c(9.0, 9.9, 8.0, 9.05)] + up[2:], tanim="kb") is None
    down = [c(9, 10.1, 8.9, 10), c(10, 10.2, 9.6, 9.7), c(9.7, 10.05, 9.65, 9.95), c(10.0, 10.05, 9.5, 9.6)]
    s2 = detect_nal(down, tanim="kb")
    assert s2 and s2.direction == "DOWN"


def test_taze_doji():
    from pattern import Candle, doji_kutulari, taze_dojiler
    M = 300_000
    k = lambda i, o, h, l, cl: Candle(i * M, o, h, l, cl)
    cs = [k(0, 10, 10.5, 9.5, 10.02),      # doji: kutu 9.5-10.5
          k(1, 10.0, 10.8, 9.9, 10.7),     # kapanış kutu üstünde -> UP, oluşum = 2. mumun kapanışı
          k(2, 10.7, 11.5, 10.6, 11.4),
          k(3, 11.4, 11.6, 11.0, 11.1)]
    assert doji_kutulari(cs, M) == [(2 * M, "UP", 9.5, 10.5)]
    # bölge 10.0-10.4'e 4. mumdan sonra dokunuldu: doji taze
    assert taze_dojiler(cs, M, "UP", 10.0, 10.4, 5 * M, M) == 1
    assert taze_dojiler(cs, M, "DOWN", 10.0, 10.4, 5 * M, M) == 0
    assert taze_dojiler(cs, M, "UP", 12.0, 12.4, 5 * M, M) == 0   # kesişmiyor
    # arada kutuya giren mum varsa taze değil
    cs2 = cs + [k(4, 11.1, 11.2, 10.4, 10.9), k(5, 10.9, 11.0, 10.8, 10.9)]
    assert taze_dojiler(cs2, M, "UP", 10.0, 10.4, 7 * M, M) == 0


def test_at_nali_seviyesi():
    """Renkleri değişen 4 mum, gövdeleri aynı fiyatta, sonra yukarı kırılım."""
    from pattern import Candle, nal_seviyeleri, taze_nallar
    M = 900_000
    ohlc = [(44.0, 44.1, 43.9, 44.0), (43.89, 44.13, 43.71, 43.86), (43.87, 44.05, 43.76, 43.91),
            (43.92, 43.99, 43.69, 43.91), (43.91, 44.51, 43.91, 44.51), (44.5, 44.76, 44.26, 44.67)]
    cs = [Candle(i * M, *x) for i, x in enumerate(ohlc)]
    sv = nal_seviyeleri(cs, M)
    assert len(sv) == 1 and sv[0][1] == "UP" and sv[0][0] == 6 * M
    _, _, lo, hi = sv[0]
    assert lo <= 43.9 <= hi
    assert taze_nallar(cs, M, "UP", 43.8, 44.0, 7 * M, M) == 1
    assert taze_nallar(cs, M, "DOWN", 43.8, 44.0, 7 * M, M) == 0
    # renkler değişiyor ama gövdeler merdiven gibi aşağı iniyor (ortak fiyat yok): seviye yok
    cs2 = [Candle(i * M, *x) for i, x in enumerate([(44.0, 44.1, 43.7, 43.8), (43.5, 43.8, 43.4, 43.7),
                                                     (43.7, 43.7, 43.2, 43.3), (43.0, 43.3, 42.9, 43.2),
                                                     (43.2, 44.9, 43.2, 44.8), (44.8, 45.0, 44.7, 44.9)])]
    assert nal_seviyeleri(cs2, M) == []


def test_bias_bosaltilmis_bolge_ve_yapi():
    from pattern import bosaltilmis_bolge, yapi_yonu
    D = 86_400_000
    g = [Candle(i * D, 100, 101, 99, 100.2) for i in range(20)]
    # güçlü düşüş mumu: 100 -> 94 (boy ortalaması 2, gövde 6 > 1.25*2); bölge = önceki gün 99..101 + açılış 100
    g.append(Candle(20 * D, 100, 100.5, 93.5, 94))
    g += [Candle((21 + i) * D, 94, 95, 93, 94.5) for i in range(3)]
    assert bosaltilmis_bolge(g) == 0          # henüz bölgeye dönmedi
    g.append(Candle(24 * D, 95, 99.5, 94.8, 99))  # bölgeye geri döndü -> aşağı hareketin yönü: short bias
    assert bosaltilmis_bolge(g) == -1
    assert bosaltilmis_bolge(g, hafiza=2) == 0  # bölge eskidi
    # yapı: yükselen pivot tepe kapanışla kırılırsa +1
    m = [Candle(i, 10, 10 + h, 9 + h, 9.5 + h) for i, h in enumerate([0, 1, 2, 3, 2, 1, 0, 1, 2, 3.5, 4.5])]
    assert yapi_yonu(m, 2) == 1


def test_esit_tepe_likidite_taze():
    from pattern import esit_seviyeler, taze_esitler
    T = 900_000
    hi = [100, 101, 103, 105, 103, 101, 100, 99, 100, 102, 105.05, 102, 100, 99, 98, 97, 96]
    cs = [Candle(i * T, h - 1, h, h - 2, h - 1, 1) for i, h in enumerate(hi)]
    ev = esit_seviyeler(cs, T)
    tepe = [e for e in ev if e[1] == "DOWN"]
    assert tepe and tepe[0][2] <= 105 and tepe[0][3] >= 105.05 and tepe[0][3] - tepe[0][2] >= 0.001 * 105 - 1e-9
    assert tepe[0][0] == cs[12].time + T          # ikinci tepenin onay mumu kapanışı
    dokunus = cs[-1].time + T
    assert taze_esitler(cs, T, "DOWN", 104.9, 106, dokunus, T) == 1
    assert taze_esitler(cs, T, "UP", 104.9, 106, dokunus, T) == 0
    assert taze_esitler(cs, T, "DOWN", 90, 95, dokunus, T) == 0
