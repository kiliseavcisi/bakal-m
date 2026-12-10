"""Telegram komutlari: /durum /pozisyonlar /rapor /dur /baslat /yardim (sadece yetkili sohbetler).
Ayrica bota yazan tum sohbetleri chats.json'a kaydeder (alici bulma icin)."""
from __future__ import annotations
import json, threading, time, httpx
from config import APP_DIR
from live import notifier as tg, stats

CHATS = APP_DIR / "chats.json"


def known_chats():
    try:
        return json.loads(CHATS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _remember(c):
    d = known_chats()
    d[str(c["id"])] = c.get("first_name") or c.get("title") or c.get("username") or ""
    try:
        CHATS.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


class Commands:
    def __init__(self, get_engine, get_settings, start_cb=None, stop_cb=None):
        self.get_engine, self.get_settings = get_engine, get_settings
        self.start_cb, self.stop_cb = start_cb, stop_cb
        self.running = False; self.offset = 0

    def start(self):
        if self.running:
            return
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self.running = False

    def reply(self, cid, text):
        s = self.get_settings()
        try:
            httpx.post(f"https://api.telegram.org/bot{s.telegram_token}/sendMessage",
                       json={"chat_id": cid, "text": text, "parse_mode": "HTML"}, timeout=15)
        except Exception:
            pass

    def handle(self, cid, text):
        s = self.get_settings(); e = self.get_engine()
        if str(cid) not in tg.chat_ids(s):
            return "Yetkisiz sohbet."
        cmd = text.strip().split()[0].split("@")[0].lower()
        if cmd in ("/start", "/yardim", "/help"):
            return "Komutlar: /durum /pozisyonlar /rapor /dur /baslat"
        if cmd == "/durum":
            if not e:
                return "Bot kapalı."
            return (f"Durum: <b>{e.status}</b> {e.progress}\nAçık işlem: {len(e.store.open_trades())}  "
                    f"Bekleyen: {len(e.store.pending())}" + (f"\nSon hata: {e.last_error}" if e.last_error else ""))
        if cmd == "/pozisyonlar":
            rows = e.store.open_trades() if e else []
            if not rows:
                return "Açık pozisyon yok."
            return "\n".join(f"{r['symbol']} {r['direction']} giriş {r['entry']:.6g} stop {r['stop']:.6g}" for r in rows)
        if cmd == "/rapor":
            if not e:
                return "Bot kapalı."
            sm = stats.summary(stats.filter_period(e.store.all_trades(), "7g"))
            return (f"Son 7 gün: {sm['islem']} işlem, kazanç %{sm['kazanc_%']}, {sm['toplam_R']:+.2f}R, "
                    f"net {sm['net_usdt']:+.2f} USDT, max düşüş {sm['max_dd_R']}R")
        if cmd == "/dur":
            if self.stop_cb:
                self.stop_cb(); return "Bot durduruluyor."
            return "Bu komut burada kullanılamıyor."
        if cmd == "/baslat":
            if self.start_cb:
                self.start_cb(); return "Bot başlatılıyor."
            return "Bu komut burada kullanılamıyor."
        return "Bilinmeyen komut. /yardim"

    def _loop(self):
        while self.running:
            s = self.get_settings()
            try:
                r = httpx.get(f"https://api.telegram.org/bot{s.telegram_token}/getUpdates",
                              params={"offset": self.offset, "timeout": 0, "limit": 50}, timeout=15).json()
                for u in r.get("result", []):
                    self.offset = u["update_id"] + 1
                    m = u.get("message") or {}
                    c = m.get("chat")
                    if c:
                        _remember(c)
                    if c and (m.get("text") or "").startswith("/"):
                        self.reply(c["id"], self.handle(c["id"], m["text"]))
            except Exception:
                pass
            time.sleep(3)
