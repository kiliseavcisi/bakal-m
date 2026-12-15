"""strategy._kenar_entry: Mustafa girişi (bölgeye giriş -> yakın kenarın dışında kapanış -> kenara pullback)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pattern import Candle  # noqa: E402
from strategy import GERI_TEST_BEKLENIYOR, IPTAL, POZISYONDA, Params, Setup, cakisma_entry  # noqa: E402

M = 900_000


def mumlar(seri):
    return [Candle(i * M, o, h, l, c) for i, (o, h, l, c) in enumerate(seri)]


def short_kurulum():
    # bölge 100-102 (short: yakın kenar 100, uzak 102)
    return Setup(direction="DOWN", htf_step=M, start=0, invalid=102.0, height=2.0, line=100.0)


def test_short_tetik_stop_bolge_ici_tepe():
    m = mumlar([(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.3), (100.3, 101.2, 99.8, 100.5),
                (100.5, 100.7, 99.0, 99.2),   # yakın kenarın altında kapanış = tetik
                (99.2, 99.6, 98.8, 99.0)])     # henüz pullback yok
    s = cakisma_entry(short_kurulum(), m, Params(), giris="kenar")
    assert s.stage == GERI_TEST_BEKLENIYOR
    assert s.H == 100.0 and abs(s.stop - 101.2 * 1.001) < 1e-9 and s.extra["tetik"] == 3 * M
    m.append(Candle(5 * M, 99.0, 100.1, 98.9, 99.5))  # kenara pullback -> limit dolar
    s = cakisma_entry(short_kurulum(), m, Params(), giris="kenar")
    assert s.stage == POZISYONDA and s.entry == 100.0


def test_uzak_kenar_kirilirsa_iptal():
    m = mumlar([(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.3), (100.3, 102.8, 100.1, 102.5)])
    assert cakisma_entry(short_kurulum(), m, Params(), giris="kenar").stage == IPTAL


def test_cok_kisa_stop_tetik_sayilmaz():
    # bölgeye sadece 100.1'e kadar girip kapanış altında: risk %0.2 < %0.3 -> tetik yok
    m = mumlar([(98, 99, 97.5, 98.5), (98.5, 100.1, 98.4, 99.9), (99.9, 99.95, 99.0, 99.2)])
    s = cakisma_entry(short_kurulum(), m, Params(), giris="kenar")
    assert "tetik" not in s.extra and s.stage not in (GERI_TEST_BEKLENIYOR, POZISYONDA)


def test_ic_kirilim_kutu_icinde():
    """giris="ic": bölgedeki tepeden önceki son pivot dip (bölgenin içinde) kapanışla kırılınca o seviyeye limit."""
    m = mumlar([(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.4), (100.4, 100.9, 100.5, 100.8),
                (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 100.3, 100.4),   # pivot dip 100.3
                (100.4, 101.3, 100.5, 101.2), (101.2, 101.5, 100.9, 101.0),   # bölgedeki tepe 101.5
                (101.0, 101.1, 100.6, 100.7), (100.7, 100.8, 100.0, 100.1)])  # 100.3 altında kapanış = ChoCh
    s = cakisma_entry(short_kurulum(), m, Params(), giris="ic")
    assert s.stage == GERI_TEST_BEKLENIYOR and s.extra["tetik"] == 8 * M
    assert s.H == 100.3 and abs(s.stop - 101.5 * 1.001) < 1e-9


def test_iptal_nedeni_kacti_ve_sure_ayri():
    import canli_test as C
    from strategy import GERI_TEST_YOK, Setup
    s = Setup.__new__(Setup)
    s.stage, s.H, s.extra = GERI_TEST_YOK, 0.0421, {"iptal_neden": "kacti"}
    assert "1R" in C.iptal_nedeni(s) and "0.0421" in C.iptal_nedeni(s)
    s.extra = {"iptal_neden": "sure", "test_mum": 24}
    assert "24 mum" in C.iptal_nedeni(s)
    s.extra = {}
    assert C.iptal_nedeni(s) == C.IPTAL_NEDEN[GERI_TEST_YOK]
