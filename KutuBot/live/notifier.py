"""Telegram: sadece onemli olaylar. Her taramada mesaj YOK."""
from __future__ import annotations
import httpx, time

_last_err = {"ts": 0, "msg": ""}


def chat_ids(s):
    return [c.strip() for c in str(s.telegram_chat_id).replace(";", ",").split(",") if c.strip()]


KINDS = {"signal": "sinyal", "order_placed": "islem", "order_filled": "islem", "stop_moved": "islem",
         "partial": "islem", "closed": "islem", "error": "hata", "alert": "hata", "daily": "ozet",
         "started": "sistem", "stopped": "sistem"}


def routes(s):
    import json
    try:
        d = json.loads(s.tg_routes) if s.tg_routes else {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _send(s, text, kind=None):
    import sys
    kind = kind or KINDS.get(sys._getframe(1).f_code.co_name, "genel")
    ids = chat_ids(s)
    if not (s.telegram_enabled and s.telegram_token and ids):
        print("[TG kapali]", text); return
    rt = routes(s)
    for cid in ids:                                     # birden fazla alici (arkadas, grup)
        if cid in rt and kind not in rt[cid] and kind != "genel":
            continue                                     # bu alici bu mesaj turunu istemiyor
        try:
            httpx.post(f"https://api.telegram.org/bot{s.telegram_token}/sendMessage",
                       json={"chat_id": cid, "text": text,
                             "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
        except Exception as e:
            print("Telegram hatasi:", e)


def alert(s, msg):
    _send(s, f"🛑 <b>{msg}</b>")


def started(s, mode):
    _send(s, (f"🚀 <b>KutuBot çalışmaya başladı</b>\nMod: <b>{mode}</b>\n"
              f"Kutu zaman dilimleri: {s.box_tfs}\nTarama aralığı: {s.scan_interval_min} dk\n"
              f"Coin sayısı: {s.universe_size}\nSinyaller bu sohbete gelecek."))


def stopped(s):
    _send(s, "⏹ <b>KutuBot durduruldu.</b>")


def signal(s, t):
    """Sadece bildirim: CHoCH + hacim onayli kurulum, 0.618 giris bolgesi."""
    long = t["direction"] == "long"
    r = abs(t["entry"] - t["stop"])
    sign = 1 if long else -1
    f = t.get("filters", {})
    _send(s, (f"{'🟢' if long else '🔴'} <b>SİNYAL · {t['symbol']} · {t['direction'].upper()}</b>\n"
              f"Formasyon: {t['pattern']} ({t['box_tf']}) → CHoCH {t['confirm_tf']}\n"
              f"Giriş (Fib 0.618): <code>{t['entry']:.6g}</code>\n"
              f"Stop: <code>{t['stop']:.6g}</code>  (1R = %{r/t['entry']*100:.2f})\n"
              f"Hedefler: 1.5R <code>{t['entry']+sign*1.5*r:.6g}</code> · "
              f"3R <code>{t['entry']+sign*3*r:.6g}</code>\n"
              f"Hacim: {f.get('hacim','-')} · Taker: {f.get('taker','-')}\n"
              f"⚠️ Fiyat 0.618 seviyesine geri gelirse (limit emir) geçerli. "
              f"Yatırım tavsiyesi değildir."))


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
