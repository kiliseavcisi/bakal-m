"""Kurulum grafiği (ALGORITMA.md C1-C6, katalog 92-98)."""
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot  # noqa: E402
import canli_test as ct  # noqa: E402
import grafik  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import POZISYONDA, Params, Setup, manage_yarim  # noqa: E402

M = 900_000
MS = {**ct.data.INTERVAL_MS, "45m": 2_700_000}
AYAR = {"formasyon_tfs": ["1h"], "doji_tfs": ["15m"], "esit_tfs": ["15m"], "nal_tfs": ["15m"], "doji": 0.1, "nal": "kb"}


def _duz(n, t0=0, adim=M, f=100.0):
    return [Candle(t0 + i * adim, f, f + 1, f - 1, f + (0.6 if i % 2 else -0.6), 10.0) for i in range(n)]


def _kurulum(up=True, son=False):
    y = 1 if up else -1
    k = [Candle(i * M, 100 + y * 1, 100 + 1.6, 100 - 1.6, 100 + y * 0.5, 10.0) for i in range(30)]
    s = Setup(direction="UP" if up else "DOWN", htf_step=M, start=5 * M, invalid=100 - y * 3, height=3.0, line=100.0 + y)
    s.H, s.stop = 100.0, 100 - y * 2.0
    s.extra = {"bolge": [98.0, 101.0] if up else [99.0, 102.0], "dokunus": 8 * M, "tetik": 20 * M, "fib": 0.5, "kirilim": "ChoCh",
               "kirilan": 101.6 if up else 98.4, "uc": 98.4 if up else 101.6, "uc_doji": True}
    if son:
        s.entry, s.entry_time, s.stage, s.exit_time, s.exit_price, s.r = 100.0, 21 * M, "STOP", 27 * M, s.stop, -1.1
    rec = {"symbol": "XUSDT", "htf": "1h", "ltf": "15m", "formasyon": "durbun", "kutu_hacim": 2.0, "hacim": 1.8,
           "denge": 0.1, "bias": [y, "yapi15"]}
    return rec, s, k


def _p():
    p = Params()
    p.exit, p.son_r, p.iz_geri, p.ilk_oran, p.kar_r, p.min_stop = "yarim", 5.0, 1.5, 1 / 3, (1.0, 2.0), 0.01
    return p


def _veri(up=True, son=False, ekler=(), mum=None, eksik=()):
    rec, s, k = _kurulum(up, son)
    return grafik.veri(rec, s, _p(), k if mum is None else mum, _duz(30, adim=4 * M), list(ekler), list(eksik), MS,
                       lambda ms: "01.01 00:00", 2, [1.0, 2.0])


@pytest.mark.parametrize("up", [True, False])
@pytest.mark.parametrize("son", [True, False])
def test_cizer(up, son):
    pytest.importorskip("matplotlib")
    ek = [("doji", "15m", 99.0, 100.0, 0), ("esit", "5m", 99.5, 99.6, 0), ("nalsev", "1h", 50.0, 500.0, 0)]
    png = grafik.ciz(_veri(up, son, ek))
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 2_000_000


def test_aciklama_icerigi():
    y = grafik.aciklama(_veri(ekler=[("doji", "15m", 99, 100, 0), ("doji", "15m", 99, 100, 1), ("esit", "5m", 99, 99.1, 0)], eksik=["1d"]))
    for x in ("LONG", "1h dürbün", "2.0 katı", "ChoCh", "101.60 üstünde", "doji: 15m×2", "eşit dip: 5m", "bakılamayan zaman dilimi: 1d",
              "Limit 100.00, stop 98.00", "HEDEF 110.00 (5.0R): kalanı kapat", "1R'de -0.5R"):
        assert x in y, x
    assert "Ne oldu" in grafik.aciklama(_veri(son=True)) and "-1.10R" in grafik.aciklama(_veri(son=True))
    kisa = grafik.aciklama(_veri(ekler=[("doji", f"{i}m", 99, 100, 0) for i in range(300)]))
    assert len(kisa) <= 1024 and kisa.count("<b>") == kisa.count("</b>")


def test_az_ve_duz_mum():
    pytest.importorskip("matplotlib")
    assert grafik.ciz(_veri(mum=[])) is None
    assert grafik.ciz(_veri(mum=_duz(5, t0=900 * M))) is None                      # kırılım mumu pencerede yok
    duz = [Candle(i * M, 100, 100, 100, 100, 0.0) for i in range(30)]
    assert grafik.ciz(_veri(mum=duz))
    rec, s, k = _kurulum()
    s.stop = s.H
    assert grafik.veri(rec, s, _p(), k, [], [], [], MS, str, 2, []) is None        # risk 0


def test_gelecek_formasyon_yok():
    d = [Candle(i * M, 100.0, 101.0, 99.0, 100.7 if i % 2 else 99.3, 10.0) for i in range(10)]
    d += [Candle(10 * M, 100, 101, 99, 100.05, 10.0), Candle(11 * M, 100.1, 103, 100.0, 102.5, 10.0)]
    d += [Candle((12 + i) * M, 103, 104, 102, 103.5, 10.0) for i in range(5)]      # doji 12. mumun açılışında doğar
    ek = lambda dok, kendi=None: [z for z in grafik.ek_formasyonlar({"15m": d}, MS, True, 99.5, 100.5, dok, M, AYAR, kendi)   # noqa: E731
                                  if z[0] == "doji"]
    assert ek(16 * M) == [("doji", "15m", 99.0, 101.0, 12 * M)]
    assert ek(11 * M) == []                                                        # o anda henüz doğmamış
    assert ek(16 * M, ("doji", "15m", 12 * M)) == []                               # kurulumun kendi kutusu
    d.append(Candle(17 * M, 103, 103, 100.5, 102, 10.0))
    assert ek(20 * M) == []                                                        # test edilmiş


def test_doji_yeri_govdeye_bakar():
    c = [Candle(0, 100, 101, 99, 100.1, 1), Candle(M, 99, 101, 99, 101, 1)]         # aynı iğneler, ikincisi doji değil
    assert grafik.formasyon_yeri(c, "doji", 2 * M, M, 99, 101) == (0, 0)


@pytest.mark.parametrize("up", [True, False])
def test_iz_basamaklari(up):
    y = 1 if up else -1
    yol = [0.5, 1.2, 0.9, 2.4, 1.0, 3.1, 2.0]
    c = [Candle(i * M, 0, 100 + (r if up else -r + .3), 100 + (r - .3 if up else -r), 0, 1) for i, r in enumerate(yol)]
    s = Setup(direction="UP" if up else "DOWN", htf_step=M, start=0, invalid=0, entry=100.0, stop=100 - y, stage=POZISYONDA)
    gercek = [(0, -1.0)]
    for i, q in enumerate(c):
        manage_yarim(s, [q], _p())
        if s.extra["trail"] != gercek[-1][1]:
            gercek.append((i, s.extra["trail"]))
    assert s.stage == POZISYONDA and grafik.iz_basamaklari(c, 100.0, 1.0, up, 1.5) == gercek and len(gercek) == 4


# ---------------------------------------------------------------- bota bağlantı
def _live(monkeypatch, tg):
    monkeypatch.setenv("MODEL", "mustafa")
    live = ct.Live.__new__(ct.Live)
    live.cfg, live.tg, live.st = ct.Cfg(), tg, {}
    monkeypatch.setattr(ct.data, "fetch_binance", lambda *a, **k: _duz(40))
    return live


def _bekle(live):
    son = time.time() + 30
    while live._grafik_kuyruk.unfinished_tasks and time.time() < son:
        time.sleep(0.02)
    assert not live._grafik_kuyruk.unfinished_tasks


def test_matplotlib_yok(monkeypatch):
    monkeypatch.setattr(grafik, "VAR", False)
    assert grafik.ciz(_veri()) is None
    yazi = []
    live = _live(monkeypatch, NS(send=yazi.append, send_photo=lambda *a: 1))
    rec, s, k = _kurulum()
    live._grafik(rec, s, k)
    _bekle(live)
    assert len(yazi) == 1 and "Neden girdi" in yazi[0]                             # resim yerine yazı


def test_resim_gider_yazi_tekrarlanmaz(monkeypatch):
    pytest.importorskip("matplotlib")
    yazi, resim = [], []
    live = _live(monkeypatch, NS(send=yazi.append, send_photo=lambda p, y: resim.append((p, y)) or 1))
    rec, s, k = _kurulum()
    live._grafik(rec, s, k)
    s.extra.clear()                                                                # ana döngü kaydı değiştirse de iş kopyayla çalışır
    _bekle(live)
    assert len(resim) == 1 and not yazi and rec["grafik"] == 1


def test_hata_emri_etkilemez(monkeypatch):
    def patla(*a, **k):
        raise RuntimeError("x")
    live = _live(monkeypatch, NS(send=patla, send_photo=patla))
    monkeypatch.setattr(ct.data, "fetch_binance", patla)
    rec, s, k = _kurulum()
    live._grafik(rec, s, k)
    _bekle(live)
    live._grafik(rec, s, k)                                                        # işçi yaşıyor
    _bekle(live)
    live._grafik({"symbol": "X"}, NS(extra=None), None)                            # bozuk kayıt: istisna çıkmaz


def test_kuyruk_siniri(monkeypatch):
    live = _live(monkeypatch, NS(send=lambda *a: None))
    kapi = ct.threading.Event()
    live._grafik_yap = lambda **k: kapi.wait(20)
    rec, s, k = _kurulum()
    t0 = time.time()
    for _ in range(60):
        live._grafik(rec, s, k)
    assert time.time() - t0 < 5 and live._grafik_kuyruk.qsize() <= 20
    kapi.set()


def test_kapali_golge_ve_diger_turler(monkeypatch):
    live = _live(monkeypatch, NS(send=lambda *a: None))
    rec, s, k = _kurulum()
    live._grafik({**rec, "golge": True}, s, k)
    live._grafik({**rec, "tur": "rover"}, s, k)
    live.cfg.grafik = False
    live._grafik(rec, s, k)
    assert "_grafik_kuyruk" not in live.__dict__
    monkeypatch.setenv("GRAFIK", "0")
    assert ct.Cfg().grafik is False


def test_emirden_sonra_cizilir(monkeypatch):
    from test_doji_kutu import DUZ_UC, _adim
    sira = []
    monkeypatch.setattr(ct.Live, "_grafik", lambda self, rec, s, m: sira.append(("emir" in rec["notified"], s.H)))
    _, msj = _adim(monkeypatch, "isaret", DUZ_UC)
    assert msj and len(sira) == 1 and sira[0][0]


def test_resim_gonderimi(monkeypatch):
    tg = bot.Telegram("GIZLI", ["1"])
    monkeypatch.setattr(tg, "hedefler", lambda: ["1"])
    monkeypatch.setattr(bot.time, "sleep", lambda x: None)
    yanit = []

    def post(url, **k):
        assert url.endswith("/sendPhoto") and k["files"]["photo"][1] == b"x"
        r = yanit.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(bot.requests, "post", post)
    ok, dolu = NS(ok=True, status_code=200), NS(ok=False, status_code=429, json=lambda: {"parameters": {"retry_after": 1}}, text="")
    red = NS(ok=False, status_code=400, text="PHOTO_INVALID")
    for y, beklenen in (([ok], 1), ([dolu, ok], 1), ([dolu, dolu], 0), ([red], 0), ([OSError("GIZLI"), ok], 1), ([OSError("GIZLI")] * 2, 0)):
        yanit[:] = y
        assert tg.send_photo(b"x", "y") == beklenen and not yanit
