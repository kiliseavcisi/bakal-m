"""Rover girişi (ALGORITMA.md R1-R8, katalog 64-72)."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
import cuzdan  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import (GERI_TEST_YOK, POZISYONDA, STOP, Params, Setup, atr14, guclu_entry,  # noqa: E402
                      manage_hedefler, rover_genislik, rover_kutu, rover_rejim, rover_tetik)

M15 = 15 * 60_000


def _dusus(n=60, son_dusus=True):
    """Yavaş yükselen seri, son mum sert düşüş (short tetiği)."""
    c, f = [], 100.0
    for i in range(n - 3):
        o = f
        f = f * 1.0005
        c.append(Candle(i * M15, o, max(o, f) + 0.05, min(o, f) - 0.05, f, 1.0))
    for i in range(n - 3, n):   # iki küçük düşüş, son mumda sert düşüş: sadece son mum tetik
        o = f
        f = f - (3.0 if son_dusus and i == n - 1 else 0.01)
        c.append(Candle(i * M15, o, o + 0.05, f - 0.05, f, 1.0))
    return c


def _ayna(c):
    return [Candle(x.time, 200 - x.open, 200 - x.low, 200 - x.high, 200 - x.close, x.volume) for x in c]


# ---------------------------------------------------------------- saf fonksiyonlar
def test_genislik_ve_rejim():
    alt = {f"C{i}": [100.0] * 200 + [90.0] for i in range(40)}     # 40 coin EMA altında
    ust = {f"D{i}": [100.0] * 200 + [110.0] for i in range(20)}    # 20 coin üstünde
    g = rover_genislik({**alt, **ust})
    assert abs(g - 40 / 60) < 1e-9 and rover_rejim(g) == "DOWN"
    assert rover_rejim(0.3) == "UP" and rover_rejim(0.5) is None and rover_rejim(None) is None


def test_genislik_az_coin_none():
    assert rover_genislik({f"C{i}": [100.0] * 201 for i in range(49)}) is None
    assert rover_genislik({}) is None


def test_genislik_az_mum_sayilmaz():
    k = {f"C{i}": [100.0] * 200 + [90.0] for i in range(50)}
    k.update({f"Y{i}": [100.0] * 150 for i in range(30)})          # < 200 mum: sayılmaz
    assert rover_genislik(k) == 1.0


def test_tetik_short_long_ve_zayif():
    c = _dusus()
    assert rover_tetik(c, len(c) - 1, up=False) is True
    assert rover_tetik(c, len(c) - 1, up=True) is False
    assert rover_tetik(_dusus(son_dusus=False), 59, up=False) is False
    a = _ayna(c)
    assert rover_tetik(a, len(a) - 1, up=True) is True


def test_tetik_az_veri():
    c = _dusus()
    assert rover_tetik(c[:25], 24, up=False) is False
    assert atr14(c, 5) is None
    duz = [Candle(i * M15, 1, 1, 1, 1, 0) for i in range(40)]
    assert atr14(duz, 39) is None and rover_tetik(duz, 39, up=False) is False


def test_kutu_icinde_yon_tf_sure():
    f = [(1000, "1h", "DOWN", 95.0, 105.0, "durbun"), (1000, "1d", "DOWN", 0.0, 1e9, "durbun")]
    assert rover_kutu(f, 2000, 100.0, "DOWN") == ("1h", 95.0, 105.0)
    assert rover_kutu(f, 2000, 100.0, "UP") is None                         # yön farklı
    assert rover_kutu(f, 2000, 110.0, "DOWN") is None                       # fiyat dışarıda (1d sayılmaz)
    assert rover_kutu(f, 1000 + 73 * 3_600_000, 100.0, "DOWN") is None      # 72 saatten eski
    assert rover_kutu(f, 500, 100.0, "DOWN") is None                        # kutu henüz yok


def _kur(up=False, giris=100.0, stop=106.0):
    return Setup(direction="UP" if up else "DOWN", htf_step=M15, start=0, invalid=stop, height=4.0, line=giris)


def _m(*hl):
    return [Candle(i * M15, (h + l) / 2, h, l, (h + l) / 2, 1.0) for i, (h, l) in enumerate(hl)]


def _p():
    p = Params()
    p.max_risk, p.fee, p.exit, p.hedefler, p.hedef_be = 0.12, 0.0, "mustafa", ct.ROVER_HEDEF, False
    return p


def test_limit_dolar_kacarsa_iptal():
    s = guclu_entry(_kur(), _m((100.2, 99.5)), _p(), test_mum=ct.ROVER_TEST_MUM)
    assert s.stage == POZISYONDA and s.entry == 100.0 and s.stop == 106.0
    s = guclu_entry(_kur(), _m((99.5, 97), (96, 93.9)), _p(), test_mum=ct.ROVER_TEST_MUM)
    assert s.stage == GERI_TEST_YOK and s.extra["iptal_neden"] == "kacti"
    s = guclu_entry(_kur(), _m((99.9, 99), (99.9, 99), (99.9, 99)), _p(), test_mum=ct.ROVER_TEST_MUM)
    assert s.stage == GERI_TEST_YOK and s.extra["iptal_neden"] == "sure"


def test_be_yok_tp_sonrasi_stop():
    p = _p()
    s = guclu_entry(_kur(), _m((100.2, 99.5)), p, test_mum=2)
    # TP1 (0.5R = 97) ve TP2 (1R = 94), sonra girişe dönüş (BE olsaydı burada kapanırdı), sonra stop 106
    yeni = manage_hedefler(s, _m((99, 96.9), (97, 93.9), (100.5, 99.5), (106.2, 101)), p)
    assert yeni == [1, 2] and s.stage == "TP2"
    assert abs(s.r - (0.25 * 0.5 + 0.25 * 1.0 - 0.5)) < 1e-9          # kalan 1/2 × −1R


def test_be_varsayilan_acik():
    p = _p()
    p.hedef_be = True
    s = guclu_entry(_kur(), _m((100.2, 99.5)), p, test_mum=2)
    manage_hedefler(s, _m((99, 96.9), (100.5, 99.5)), p)
    assert s.stage == "TP1" and abs(s.r - 0.125) < 1e-9                # BE: kalan 0R


def test_dort_hedef_tamami():
    p = _p()
    s = guclu_entry(_kur(), _m((100.2, 99.5)), p, test_mum=2)
    assert manage_hedefler(s, _m((99, 87.9)), p) == [1, 2, 3, 4]
    assert s.stage == "TP4" and abs(s.r - 1.25) < 1e-9
    s = guclu_entry(_kur(), _m((100.2, 99.5)), p, test_mum=2)
    manage_hedefler(s, _m((106.5, 96.5)), p)                            # aynı mumda stop önce sayılır
    assert s.stage == STOP and abs(s.r + 1) < 1e-9


def test_ayar_varsayilan_kapali(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_ROVER", raising=False)
    assert ct.Cfg().mus_rover is False
    for v in ("evet", "true", "2", ""):
        monkeypatch.setenv("MUSTAFA_ROVER", v)
        assert ct.Cfg().mus_rover is False
    monkeypatch.setenv("MUSTAFA_ROVER", "1")
    assert ct.Cfg().mus_rover is True


# ---------------------------------------------------------------- tarayıcı
def _canli(monkeypatch, c, gen=0.7, simdi=None, hata=False, tfs=("30m", "1h", "2h", "4h")):
    def fetch(sym, tf, n):
        if hata:
            raise TimeoutError("ağ")
        return c
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    monkeypatch.setattr(ct, "now_ms", lambda: simdi if simdi is not None else len(c) * M15 + 60_000)
    return NS(cfg=NS(mus_rover=True, directions=["UP", "DOWN"], mus_tfs=list(tfs)), _genislik=gen,
              st={"seen": {}, "setups": {}}, _lock=threading.Lock(), _errors=[])


def _forms(c, yon="DOWN"):
    x = c[-1].close
    return [(c[-10].time, "1h", yon, x * 0.9, x * 1.1, "durbun")]


def test_tarama_tek_sefer(monkeypatch):
    c = _dusus()
    self = _canli(monkeypatch, c)
    assert ct.Live._scan_rover(self, "XUSDT", _forms(c)) == 1
    rec = next(iter(self.st["setups"].values()))
    atr = atr14(c, len(c) - 1)
    assert rec["tur"] == "rover" and rec["ltf"] == "15m" and rec["tfler"] == "1h"
    assert rec["setup"]["line"] == c[-1].close
    assert abs(rec["setup"]["invalid"] - (c[-1].close + 6 * atr)) < 1e-9
    assert rec["setup"]["start"] == c[-1].time + M15
    assert ct.Live._scan_rover(self, "XUSDT", _forms(c)) == 0             # aynı tetik ikinci kez açılmaz


def test_rejim_kutu_ve_ayar_sartlari(monkeypatch):
    c = _dusus()
    assert ct.Live._scan_rover(_canli(monkeypatch, c, gen=None), "X", _forms(c)) == 0     # genişlik yok
    assert ct.Live._scan_rover(_canli(monkeypatch, c, gen=0.5), "X", _forms(c)) == 0      # rejim arada
    assert ct.Live._scan_rover(_canli(monkeypatch, c, gen=0.3), "X", _forms(c)) == 0      # rejim long, tetik short
    assert ct.Live._scan_rover(_canli(monkeypatch, c), "X", []) == 0                      # kutu yok
    assert ct.Live._scan_rover(_canli(monkeypatch, c), "X", _forms(c, "UP")) == 0         # kutu ters yön
    assert ct.Live._scan_rover(_canli(monkeypatch, c, tfs=("4h",)), "X", _forms(c)) == 0  # 1h taranmıyor
    self = _canli(monkeypatch, c)
    self.cfg.mus_rover = False
    assert ct.Live._scan_rover(self, "X", _forms(c)) == 0
    self = _canli(monkeypatch, c)
    self.cfg.directions = ["UP"]
    assert ct.Live._scan_rover(self, "X", _forms(c)) == 0


def test_veri_yoksa_kurulum_yok(monkeypatch):
    c = _dusus()
    self = _canli(monkeypatch, c, hata=True)
    assert ct.Live._scan_rover(self, "X", _forms(c)) == 0 and self._errors and not self.st["setups"]


def test_kapanmamis_ve_eski_tetik(monkeypatch):
    c = _dusus()
    # son mum henüz kapanmadı: tetik mumu yok sayılır, bir önceki (kapanmış) mum tetik değil
    self = _canli(monkeypatch, c, simdi=(len(c) - 1) * M15 + 60_000)
    assert ct.Live._scan_rover(self, "X", _forms(c)) == 0
    self = _canli(monkeypatch, c, simdi=len(c) * M15 + 31 * 60_000)       # 31 dk geç
    assert ct.Live._scan_rover(self, "X", _forms(c)) == 0


def test_genislik_hesapla_onbellek_ve_hata(monkeypatch):
    sayac = {"n": 0}

    def fetch(sym, tf, n):
        sayac["n"] += 1
        if sym.startswith("H"):
            raise TimeoutError("ağ")
        return [Candle(i, 1, 1, 1, 100.0 if i < 249 else 90.0, 1) for i in range(250)]
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    monkeypatch.setattr(ct, "now_ms", lambda: 10 * 3_600_000)
    self = NS(cfg=NS(workers=4))
    syms = [f"C{i}" for i in range(60)] + [f"H{i}" for i in range(10)]
    assert ct.Live._genislik_hesapla(self, syms) == 1.0
    n = sayac["n"]
    assert ct.Live._genislik_hesapla(self, syms) == 1.0 and sayac["n"] == n   # aynı saat: tekrar çekilmez
    self2 = NS(cfg=NS(workers=4))
    assert ct.Live._genislik_hesapla(self2, [f"H{i}" for i in range(60)]) is None
    assert self2._gen_ob is None                                          # başarısız sonuç önbelleğe girmez


def test_cuzdan_rover_emri_vermez():
    c = cuzdan.Uygulayici.__new__(cuzdan.Uygulayici)
    c._acil_kontrol = lambda: (_ for _ in ()).throw(AssertionError("rover borsaya gitmemeli"))
    assert c.emir_ver("k", {"tur": "rover", "symbol": "XUSDT"}, None) is None


def test_mesajlar():
    rec = {"tur": "rover", "symbol": "XUSDT", "tfler": "1h", "genislik": 0.7}
    s = guclu_entry(_kur(), _m((100.2, 99.5)), _p(), test_mum=2)
    assert "rover" in ct.label(rec)
    cfg = NS(p=Params(), model="mustafa", when=lambda t: "")
    assert "0.5R" in ct.msg_tp(rec, s, 1, cfg) and "stop yerinde" in ct.msg_tp(rec, s, 1, cfg)
    e = ct.msg_mustafa_emir(rec, s, cfg)
    assert "TP 4" in e and "2R" in e and "borsaya emir gitmez" in e
    g = ct.msg_entry(rec, s, NS(p=NS(model="cakisma"), model="mustafa"))
    assert "TP 4" in g and "çekilmez" in g and "TP1 gelince" not in g
