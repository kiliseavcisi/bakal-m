"""Draco modu (ALGORITMA.md D1-D8, katalog 101-112)."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
import cuzdan  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import POZISYONDA, STOP, SURE, Setup, draco_stop, draco_yer, ema_uzaklik, piyasa_isisi, sanal_sonuclar  # noqa: E402

M15, SAAT, H4 = 900_000, 3_600_000, 14_400_000
T0 = 480_000 * SAAT                                   # bütün periyotlara hizalı bir an
SERI = [(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.4), (100.4, 100.9, 100.5, 100.8),
        (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 100.3, 100.4), (100.4, 101.3, 100.5, 101.2),
        (101.2, 101.5, 100.9, 101.0), (101.0, 101.1, 100.6, 100.7), (100.7, 100.8, 100.0, 100.1)]   # son mum: short kırılım
N = 110                                               # öncesinde kutuya değmeyen mumlar (hacim ortalaması için)


def _m15(hacim=3.0):
    once = [Candle(T0 + i * M15, 98, 98.5, 97.5, 98, 1.0) for i in range(N)]
    m = once + [Candle(T0 + (N + i) * M15, *x, 1.0) for i, x in enumerate(SERI)]
    m[-1] = Candle(m[-1].time, *SERI[-1], hacim)
    return m


TT = T0 + (N + len(SERI) - 1) * M15
SIMDI = TT + M15 + 5_000


def _h4(yon=-1, n=300, son=None):
    son = son if son is not None else SIMDI // H4 * H4 - H4
    return [Candle(son - (n - 1 - i) * H4, 100, 101, 99, 100 + yon * i * 0.01, 1.0) for i in range(n)]


def _uzak(oran=-0.08, step=H4, n=300, son=None):
    """Düz seri, son 5 mum oran kadar uzakta."""
    son = son if son is not None else SIMDI // step * step - step
    return [Candle(son - (n - 1 - i) * step, 100, 101, 99, 100 * (1 + (oran if i >= n - 5 else 0)), 1.0) for i in range(n)]


class Tg:
    def __init__(self):
        self.m = []

    def send(self, x):
        self.m.append(x)
    send_sahip = send


@pytest.fixture
def bot(monkeypatch, tmp_path):
    """Gerçek Cfg + gerçek Live; veri ve saat sahte."""
    for k in ("MUSTAFA_ML", "MUSTAFA_DRACO", "GRAFIK"):
        monkeypatch.setenv(k, "1" if k == "MUSTAFA_DRACO" else "0")
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.setattr(ct, "MODEL_ADI", "mustafa")
    monkeypatch.setattr(ct, "TRADES_FILE", tmp_path / "canli_islemler_mustafa.csv")
    veri = {"15m": _m15(), "4h": {"BTCUSDT": _h4(), "XUSDT": _uzak()}, "1d": {"XUSDT": _uzak(step=24 * SAAT, n=100)},
            "1m": [Candle(SIMDI // 60_000 * 60_000 - 60_000, 100, 100.1, 99.9, 100.0, 1.0)]}
    saat = {"t": SIMDI}

    def fetch(sym, tf, n):
        v = veri.get(tf)
        v = v.get(sym) if isinstance(v, dict) else v
        if v is None:
            raise TimeoutError("ağ")
        return v[-n:]
    monkeypatch.setattr(ct.data, "fetch_artimli", fetch)
    monkeypatch.setattr(ct.data, "fetch", lambda kaynak, sym, tf, limit=20: fetch(sym, tf, limit))   # testte ağ yok
    monkeypatch.setattr(ct, "now_ms", lambda: saat["t"])
    st = {"seen": {}, "setups": {}, "started_at": 0, "used_choch": [], "boxes": {}, "last_scan": 0, "scan_count": 0}
    live = ct.Live(ct.Cfg(), Tg(), st)
    live._gen_ob = (SIMDI // SAAT, 0.7)               # coinlerin %70'i EMA200 altında → short
    live._isi_ob = (SIMDI // SAAT, {"UP": 0.1, "DOWN": 0.1})
    live.cuzdan = NS(emir_ver=lambda *a: live.emirler.append(a), iptal=lambda k: None, sure_doldu=lambda k: None)
    live.emirler, live.veri, live.saat = [], veri, saat
    return live


def _kutu(live, key="k", sym="XUSDT", **kw):
    s = Setup(direction="DOWN", htf_step=M15, start=T0, invalid=102.0, height=2.0, line=100.0)
    rec = {"symbol": sym, "htf": "1h", "ltf": "15m", "formasyon": "nal", "tfler": "1h", "ilk": key, "ta": T0, "hv_a": 2.0,
           "hv_b": 2.0, "kutu_hacim": 2.0, "durbun": T0, "notified": [], "last": 0, "setup": ct.to_dict(s), **kw}
    live.st["setups"][key] = rec
    return rec


def _calis(live, **kw):
    rec = _kutu(live, **kw)
    live._step("k", rec, live.veri["15m"])
    return _dr(live)


def _dr(live):
    return [r for r in live.st["setups"].values() if r.get("tur") == "draco"]


def _acik(live, sym, up=False, k=0):
    live.st["setups"][f"a{sym}{up}{k}"] = {"symbol": sym, "tur": "draco", "ltf": "15m", "notified": ["emir"], "last": 0,
                                           "setup": {"stage": POZISYONDA, "direction": "UP" if up else "DOWN"}}


# ---------------------------------------------------------------- saf fonksiyonlar
def test_ema_uzaklik():
    f = lambda m, az=200: ema_uzaklik(m, SIMDI, H4, 200, az)   # noqa: E731
    assert f(_h4(1)) > 0 > f(_h4(-1)) and f(_h4(0)) == 0
    assert f(_h4(1, n=199)) is None and f([]) is None                                          # az veri
    assert f(_h4(1, son=SIMDI // H4 * H4 - 5 * H4)) is None                                    # bayat
    assert f(_h4(1) + [Candle(SIMDI // H4 * H4, 100, 101, 1, 1.0, 1.0)]) > 0                   # kapanmamış mum sayılmaz


def _saatlik(fiyat, n=340):
    q = SIMDI // SAAT * SAAT
    return [Candle(q - (n - i) * SAAT, *fiyat(i - n), 1.0) for i in range(n)]


def test_isi_elle_hesap():
    """Fiyat 100'de düz; 10 saat önceki mumda 104.5'e iğne: açık bütün long'lar hedefte, short'lar sonuçsuz."""
    m = _saatlik(lambda k: (100, 104.5 if k == -10 else 100.5, 99.5, 100))
    r = sanal_sonuclar(m, SIMDI, True)
    q = SIMDI // SAAT
    beklenen = sum(1 for g in range(q - 335, q - 9) if g % 4 == 0)     # son 14 günde, iğne mumu dahil girilenler
    assert len(r) == beklenen and set(r) == {0.35} and sanal_sonuclar(m, SIMDI, False) == []
    # iğne 8 gün önceyse kapanışlar son 7 günde değil → sayılmaz
    assert sanal_sonuclar(_saatlik(lambda k: (100, 104.5 if k == -192 else 100.5, 99.5, 100)), SIMDI, True) == []
    # aynı mumda stop ve hedef → stop; henüz kapanmamış mum (gelecek) sayılmaz
    m = _saatlik(lambda k: (100, 104.5 if k == -10 else 100.5, 87 if k == -10 else 99.5, 100))
    assert set(sanal_sonuclar(m, SIMDI, True)) == {-1.0}
    m = _saatlik(lambda k: (100, 100.5, 99.5, 100)) + [Candle(q * SAAT, 100, 200, 100, 150, 1.0)]
    assert sanal_sonuclar(m, SIMDI, True) == []


def test_isi_az_ornek():
    m = _saatlik(lambda k: (100, 104.5 if k == -10 else 100.5, 99.5, 100))
    assert piyasa_isisi({"A": m}, SIMDI, True) is None and piyasa_isisi({}, SIMDI, True) is None
    assert abs(piyasa_isisi({str(i): m for i in range(10)}, SIMDI, True) - 0.35) < 1e-9


def test_isi_taramada_hesaplanir(bot):
    bot.veri["1h"] = _saatlik(lambda k: (100, 104.5 if k == -10 else 100.5, 99.5, 100))
    bot._gen_ob = bot._isi_ob = None
    bot._genislik_hesapla([f"C{i}" for i in range(60)])
    assert bot._isi_ob[0] == SIMDI // SAAT and abs(bot._isi_ob[1]["UP"] - 0.35) < 1e-9 and bot._isi_ob[1]["DOWN"] is None


def test_stop_mesafesi():
    assert draco_stop(100, 100, 103, 0.12, 0.15) == 0.12
    assert abs(draco_stop(100, 100, 112, 0.12, 0.15) - 0.126) < 1e-12
    assert draco_stop(100, 100, 115, 0.12, 0.15) is None
    assert draco_stop(0, 100, 101, 0.12, 0.15) is None and draco_stop(100, 0, 101, 0.12, 0.15) is None


def test_portfoy_siniri(bot):
    assert draco_yer([], "A", True) == ""
    assert "aynı coin" in draco_yer([("A", True)] * 2, "A", True) and draco_yer([("A", True)] * 2, "A", False) == ""
    assert "yön dengesi" in draco_yer([(str(i), True) for i in range(7)], "A", True)
    assert draco_yer([(str(i), True) for i in range(7)], "A", False) == ""
    assert "sınırı" in draco_yer([(str(i), i % 2 == 0) for i in range(25)], "A", True)
    for i in range(7):                                   # 7 short açık: 8. short açılmaz, atlanan sayılır
        _acik(bot, f"C{i}")
    _calis(bot)
    assert len(_dr(bot)) == 7 and bot.st["draco_atlanan"] == 1


# ---------------------------------------------------------------- ayar
def test_ayar_varsayilan_kapali(monkeypatch, bot):
    monkeypatch.delenv("MUSTAFA_DRACO")
    assert ct.Cfg().mus_draco is False
    for v in ("evet", "true", "2", "", "0"):
        monkeypatch.setenv("MUSTAFA_DRACO", v)
        assert ct.Cfg().mus_draco is False
    bot.cfg.mus_draco = False
    assert _calis(bot) == []


# ---------------------------------------------------------------- giriş
def test_step_ucta_uca(bot):
    """Kutu içi kırılım → Draco kâğıt işlemi; hedefte kapanır, borsaya Draco emri gitmez."""
    r, = _calis(bot)
    s = r["setup"]
    assert s["entry"] == 100.0 and abs(s["stop"] - 112.0) < 1e-9 and abs(s["target"] - 97.0) < 1e-9
    assert s["stage"] == POZISYONDA and r["genislik"] == 0.7 and r["hedef_r"] == 0.25 and r["isi"] == 0.1
    assert any("Draco girişi" in x for x in bot.tg.m)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot._step(key, r, bot.veri["15m"], [Candle(SIMDI // 60_000 * 60_000 + 60_000, 100, 101, 95.7, 96, 1.0)])
    assert key not in bot.st["setups"]
    satir, = ct.read_trades(ct.draco_dosya())
    assert satir["sonuc"] == "TP1" and abs(float(satir["r"]) - (0.25 - 0.001 / 0.12)) < 1e-3
    assert "isabet %100" in ct.draco_ozet()
    assert all(a[1].get("tur") != "draco" for a in bot.emirler)


def test_stop_once_sayilir(bot):
    r, = _calis(bot)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot._step(key, r, bot.veri["15m"], [Candle(SIMDI + 60_000, 100, 112.5, 95, 100, 1.0)])
    satir, = ct.read_trades(ct.draco_dosya())
    assert satir["sonuc"] == STOP and float(satir["r"]) < -1


def test_sure_dolunca_kapanir(bot):
    r, = _calis(bot)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot.saat["t"] = SIMDI + 14 * 24 * SAAT + 60_000
    r["last"] = bot.saat["t"] - 2 * M15
    m = [Candle(bot.saat["t"] - (50 - i) * M15, 99, 99.5, 98.5, 99, 1.0) for i in range(50)]
    bot._step(key, r, m)
    satir, = ct.read_trades(ct.draco_dosya())
    assert satir["sonuc"] == SURE and float(satir["r"]) > 0


def test_ayni_tetik_bir_kez(bot):
    assert len(_calis(bot)) == 1
    n = Setup(direction="DOWN", htf_step=M15, start=T0, invalid=102.0, H=100.75, extra={"uc": 101.5, "tetik": TT})
    rec = {"symbol": "XUSDT", "htf": "2h", "ltf": "15m", "kutu_hacim": 2.0, "notified": []}
    assert bot._draco_dene("k2", rec, n, bot.veri["15m"], TT, M15) is False and len(_dr(bot)) == 1


def test_hacim_sarti(bot):
    assert _calis(bot, kutu_hacim=None) == []
    bot.st["seen"].clear()
    bot.cfg.mus_hacim = bot.cfg.mus_kutu_hacim = 0       # ana modelde şart kapalı olsa da Draco'da var
    bot.st["mus_tetik"], bot.st["mus_kullanilan"] = {}, {}
    bot.veri["15m"] = _m15(hacim=1.0)
    assert _calis(bot) == []


def test_gec_tetik(bot):
    bot.saat["t"] = TT + M15 + ct.DRACO_GEC_MS + 1000
    assert _calis(bot) == []


@pytest.mark.parametrize("boz", ["btc_yok", "coin_ters", "genislik_yok", "genislik_arada", "genislik_eski", "1m_yok", "1m_eski",
                                 "isi_yok", "isi_yuksek", "isi_eski", "yakin_4h", "kacmis_1d", "1d_yok", "1d_az"])
def test_veri_yoksa_islem_yok(bot, boz):
    if boz == "btc_yok":
        bot.veri["4h"]["BTCUSDT"] = None
    elif boz == "coin_ters":
        bot.veri["4h"]["XUSDT"] = _uzak(0.08)
    elif boz.startswith("isi"):
        bot._isi_ob = {"isi_yok": (SIMDI // SAAT, {"UP": 0.1, "DOWN": None}), "isi_eski": (SIMDI // SAAT - 3, {"DOWN": 0.1}),
                       "isi_yuksek": (SIMDI // SAAT, {"UP": 0.1, "DOWN": 0.22})}[boz]
    elif boz == "yakin_4h":
        bot.veri["4h"]["XUSDT"] = _uzak(-0.03)
    elif boz == "kacmis_1d":
        bot.veri["1d"]["XUSDT"] = _uzak(-0.35, step=24 * SAAT, n=100)
    elif boz == "1d_yok":
        bot.veri["1d"] = {}
    elif boz == "1d_az":
        bot.veri["1d"]["XUSDT"] = _uzak(step=24 * SAAT, n=31)
    elif boz == "1m_yok":
        bot.veri["1m"] = {}
    elif boz == "1m_eski":
        bot.veri["1m"] = [Candle(SIMDI - 600_000, 100, 100, 100, 100, 1.0)]
    else:
        bot._gen_ob = {"genislik_yok": None, "genislik_arada": (SIMDI // SAAT, 0.5),
                       "genislik_eski": (SIMDI // SAAT - 3, 0.7)}[boz]
    assert _calis(bot) == []


def test_draco_hatasi_ana_modeli_etkilemez(bot, monkeypatch):
    monkeypatch.setattr(bot, "_draco_dene", lambda *a: 1 / 0)
    rec = _kutu(bot)
    bot.cfg.mus_draco = True
    bot._step("k", rec, bot.veri["15m"])                  # istisna dışarı sızmaz
    assert _dr(bot) == []


# ---------------------------------------------------------------- ayrılık, yeniden başlatma
def test_sinirlar_ayri(bot, monkeypatch):
    """25 açık Draco ana modelin sınırını doldurmaz; açık ana işlem de Draco sınırına girmez."""
    gorulen = []
    for f in ("_denge", "_taze_doji", "_taze_esit", "_bias"):   # ana modelin filtrelerine ulaşıldı mı
        monkeypatch.setattr(bot, f, lambda *a, f=f: gorulen.append(f))
    bot.cfg.max_acik, bot.cfg.coin_max = 2, 1
    for i in range(6):
        _acik(bot, "XUSDT" if i == 0 else f"C{i}")
    bot.st["setups"]["ana"] = {"symbol": "YUSDT", "ltf": "15m", "notified": ["emir"], "last": 0,
                               "setup": {"stage": POZISYONDA, "direction": "DOWN"}}
    _calis(bot)
    assert len(_dr(bot)) == 7 and "_denge" in gorulen and not bot.st.get("atlanan")


def test_kayit_ayri_dosya(bot):
    r, = _calis(bot)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot._step(key, r, bot.veri["15m"], [Candle(SIMDI + 60_000, 100, 112.5, 99, 100, 1.0)])
    assert not ct.TRADES_FILE.exists() and ct.read_trades() == []
    assert ct.draco_dosya().name == "canli_draco_mustafa.csv" and "Henüz" in ct.stats_line()
    assert not bot.st.get("ders_bekle") and not bot.st.get("ders_ist")


def test_ayar_kapaninca_takip_surer(bot, monkeypatch):
    r, = _calis(bot)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot.cfg.mus_draco = False
    monkeypatch.setattr(ct, "DRACO_HEDEF", 5.0)            # yeni sürümde hedef değişse bile kayıttaki geçerli
    bot._step(key, r, bot.veri["15m"], [Candle(SIMDI + 60_000, 100, 101, 95.7, 96, 1.0)])
    assert ct.read_trades(ct.draco_dosya())[0]["sonuc"] == "TP1"


def test_veri_boslugu(bot):
    r, = _calis(bot)
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot.saat["t"] = SIMDI + 12 * 24 * SAAT
    m = [Candle(bot.saat["t"] - (100 - i) * M15, 90, 91, 89, 90, 1.0) for i in range(100)]
    bot._step(key, r, m)
    assert key not in bot.st["setups"] and not ct.draco_dosya().exists() and "sayılmadan silindi" in bot.tg.m[-1]


def test_cuzdan_draco_emri_vermez():
    c = cuzdan.Uygulayici.__new__(cuzdan.Uygulayici)
    c._acil_kontrol = lambda: (_ for _ in ()).throw(AssertionError("draco borsaya gitmemeli"))
    assert c.emir_ver("k", {"tur": "draco", "symbol": "XUSDT"}, None) is None


def test_mesajlar(bot):
    r, = _calis(bot)
    t = next(x for x in bot.tg.m if "Draco girişi" in x)
    assert "0.25R" in t and "piyasa ısısı 0.10" in t and "Borsaya emir gitmez" in t and "1 stop yaklaşık 4 kazancı siler" in t and "%70" in t
    key = next(k for k, v in bot.st["setups"].items() if v is r)
    bot._step(key, r, bot.veri["15m"], [Candle(SIMDI + 60_000, 100, 101, 95.7, 96, 1.0)])
    assert "%81 isabet" in bot.tg.m[-1] and "HEDEF (0.25R)" in bot.tg.m[-1] and "isabet" in bot.tg.m[-1] and "başabaş" in bot.tg.m[-1]


def test_gunluk_ozet_ayri(bot):
    _calis(bot)
    bot.st["gun"], bot.st["draco_atlanan"] = "2020-01-01", 4
    bot.st["setups"].pop("k", None)
    bot.gunluk_ozet()
    t = next(x for x in bot.tg.m if "Günlük özet" in x)
    assert "Açık işlemler (0)" in t and "açık 1" in t and "atlanan 4" in t and bot.st["draco_atlanan"] == 0
