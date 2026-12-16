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


# ---- kademeli kâr (MUSTAFA_CIKIS=kademe): 1R ve 2R'de 1/3 kâr, kalan kayan stop ----
def _kademe_poz():
    from strategy import Setup as S_
    s = S_(direction="UP", htf_step=0, start=0, invalid=99.0)
    s.stage, s.entry, s.stop, s.entry_time = POZISYONDA, 100.0, 99.0, 0
    p = Params()
    p.exit, p.ilk_tp, p.kar_r, p.ilk_oran, p.fee = "yarim", 1.0, (1.0, 2.0), 1 / 3, 0.0
    return s, p


_KADEME_YOL = [(100, 101.1, 99.5, 101), (101, 102.2, 100.6, 102), (102, 103.1, 102.1, 103), (103, 103.2, 101.9, 102)]


def test_kademe_1r_2r_kar_kalan_kayan_stop():
    from strategy import manage_yarim
    s, p = _kademe_poz()
    olay = manage_yarim(s, mumlar(_KADEME_YOL), p)
    assert olay == [1, 2]
    # 1/3 x 1R + 1/3 x 2R + kalan 1/3, 3R görülünce +2R'ye çekilen stoptan
    assert s.stage == "TP2" and abs(s.r - (1 + 2 + 2) / 3) < 1e-9


def test_kademe_ayni_mum_stop_once():
    from strategy import STOP, manage_yarim
    s, p = _kademe_poz()
    assert manage_yarim(s, mumlar([(100, 101.2, 98.9, 99)]), p) == []
    assert s.stage == STOP and abs(s.r + 1) < 1e-9 and s.extra["kn"] == 0


def test_kademe_parca_parca_ayni_sonuc():
    from strategy import manage_yarim
    s, p = _kademe_poz()
    for c in mumlar(_KADEME_YOL):   # canlıda mumlar tek tek gelir, durum s.extra'dan devam eder
        manage_yarim(s, [c], p)
    s2, _ = _kademe_poz()
    manage_yarim(s2, mumlar(_KADEME_YOL), p)
    assert s.stage == s2.stage and abs(s.r - s2.r) < 1e-9


def test_kademe_sure_kismi_kar_sayilir():
    from strategy import SURE, kalan_kapat, manage_yarim
    s, p = _kademe_poz()
    manage_yarim(s, mumlar([(100, 101.1, 99.5, 100.5)]), p)   # 1R görüldü: 1/3 kâr, stop girişe
    kalan_kapat(s, SURE, 100.5, 10 * M, p)
    assert s.stage == SURE and abs(s.r - (1 / 3 + 2 / 3 * 0.5)) < 1e-9


def test_iz_modu_eski_davranis_ayni():
    from strategy import manage_yarim
    s, p = _kademe_poz()
    p.kar_r, p.ilk_oran = (), 0.0   # MUSTAFA_CIKIS=iz: kısmi kâr yok
    manage_yarim(s, mumlar(_KADEME_YOL), p)
    assert s.stage == "TP1" and abs(s.r - 2.0) < 1e-9


def test_kademe_genel_hedefte_kalan_kapanir():
    from strategy import HEDEF, manage_yarim
    s, p = _kademe_poz()
    p.son_r = 3.0
    manage_yarim(s, mumlar(_KADEME_YOL), p)   # 3. mum 3R'yi görür: kalan 1/3 hedefte kapanır
    assert s.stage == HEDEF and abs(s.r - (1 + 2 + 3) / 3) < 1e-9


def test_kademe_girise_donus_stoplamaz_geri_1_5():
    """1R'de 1/3 kâr + stop -0.5R: fiyat girişe dönse de kalan 2/3 yaşar (THE örneği), sonra 2R/3R gelir."""
    from strategy import manage_yarim
    s, p = _kademe_poz()
    p.iz_geri = 1.5
    yol = [(100, 101.1, 99.8, 101), (101, 101, 99.9, 100), (100, 102.1, 99.9, 102),   # 1R, girişe dönüş, 2R
           (102, 103.1, 102, 103), (103, 103, 101.4, 101.5)]                          # 3R, stop +1.5R
    manage_yarim(s, mumlar(yol[:2]), p)
    assert s.stage == POZISYONDA and s.extra["trail"] == -0.5      # girişte kapanmadı
    manage_yarim(s, mumlar(yol[2:]), p)
    assert s.stage == "TP2" and abs(s.r - (1 / 3 + 2 / 3 + 1.5 / 3)) < 1e-9


def test_kademe_1r_sonrasi_en_kotu_net_sifir():
    from strategy import manage_yarim
    s, p = _kademe_poz()
    p.iz_geri = 1.5
    manage_yarim(s, mumlar([(100, 101.1, 99.8, 101), (101, 101, 99.4, 99.5)]), p)
    assert s.stage == "TP1" and abs(s.r) < 1e-9     # +1/3 kâr - 2/3 x 0.5R = 0


def test_kademe_formasyon_boyu_seviyeleri():
    """Kâr seviyeleri formasyon (kutu) boyunun 1x ve 2x'i; boy 1.5R ise 1.5R ve 3R'de 1/3 kapanır."""
    from strategy import kar_seviyeleri, manage_yarim
    s, p = _kademe_poz()
    p.kar_boy, p.iz_geri, p.son_r = (1.0, 2.0), 1.5, 5.0
    s.height = 1.5   # risk 1 -> boy 1.5R
    assert kar_seviyeleri(s, p) == [1.5, 3.0]
    yol = [(100, 101.6, 99.8, 101.5), (101.5, 103.1, 101.4, 103), (103, 103, 101.4, 101.5)]
    olay = manage_yarim(s, mumlar(yol), p)
    # 1.5R ve 3R kârı; 3R görülünce stop +1.5R, 3. mumda oradan kapanır
    assert olay == [1, 2] and abs(s.r - (1.5 + 3 + 1.5) / 3) < 1e-9


def test_kademe_boy_yoksa_1r_2r_ve_kucuk_boy_en_az_0_3r():
    from strategy import kar_seviyeleri
    s, p = _kademe_poz()
    p.kar_boy = (1.0, 2.0)
    s.height = 0.0
    assert kar_seviyeleri(s, p) == [1.0, 2.0]     # boy bilinmiyor: güvenli varsayılan
    s.height = 0.1
    assert kar_seviyeleri(s, p) == [0.3, 0.31]    # çok küçük boy: en az 0.3R, artan sıra


def test_kademe_eski_acik_islem_seviyesi_degismez():
    from strategy import manage_yarim
    s, p = _kademe_poz()
    p.kar_boy = (1.0, 2.0)
    s.height = 3.0
    s.extra.update(kn=1, kar=1 / 3, best=1, trail=0.0)   # yeni sürümden önce açılmış, 1R görmüş işlem
    manage_yarim(s, mumlar([(101, 101.5, 100.5, 101)]), p)
    assert s.extra["kar_seviye"] == [1.0, 2.0]
