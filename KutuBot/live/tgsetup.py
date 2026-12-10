"""Telegram baglanti yardimcilari: bot dogrulama, chat id'yi OTOMATIK bulma, .env kaydi."""
from __future__ import annotations
import httpx


def _call(token, method, **params):
    r = httpx.get(f"https://api.telegram.org/bot{token}/{method}", params=params, timeout=15)
    try:
        d = r.json()
    except Exception:
        raise RuntimeError(f"Telegram yaniti okunamadi (HTTP {r.status_code})")
    if not d.get("ok"):
        raise RuntimeError(d.get("description", f"HTTP {r.status_code}"))
    return d["result"]


def get_me(token):
    """Token gecerliyse bot bilgisini dondurur, degilse RuntimeError."""
    return _call(token.strip(), "getMe")


def find_chat_id(token):
    """Bota yazilmis son mesajlardan chat id bulur. Yoksa None."""
    ups = _call(token.strip(), "getUpdates", limit=100, timeout=0)
    for u in reversed(ups):
        for key in ("message", "channel_post", "my_chat_member", "edited_message"):
            c = (u.get(key) or {}).get("chat")
            if c and "id" in c:
                return str(c["id"]), (c.get("first_name") or c.get("title") or c.get("username") or "")
    return None


def find_chat_ids(token):
    """Bota yazmis TUM sohbetler (siz, arkadasiniz, gruplar): [(id, isim), ...]"""
    ups = _call(token.strip(), "getUpdates", limit=100, timeout=0)
    out = {}
    for u in ups:
        for key in ("message", "channel_post", "my_chat_member", "edited_message"):
            c = (u.get(key) or {}).get("chat")
            if c and "id" in c:
                out[str(c["id"])] = c.get("first_name") or c.get("title") or c.get("username") or ""
    try:                                          # komut dinleyicisinin gordugu sohbetler
        from live.tgbot import known_chats
        for k, v in known_chats().items():
            out.setdefault(k, v)
    except Exception:
        pass
    return list(out.items())


def send_test(token, chat_id, text="✅ KutuBot bağlandı. Sinyaller bu sohbete gelecek."):
    return _call(token.strip(), "sendMessage", chat_id=chat_id, text=text)


def save_env(path, updates: dict):
    """.env icinde ilgili anahtarlari gunceller, digerlerine dokunmaz."""
    import pathlib, secrets_store
    SECRET = {"TELEGRAM_TOKEN", "BINANCE_API_KEY", "BINANCE_API_SECRET"}
    updates = {k: (secrets_store.encrypt(v) if k in SECRET else v) for k, v in updates.items()}
    p = pathlib.Path(path)
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    done = set()
    for i, ln in enumerate(lines):
        k = ln.split("=", 1)[0].strip()
        if k in updates:
            lines[i] = f"{k}={updates[k]}"; done.add(k)
    for k, v in updates.items():
        if k not in done:
            lines.append(f"{k}={v}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
