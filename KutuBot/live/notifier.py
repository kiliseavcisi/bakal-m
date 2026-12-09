"""Telegram: sadece onemli olaylar. Her taramada mesaj YOK."""
from __future__ import annotations
import httpx, time

_last_err = {"ts": 0, "msg": ""}


def _send(s, text):
    if not (s.telegram_enabled and s.telegram_token and s.telegram_chat_id):
        print("[TG kapali]", text); return
    try:
        httpx.post(f"https://api.telegram.org/bot{s.telegram_token}/sendMessage",
                   json={"chat_id": s.telegram_chat_id, "text": text,
                         "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
    except Exception as e:
        print("Telegram hatasi:", e)


def order_placed(s, t):
    _send(s, (f"🟡 <b>EMİR VERİLDİ</b>\n<b>{t['symbol']}</b> · {t['direction'].upper()} · "
              f"kutu {t['box_tf']} / onay {t['confirm_tf']}\n"
              f"Giriş: <code>{t['entry']:.6g}</code>  Stop: <code>{t['stop']:.6g}</code>\n"
              f"Risk: 1R = {abs(t['entry']-t['stop'])/t['entry']*100:.2f}%  "
              f"Kaldıraç: {t['leverage']:.1f}x\nFormasyon: {t['pattern']}"))


def order_filled(s, t):
    _send(s, (f"🟢 <b>POZİSYON AÇILDI</b>\n<b>{t['symbol']}</b> · {t['direction'].upper()}\n"
              f"Giriş: <code>{t['entry']:.6g}</code>  Stop: <code>{t['stop']:.6g}</code>  "
              f"Miktar: {t['qty']:.4g}"))


def stop_moved(s, sym, new_stop, note):
    _send(s, f"🔧 <b>STOP KAYDI</b> · <b>{sym}</b>\nYeni stop: <code>{new_stop:.6g}</code> ({note})")


def partial(s, sym, name, price, frac):
    _send(s, f"💰 <b>{name}</b> · <b>{sym}</b>\n%{frac*100:.0f} kapatıldı @ <code>{price:.6g}</code>")


def closed(s, sym, reason, r):
    icon = "✅" if r > 0 else "❌"
    _send(s, f"{icon} <b>İŞLEM KAPANDI</b> · <b>{sym}</b>\nSonuç: <b>{r:+.2f}R</b> ({reason})")


def daily(s, stats, open_n, pending_n):
    _send(s, (f"📊 <b>GÜNLÜK ÖZET</b>\nKapanan: {stats['islem']}  Sonuç: "
              f"<b>{stats.get('toplam_R',0):+.2f}R</b>\nİsabet: %{stats.get('kazanc_%',0)}  "
              f"Açık: {open_n}  Bekleyen: {pending_n}"))


def error(s, msg):
    """Ayni hatayi 1 saatte bir tekrar etme."""
    now = time.time()
    if msg == _last_err["msg"] and now - _last_err["ts"] < 3600:
        return
    _last_err.update({"ts": now, "msg": msg})
    _send(s, f"⚠️ <b>BOT HATASI</b>\n{msg}")
