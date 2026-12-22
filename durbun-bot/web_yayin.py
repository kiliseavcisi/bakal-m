"""İşlemleri Netlify'daki web sayfasına gönderir (durbun-bot/web).

.env:  WEB_URL=https://SITEN.netlify.app   WEB_ANAHTAR=<Netlify'daki BOT_ANAHTAR ile aynı>
Her dakika (arka planda) özet gönderilir: kartlar, açık/bekleyen işlemler, son 500 kapanan işlem,
ML karşılaştırması. Bakiye / cüzdan bilgisi GÖNDERİLMEZ.
"""
from __future__ import annotations

import csv
import json
import logging
import os
import threading
import time
from pathlib import Path

import requests

log = logging.getLogger("web")
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
ASAMA = {"geri_test_bekleniyor": "limit", "pozisyonda": "pozisyon"}


def _csv(ad: str) -> list[dict]:
    try:
        with open(HERE / ad, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (FileNotFoundError, OSError):
        return []


def _f(x, v=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return v


def anlik(st: dict, surum: str = "", hedefler=(1, 2, 3)) -> dict:
    islem = _csv("canli_islemler_mustafa.csv")
    golge = _csv("canli_golge_mustafa.csv")
    acik = []
    for rec in (st.get("setups") or {}).values():
        s = rec.get("setup") or {}
        if rec.get("golge") or rec.get("tur") == "draco" or s.get("stage") not in ASAMA:
            continue
        up = s.get("direction") == "UP"
        giris = _f(s.get("entry")) or _f(s.get("H"))
        stop = _f(s.get("stop"))
        risk = abs(giris - stop)
        trail = (s.get("extra") or {}).get("trail")
        cik = os.getenv("MUSTAFA_CIKIS", "kademe").strip().lower()
        iz = cik in ("iz", "kademe")
        if iz and trail is not None and trail > -1:   # iz süren stop: güncel stop seviyesi
            stop = giris + (1 if up else -1) * trail * risk
        acik.append({"sembol": rec.get("symbol"), "yon": "LONG" if up else "SHORT", "durum": ASAMA[s["stage"]],
                     "giris": giris, "stop": stop,
                     "tp": [giris + (1 if up else -1) * k * risk for k in
                            list((s.get("extra") or {}).get("kar_seviye") or (1, 2)) + [float(os.getenv("SON_R", "5"))]]
                     if cik == "kademe" else
                     [] if iz else [giris + (1 if up else -1) * k * risk for k in hedefler],
                     "kurulum": rec.get("tfler") or rec.get("htf") or "", "ml": rec.get("ml"),
                     "hacim": rec.get("hacim"), "iz": iz, "trail": trail,
                     "fib": (s.get("extra") or {}).get("fib"),
                     "zaman": s.get("entry_time") or (s.get("extra") or {}).get("tetik") or 0})
    kapali = [{"sembol": r.get("sembol"), "yon": "LONG" if r.get("yon") == "UP" else "SHORT",
               "sonuc": r.get("sonuc"), "r": round(_f(r.get("r")), 3), "giris": _f(r.get("giris")),
               "stop": _f(r.get("stop")), "kurulum": r.get("periyot") or "", "ml": r.get("ml") or None,
               "giris_zamani": r.get("giris_zamani"), "cikis_zamani": r.get("cikis_zamani")} for r in islem[-500:]]
    rs = [_f(r.get("r")) for r in islem]
    rg = [_f(r.get("r")) for r in golge]
    return {
        "t": int(time.time()), "surum": surum, "model": "Mehmet modeli",
        "ozet": {"islem": len(rs), "toplam_r": round(sum(rs), 2),
                 "kar_orani": round(sum(r > 0 for r in rs) / len(rs), 3) if rs else None,
                 "ort_r": round(sum(rs) / len(rs), 3) if rs else None,
                 "acik": sum(a["durum"] == "pozisyon" for a in acik), "emir": sum(a["durum"] == "limit" for a in acik)},
        "ml": {"alinan_n": len(rs), "alinan_ort": round(sum(rs) / len(rs), 3) if rs else None,
               "elenen_n": len(rg), "elenen_ort": round(sum(rg) / len(rg), 3) if rg else None},
        "acik": sorted(acik, key=lambda a: (a["durum"] != "pozisyon", -(a["zaman"] or 0))),
        "kapali": kapali,
    }


class Yayinci:
    """Canlı motor her turda çağırır; en fazla dakikada bir, arka planda gönderir."""

    def __init__(self):
        self.url = os.getenv("WEB_URL", "").strip().rstrip("/")
        self.anahtar = os.getenv("WEB_ANAHTAR", "").strip()
        self.son = 0.0
        self.hata_sayisi = 0
        self._calisiyor = False

    @property
    def acik(self) -> bool:
        return bool(self.url and self.anahtar)

    def gonder(self, st: dict, surum: str = "") -> None:
        if not self.acik or self._calisiyor or time.time() - self.son < 55:
            return
        self.son = time.time()
        try:
            govde = json.dumps(anlik(st, surum), ensure_ascii=False)
        except Exception as e:  # noqa: BLE001
            log.warning("Web verisi hazırlanamadı: %s", e)
            return
        self._calisiyor = True
        threading.Thread(target=self._yolla, args=(govde,), daemon=True).start()

    def _yolla(self, govde: str) -> None:
        try:
            r = requests.post(f"{self.url}/api/veri", data=govde.encode("utf-8"), timeout=20,
                              headers={"X-Bot-Anahtar": self.anahtar, "Content-Type": "application/json"})
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} {r.text[:80]}")
            if self.hata_sayisi:
                log.info("Web sayfası güncelleniyor (bağlantı düzeldi)")
            self.hata_sayisi = 0
        except Exception as e:  # noqa: BLE001
            self.hata_sayisi += 1
            if self.hata_sayisi in (1, 10) or self.hata_sayisi % 60 == 0:
                log.warning("Web sayfasına gönderilemedi (%d. kez): %s", self.hata_sayisi, e)
        finally:
            self._calisiyor = False
