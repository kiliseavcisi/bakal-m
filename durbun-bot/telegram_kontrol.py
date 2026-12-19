"""Telegram abonelik kontrolü: bot adı, webhook, aboneler, dinleyen pencere. TELEGRAM_KONTROL.bat çalıştırır."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

from bot import ABONE_FILE, aboneler, load_env

HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)  # exe: kendi klasörü


def rapor() -> list[str]:
    """Kontrol sonuçlarını satır satır döndürür (panel de kullanır)."""
    out: list[str] = []
    print = out.append  # noqa: A001
    load_env()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("❌ .env içinde TELEGRAM_BOT_TOKEN yok.")
        return out
    api = lambda m: requests.post(f"https://api.telegram.org/bot{token}/{m}", timeout=20).json()  # noqa: E731
    me = api("getMe")
    if not me.get("ok"):
        print(f"❌ Token geçersiz: {me.get('description')}")
        return out
    print(f"✅ Bot: @{me['result']['username']}  ← arkadaşın bu adı Telegram'da aratıp BAŞLAT'a basmalı")
    wh = api("getWebhookInfo").get("result", {})
    if wh.get("url"):
        print("⚠️  Botta webhook var: /start mesajları başka yere gidiyor. Bot penceresi açılınca otomatik kaldırılır.")
    else:
        print("✅ Webhook yok")
    k = HERE / "telegram_dinleyici.json"
    try:
        d = json.loads(k.read_text())
        fark = time.time() - d.get("t", 0)
        if fark < 180:
            print(f"✅ /start'ı dinleyen pencere çalışıyor ({d.get('kim')}, {int(fark)} sn önce)")
        else:
            print(f"❌ Dinleyen pencere {int(fark // 60)} dk'dır sessiz. BASLAT_MUSTAFA.bat açık mı?")
    except (FileNotFoundError, json.JSONDecodeError):
        print("❌ Henüz hiçbir pencere /start dinlemedi. Bot yeni sürüm değil ya da çalışmıyor:")
        print("   son sürümü indirip BASLAT_MUSTAFA.bat ile yeniden başlat.")
    sifre = os.getenv("ABONE_SIFRE", "").strip()
    print("🔒 Şifre: " + (f"var → arkadaşın '/start {sifre}' yazmalı" if sifre else "yok → '/start' yeterli"))
    liste = aboneler()
    print(f"\nAboneler ({ABONE_FILE.name}): {len(liste)}")
    for a in liste:
        print(f"  - {a.get('ad') or '?'}  (id {a['id']})")
    return out


def main() -> None:
    try:
        satirlar = rapor()
    except requests.RequestException as e:
        satirlar = [f"❌ Telegram'a bağlanılamadı: {e}"]
    for x in satirlar:
        print(x)


if __name__ == "__main__":
    main()
