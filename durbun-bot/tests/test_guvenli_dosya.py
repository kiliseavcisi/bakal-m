import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import guvenli_dosya as G  # noqa: E402


def _kilitli(n_kez):
    """İlk n_kez çağrıda Windows'taki gibi PermissionError veren os.replace."""
    gercek = os.replace
    sayac = {"n": 0}

    def sahte(a, b):
        sayac["n"] += 1
        if sayac["n"] <= n_kez:
            raise PermissionError(5, "Erişim engellendi")
        return gercek(a, b)
    return sahte, sayac


def test_kilit_gecici_ise_tekrar_dener_ve_yazar(tmp_path, monkeypatch):
    hedef = tmp_path / "durum.json"
    hedef.write_text("eski")
    sahte, sayac = _kilitli(3)
    monkeypatch.setattr(G.os, "replace", sahte)
    G.atomik_yaz(hedef, "yeni", bekle=lambda s: None)
    assert hedef.read_text() == "yeni" and sayac["n"] == 4
    assert not list(tmp_path.glob("*.tmp"))


def test_kilit_kalici_ise_hata_eski_dosya_saglam_tmp_kalmaz(tmp_path, monkeypatch):
    hedef = tmp_path / "durum.json"
    hedef.write_text("eski")
    sahte, _ = _kilitli(99)
    monkeypatch.setattr(G.os, "replace", sahte)
    try:
        G.atomik_yaz(hedef, "yeni", bekle=lambda s: None)
        assert False, "hata bekleniyordu"
    except PermissionError:
        pass
    assert hedef.read_text() == "eski"
    assert not list(tmp_path.glob("*.tmp"))


def test_kaydet_kilitte_cokmez(tmp_path, monkeypatch):
    """Durum dosyası kilitliyken bot çökmez, üçüncü turda sahibine bir kez söyler."""
    import sade
    sahip = []
    b = sade.Bot(sade.Ayar(), type("T", (), {"send_sahip": lambda self, m: sahip.append(m)})(), {"setups": {}, "gorulen": {}, "elenen": []})
    monkeypatch.setattr(sade, "DURUM", tmp_path / "canli_state_sade.json")

    def kilitli(*a):
        raise PermissionError(5, "Erişim engellendi")
    monkeypatch.setattr(sade, "atomik_yaz", kilitli)
    for _ in range(5):
        b.kaydet()
    assert len(sahip) == 1


def test_eski_tmp_temizlenir(tmp_path):
    eski = tmp_path / "canli_state_sade.tmp"
    eski2 = tmp_path / "canli_state_sade.json.123.ab.tmp"
    for p in (eski, eski2):
        p.write_text("x")
        os.utime(p, (1, 1))
    G.eski_tmp_temizle(tmp_path, "canli_state_sade.json")
    assert not eski.exists() and not eski2.exists()
