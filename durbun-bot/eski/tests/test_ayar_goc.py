import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canli_test as ct  # noqa: E402


def _calistir(tmp_path, monkeypatch, icerik, once=None):
    (tmp_path / ".env").write_text(icerik, encoding="utf-8")
    monkeypatch.setattr(ct, "HERE", tmp_path)
    for k in ("AYAR_GOC", "MUSTAFA_GIRIS", "MUSTAFA_BIAS", "MUSTAFA_UC_HACIM", "MUSTAFA_CIKIS",
              "MUSTAFA_FIB", "MUSTAFA_FORMASYON"):
        monkeypatch.delenv(k, raising=False)
    if once:
        monkeypatch.setenv("AYAR_GOC", once)
    ct._GOC_NOTU.clear()
    ct.ayar_goc()
    satir = dict(x.split("=", 1) for x in (tmp_path / ".env").read_text(encoding="utf-8").splitlines() if "=" in x)
    return satir


def test_eski_env_yeni_varsayilana(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_GIRIS=kenar\nMUSTAFA_CIKIS=mustafa\nMUSTAFA_BIAS=bos\n")
    assert s["MUSTAFA_GIRIS"] == "ic" and s["MUSTAFA_CIKIS"] == "kademe"
    assert s["MUSTAFA_BIAS"] == "bos"            # 13c'den gelmeyen bilinçli 'bos' seçimine dokunulmaz
    assert s["AYAR_GOC"] == ct.AYAR_GOC


def test_bilerek_secilen_deger_korunur(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_GIRIS=ic2\nAYAR_GOC=20261212\n", once="20261212")
    assert s["MUSTAFA_GIRIS"] == "ic2"


def test_13c_geri_alinir(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_BIAS=bos\nMUSTAFA_UC_HACIM=1.0\nAYAR_GOC=20261213\n", once="20261213")
    assert s["MUSTAFA_BIAS"] == "yapi15" and s["MUSTAFA_UC_HACIM"] == "0"   # bos -> bosyapi -> yapi15


def test_guncel_env_dokunulmaz(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, f"MUSTAFA_BIAS=bos\nAYAR_GOC={ct.AYAR_GOC}\n", once=ct.AYAR_GOC)
    assert s["MUSTAFA_BIAS"] == "bos" and not ct._GOC_NOTU


def test_bosyapi_yapi15e_gecer(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_BIAS=bosyapi\nAYAR_GOC=20261215b\n", once="20261215b")
    assert s["MUSTAFA_BIAS"] == "yapi15" and s["AYAR_GOC"] == ct.AYAR_GOC


def test_yapi15_sonrasi_bilincli_bosyapi_korunur(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, f"MUSTAFA_BIAS=bosyapi\nAYAR_GOC={ct.AYAR_GOC}\n", once=ct.AYAR_GOC)
    assert s["MUSTAFA_BIAS"] == "bosyapi"


def test_hacimli_kutu_gocu(tmp_path, monkeypatch):
    s = _calistir(tmp_path, monkeypatch, "MUSTAFA_FIB=0.618\nMUSTAFA_FORMASYON=durbun\nAYAR_GOC=20261218\n", once="20261218")
    assert s["MUSTAFA_FIB"] == "0.5" and s["MUSTAFA_FORMASYON"] == "durbun,nal,doji"
    s = _calistir(tmp_path, monkeypatch, f"MUSTAFA_FIB=0.618\nAYAR_GOC={ct.AYAR_GOC}\n", once=ct.AYAR_GOC)
    assert s["MUSTAFA_FIB"] == "0.618"            # sonradan bilerek seçilen korunur
