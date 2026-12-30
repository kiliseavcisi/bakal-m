"""Dürbün mum Telegram bildirim botu.

Kullanım:
    python bot.py              # tarayıcıyı başlatır
    python bot.py --chat-id    # bota mesaj attıktan sonra chat id'ni gösterir
    python bot.py --once       # tek tur tarar ve çıkar (cron için)
    python bot.py --test       # Telegram'a deneme mesajı yollar
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import collections
import queue
import re
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

import data
from guvenli_dosya import atomik_yaz
from pattern import Signal, detect

log = logging.getLogger("durbun")
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)  # exe: kendi klasörü
STATE_FILE = HERE / "state.json"


def load_env(path: Path | None = None) -> None:
    """Basit .env okuyucu (ek kütüphane gerektirmez)."""
    path = path or HERE / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def csv(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


# ---------------------------------------------------------------- Telegram
ABONE_FILE = HERE / "aboneler.json"
OFFSET_FILE = HERE / "telegram_offset.json"
KARSILAMA = (
    "👋 <b>Hoş geldin!</b> Bu bot kripto vadeli paritelerde (Binance USDT.P) hacimli kutu (dürbün, at nalı, engulf) + ChoCh + BoS "
    "kurulumlarını otomatik tarar ve <b>kâğıt üstünde</b> test eder.\n\n"
    "Gelecek mesajlar:\n"
    "📝 yeni işlem (giriş, stop, hedef)\n"
    "✅/❌ kapanan işlemin sonucu\n"
    "🗓 her gece günlük özet\n\n"
    "Komutlar: /dur (mesajları durdur) · /yardim\n"
    "<i>Yatırım tavsiyesi değildir. Risk yönetimi sana aittir.</i>")


def aboneler() -> list[dict]:
    try:
        return json.loads(ABONE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _abone_kaydet(liste: list[dict]) -> None:
    atomik_yaz(ABONE_FILE, json.dumps(liste, ensure_ascii=False, indent=1))


class Telegram:
    def __init__(self, token: str, chat_ids: list[str]):
        self.base = f"https://api.telegram.org/bot{token}"
        self.chat_ids = chat_ids
        self.secimler = collections.deque()      # FIB_YONTEMI.md F13: (kurulum no, al/gec, alındığı an ms); ana döngü işler

    def hedefler(self) -> list[str]:
        """.env'deki sohbetler + bota /start yazan aboneler (tekrarsız)."""
        out = list(self.chat_ids)
        for a in aboneler():
            if str(a["id"]) not in out:
                out.append(str(a["id"]))
        return out

    def _api(self, metod: str, **params):
        r = requests.post(f"{self.base}/{metod}", json=params, timeout=20)
        return r.json()

    def tanitim_ayarla(self) -> None:
        """Botun açılış ekranı: açıklama, kısa açıklama ve komut listesi."""
        try:
            wh = self._api("getWebhookInfo").get("result", {})
            if wh.get("url"):
                self._api("deleteWebhook")
                log.warning("Telegram: botta webhook vardı (%s), kaldırıldı; /start artık bu programa gelir.",
                            wh["url"].split("/")[2] if "//" in wh["url"] else "?")
            self._api("setMyDescription", description=(
                "Kripto vadeli paritelerde hacimli kutu (dürbün, at nalı, engulf), kutuya dönüş, "
                "ChoCh ve BoS kurulumlarını otomatik tarar; giriş, stop, hedef ve günlük özet mesajları gönderir. "
                "Kâğıt üstünde test, yatırım tavsiyesi değildir. Başlamak için BAŞLAT'a bas."))
            self._api("setMyShortDescription", short_description="Kripto kurulum sinyalleri (kâğıt üstünde test)")
            self._api("setMyCommands", commands=[
                {"command": "start", "description": "Mesajları almaya başla"},
                {"command": "dur", "description": "Mesajları durdur"},
                {"command": "yardim", "description": "Mesajların anlamı"}])
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram açılış ekranı ayarlanamadı: %s", e)

    def dinle(self, sifre: str = "") -> None:
        """Gelen /start, /dur, /yardim komutlarını işler (tek bir pencere çağırır)."""
        try:
            offset = json.loads(OFFSET_FILE.read_text()).get("offset", 0)
        except (FileNotFoundError, json.JSONDecodeError):
            offset = 0
        try:
            yanit = self._api("getUpdates", offset=offset, timeout=0, allowed_updates=["message", "callback_query"])
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram dinlenemedi (ağ): %s", e)
            return
        if not yanit.get("ok"):
            if yanit.get("error_code") == 409:
                if "webhook" in str(yanit.get("description", "")).lower():
                    self._api("deleteWebhook")  # eski webhook /start mesajlarını yutuyordu
                    log.warning("Telegram: botta webhook vardı, kaldırıldı. /start artık çalışır.")
                else:
                    log.warning("Telegram: bu bot başka bir programda da açık (aynı token iki yerde çalışıyor). "
                                "/start mesajları oraya gidiyor; diğer programı kapat.")
            else:
                log.warning("Telegram getUpdates hatası: %s", yanit.get("description"))
            return
        for u in yanit.get("result", []):
            offset = max(offset, u["update_id"] + 1)
            if u.get("callback_query"):
                self._dugme(u["callback_query"])
                continue
            msg = u.get("message") or {}
            chat, metin = msg.get("chat") or {}, (msg.get("text") or "").strip()
            if not chat or not metin:
                continue
            cid = str(chat["id"])
            ad = chat.get("first_name") or chat.get("title") or chat.get("username") or ""
            kelime, _, arg = metin.partition(" ")
            komut = "/" + kelime.lstrip("/").split("@")[0].lower()
            # eğik çizgisiz / yazım hatalı başlatmalar: "Start", "star", "Başlat", "basla"...
            if komut in ("/star", "/strat", "/stat", "/başlat", "/baslat", "/başla", "/basla"):
                komut = "/start"
            if komut in ("/stop", "/durdur"):
                komut = "/dur"
            liste = aboneler()
            log.info("Telegram mesajı: %s (%s): %s", ad, cid, metin[:40])
            if komut == "/start":
                if sifre and arg.strip() != sifre and cid not in self.chat_ids:
                    self._gonder_tek(cid, "🔒 Bu bot şifreli. Şifreyi botun sahibinden al ve <code>/start ŞİFRE</code> yaz.")
                    continue
                if cid not in self.chat_ids and all(str(a["id"]) != cid for a in liste):
                    liste.append({"id": cid, "ad": ad, "t": int(time.time())})
                    _abone_kaydet(liste)
                    log.info("Yeni abone: %s (%s)", ad, cid)
                self._gonder_tek(cid, KARSILAMA)
            elif komut in ("/acil", "/devam") and cid in self.chat_ids:
                # sadece sahip: cüzdandaki tüm emir/pozisyonları kapat ve yeni emri durdur / tekrar başlat
                import cuzdan
                cuzdan.Uygulayici.acil_ayarla(komut == "/acil")
                self._gonder_tek(cid, "🛑 Acil durdurma istendi: bot açtığı tüm borsa emir ve pozisyonlarını kapatacak, "
                                      "/devam yazılana kadar yeni emir vermeyecek." if komut == "/acil" else
                                 "▶️ Acil durdurma kaldırıldı: borsa emirleri yeniden verilebilir.")
                log.warning("Sahip komutu: %s", komut)
            elif komut == "/dur":
                _abone_kaydet([a for a in liste if str(a["id"]) != cid])
                self._gonder_tek(cid, "🔕 Mesajlar durduruldu. Tekrar başlamak için /start")
            elif komut in ("/yardim", "/yardım", "/help"):
                self._gonder_tek(cid, KARSILAMA)
            elif cid not in self.chat_ids and all(str(a["id"]) != cid for a in liste):
                ek = " ŞİFRE" if sifre else ""
                self._gonder_tek(cid, f"Mesajları almak için <code>/start{ek}</code> yaz ya da menüden /start seç.")
        OFFSET_FILE.write_text(json.dumps({"offset": offset}))

    def _dugme(self, q: dict) -> None:
        """Al/Geç düğmesi: yalnız sahibin sohbetinden, yalnız kendi düğmelerimiz."""
        m = re.fullmatch(r"fib:(al|gec):(\d{1,9})", str(q.get("data") or ""))
        sahip = str(((q.get("message") or {}).get("chat") or {}).get("id")) in self.chat_ids
        if m and sahip:
            import data
            self.secimler.append((int(m[2]), m[1], data._now_ms()))
        try:
            self._api("answerCallbackQuery", callback_query_id=q.get("id"), text="Alındı, bir dakika içinde onaylanır" if m and sahip else "Bu düğme sana ait değil")
        except Exception as e:  # noqa: BLE001  hata metninde token'lı adres olabilir
            log.debug("Düğme yanıtlanamadı: %s", type(e).__name__)

    def send_dugmeli(self, text: str, dugmeler: list) -> None:
        """Sahibe düğmeli mesaj; dugmeler: satır satır (yazı, veri)."""
        self.send_sahip(text, {"inline_keyboard": [[{"text": a, "callback_data": v} for a, v in s] for s in dugmeler]})

    def send_sahip(self, text: str, dugme: dict | None = None) -> None:
        """Sadece .env'deki sahibin sohbetlerine (hesap/bakiye bilgisi abonelere gitmesin). Ulaşmayan mesaj
        kuyrukta bekler, sahip_kuyrugu() her turda yeniden dener (katalog 39)."""
        log.info("Sahibe: %s", re.sub(r"<[^>]+>", "", text))
        kuyruk = self.__dict__.setdefault("kuyruk", [])
        kuyruk += [(cid, text, dugme) if dugme else (cid, text) for cid in self.chat_ids]
        del kuyruk[:-100]
        self.sahip_kuyrugu()

    def sahip_kuyrugu(self) -> None:
        kuyruk = self.__dict__.setdefault("kuyruk", [])
        while kuyruk:
            if not self._gonder_tek(*kuyruk[0]):
                return                    # sıra bozulmasın: sonraki turda buradan sürer
            kuyruk.pop(0)

    def _gonder_tek(self, cid: str, text: str, dugme: dict | None = None) -> bool:
        """False: ulaşmadı, yeniden denenmeli. True: gitti ya da Telegram kalıcı olarak reddetti."""
        for ek in ({"parse_mode": "HTML"}, {}):
            govde = text if ek else re.sub(r"</?(b|i|code|a)\b[^>]*>", "", text)
            try:
                r = self._api("sendMessage", chat_id=cid, text=govde[:4000], disable_web_page_preview=True, **ek, **({"reply_markup": dugme} if dugme else {}))
            except Exception as e:  # noqa: BLE001  hata metninde token'lı adres olabilir: yalnız türü
                log.warning("Telegram'a ulaşılamadı (%s), mesaj sırada bekliyor", type(e).__name__)
                return False
            if r.get("ok"):
                return True
            if r.get("error_code") != 400:       # 400: biçim bozuk olabilir, düz yazı denenir
                break
        log.warning("Telegram mesajı almadı (%s): %s", cid, r.get("description"))
        return r.get("error_code") not in (429, 500, 502, 503, 504)

    def send(self, text: str) -> None:
        """Gönder; Telegram sınırına (429) takılırsa bekleyip, ağ hatasında birkaç kez tekrar dener.
        4096 karakterden uzun mesajlar bölünür."""
        parcalar = [text[i:i + 4000] for i in range(0, len(text), 4000)] or [""]
        for cid in self.hedefler():
            for parca in parcalar:
                for deneme in range(4):
                    try:
                        r = requests.post(
                            f"{self.base}/sendMessage",
                            json={"chat_id": cid, "text": parca, "parse_mode": "HTML",
                                  "disable_web_page_preview": True},
                            timeout=15,
                        )
                        if r.status_code == 429:
                            bekle = r.json().get("parameters", {}).get("retry_after", 5)
                            time.sleep(min(int(bekle) + 1, 60))
                            continue
                        if not r.ok:
                            if r.status_code in (400, 403) and cid not in self.chat_ids:
                                # abone botu engellemiş / sohbet silinmiş: listeden çıkar
                                _abone_kaydet([x for x in aboneler() if str(x["id"]) != cid])
                                log.info("Abone çıkarıldı (%s): %s", cid, r.text[:80])
                                break
                            log.error("Telegram hatası (%s): %s", cid, r.text)
                        break
                    except requests.RequestException as e:
                        if deneme == 3:
                            log.error("Telegram'a ulaşılamadı: %s", e)
                        else:
                            time.sleep(3 * (deneme + 1))

    def send_photo(self, png: bytes, yazi: str = "") -> int:
        """Resim gönderir (yazı en çok 1024 karakter). Kaç sohbete ulaştığını döndürür, hata fırlatmaz."""
        ulasan = 0
        for cid in self.hedefler():
            for deneme in range(2):
                try:
                    r = requests.post(f"{self.base}/sendPhoto", data={"chat_id": cid, "caption": yazi, "parse_mode": "HTML"},
                                      files={"photo": ("kurulum.png", png, "image/png")}, timeout=40)
                    if r.status_code == 429 and deneme == 0:
                        time.sleep(min(int(r.json().get("parameters", {}).get("retry_after", 5)) + 1, 60))
                        continue
                    if r.ok:
                        ulasan += 1
                    else:
                        log.warning("Telegram resmi almadı (%s): %s", cid, r.text[:120])
                    break
                except Exception as e:  # noqa: BLE001
                    if deneme:   # hata metninde token'lı adres olabilir: sadece türü yazılır
                        log.warning("Resim gönderilemedi (%s): %s", cid, type(e).__name__)
                    else:
                        time.sleep(3)
        return ulasan

    def print_chat_ids(self) -> None:
        r = requests.get(f"{self.base}/getUpdates", timeout=15)
        r.raise_for_status()
        seen = {}
        for u in r.json().get("result", []):
            msg = u.get("message") or u.get("channel_post") or {}
            chat = msg.get("chat")
            if chat:
                seen[chat["id"]] = chat.get("title") or chat.get("username") or chat.get("first_name")
        if not seen:
            print("Hiç mesaj yok. Önce Telegram'da bota /start yaz, sonra tekrar dene.")
        for cid, name in seen.items():
            print(f"TELEGRAM_CHAT_ID={cid}   ({name})")


class Postaci:
    """Katalog 131: Telegram işleri tek bir yan iş parçacığında, sırayla yapılır; ulaşılamazsa bot beklemez.
    Komut dinleme (/acil) bekleyen mesajların önüne geçer. Aynı anda en çok bir dinleme ve bir kuyruk işi sırada durur."""
    EN_COK = 500

    def __init__(self, tg: Telegram):
        self.tg, self.is_, self.no = tg, queue.PriorityQueue(), 0
        self.sirada, self.kilit = set(), threading.Lock()
        threading.Thread(target=self._calis, daemon=True, name="telegram").start()

    def __getattr__(self, ad):
        return getattr(self.tg, ad)

    def _koy(self, sira: int, f, *a, tek: str = "") -> None:
        with self.kilit:
            if tek in self.sirada:
                return
            if not tek and self.is_.qsize() >= self.EN_COK:
                log.warning("Telegram sırası dolu, mesaj atlandı")
                return
            if tek:
                self.sirada.add(tek)
            self.no += 1
            self.is_.put((sira, self.no, tek, f, a))

    def _calis(self) -> None:
        while True:
            _, _, tek, f, a = self.is_.get()
            with self.kilit:
                self.sirada.discard(tek)
            try:
                f(*a)
            except Exception as e:  # noqa: BLE001  hata metninde token'lı adres olabilir: yalnız türü
                log.warning("Telegram işi yapılamadı: %s", type(e).__name__)
            finally:
                self.is_.task_done()

    def tanitim_ayarla(self) -> None:
        self._koy(1, self.tg.tanitim_ayarla)

    def send(self, text: str) -> None:
        self._koy(1, self.tg.send, text)

    def send_sahip(self, text: str) -> None:
        self._koy(1, self.tg.send_sahip, text)

    def send_dugmeli(self, text: str, dugmeler: list) -> None:
        self._koy(1, self.tg.send_dugmeli, text, dugmeler)

    def sahip_kuyrugu(self) -> None:
        self._koy(1, self.tg.sahip_kuyrugu, tek="kuyruk")

    def dinle(self, sifre: str = "") -> None:
        self._koy(0, self.tg.dinle, sifre, tek="dinle")

    def send_photo(self, png: bytes, yazi: str = "") -> int:
        self._koy(1, self._resim, png, yazi)
        return 1

    def _resim(self, png: bytes, yazi: str) -> None:
        if not self.tg.send_photo(png, yazi):
            self.tg.send(yazi)


# ---------------------------------------------------------------- Mesaj
def fmt(x: float) -> str:
    return f"{x:,.8f}".rstrip("0").rstrip(".") if x < 1 else f"{x:,.4f}".rstrip("0").rstrip(".")


def build_message(sig: Signal, source: str, symbol: str, interval: str) -> str:
    up = sig.direction == "UP"
    head = "🟢 <b>DÜRBÜN YÜKSELİŞ</b>" if up else "🔴 <b>DÜRBÜN DÜŞÜŞ</b>"
    colors = "🟥🟥🟩🟩" if up else "🟩🟩🟥🟥"
    last = sig.candles[-1]
    t = datetime.fromtimestamp(last.time / 1000, tz=timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
    rule = ("2-3. mum gövdeleri çizginin üstüne çıkmadı" if up
            else "2-3. mum gövdeleri çizginin altına inmedi")
    return (
        f"{head}\n"
        f"<b>{symbol}</b> · {interval} · {source}\n"
        f"Mumlar: {colors}\n"
        f"Gövde çizgisi: <code>{fmt(sig.line)}</code> ({rule})\n"
        f"4. mum kapanış: <code>{fmt(last.close)}</code>\n"
        f"4. mum açılış zamanı: {t}\n"
        f"\n<i>Mum boyuna sinyalden sonra bak. Yatırım tavsiyesi değildir.</i>"
    )


# ---------------------------------------------------------------- Durum
def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=1))


# ---------------------------------------------------------------- Tarama
def watchlist() -> list[tuple[str, str]]:
    items = [("binance", s) for s in csv("BINANCE_SYMBOLS", "BTCUSDT,ETHUSDT")]
    items += [("yahoo", s) for s in csv("YAHOO_SYMBOLS")]
    return items


def scan_once(tg: Telegram, state: dict, strict: bool, directions: set[str]) -> int:
    sent = 0
    intervals = csv("INTERVALS", "1h,4h")
    for source, symbol in watchlist():
        for interval in intervals:
            key = f"{source}:{symbol}:{interval}"
            try:
                candles = data.fetch(source, symbol, interval)
            except Exception as e:  # ağ/sembol hatası bir sembolü durdurmasın
                log.warning("%s alınamadı: %s", key, e)
                continue
            sig = detect(candles, strict_wicks=strict)
            if not sig or sig.direction not in directions:
                continue
            stamp = sig.candles[-1].time
            if state.get(key) == stamp:
                continue  # bu mum için zaten bildirildi
            state[key] = stamp
            log.info("SİNYAL %s %s", key, sig.direction)
            tg.send(build_message(sig, source, symbol, interval))
            sent += 1
    save_state(state)
    return sent


def main() -> None:
    load_env()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description="Dürbün mum Telegram botu")
    p.add_argument("--chat-id", action="store_true", help="chat id'leri listele")
    p.add_argument("--once", action="store_true", help="tek tur tara ve çık")
    p.add_argument("--test", action="store_true", help="deneme mesajı gönder")
    args = p.parse_args()

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN tanımlı değil (.env dosyasına yaz).")
    tg = Telegram(token, csv("TELEGRAM_CHAT_ID"))

    if args.chat_id:
        tg.print_chat_ids()
        return
    if not tg.chat_ids:
        sys.exit("TELEGRAM_CHAT_ID tanımlı değil. Bulmak için: python bot.py --chat-id")
    if args.test:
        tg.send("✅ Dürbün bot bağlantısı çalışıyor.")
        return

    strict = os.getenv("STRICT_WICKS", "0") == "1"
    directions = {d.upper() for d in csv("DIRECTIONS", "UP,DOWN")}
    every = int(os.getenv("CHECK_EVERY_SECONDS", "60"))
    state = load_state()

    if args.once:
        scan_once(tg, state, strict, directions)
        return

    log.info("Başladı: %d sembol, periyotlar=%s, her %ds", len(watchlist()), csv("INTERVALS", "1h,4h"), every)
    if os.getenv("STARTUP_MESSAGE", "1") == "1":
        tg.send("👀 Dürbün bot başladı, formasyon taranıyor.")
    while True:
        try:
            scan_once(tg, state, strict, directions)
        except Exception:
            log.exception("Tarama hatası")
        time.sleep(every)


if __name__ == "__main__":
    main()
