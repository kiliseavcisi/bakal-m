from collections import namedtuple

import ders

C = namedtuple("C", "time high low close")


def _m(seri):
    return [C(i, h, l, (h + l) / 2) for i, (h, l) in enumerate(seri)]


def test_dar_stop():
    # long giriş 100, stop 99 (risk 1): 98.6'ya iğne (stop), sonra 102'ye gidiyor
    ms = _m([(100.2, 99.5), (100, 98.6), (101, 99.5), (102.1, 100.5)])
    a = ders.analiz(ms, True, 100, 99, 0, 1)
    assert a["kat"] == "dar_stop"
    assert a["gerekli"][1.0] == 1.4 and a["gerekli"][2.0] == 1.4
    assert a["ideal_giris"] == 98.6


def test_yanlis_yon_ve_yari_yol():
    ms = _m([(99.9, 98.9), (99, 95), (97, 94)])
    assert ders.analiz(ms, False, 99, 100, 0, 0)["kat"] == "dar_stop"  # short: stop 100, sonra 95'e düştü
    ms = _m([(100.1, 99.5), (99.6, 98.5), (99, 96)])
    a = ders.analiz(ms, True, 100, 99, 0, 1)
    assert a["kat"] == "yanlis_yon" and not a["gerekli"]
    ms = _m([(100.6, 99.9), (100.2, 98.8), (99, 97)])
    assert ders.analiz(ms, True, 100, 99, 0, 1)["kat"] == "yari_yol"


def test_mesaj_ozet():
    a = ders.analiz(_m([(100, 98.6), (102.1, 100.5)]), True, 100, 99, 0, 0)
    assert "Ders" in ders.ders_mesaji("XUSDT", True, a, btc_ters=True)
    o = ders.ozet({"kat": {"dar_stop": 2, "yanlis_yon": 1}, "gerekli1": [1.4, 1.8], "btc": {"ters": [3, -2.0]}})
    assert "stop 1.5R olsaydı 1/3" in o and "BTC ters" in o
