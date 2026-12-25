"""Katalog 39: sahibine giden uyarılar kaybolmaz."""
import logging

import bot


def tg(monkeypatch, yanitlar):
    """yanitlar: her istekte dönecek sözlük ya da fırlatılacak hata; gidenler listesi döner."""
    t, giden = bot.Telegram("1:x", ["7"]), []

    def api(metod, **p):
        giden.append(p)
        y = yanitlar.pop(0) if yanitlar else {"ok": True}
        if isinstance(y, Exception):
            raise y
        return y
    monkeypatch.setattr(t, "_api", api)
    return t, giden


def test_sahip_mesaji_kuyrukta(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    t, giden = tg(monkeypatch, [OSError("ağ yok"), {"ok": False, "error_code": 502}])
    t.send_sahip("🚨 <b>STOP KONULAMADI</b>")
    t.sahip_kuyrugu()
    assert len(giden) == 2 and len(t.kuyruk) == 1 and "STOP KONULAMADI" in caplog.text
    t.send_sahip("ikinci")
    assert [g["text"] for g in giden[2:]] == ["🚨 <b>STOP KONULAMADI</b>", "ikinci"] and t.kuyruk == []


def test_sahip_mesaji_bicim_hatasi(monkeypatch):
    t, giden = tg(monkeypatch, [{"ok": False, "error_code": 400, "description": "can't parse entities"}])
    t.send_sahip("🚨 <b>X</b> hata: <html>502</html>")
    assert "parse_mode" not in giden[1] and giden[1]["text"] == "🚨 X hata: <html>502</html>" and t.kuyruk == []


def test_kalici_ret_kuyrugu_tikamaz(monkeypatch):
    t, giden = tg(monkeypatch, [{"ok": False, "error_code": 403, "description": "blocked"}])
    t.send_sahip("a")
    t.send_sahip("b")
    assert [g["text"] for g in giden] == ["a", "b"] and t.kuyruk == []
