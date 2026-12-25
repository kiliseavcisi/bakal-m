"""BOS kırılımı ve kural sabitleme (ALGORITMA.md H4b, H6b, katalog 81-84)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import CHOCH_BEKLENIYOR, GERI_TEST_BEKLENIYOR, Params, Setup, cakisma_entry  # noqa: E402

M = 900_000
# kutu 100-102 (short). Fiyat doğrudan tepeye (101.8) çıkar: uçtan önce kutuda pivot dip yok -> ChoCh yok.
# Sonra 101.0 dibi oluşur (4. mum) ve 7. mum onun altında kapanır -> BOS.
SERI = [(99, 99.5, 98.8, 99.4), (100.9, 101.8, 100.8, 101.6), (101.6, 101.7, 101.3, 101.4),
        (101.4, 101.5, 101.2, 101.3), (101.3, 101.4, 101.0, 101.2), (101.2, 101.5, 101.1, 101.4),
        (101.4, 101.6, 101.2, 101.3), (101.3, 101.35, 100.6, 100.7)]


def _gir(seri, up=False, **kw):
    if up:   # ayna: 200 - fiyat
        seri = [(200 - o, 200 - l, 200 - h, 200 - c) for o, h, l, c in seri]
    m = [Candle(i * M, *x) for i, x in enumerate(seri)]
    yakin, uzak = (100.0, 98.0) if up else (100.0, 102.0)
    s = Setup(direction="UP" if up else "DOWN", htf_step=M, start=0, invalid=uzak, height=2.0, line=yakin)
    return cakisma_entry(s, m, Params(**{"mus_fib": 0.5, "fib_ici": True, "kirilim": "ikisi", **kw}), giris="ic")


def test_bos_short_ve_long():
    s = _gir(SERI)
    assert s.stage == GERI_TEST_BEKLENIYOR and s.extra["kirilim"] == "BOS" and s.extra["kirilan"] == 101.0
    assert s.extra["tetik"] == 7 * M and abs(s.H - (101.8 + 100.6) / 2) < 1e-9 and s.stop > 101.8
    y = _gir(SERI, up=True)
    assert y.extra["kirilim"] == "BOS" and abs(y.H - (200 - s.H)) < 1e-9 and y.stop < 98.2


def test_choch_modunda_bos_sayilmaz():
    s = _gir(SERI, kirilim="choch")
    assert s.stage == CHOCH_BEKLENIYOR and "tetik" not in s.extra


def test_choch_ikisi_modunda_aynen():
    seri = [(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.4), (100.4, 100.9, 100.5, 100.8), (100.8, 101.0, 100.6, 100.9),
            (100.9, 101.0, 100.3, 100.4), (100.4, 101.3, 100.5, 101.2), (101.2, 101.5, 100.9, 101.0),
            (101.0, 101.1, 100.6, 100.7), (100.7, 100.8, 100.0, 100.1)]
    a, b = _gir(seri), _gir(seri, kirilim="choch")
    assert a.extra["kirilim"] == "ChoCh" and (a.H, a.stop) == (b.H, b.stop)
    assert "tetik" not in _gir(seri, kirilim="bos").extra       # pivot uçtan önce: BOS değil


def test_bos_sadece_ilk_kirilim():
    # kırılım mumunda fib kutu dışında kalır (derin iğne); sonraki mum seviyenin altında ama yeni kırılım değil
    seri = SERI[:7] + [(101.3, 101.35, 97.0, 100.7), (100.7, 100.9, 100.5, 100.6)]
    assert "tetik" not in _gir(seri).extra


def test_bos_seri_basi():
    seri = [(101, 101.9, 100.9, 101.5), (101.5, 101.6, 100.8, 101.4), (101.4, 101.5, 101.0, 101.2),
            (101.2, 101.3, 101.0, 101.1), (101.1, 101.2, 100.2, 100.3)]
    assert "tetik" not in _gir(seri).extra                       # 2+2 mum sığmayan pivot yok sayılır


def test_ayar(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_KIRILIM", raising=False)
    assert ct.Cfg().params("15m", "1h").kirilim == "ikisi"
    monkeypatch.setenv("MUSTAFA_KIRILIM", " BOS ")
    assert ct.Cfg().p.kirilim == "bos"
    monkeypatch.setenv("MUSTAFA_KIRILIM", "bosss")
    assert ct.Cfg().p.kirilim == "ikisi"


def test_verilmis_emrin_kurali_degismez():
    def kural(rec):
        p = Params(mus_fib=0.5, fib_ici=True, kirilim="ikisi")
        ct.Live._kural_sabitle(rec, p)
        return p.mus_fib, p.fib_ici, p.kirilim
    yeni = (0.5, True, "ikisi")
    k = {"mus_fib": 0.618, "fib_ici": True, "kirilim": "bos"}
    assert kural({"notified": ["tetik", "emir"], "setup": {}, "kural": k}) == (0.618, True, "bos")
    assert kural({"notified": ["tetik", "emir"], "setup": {"extra": {"fib": 0.618}}}) == (0.618, False, "choch")
    assert kural({"notified": [], "setup": {"extra": {}}}) == yeni          # kırılım yok: güncel ayar
    assert kural({"tur": "supurme", "notified": ["tetik"], "setup": {}}) == yeni
