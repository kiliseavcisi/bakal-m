"""Doji kutusu formasyonu (ALGORITMA.md H1b, katalog 85-89)."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle, doji_formasyonlari, doji_kutulari  # noqa: E402

M = 900_000


def _seri(doji_v=20.0, son=(99.5, 99.6, 97.0, 97.5), once=20, adim=M, t0=0):
    """once adet düz mum (gövde büyük), 1 doji (98-102), 1 iç mum, sonra kırılım mumu."""
    c = [(99.0, 101.0, 98.5, 100.8, 10.0) if i % 2 else (100.8, 101.0, 98.5, 99.0, 10.0) for i in range(once)]
    c += [(100.0, 102.0, 98.0, 100.1, doji_v), (100.1, 101.0, 99.0, 99.5, 10.0), (*son, 10.0)]
    return [Candle(t0 + i * adim, *x) for i, x in enumerate(c)]


def test_yon_ve_olusum():
    c = _seri()
    assert doji_formasyonlari(c, M) == [(23 * M, "DOWN", 98.0, 102.0, 2.0)]
    assert doji_formasyonlari(_seri(son=(99.5, 103, 99.4, 102.5)), M)[0][:2] == (23 * M, "UP")
    assert doji_kutulari(c, M) == [(23 * M, "DOWN", 98.0, 102.0)]         # filtre kullanımı aynen


def test_kirilmayan_doji_yok():
    assert doji_formasyonlari(_seri()[:-1], M) == []                      # dışına kapanış henüz yok
    assert doji_formasyonlari(_seri(son=(99.5, 99.6, 97.0, 98.5)), M) == []   # iğne yetmez, kapanış şart


def test_bozuk_mumlar():
    duz = [Candle(i * M, 1, 1, 1, 1, 0) for i in range(40)]
    assert doji_formasyonlari(duz, M) == [] and doji_formasyonlari([], M) == []
    assert doji_formasyonlari(_seri(once=10), M)[0][4] is None            # önceki 20 mum yok
    assert doji_formasyonlari(_seri(doji_v=float("nan")), M)[0][4] is None


def _tara(monkeypatch, doji_v=20.0, forms=("durbun", "nal", "doji"), durbun=False):
    simdi, st = 1_800_000_000_000, ct.data.INTERVAL_MS["1h"]
    c = _seri(doji_v, adim=st, t0=simdi // st * st - 23 * st)
    monkeypatch.setattr(ct.data, "fetch_artimli", lambda *a: c)
    monkeypatch.setattr(ct, "now_ms", lambda: simdi)
    monkeypatch.setattr(ct, "detect_nal", lambda w, **k: None)
    monkeypatch.setattr(ct, "detect", lambda w, **k: NS(direction="DOWN", line=99.0) if durbun and w[-1] is c[-1] else None)
    rov = []
    self = NS(cfg=NS(mus_tfs=["1h"], strict=False, nal_tanim="kb", mus_tek_tfs=["1h"], directions={"UP", "DOWN"},
                     formasyonlar=list(forms), mus_kutu_hacim=0.0 if durbun else 1.5, mus_conf="orantili", mus_doji=0.1),
              st={"seen": {}, "setups": {}}, _lock=threading.RLock(), _errors=[],
              _scan_supurme=lambda s: 0, _scan_guclu=lambda s: 0, _scan_rover=lambda s, f: rov.extend(f) or 0)
    ct.Live._scan_mustafa(self, "XUSDT")
    assert not self._errors
    return self.st["setups"], rov


def test_doji_kurulumu_ve_hacim(monkeypatch):
    s, _ = _tara(monkeypatch)
    r, = s.values()
    assert r["formasyon"] == "doji" and r["kutu_hacim"] == 2.0 and r["setup"]["direction"] == "DOWN"
    assert (r["setup"]["line"], r["setup"]["invalid"]) == (98.0, 102.0)
    monkeypatch.setattr(ct, "MODEL_ADI", "mustafa")
    assert ct.label(r) == "1h doji kutusu"
    assert not _tara(monkeypatch, doji_v=12.0)[0]                         # hacimsiz doji
    assert not _tara(monkeypatch, forms=("durbun", "nal"))[0]             # ayar kapalı


def test_ayni_anda_durbun_ve_doji(monkeypatch):
    s, _ = _tara(monkeypatch, durbun=True)
    assert sorted(r["formasyon"] for r in s.values()) == ["doji", "durbun"]
    assert len({r["ilk"] for r in s.values()}) == 2


def test_rover_doji_gormez(monkeypatch):
    _, rov = _tara(monkeypatch, durbun=True)
    assert [f[5] for f in rov] == ["durbun"]


def test_ayar(monkeypatch):
    monkeypatch.setenv("FORMASYONLAR", "durbun,doji")
    monkeypatch.setenv("MODEL", "")
    assert ct.Cfg().formasyonlar == ["durbun"]
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.setenv("MUSTAFA_FORMASYON", "doji")
    assert ct.Cfg().formasyonlar == ["doji"]


def test_ayar_goc(tmp_path, monkeypatch):
    from test_ayar_goc import _calistir
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_FORMASYON=durbun,nal\nAYAR_GOC=20261222\n", once="20261222")
    assert s["MUSTAFA_FORMASYON"] == "durbun,nal,doji"
    s = _calistir(tmp_path, monkeypatch, f"MUSTAFA_FORMASYON=durbun\nAYAR_GOC={ct.AYAR_GOC}\n", once=ct.AYAR_GOC)
    assert s["MUSTAFA_FORMASYON"] == "durbun"


# ---------------------------------------------------------------- H4c: dönüş mumu doji
def _adim(monkeypatch, donus, uc_mum):
    """_step'i kutu kırılımına kadar çalıştırır; diğer filtreler kapalı."""
    from test_bos import SERI
    monkeypatch.setenv("MODEL", "mustafa")
    for k, v in {"MUSTAFA_DONUS_DOJI": donus, "MUSTAFA_HACIM": "0", "MUSTAFA_DOJI": "0", "MUSTAFA_ESIT": "0",
                 "MUSTAFA_TREND": "0", "MUSTAFA_DENGE": "kapali", "MUSTAFA_ML": "0", "MUSTAFA_NAL_SEVIYE": "0",
                 "MUSTAFA_MIN_RISK": "0.001"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(ct, "MODEL_ADI", "mustafa")
    monkeypatch.setattr(ct, "too_tight", lambda *a: None)
    seri = [SERI[0], uc_mum, *SERI[2:]]
    t0 = 2_000_000 * M
    m = [Candle(t0 + i * M, *x) for i, x in enumerate(seri)]
    monkeypatch.setattr(ct, "now_ms", lambda: t0 + len(m) * M + 60_000)
    setup = ct.to_dict(ct.Setup(direction="DOWN", htf_step=M, start=t0, invalid=102.0, height=2.0, line=100.0))
    rec = {"symbol": "XUSDT", "htf": "1h", "ltf": "15m", "tfler": "1h", "formasyon": "doji", "ilk": "i", "kutu_hacim": 2.0,
           "notified": [], "last": 0, "setup": setup}
    mesaj = []
    live = ct.Live.__new__(ct.Live)
    live.cfg, live.tg = ct.Cfg(), NS(send=mesaj.append)
    live.st = {"seen": {}, "setups": {"k": rec}}
    live._denge = lambda *a: None
    live.cuzdan = None
    live._step("k", rec, m)
    return live.st["setups"], [x for x in mesaj if "limit emir" in x]


DOJI_UC, DUZ_UC = (101.35, 101.8, 100.9, 101.4), (100.9, 101.8, 100.8, 101.6)


def test_donus_doji_sarti(monkeypatch):
    s, msj = _adim(monkeypatch, "sart", DOJI_UC)
    assert "emir" in s["k"]["notified"] and "dönüş mumu doji" in msj[0]
    s, msj = _adim(monkeypatch, "sart", DUZ_UC)
    assert not s and not msj                                              # doji değil → emir yok
    s, msj = _adim(monkeypatch, "isaret", DUZ_UC)
    assert msj and "dönüş mumu doji" not in msj[0]
    assert "dönüş mumu doji" not in _adim(monkeypatch, "0", DOJI_UC)[1][0]


def test_donus_doji_ayari(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    monkeypatch.delenv("MUSTAFA_DONUS_DOJI", raising=False)
    assert ct.Cfg().mus_donus_doji == "isaret"
    monkeypatch.setenv("MUSTAFA_DONUS_DOJI", "şart")
    assert ct.Cfg().mus_donus_doji == "isaret"
