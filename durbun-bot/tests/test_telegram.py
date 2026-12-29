"""Katalog 39: sahibine giden uyarılar kaybolmaz."""
import logging
import threading
import time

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


def test_telegram_yavasken_bot_beklemez():
    """131: Telegram yanıt vermezken bot beklemez; mesajlar sırasını korur, komut dinleme hepsinin önüne geçer."""
    kapi, olan = threading.Event(), []

    class Yavas:
        chat_ids = ["7"]

        def send(self, m):
            kapi.wait(10)
            if m == "hatalı":
                raise RuntimeError("bot1:GIZLI")
            olan.append(m)

        def send_photo(self, png, yazi=""):
            return 0

        def dinle(self, sifre=""):
            olan.append(f"dinle {sifre}")

        def sahip_kuyrugu(self):
            olan.append("kuyruk")
        send_sahip = send
    p, bas = bot.Postaci(Yavas()), time.monotonic()
    p.send("1")
    while p.is_.qsize():
        time.sleep(0.01)
    p.send_sahip("2")
    p.send("hatalı")
    assert p.send_photo(b"x", "resim yazısı") == 1
    for _ in range(3):
        p.sahip_kuyrugu()
        p.dinle("s")
    assert time.monotonic() - bas < 5 and olan == [] and p.chat_ids == ["7"]
    kapi.set()
    p.is_.join()
    assert olan == ["1", "dinle s", "2", "resim yazısı", "kuyruk"]


def test_telegram_sirasi_tasmaz(monkeypatch):
    """131: uzun kesintide sıra sınırsız büyümez, dinleme yine de sıraya girer."""
    monkeypatch.setattr(bot.Postaci, "EN_COK", 5)
    monkeypatch.setattr(bot.Postaci, "_calis", lambda self: None)
    p = bot.Postaci(None)
    for i in range(20):
        p._koy(1, print, i)
    p._koy(0, print, tek="dinle")
    assert p.is_.qsize() == 6 and p.is_.get()[2] == "dinle"
