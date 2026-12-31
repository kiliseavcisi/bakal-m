"""Tek seferlik kolay kurulum: token'ı sorar, chat id'yi bulur, .env dosyasını yazar,
Telegram'a deneme mesajı gönderir. KURULUM.bat bu dosyayı çalıştırır."""
from __future__ import annotations

import re
import sys
import os
from pathlib import Path

try:
    import requests
except ImportError:
    print("requests paketi yok. Önce şunu çalıştır:  python -m pip install requests")
    sys.exit(1)

HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)  # exe: kendi klasörü
ENV = HERE / ".env"
EXAMPLE = HERE / ".env.example"


def api(token: str, method: str, **params):
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=20)
    return r.json()


def set_keys(text: str, values: dict) -> str:
    lines = text.splitlines()
    for key, val in values.items():
        for i, line in enumerate(lines):
            if line.split("=", 1)[0].strip() == key:
                lines[i] = f"{key}={val}"
                break
        else:
            lines.append(f"{key}={val}")
    return "\n".join(lines) + "\n"


def find_chat(token: str):
    res = api(token, "getUpdates").get("result", [])
    for u in reversed(res):
        msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        chat = msg.get("chat")
        if chat:
            return chat["id"], chat.get("first_name") or chat.get("title") or ""
    return None, None


def main() -> None:
    print("=" * 50)
    print("   DÜRBÜN BOT KURULUMU")
    print("=" * 50)
    print()
    token = input("1) BotFather'ın verdiği TOKEN'ı buraya yapıştır ve Enter'a bas:\n   ").strip()
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]{30,}", token):
        print("\n   Bu bir token'a benzemiyor. Örnek: 123456789:AAH...  Tekrar dene.")
        return
    try:
        me = api(token, "getMe")
    except requests.RequestException as e:
        print(f"\n   Telegram'a bağlanılamadı (internet bağlantını kontrol et): {e}")
        return
    if not me.get("ok"):
        print("\n   Telegram bu token'ı kabul etmedi. BotFather'dan token'ı tekrar kopyala.")
        return
    name = me["result"]["username"]
    print(f"\n   Bot bulundu: @{name}")

    print(f"\n2) Telegram'da şu adresi aç:  t.me/{name}")
    print("   BAŞLAT düğmesine bas (ya da /start yaz).")
    chat_id = None
    for _ in range(5):
        input("   Bastıktan sonra buraya dön ve Enter'a bas... ")
        chat_id, who = find_chat(token)
        if chat_id:
            break
        print("   Henüz mesaj görünmüyor. Bota /start yazıp tekrar Enter'a bas.")
    if not chat_id:
        print("\n   Mesaj bulunamadı. Kurulumu tekrar çalıştır.")
        return
    print(f"   Sohbet bulundu: {who} ({chat_id})")

    base = ENV.read_text(encoding="utf-8") if ENV.exists() else (
        EXAMPLE.read_text(encoding="utf-8") if EXAMPLE.exists() else "")
    ENV.write_text(set_keys(base, {"TELEGRAM_BOT_TOKEN": token, "TELEGRAM_CHAT_ID": chat_id}),
                   encoding="utf-8")
    print("\n3) Ayarlar kaydedildi (.env dosyası).")

    sent = api(token, "sendMessage", chat_id=chat_id,
               text="✅ Kurulum tamam! " + ("Botu başlatmak için BASLAT.bat dosyasına çift tıkla."
                                          if sys.platform.startswith("win") else "Bot sunucuda başlatılıyor."))
    if sent.get("ok"):
        print("   Telegram'a deneme mesajı gönderildi, kontrol et.")
    else:
        print(f"   Deneme mesajı gönderilemedi: {sent}")
    print("\n" + "=" * 50)
    print("   KURULUM BİTTİ." + (" Şimdi BASLAT.bat'a çift tıkla." if sys.platform.startswith("win") else ""))
    print("=" * 50)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
