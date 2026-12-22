"""Tek hacimli kutu kuralı (ALGORITMA.md H1-H7, katalog 73-79)."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402
from pattern import Candle  # noqa: E402
from strategy import (CHOCH_BEKLENIYOR, GERI_TEST_BEKLENIYOR, POZISYONDA, Params, Setup, cakisma_entry,  # noqa: E402
                      kutu_hacmi)

M = 900_000
SAAT = 3_600_000


def _hacim(once, kutu):
    return [Candle(i * M, 1, 1, 1, 1, v) for i, v in enumerate(once + kutu)]


def test_kutu_hacmi_orani():
    assert kutu_hacmi(_hacim([10.0] * 20, [20.0] * 4), 23) == 2.0
    # sonraki mum oranı değiştirmez (gelecek bilgisi yok)
    assert kutu_hacmi(_hacim([10.0] * 20, [20.0] * 4 + [999.0]), 23) == 2.0


def test_kutu_hacmi_veri_yok():
    c = _hacim([10.0] * 20, [20.0] * 4)
    assert kutu_hacmi(c, 22) is None and kutu_hacmi(c, 24) is None and kutu_hacmi([], 0) is None
    assert kutu_hacmi(_hacim([0.0] * 20, [20.0] * 4), 23) is None
    assert kutu_hacmi(_hacim([10.0] * 20, [float("nan")] * 4), 23) is None


# ---------------------------------------------------------------- giriş: kırılım ve fib kutunun içinde
SERI = [(98, 99, 97.5, 98.5), (98.5, 100.6, 98.4, 100.4), (100.4, 100.9, 100.5, 100.8),
        (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 100.3, 100.4), (100.4, 101.3, 100.5, 101.2),
        (101.2, 101.5, 100.9, 101.0), (101.0, 101.1, 100.6, 100.7)]


def _gir(son, line=100.0, invalid=102.0, **kw):
    m = [Candle(i * M, *x) for i, x in enumerate(SERI + [son])]
    s = Setup(direction="DOWN", htf_step=M, start=0, invalid=invalid, height=2.0, line=line)
    return cakisma_entry(s, m, Params(mus_fib=0.5, **kw), giris="ic")


def test_fib_yarisi_kutu_icinde():
    s = _gir((100.7, 100.8, 100.0, 100.1), fib_ici=True)      # uç 101.5, karşı uç 100.0 -> yarısı 100.75
    assert s.stage == GERI_TEST_BEKLENIYOR and abs(s.H - 100.75) < 1e-9 and s.extra["kirilan"] == 100.3


def test_fib_kutu_disi_emir_yok():
    dusus = (100.7, 100.8, 97.0, 97.2)                        # yarısı 99.25: kutunun (100-102) altında
    s = _gir(dusus, fib_ici=True)
    assert s.stage == CHOCH_BEKLENIYOR and "tetik" not in s.extra
    assert _gir(dusus).stage == GERI_TEST_BEKLENIYOR           # şart kapalıyken eskisi gibi


# ---------------------------------------------------------------- tarama
def _tara(monkeypatch, kutu_v, esik=1.5, forms=("durbun", "nal"), ad="durbun", tfs=("1h", "2h")):
    """Her TF'de son 4 mumda aynı yönlü, birbiriyle çakışan kutu."""
    simdi = 1_800_000_000_000
    istek = []

    def mumlar(sym, tf, limit):
        istek.append((tf, limit))
        st = ct.data.INTERVAL_MS[tf]
        t1 = simdi // st * st
        return [Candle(t1 - (40 - i) * st, 100, 102, 98, 100, kutu_v if i >= 36 else 10.0) for i in range(40)]

    sig = NS(direction="DOWN", line=100.0)
    son = lambda w: w[-1].volume == kutu_v and w[0].volume == kutu_v and kutu_v != 10.0   # noqa: E731
    monkeypatch.setattr(ct.data, "fetch_artimli", mumlar)
    monkeypatch.setattr(ct, "now_ms", lambda: simdi)
    monkeypatch.setattr(ct, "detect", lambda w, **k: sig if ad == "durbun" and son(w) else None)
    monkeypatch.setattr(ct, "detect_nal", lambda w, **k: sig if ad == "nal" and son(w) else None)
    monkeypatch.setattr(ct, "nal_box", lambda s: (100.0, 102.0))
    self = NS(cfg=NS(mus_tfs=list(tfs), strict=False, nal_tanim="kb", mus_tek_tfs=list(tfs), directions={"UP", "DOWN"},
                     formasyonlar=list(forms), mus_doji=0.1, mus_kutu_hacim=esik, mus_conf="orantili"),
              st={"seen": {}, "setups": {}}, _lock=threading.RLock(), _errors=[],
              _scan_supurme=lambda s: 0, _scan_guclu=lambda s: 0, _scan_rover=lambda s, f: 0)
    n = ct.Live._scan_mustafa(self, "XUSDT")[0]
    assert not self._errors
    return n, self, istek


def test_cakisma_kurulumu_yok_tek_kutular_var(monkeypatch):
    n, self, _ = _tara(monkeypatch, 20.0)
    assert n == 2 and sorted(r["tfler"] for r in self.st["setups"].values()) == ["1h", "2h"]
    assert all(r["kutu_hacim"] == 2.0 for r in self.st["setups"].values())


def test_hacimsiz_kutu_acilmaz(monkeypatch):
    assert _tara(monkeypatch, 12.0)[0] == 0
    assert _tara(monkeypatch, 12.0, esik=0.0)[0] == 2          # şart kapalı
    n, self, _ = _tara(monkeypatch, float("inf"))              # bozuk hacim -> None -> açılmaz
    assert n == 0 and not self.st["seen"]


def test_at_nali_da_alinir_ve_ayar_uygulanir(monkeypatch):
    n, self, _ = _tara(monkeypatch, 20.0, ad="nal")
    assert n == 2 and all(r["formasyon"] == "nal" for r in self.st["setups"].values())
    assert _tara(monkeypatch, 20.0, ad="nal", forms=("durbun",))[0] == 0


def test_en_az_60_mum(monkeypatch):
    _, _, istek = _tara(monkeypatch, 20.0, tfs=("1h", "1d", "1w"))
    assert all(lim >= 60 for _, lim in istek)


# ---------------------------------------------------------------- güncelleme (H7)
def _eski(rec, esik=1.5):
    self = NS(cfg=NS(mus_kutu_hacim=esik), st={"seen": {"k": 1}, "setups": {"k": rec}})
    return ct.Live._kutu_kurali_eski(self, "k", rec), self.st


def _rec(**kw):
    return {"tfler": "1h", "notified": [], "setup": {"stage": "KUTU"}, **kw}


def test_eski_cakisma_silinir():
    sil, st = _eski(_rec(tfler="1h+2h", kutu_hacim=9.0))
    assert sil and not st["setups"] and "k" in st["seen"]      # çift geri gelmesin
    sil, st = _eski(_rec())                                    # hacmi bilinmeyen tek kutu: yeniden taranır
    assert sil and not st["setups"] and "k" not in st["seen"]


def test_acik_isleme_dokunulmaz():
    for r in (_rec(tfler="1h+2h", setup={"stage": POZISYONDA}), _rec(tfler="1h+2h", notified=["emir"]),
              _rec(tur="supurme"), _rec(kutu_hacim=1.5)):
        sil, st = _eski(r)
        assert not sil and st["setups"]
    assert not _eski(_rec(), esik=0.0)[0]


def test_ayarlar(monkeypatch):
    monkeypatch.setenv("MODEL", "mustafa")
    for k in ("MUSTAFA_FIB", "MUSTAFA_KUTU_HACIM", "MUSTAFA_FORMASYON", "MUSTAFA_GIRIS"):
        monkeypatch.delenv(k, raising=False)
    c = ct.Cfg()
    assert (c.p.mus_fib, c.mus_kutu_hacim, c.p.fib_ici) == (0.5, 1.5, True) and c.formasyonlar == ["durbun", "nal", "doji"]
    assert c.params("15m", "1h").fib_ici and c.params("15m", "1h").mus_fib == 0.5
    monkeypatch.setenv("MUSTAFA_FIB", "abc")
    monkeypatch.setenv("MUSTAFA_KUTU_HACIM", "-3")
    c = ct.Cfg()
    assert c.p.mus_fib == 0.5 and c.mus_kutu_hacim == 1.5
