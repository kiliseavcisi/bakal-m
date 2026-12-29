"""Canlı kâğıt üstünde test (paper trading): gerçek para yok.

Şu anda oluşan fiyatlarla dürbün → alt TF ChoCh → geri test → giriş
zincirini takip eder. Kurallar backtest.py ile birebir aynıdır (strategy.py).

Telegram bildirimleri:
  ⏳ ChoCh geldi, geri test bekleniyor  (seviye, stop, planlanan hedef)
  🎯 GİRİŞ                               (giriş, stop, hedef)
  ✅ HEDEF / ❌ STOP                      (sonuç + o ana kadarki toplam istatistik)

Kapanan işlemler canli_islemler.csv dosyasına yazılır.

Kullanım:
    python canli_test.py            # çalıştır (PC açık kaldıkça)
    python canli_test.py --rapor    # şimdiye kadarki sonuçları göster
"""
from __future__ import annotations

import argparse
import csv as csvmod
import json
import logging
import os
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import data
from guvenli_dosya import atomik_yaz, eski_tmp_temizle
from bot import Telegram, csv, load_env
from filters import cmf, volume_ratio
from pattern import bosaltilmis_bolge, detect, detect_nal, doji_formasyonlari, esit_seviyeler, nal_box, taze_dojiler, taze_esitler, taze_nallar, yapi_yonu
from strategy import (ACTIVE, CHOCH_BEKLENIYOR, GERI_TEST_BEKLENIYOR, GERI_TEST_YOK, HEDEF, KUTU_BEKLENIYOR, POZISYONDA,
                      STOP, SURE, Params, cakisma_entry, supurme_entry, guclu_entry, guclu_mum, ema_trend, kutu_entry, kutu_kenarlari, mtf_entry, Setup, advance_to_entry, box_setup, close_trade, manage_hedefler, manage_kademeli,
                      manage_position, manage_trail, manage_yarim, kalan_kapat, kar_seviyeleri, market_entry, advance_test_entry,
                      new_setup, risk_pct, rover_genislik, rover_rejim, rover_tetik, rover_kutu, atr14, kutu_hacmi, ema_uzaklik, piyasa_isisi, draco_yer, draco_stop)
from structure import structure_events

log = logging.getLogger("canli")
GUCLU_SURE_MS = 12 * 3_600_000  # güçlü mum: limit en fazla 12 saat bekler; daha eski mum taranmaz
SUP_SURE_MS = 120 * 3_600_000   # eşit seviye en fazla 120 saat takip edilir (süpürülmezse silinir)
# Rover girişi (ALGORITMA.md R1-R8, katalog 64-72): varsayılan kapalı, sadece kâğıt işlem
ROVER_TFS = ("30m", "1h", "2h", "4h")    # kutu zaman dilimleri
ROVER_KUTU_SAAT = 72                     # kutu en fazla 72 saat geçerli
ROVER_STOP_ATR = 6.0                     # stop = 6 x ATR14 (15m)
ROVER_HEDEF = (0.5, 1.0, 1.5, 2.0)       # çeyrek kapama, stop girişe çekilmez
ROVER_TEST_MUM = 2                       # limit 2 adet 15m mumu (30 dk) bekler
ROVER_GEC_MS = 30 * 60_000               # kapanışı 30 dk'dan eski tetik alınmaz
ROVER_MIN_COIN = 50                      # genişlik için en az geçerli coin
# Draco modu (ALGORITMA.md D1-D8, katalog 101-112): varsayılan kapalı, sadece kâğıt işlem
DRACO_ACIK, DRACO_AYNI, DRACO_FARK = 25, 2, 7   # toplam / coin+yön başına / |long - short|
DRACO_STOP, DRACO_STOP_MAX = 0.12, 0.15         # stop en az %12; doğal stop %15'i aşarsa işlem yok
DRACO_HEDEF = 0.25                              # R; tek hedef, tamamı kapanır
DRACO_BASABAS = round(100 * (1 + 0.001 / DRACO_STOP) / (1 + DRACO_HEDEF))   # başabaş isabet %'si (komisyon dahil)
DRACO_4H_EN_AZ, DRACO_1D_EN_COK = 0.04, 0.20    # D3b: 4h EMA50'den en az, günlük EMA50'den en çok uzaklık
DRACO_ISI = 0.22                                # D3b: piyasa ısısı bunun altında olmalı
DRACO_HACIM = 1.5                               # kutu ve kırılım mumu hacmi
DRACO_GEC_MS = 15 * 60_000                      # tetik kapanışından en geç 15 dk sonra girilir
DRACO_GUN = 14                                  # en uzun tutma
SURUM = "2026-12-22e · Mehmet modeli (Draco modu: kaçmış fiyat ve ısınmış piyasa elenir, hedef 0.25R; varsayılan KAPALI, sadece kâğıt, stop en az %2, kurulum grafiği: formasyonlar, kırılım, giriş, stop izi, doji kutuları da aranır, BOS da kırılım sayılır, çakışma kuralı kaldırıldı: tek hacimli dürbün/at nalı kutusu, kırılım ve fib 0.5 girişi kutunun içinde, rover girişi eklendi, varsayılan KAPALI ve sadece kâğıt: 2020-2026 testte −0.024R, güçlü 4h mumu varsayılan KAPALI: 7 yıl/200 coinde −0.02R, güçlü 4h mumu girişi: coin + BTC 4h trendi yönünde, mumun ortasına limit, süpürme girişi eklendi, varsayılan kapalı, bias: 15m yapı, likidite + 5m doji şartı, 45m kutu yok, ChoCh kutunun içinde, cüzdan hata korumaları + /acil, BTC ters yarım risk, bias: günlük boşaltılmış bölge + 4h yapı, at nalı seviyesi, 1w tek kutu, BTC'den bağımsız yön (sadece uyarı), taze doji, cüzdan stop koruması, iz süren stop, tek kutu, coin trendi, alıcı/satıcı dengesi, stop dersi, stop ≥%1, dar stop genişletilir) + cüzdan"  # başlangıç mesajında görünür: hangi sürümün çalıştığını anlamak için
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)  # exe: kendi klasörü
# kutu modeli ayrı dosyalarla çalışır: kalite modeliyle aynı anda iki pencerede çalıştırılabilir
MODEL_ADI = os.getenv("MODEL", "").strip().lower().replace("mehmet", "mustafa")
_EK = f"_{MODEL_ADI}" if MODEL_ADI in ("kutu", "mtf", "mustafa") else ""
STATE_FILE = HERE / f"canli_state{_EK}.json"
TRADES_FILE = HERE / f"canli_islemler{_EK}.csv"
FIELDS = ["sembol", "yon", "durbun_zamani", "giris_zamani", "giris", "stop", "hedef",
          "risk_yuzde", "sonuc", "r", "cikis_zamani", "periyot", "formasyon", "kurulum", "ml", "ozellik"]
AD = {"durbun": "dürbün", "nal": "at nalı", "doji": "doji"}
BIAS_AD = {"bos": "günlük boşaltılmış bölge", "yapi": "4h piyasa yapısı", "yapi15": "15m piyasa yapısı"}
# Dürbün zaman dilimi : ChoCh / geri test zaman dilimi
DEFAULT_LTF_MAP = {"1h": "5m", "2h": "15m", "4h": "15m", "6h": "30m", "8h": "30m",
                   "12h": "1h", "1d": "1h", "3d": "4h", "1w": "4h"}


# ---------------------------------------------------------------- yardımcılar
TICKS: dict = {}   # parite -> en küçük fiyat adımı (Binance)
_TICK = [0.0]      # şu an mesajı yazılan paritenin fiyat adımı


def set_tick(symbol: str) -> None:
    _TICK[0] = TICKS.get(symbol, 0.0)


def _decimals(x: float) -> int:
    """Fiyat adımı biliniyorsa onun hanesi, yoksa en az 5 anlamlı hane."""
    import math
    if _TICK[0] > 0:
        return max(0, round(-math.log10(_TICK[0])))
    if x == 0:
        return 2
    return max(2, 5 - int(math.floor(math.log10(abs(x)))) - 1)


def _round(x: float) -> float:
    t = _TICK[0]
    return round(x / t) * t if t > 0 else x


def fmt(x: float) -> str:
    d = _decimals(x)
    s = f"{_round(x):,.{d}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def now_ms() -> int:
    return int(time.time() * 1000)


class Cfg:
    def __init__(self) -> None:
        self.symbols = csv("BINANCE_SYMBOLS", "ALL")
        self.top_n = int(os.getenv("TOP_N", "200"))
        self.quote = os.getenv("QUOTE", "USDT")
        self.htfs = csv("HTFS", "1h,2h,4h,6h,12h,1d")
        self.ltf_map = dict(DEFAULT_LTF_MAP)
        self.ltf_map.update(dict(x.split(":") for x in csv("LTF_MAP")))
        for h in self.htfs:
            if h not in data.INTERVAL_MS or self.ltf_map.get(h) not in data.INTERVAL_MS:
                sys.exit(f"Desteklenmeyen zaman dilimi: {h} (LTF_MAP'e ekle, ör. {h}:15m)")
        self.scan_ms = int(float(os.getenv("SCAN_EVERY_MINUTES", "15")) * 60_000)
        self.formasyonlar = [f for f in csv("FORMASYONLAR", "durbun,nal") if f in ("durbun", "nal")]
        self.nal_gun = int(os.getenv("NAL_GUN", "60"))
        # At nalı tanımı: kb = KutuBot (4. mum 3.'yü yutar, doji yok) / tv = TradingView göstergesi (eski).
        # Geri test (40 coin, 5m, 2025-26, dürbün + at nalı): kb 303 işlem +0.35R / 106R, tv 272 işlem +0.36R / 98R.
        self.nal_tanim = os.getenv("NAL_TANIM", "kb").lower()
        # Taze doji şartı: kırılım anında bölgeyle kesişen, aynı yönlü, henüz test edilmemiş bir doji kutusu
        # (5m..1d) olmalı. Geri test (40 coin, 5m, 2025-26): 303 işlem +0.35R / 106R -> 245 işlem +0.44R / 109R,
        # PF 1.72 -> 1.94, 8 çeyreğin 8'i artı; dojisiz işlemler 80 işlem +0.07R. 0 = kapalı.
        self.mus_doji = float(os.getenv("MUSTAFA_DOJI", "0.1"))
        self.mus_doji_tfs = csv("MUSTAFA_DOJI_TFS", "5m,15m,30m,1h,2h,4h,6h,12h,1d")
        # Likidite + 5m doji (2026-12-13): bölgede en az MUSTAFA_ESIT adet taze eşit tepe/dip (stop havuzu) ve
        # MUSTAFA_DOJI_ZORUNLU zaman dilimlerinde taze doji olmalı. Geri test (80 coin 2025-26, ChoCh kutuda,
        # bias, hacim, denge): şart yokken 301 işlem +0.26R, stop %46, yeni 40 coin +0.28R, 5/8 çeyrek artı,
        # toplam 78R; ikisi birlikte 106 işlem +0.83R, stop %38, yeni 40 coin +1.04R, 8/8 çeyrek, toplam 88R.
        # Tek başına: eşit seviye >=2 151 işlem +0.59R; 5m doji 224 işlem +0.43R. 0 / boş = kapalı.
        self.mus_esit = int(os.getenv("MUSTAFA_ESIT", "2"))
        self.mus_esit_tfs = csv("MUSTAFA_ESIT_TFS", "5m,15m,30m,1h,2h,4h,6h,12h,1d")
        self.mus_doji_zorunlu = csv("MUSTAFA_DOJI_ZORUNLU", "5m")
        # Uç mum hacmi: bölgedeki tepe/dip (likiditenin süpürüldüğü) mumun hacmi, kırılımdan önceki 20 alt TF mumun
        # ortalamasının en az bu katı. Geri test (likidite + 5m doji ile): 106 işlem +0.83R, stop %38 -> 73 işlem
        # +1.01R, stop %33, yeni 40 coin +1.04 -> +1.19R, 8/8 çeyrek; ama toplam R 88 -> 74. Varsayılan 0 = kapalı.
        self.mus_uc_hacim = float(os.getenv("MUSTAFA_UC_HACIM", "0"))
        # At nalı seviyesi: renkleri sırayla değişen 4 mumun
        # üst üste binen gövdeleri. Bölgede taze (test edilmemiş) at nalı seviyesi var mı (5m..1h)?
        # Geri test (80 coin, 2025-26, dürbün + taze doji): seviye varsa 287 işlem +0.26R (2025 +0.24 / 2026 +0.28,
        # PF 1.52, 7/8 çeyrek), yoksa 295 işlem +0.09R. Şart yapılınca toplam R 104 -> 74 (işlem yarıya iner).
        # isaret = sadece mesajda göster (varsayılan), sart = yoksa emir verme, 0 = kapalı.
        self.mus_nal_seviye = os.getenv("MUSTAFA_NAL_SEVIYE", "isaret").strip().lower()
        self.mus_nal_tfs = csv("MUSTAFA_NAL_TFS", "5m,15m,30m,1h")
        # Bias (yol): coinin büyük zaman dilimindeki yönü; işlem bu yönde olmalı (MUSTAFA_TREND açıkken).
        # bosyapi (varsayılan): fiyat günlük boşaltılmış bölgedeyse (güçlü günlük mumun çıktığı bölgeye son
        #   MUSTAFA_BOS_GUN gün içinde dönüş) o hareketin yönü, değilse 4h piyasa yapısı (son kırılan pivot).
        # bos: sadece boşaltılmış bölge yönündeki işlemler (az ama güçlü). yapi: sadece 4h yapı. ema: eski 4h EMA50.
        # Geri test (80 coin, 2025-26, dürbün + doji + hacim + denge): ema 622 işlem +0.175R (yeni 40 coin +0.109R),
        # bosyapi 673 işlem +0.244R (yeni 40 coin +0.189R), bos 306 işlem +0.385R (yeni 40 coin +0.322R).
        # Varsayılan "bosyapi" (toplam R en yüksek). Geri test (likidite + 5m doji ile): bosyapi 106 işlem +0.83R,
        # toplam 88R; "bos" (sadece günlük boşaltılmış bölge) 31 işlem +1.23R ama toplam 38R; + uç hacmi 18 işlem 23R.
        # yapi15 (2026-12-18 varsayılan): 15m piyasa yapısı (son kırılan pivot, 2+2 mum). Mustafa'nın girişten önce
        # paylaştığı 62 kurulumun %84'ü 15m son yapı kırılımı yönünde (1h %68, 4h %56, günlük bölge ~yazı-tura).
        # Formasyon düşüş diyorsa düşüş, yükseliş diyorsa yükseliş; BTC yükselirken long, coinler düşerken short.
        self.mus_bias = os.getenv("MUSTAFA_BIAS", "yapi15").strip().lower()
        self.mus_bos_k = float(os.getenv("MUSTAFA_BOS_K", "1.25"))
        self.mus_bos_gun = int(float(os.getenv("MUSTAFA_BOS_GUN", "60")))
        self.nal_mod = os.getenv("NAL_MOD", "kutu")  # kutu = kutuya dönünce ChoCh, hemen = dürbün gibi
        # tarama özeti: hata = sadece veri alınamazsa (+ açılıştaki ilk tarama), her = her taramada, 0 = hiç.
        # Eski .env'lerdeki SCAN_NOTIFY=1 artık "hata" sayılır: 15 dk'lık özetler işlem mesajlarını yukarıda bırakıyordu.
        self.scan_notify = os.getenv("SCAN_NOTIFY", "hata").strip().lower()
        if self.scan_notify in ("1", "evet"):
            self.scan_notify = "hata"
        self.notify_kutu = os.getenv("NOTIFY_KUTU", "0") == "1"  # kutu modeli: 📦 kutuya dönüş mesajları
        self.gunluk = os.getenv("GUNLUK_OZET", "1") == "1"        # her gece önceki günün özeti
        self.directions = {d.upper() for d in csv("DIRECTIONS", "UP,DOWN")}
        self.strict = os.getenv("STRICT_WICKS", "0") == "1"
        self.every = int(os.getenv("CHECK_EVERY_SECONDS", "60"))
        self.workers = int(os.getenv("MAX_WORKERS", "8"))
        try:
            self.tz = ZoneInfo(os.getenv("TIMEZONE", "Europe/Istanbul"))
        except Exception:  # Windows'ta tzdata paketi yoksa
            self.tz = timezone(timedelta(hours=3))
        self.notify_choch = os.getenv("NOTIFY_CHOCH", "1") == "1"
        self.p = Params(
            expire_bars=int(os.getenv("SETUP_EXPIRE_BARS", "6")),
            retest_bars=int(os.getenv("RETEST_BARS", "20")),
            touch_tol=float(os.getenv("TOUCH_TOL", "0.002")),
            stop_buffer=float(os.getenv("STOP_BUFFER", "0.002")),
            max_risk=float(os.getenv("MAX_RISK", "0.05")),
            tp_r=float(os.getenv("TP_R", "2")),
            fee=float(os.getenv("FEE", "0.001")),
            entry=os.getenv("ENTRY", "limit"),
            stop=os.getenv("STOP", "choch_mumu"),
            kosu=os.getenv("KOSU", "1") == "1",
            fib=float(os.getenv("FIB", "0")),
            hedefler=tuple(float(x) for x in os.getenv("HEDEFLER", "1,2,3").split(",")),
            denge=float(os.getenv("DENGE", "0")),
            trend=int(os.getenv("TREND", "0")),
            exit=os.getenv("EXIT", "kademeli"),
            tp_adim=float(os.getenv("TP_ADIM", "0.2")),
            lb=int(os.getenv("PIVOT_LB", "5")),
            rb=int(os.getenv("PIVOT_RB", "5")),
        )

        # varsayılan: araştırmayla bulunan kalite modeli. Eski davranış için MODEL=grup
        self.model = os.getenv("MODEL", "").strip().lower().replace("mehmet", "mustafa") or "kalite"
        self.min_risk = float(os.getenv("MIN_RISK", "0.004"))
        self.kalite_hacim = True
        self.kutu_ic = False
        self.kutu_kalite_tf: set = set()
        self.notify_plan = False
        self.mus_hacim = 0.0
        self.mus_ml = False
        self.mus_giris = "aralik"
        self.mus_kutu_hacim = 0.0
        self.mus_donus_doji = "0"
        self.mus_tek_tfs: list = []
        self.mus_tetik_saat = 96
        self.mus_btc_long = False
        self.mus_sup = False
        self.mus_sup_tfs: dict = {}
        self.mus_sup_saat = 12.0
        self.mus_sup_denge = 0.55
        self.mus_guclu = False
        self.mus_guclu_govde, self.mus_guclu_hacim = 2.0, 3.0
        self.mus_rover = False
        self.mus_trend = False
        self.mus_denge, self.mus_denge_ters = None, 0.0
        self.max_acik = int(os.getenv("MAX_ACIK", "20"))
        self.coin_max = int(os.getenv("COIN_MAX", "1"))  # aynı coinde aynı anda en fazla açık işlem
        # pozisyon büyüklüğü: KASA (USDT) verilirse giriş mesajına işlem başı RISK_YUZDE riskle miktar yazılır
        self.kasa = float(os.getenv("KASA", "0") or 0)
        self.risk_yuzde = float(os.getenv("RISK_YUZDE", "1"))       # aynı anda en fazla açık pozisyon
        self.gec_dk = int(os.getenv("GEC_KALMA_DK", "20"))     # sinyal bundan geç fark edilirse işleme alınmaz
        self.yonetim_1m = os.getenv("YONETIM_1M", "1") == "1"  # pozisyon TP/stop takibi 1 dakikalık mumlarla
        self.kutu_stop = "kutu"
        if self.model == "kalite":
            # Araştırmayla bulunan model (100 coin, 2020-2026, her yıl artıda):
            # 4h dürbün/at nalı + kalite filtresi (coin trendi + BTC aynı yönde + ılımlı geri çekilme
            # + hacim ≥ ortalama), formasyon kapanınca piyasa girişi, stop 1.5 ATR, kaydırmalı stop.
            # giriş: test = Mustafa'nın yöntemi (gövde çizgisine geri dönüş/test, stop dürbünün dibi);
            #        hemen = formasyon kapanınca piyasa girişi, stop 1.5 ATR
            self.giris = os.getenv("KALITE_GIRIS", "test").lower()
            self.p.model = "test" if self.giris == "test" else "hemen"
            if self.p.model == "test":
                self.p.entry = os.getenv("TEST_GIRIS", "kapanis")  # kapanis (onaylı) ya da limit
            self.p.kalite = True
            # çıkış hazır ayarı (geri test, 100 coin 2020-2026, kalite girişleri):
            #   kar   : kaydırmalı stop          başarı ~%30-36, işlem başı ~+0.19R (en kârlı)
            #   denge : 1R'de %50 kapat + taşı    başarı ~%54,    işlem başı ~+0.12R, zararlı yıl yok
            #   grup  : 0.3R'de %50 kapat + taşı  başarı ~%78 (grubun oranı), işlem başı ~0R
            # varsayılan: Mustafa'nın yönetimi (1R/2R/3R'de üçte bir kapat, TP1'de stop girişe)
            self.cikis = os.getenv("KALITE_CIKIS", "mustafa").lower()
            self.p.boy_kat = float(os.getenv("BOY_KAT", "2"))
            if self.cikis == "mustafa":
                self.p.exit = "mustafa"      # hedefler HEDEFLER (varsayılan 1,2,3 R)
            elif self.cikis == "boy":
                self.p.exit = "boy"          # hedef = formasyon boyunun BOY_KAT katı
            elif self.cikis == "boyyarim":
                self.p.exit = "boyhedef"     # 1× boyda yarısı (stop girişe), kalanı BOY_KAT× boyda
            elif self.cikis == "kar":
                self.p.exit = "kaydir"
            else:
                self.p.exit = "yarim"
                self.p.ilk_tp = float(os.getenv("ILK_TP", "0.3" if self.cikis == "grup" else "1"))
                self.p.ilk_oran = float(os.getenv("ILK_ORAN", "0.5"))
            self.p.stop_atr = float(os.getenv("STOP_ATR", "1.5"))
            # stop iğneyle değil mum kapanışıyla (dakika; 0 = iğneyle). Acil stop iğneyle -ACIL_STOP R'de.
            self.p.stop_kapanis = int(os.getenv("STOP_KAPANIS", "240"))
            self.p.acil_stop = float(os.getenv("ACIL_STOP", "2"))
            self.p.denge = -1.0
            self.nal_mod = "hemen"
            # kalite modeli 4h'de araştırıldı; başka zaman dilimi için KALITE_HTFS
            self.htfs = csv("KALITE_HTFS", "4h")
        if self.model == "kutu":
            # Kutu modeli (formasyon_kutu_test.py, 100 coin 2020-2026, 4h dürbün + kalite T+B+P,
            # 2x boy hedef: işlem başı ~+0.09R, IS +0.14R / OOS +0.07R; aynı riskle rastgele ~-0.01R):
            # 4h dürbün/at nalı -> fiyat kutuya döner -> 15m ChoCh -> ChoCh kapanışından giriş,
            # stop kutunun dibi (ya da dokunuştan sonraki en dip iğne), hedef girişten 2x formasyon boyu.
            self.p.model = "kutu"
            self.p.kalite = True
            self.kalite_hacim = False  # test T+B+P ile yapıldı (hacim şartı yok)
            # çıkış: boyyarim (varsayılan, grubun "formasyon boyunun 2 katı" kuralı + Mustafa'nın yönetimi):
            #   TP1 = girişten 1x formasyon boyu (%50 kapat, stop girişe), TP2 = 2x formasyon boyu
            # boy = tamamı 2x boyda; mustafa = 1/2/3R'de üçte bir
            # Geri test (4h T+B+P ve 1d, kutu içi confirme): boy +0.19R, boyyarim +0.11..+0.12R, mustafa ~0R
            # varsayılan boy (grubun kuralı: hedef 2x formasyon boyu). Geri test 2024-26: 4h +0.21R / 1d +0.17R;
            # boyyarim (TP1 1x boy %50 + stop girişe, TP2 2x boy) 4h +0.11R / 1d +0.11R ama daha sık kazanç
            cik = os.getenv("KUTU_CIKIS", "boy").lower()
            self.p.exit = {"boy": "boy", "mustafa": "mustafa"}.get(cik, "boyhedef")
            self.kutu_ic = os.getenv("KUTU_IC_CONFIRME", "1") == "1"   # confirme kutunun içinde
            self.kutu_kalite_tf = set(csv("KUTU_KALITE_TF", "4h"))      # T+B+P filtresi bu TF'lerde
            self.p.boy_kat = float(os.getenv("BOY_KAT", "2"))
            self.p.max_risk = float(os.getenv("MAX_RISK", "0.12"))
            self.p.stop_kapanis = 0
            self.p.denge = -1.0
            self.nal_mod = "hemen"
            self.min_risk = float(os.getenv("MIN_RISK", "0.003"))
            self.kutu_gun = float(os.getenv("KUTU_GUN", "10"))  # pozisyonda en fazla kaç gün
            # kutu = kutunun dibi (varsayılan); dip = dokunuştan sonraki en dip iğne (stop ~%40 daha kısa,
            # geri testte işlem başı R aynı: +0.09R, başarı %35 yerine %25)
            self.kutu_stop = os.getenv("KUTU_STOP", "kutu").lower()
            # tüm zaman dilimleri: formasyon -> confirme (ChoCh) zaman dilimi
            # geri testte kutu içi confirme 4h (T+B+P ile) ve 1d'de artıda; 1h/2h/6h ekside
            self.htfs = csv("KUTU_HTFS", "4h,1d")
            self.formasyonlar = [f for f in csv("KUTU_FORMASYON", "durbun,nal") if f in ("durbun", "nal")]
            for h in self.htfs:
                if h not in data.INTERVAL_MS:
                    sys.exit(f"Desteklenmeyen zaman dilimi: {h}")
                self.ltf_map[h] = "4h" if h in ("1w", "3d") else os.getenv("KUTU_LTF", "15m")
        if self.model == "mtf":
            # Altın botlarının (LEO/ORION) mantığı, kriptoda: yön günlük trendden (coin + BTC aynı yönde),
            # giriş 15m dürbünden, stop son MTF_STOP_MUM adet 4h mumunun tepesi/dibi ötesi,
            # TP 0.5/1/1.5/2R (her birinde 1/4 kapat), TP2'de stop girişe.
            # Geri test (100 coin 2020-26): TP1 başarısı ~%67, işlem başı ~-0.03R (rastgele girişle aynı).
            self.p.model = "mtf"
            self.p.exit = "kademeli"
            self.p.tp_adim = float(os.getenv("TP_ADIM", "0.5"))
            self.p.kosu = False
            self.p.tp_r = 2.0
            self.p.max_risk = float(os.getenv("MAX_RISK", "0.15"))
            self.p.kalite = False
            self.p.denge = -1.0
            self.p.trend = 0
            self.min_risk = float(os.getenv("MIN_RISK", "0.003"))
            self.kutu_gun = float(os.getenv("MTF_GUN", "10"))
            self.mtf_stop_tf = os.getenv("MTF_STOP_TF", "4h")
            self.mtf_stop_mum = int(os.getenv("MTF_STOP_MUM", "6"))
            self.mtf_max = int(os.getenv("MTF_MAX_ACIK", "10"))
            self.mtf_bekle_ms = int(float(os.getenv("MTF_BEKLE_SAAT", "4")) * 3_600_000)  # aynı coinde yeni sinyal arası
            self.htfs = ["15m"]
            self.ltf_map["15m"] = "15m"
            self.formasyonlar = ["durbun"]
        if self.model == "mustafa":
            # Mustafa modeli (BCH örneği): farklı zaman dilimlerindeki (1h..1d) aynı yönlü iki formasyonun
            # kutuları kesişir -> fiyat bölgeye döner -> son 24 saatin dibi/tepesi 15m kapanışla kırılır ->
            # kırılan seviyeye PULLBACK'te limit emir; stop bölgenin öbür ucu; TP 1/2/3R, TP1'de stop girişe.
            # Geri test (200 coin 2020-26, aynı yönde rastgeleye göre): SHORT +0.09..+0.11R (rastgele ~0),
            # LONG ~0R. Varsayılan sadece SHORT (MUSTAFA_YON=ikisi ile long da).
            self.p.model = "cakisma"
            self.p.exit = "mustafa"
            # çıkış: mustafa = TP 1/2/3R üçte bir (varsayılan), bot = tek TP 0.5R (gruptaki kripto botu gibi,
            # başarı ~%71 ama işlem başı ~+0.03R)
            # iz (2026-12-07b varsayılan): sabit hedef yok, 1R'de stop girişe, sonra her +1R'de stop 1R kayar
            # (1R'de giriş, 2R'de +1R, 3R'de +2R...), en fazla MUSTAFA_GUN (10) gün. Mustafa kazananları 5-10R'ye
            # taşıyor; geri test (100 coin 2020-26, BTC+coin trendi): tek kutu -0.005 -> +0.040R, çakışma +0.014 ->
            # +0.087R, 7 yılın hepsinde daha iyi. mustafa = TP 1/2/3R üçte bir (eski).
            # kademe (2026-12-15 varsayılan, kullanıcı seçimi): 1R'de 1/3 kâr al + stop girişe, 2R'de 1/3 kâr al,
            # kalan 1/3 kayan stopla. Geri test (106 işlem): +0.47R, 50R, işlemlerin %62'si kârla kapanır, 8/8 çeyrek
            # artı. Yalnız kayan stop (iz): +0.83R, 88R ama %45 kârlı. Ayrıntı: ALGORITMA.md
            self.mus_cikis = os.getenv("MUSTAFA_CIKIS", "kademe").lower()
            # geri test aynı coinde üst üste sinyallere izin veriyordu; tek işlem sınırı sinyallerin ~%58'ini
            # atlatıyordu (atlananlar ortalamada daha iyiydi). Mustafa modelinde coin başına 3, toplam 60.
            self.coin_max = int(os.getenv("COIN_MAX", "3"))
            self.max_acik = int(os.getenv("MAX_ACIK", "60"))
            self.p.hedefler = (0.5,) if self.mus_cikis == "bot" else \
                tuple(float(x) for x in os.getenv("HEDEFLER", "1,2,3").split(","))
            self.p.tp_r = max(self.p.hedefler)
            if self.mus_cikis == "iz":
                self.p.exit, self.p.ilk_tp, self.p.ilk_oran = "yarim", 1.0, 0.0
            elif self.mus_cikis == "kademe":
                self.p.exit, self.p.ilk_tp = "yarim", 1.0
                self.p.kar_r = tuple(float(x) for x in os.getenv("KAR_R", "1,2").split(","))
                self.p.ilk_oran = 1.0 / (len(self.p.kar_r) + 1)
                # genel hedef: kalan 1/3 burada kapanır (kayan stop o zamana kadar korur). Geri test: 5R 52R / +0.49R,
                # hedefsiz 50R; 4R-7R arası aynı bölge. Yapısal hedefler (karşı kutu) çoğunlukla 2R'den yakın kalıyor.
                self.p.son_r = float(os.getenv("SON_R", "5"))
                # kâr seviyeleri formasyon (kutu) boyunun 1 ve 2 katı (kullanıcı bulgusu, 2026-12-16): işlemlerin %90'ı
                # en az 1x boy gidiyor. Geri test 1x/2x boy/5R: 64R / +0.60R (IS +0.61 / OOS +0.58), 6/8 çeyrek artı;
                # 1R/2R/5R 54R, 8/8. Boy yoksa 1R/2R. KAR_BOY= (boş) ile 1R/2R'ye dönülür.
                self.p.kar_boy = tuple(float(x) for x in os.getenv("KAR_BOY", "1,2").split(",") if x.strip())
                # stop girişe hemen çekilmez: 1R'de 1/3 kâr + stop -0.5R (net risk sıfır: +0.33R kâr = 2/3 x 0.5R),
                # 2R'de +0.5R, 3R'de +1.5R... Geri test: 54R / +0.51R (IS +0.49 / OOS +0.54), 1R'de girişe çekme 52R.
                # Girişe dönüp sonra hedefe giden işlemler (iğneyle BE stop) erken kapanmaz.
                self.p.iz_geri = float(os.getenv("IZ_GERI", "1.5"))
            self.p.max_risk = float(os.getenv("MAX_RISK", "0.12"))
            self.p.kalite = False
            self.p.denge = -1.0
            self.p.trend = 0
            self.p.stop_kapanis = 0
            # en küçük stop mesafesi: 2-5 Aralık tekrar oynatmasında (146 coin) stopu %1'in altındaki işlemler
            # -0.45R/işlem, %1 ve üstü +0.04R; 100 coin geri testte de dar stopta komisyon tek başına ~0.2R
            # 2026-12-22c: %1 → %2 (stop çalışması, ALGORITMA H8): 200 coin 2020-26 stop %68 → %57, −0.100R → −0.076R;
            # canlı filtrelerle 80 coin 2025-26 stop %70 → %56, −0.125R → +0.018R (istatistiksel olarak sıfır).
            self.min_risk = sayi(os.getenv("MUSTAFA_MIN_RISK", "0.02"), 0.02, 0.0, 0.05)
            # stop bundan darsa kurulum atlanmaz, stop MUSTAFA_MIN_RISK'e genişletilir (MUSTAFA_STOP_GENISLET=0: atlanır).
            # Geri test (100 coin, trend + hacim filtreli): genişletilen işlemler ~0R (rastgele -0.11R); işlem sayısı
            # ~3 katı. JTO 04.12 short (stop %0.48) bu sayede alınır.
            if os.getenv("MUSTAFA_STOP_GENISLET", "1") == "1":
                self.p.min_stop = self.min_risk
            self.kutu_gun = float(os.getenv("MUSTAFA_GUN", "10"))
            # yön formasyondan gelir (yukarı formasyon long, aşağı formasyon short). Long için BTC de
            # yükselişte olmalı (4h kapanış EMA200 üstünde): geri testte BTC ters yöndeki longlar zararda.
            yon = os.getenv("MUSTAFA_YON", "ikisi").lower()
            self.mus_btc_long = os.getenv("MUSTAFA_BTC_LONG", "0") == "1"
            # trend filtresi: işlem yönü hem BTC'nin (4h kapanış EMA200'ün doğru tarafında) hem coinin kendi 4h
            # trendinin (kapanış EMA50'nin doğru tarafında, EMA50 10 mumda aynı yönde) yönünde olmalı. Grup da
            # düşen piyasada short arıyor. Geri test (100 coin, stop >= %1): tek kutu +0.01R, çakışma +0.04R
            # (rastgele -0.06/-0.11R); filtresiz -0.04/-0.07R. 2-5 Aralık'ta BTC düşerken açılan longlar -37R.
            # 2026-12-06: varsayılan "coin": formasyona göre, sadece coinin kendi 4h trendi şart (BTC düşerken ETH
            # yükselebilir); BTC ters trenddeyse emir mesajına uyarı eklenir. Geri test: sadece coin trendi ≈ BTC+coin
            # (tek -0.003 / +0.002R, çakışma -0.003 / +0.009R); hiç filtre yok -0.05/-0.06R.
            # "ikisi" = BTC ve coin trendi ikisi de şart (eski "1"), "0"/"kapali" = filtre yok, sadece uyarı.
            # "serbest" (varsayılan 2026-12-11): BTC'nin yönü işlemi engellemez; formasyon + ChoCh + coinin kendi 4h
            # trendi yeter, BTC ters ise emir mesajına sadece uyarı eklenir. Geri test (80 coin, dürbün + taze doji):
            # BTC+coin 360 işlem +0.31R; serbest 523 işlem +0.18R (BTC'ye ters longlar 43 işlem +0.07R, ters shortlar
            # 117 işlem -0.15R). "ikisi" ile BTC şartı geri gelir.
            tr = os.getenv("MUSTAFA_TREND", "serbest").strip().lower()
            self.mus_trend = {"1": "ikisi", "coin": "coin", "ikisi": "ikisi", "2": "ikisi", "serbest": "serbest",
                              "long": "serbest"}.get(tr, "")
            # alıcı/satıcı dengesi: tetikten önceki 24 saatin (97 adet 15m
            # mum) taker alış-satış farkı / toplam hacim, işlem yönünde en az MUSTAFA_DENGE olmalı. Geri test (69 coin,
            # 2024-06..2026-11, stop C, TP 1/2/3R): coin trendi yönündeki işlemler denge > 0.02 ise tek kutu +0.023R /
            # çakışma +0.052R, değilse -0.019 / -0.013R; her yılda ve 46/69 coinde aynı yönde. Kutunun içindeki denge
            # (dokunuştan tetiğe) ise bir şey söylemedi. "coin" modunda BTC ters ise denge en az MUSTAFA_DENGE_TERS
            # çakışma +0.064R, tek +0.019R ama 2026'da ikisi de ~-0.04R.
            # 2-6 Aralık tekrarı (146 coin): denge şartı yok 89 işlem +14.6R, > 0 ise 44 işlem +14.8R, > 0.02 ise 33 işlem +9.1R
            dg = os.getenv("MUSTAFA_DENGE", "0").strip().lower()
            self.mus_denge = None if dg in ("kapali", "kapalı", "yok", "off") else float(dg)
            self.mus_denge_ters = float(os.getenv("MUSTAFA_DENGE_TERS", "0.04"))
            self.directions = {"short": {"DOWN"}, "long": {"UP"}}.get(yon, {"UP", "DOWN"})
            # formasyon zaman dilimleri: 30 dk'dan haftalığa kadar hepsi (her çift birbiriyle çakışabilir).
            # Geri test TP 1/2/3R (ilk 100 / yeni 100 coin): 30m..1d SHORT +0.13/+0.13R, LONG +0.03/+0.01R;
            # sadece 30m/45m/1h SHORT +0.11/+0.12R. 1w test edilmedi (kullanıcı isteğiyle eklendi).
            # 2026-12-13: 45m çıkarıldı (son sistem: ChoCh kutuda + likidite + 5m doji ile 21 işlem +0.05R, 2/7 çeyrek;
            # kazanan geri test 45m'siz yapıldı: 106 işlem +0.83R). 15m kutu -> 5m ChoCh de denendi: 32 işlem -0.19R.
            self.mus_tfs = csv("MUSTAFA_TFS", "30m,1h,2h,4h,6h,12h,1d,1w")
            self.notify_plan = os.getenv("NOTIFY_PLAN", "0") == "1"
            # hacim şartı: kırılım (tetik) mumunun hacmi son 96 confirme mumunun ortalamasının en az bu katı.
            # Geri test (gerçek zamanlı sayım): hacimsiz kırılımlar (<1x) en kötü grup (-0.03R); >=1.5x biraz daha iyi
            self.mus_hacim = float(os.getenv("MUSTAFA_HACIM", "1.5"))
            # makine öğrenmesi filtresi: sadece modelin en iyi %30'a koyduğu kurulumlar (mustafa_ml.py)
            self.mus_ml = os.getenv("MUSTAFA_ML", "1") == "1"
            # giriş: kenar = Mustafa'nın girişi (bölgeye giren fiyat yakın kenarın dışında kapanınca kenara pullback
            # limiti, stop bölge içindeki en uç iğnenin ötesi; OP 0.07246/0.07405 örneği). aralik = eski giriş
            # (son 24 saatin dibi/tepesi kırılınca, stop bölgenin öbür ucu). ML modeli aralik girişleriyle eğitildi;
            # kenar girişte ML filtresi MUSTAFA_ML_KENAR=1 olmadıkça kapalı (yeni girişlerle yeniden eğitilmeli).
            # ic = kırılım kutunun içinde (Mustafa'nın tarifi): bölgedeki uçtan önceki son pivot
            # 15m kapanışla kırılınca o seviyeye pullback limiti, stop uç ötesi.
            # ic2 (2026-12-07b varsayılan): fiyatı bölgeye iten son tepe/dip (bölgedeki uçtan önceki son pivot)
            # kapanışla kırılınca o seviyeye limit; Mustafa'nın tarifi. Geri test (100 coin 2020-26, BTC+coin trendi,
            # iz süren stop): tek kutu kenar +0.040 -> ic2 +0.064R, çakışma +0.087 -> +0.127R (alıcı dengesi lehteyse
            # +0.097 / +0.161R), işlem sayısı yaklaşık yarısı. 2-6 Aralık tekrarı (146 coin, iz): kenar 44 işlem +20.0R,
            # ic2 22 işlem +35.7R (açık pozisyonlar son fiyatla).
            # 2026-12-12d: varsayılan "ic" (ChoCh kutunun içinde: kırılan dip/tepe bölgenin içinde olmalı; kutunun
            # dışında yapılan kırılım sayılmaz). Geri test (80 coin 2025-26, dürbün + doji + hacim + denge + bias,
            # fib 0.618, iz): ic2 682 işlem +0.234R (yeni 40 coin +0.165R, toplam 159R); ic 301 işlem +0.259R
            # (yeni 40 coin +0.281R, toplam 78R). Kırılım kapanışının da kutuda olması şartı daha kötü (+0.174R).
            self.mus_giris = os.getenv("MUSTAFA_GIRIS", "ic").lower()
            # Fibonacci girişi (ic/ic2): limit, onay bacağının (bölgedeki uç -> kırılıma kadarki karşı uç) bu geri
            # çekilmesinde (Mustafa "perfect entry": 0.618, kaçma riski varsa 0.5). 0 = kırılan seviyeye limit.
            # Geri test (100 coin 2020-26, trend + iz): kırılım tek +0.064R / çakışma +0.127R; fib 0.618 +0.089 / +0.080R
            # ama kurulumların sadece %19'unda dolar (toplam R 4'te 1); fib 0.5 +0.066 / +0.109R, %39 dolar.
            # Yarısı kırılımda yarısı fibte: tek +0.041 / çakışma +0.082R. 2026-12-07c: kullanıcı isteğiyle varsayılan
            # 0.618 (Mustafa'nın tarifi); MUSTAFA_FIB=0 eski davranış (kırılan seviyeye limit, toplam R daha yüksek).
            # 2026-12-22: kullanıcı kararıyla 0.5 ve limit seviyesi kutunun içinde olmak zorunda (H5)
            self.p.mus_fib = sayi(os.getenv("MUSTAFA_FIB", "0.5"), 0.5, 0.0, 0.9)
            self.p.fib_ici = self.mus_giris == "ic"
            # dönüş mumu doji (H4c): isaret | sart | 0
            self.mus_donus_doji = os.getenv("MUSTAFA_DONUS_DOJI", "isaret").strip().lower()
            if self.mus_donus_doji not in ("isaret", "sart", "0"):
                log.warning("MUSTAFA_DONUS_DOJI '%s' geçersiz, 'isaret' kullanılıyor", self.mus_donus_doji)
                self.mus_donus_doji = "isaret"
            # BOS da kırılım sayılır (H4b, 2026-12-22 kullanıcı kararı): ikisi | choch | bos
            self.p.kirilim = os.getenv("MUSTAFA_KIRILIM", "ikisi").strip().lower()
            if self.p.kirilim not in ("ikisi", "choch", "bos"):
                log.warning("MUSTAFA_KIRILIM '%s' geçersiz, 'ikisi' kullanılıyor", self.p.kirilim)
                self.p.kirilim = "ikisi"
            self.grafik = os.getenv("GRAFIK", "1").strip() == "1"   # kurulum grafiği (C1-C6)
            # stop onay bacağının bu fib seviyesinin ötesinde (0 = bölgedeki uç). 0.5: tek +0.031 / çakışma +0.061R
            self.p.mus_fib_stop = float(os.getenv("MUSTAFA_FIB_STOP", "0"))
            # kurulum = tek formasyon kutusu (iki kutunun çakışması kuralı 2026-12-22'de kaldırıldı)
            # kutu hacmi (H2-H3, 2026-12-22): formasyonun 4 mumu / önceki 20 mum ortalaması en az bu kadar; 0 = kapalı
            self.mus_kutu_hacim = sayi(os.getenv("MUSTAFA_KUTU_HACIM", "1.5"), 1.5, 0.0, 20.0)
            # likidite süpürme girişi (2026-12-19, Mustafa'nın işlemlerinden çıkarıldı): eşit dip/tepe süpürülüp
            # fiyat seviyenin berisinde kapanınca seviyeye limit, stop süpürme ucunun ötesi. kutu_tf:onay_tf
            # Kapsam: girişine fiyat gelen 120 işlemin 91'inde girişte 15m/1h eşit seviye süpürmesi var.
            # Geri test (aynı 12 günlük pencereler): 3768 süpürme girişi, coin-günü 2.6 sinyal, ort -0.25R
            # (kutu şartıyla -0.28, kutu ötesi stopla -0.24); Mustafa'yla eşleşen 136 girişte bile -0.40R.
            # Bu yüzden varsayılan KAPALI (fail-closed); MUSTAFA_SUPURME=1 bilerek açılır.
            self.mus_sup = os.getenv("MUSTAFA_SUPURME", "0") == "1"
            self.mus_sup_tfs = sup_tfleri(os.getenv("MUSTAFA_SUPURME_TFS", "15m:5m,1h:15m"))
            # süpürmeden sonra geri alma (seviyenin berisinde kapanış) en geç bu kadar saat içinde olmalı
            self.mus_sup_saat = sayi(os.getenv("MUSTAFA_SUPURME_SAAT", "12"), 12.0, 0.25, 96)
            # denge onayı (önce lehte kapanışla alıcı/satıcı dengesi görülür, giriş sonraki geri çekilmede): geri almadan
            # sonra son 15 dk'da taker alış oranı long >= bu, short <= 1-bu olan kapanış beklenir. 0 = onay yok.
            # Geri test: onaysız -0.25R, 0.50 -0.21R, 0.55 -0.165R (min stop %1.5 ile -0.125R); hâlâ ekside.
            self.mus_sup_denge = sayi(os.getenv("MUSTAFA_SUPURME_DENGE", "0.55"), 0.55, 0.0, 0.9)
            # güçlü 4h mumu girişi (2026-12-19, bağımsız kural keşfi; ALGORITMA.md G1-G8): gövde > 2x ve hacim > 3x
            # son 20 mum ortalaması, 20 mumun tepesini/dibini kıran kapanış, coin ve BTC 4h trendi (EMA50 + eğim) aynı
            # yönde; limit mumun ortası, stop mumun ucunun ötesi, 12 saat. Geri test (80 coin, 2 yıl, botun kademeli
            # çıkışı, komisyonlu): 1155 işlem, A2025 +0.15R, A2026 +0.41R, görülmemiş 40 coin +0.09R, 8 çeyreğin 6'sı artı.
            # BTC trendi bu kuralın parçası (BTC tersken aynı sinyaller -0.3R); kutu kurulumlarındaki BTC uyarısı ayrı.
            # Genişletilmiş test (200 coin, 2020-2026, aynı kod): ortalama -0.02R; 2024 -0.21R, 2025 -0.20R, sadece 2026
            # +0.21R. Kalıcı avantaj yok -> varsayılan KAPALI (fail-closed). Açmak için MUSTAFA_GUCLU=1.
            self.mus_guclu = os.getenv("MUSTAFA_GUCLU", "0") == "1"
            self.mus_guclu_govde = sayi(os.getenv("MUSTAFA_GUCLU_GOVDE", "2"), 2.0, 1.2, 5.0)
            self.mus_guclu_hacim = sayi(os.getenv("MUSTAFA_GUCLU_HACIM", "3"), 3.0, 1.0, 10.0)
            # Rover girişi (2026-12-20; paylaşılan 264 işlemin ortak kurgusu, ALGORITMA.md R1-R8): piyasa genişliği
            # rejimi + 30m-4h kutu içinde 15m momentum tetiği, stop 6 ATR, 0.5/1/1.5/2R çeyrek, BE yok.
            # Uzun test (100 coin, 2020-2026): −0.024R/işlem, kutu içinde rastgele an −0.009R → avantaj yok.
            # Varsayılan KAPALI; açılırsa sadece kâğıt işlem (cüzdana emir gitmez). Açmak için MUSTAFA_ROVER=1.
            self.mus_rover = os.getenv("MUSTAFA_ROVER", "0").strip() == "1"
            # Draco modu (2026-12-22d, ALGORITMA.md D1-D8): az stop / yüksek isabet. Kutu içi kırılım + güçlü trend,
            # stop en az %12, hedef 0.25R, en fazla 25 açık, coin+yön 2, yön farkı 7. 2026-12-22e: D3b elemesi (4h EMA50'den
            # >= %4, günlük EMA50'den < %20 uzakta, piyasa ısısı < 0.22). 200 coin, 2020-23 / 2024-26: isabet
            # %85.9 / %86.9, stop %11.4 / %12.2, işlem başı +0.087R / +0.082R. Varsayılan KAPALI, sadece kâğıt.
            self.mus_draco = os.getenv("MUSTAFA_DRACO", "0").strip() == "1"
            # 2026-12-11 karşılaştırma testi (40 coin, 5m veri, 2025-01..2026-12, trend + hacim + denge, ic2 + fib 0.618, iz):
            # 30m tek kutu 15m confirme ile en iyi grup (+0.40R, 8 çeyreğin 7'si artı, iki yılda da artı) -> eklendi.
            # 2026-12-11: kullanıcı isteğiyle 1w tek kutu da eklendi (onay 4h'te aranır).
            self.mus_tek_tfs = csv("MUSTAFA_TEK_TFS", "30m,1h,2h,4h,6h,12h,1d,1w")
            # kırılım (ChoCh) bölgeye dokunuştan sonra en fazla kaç saat beklenir. Eskiden 96 confirme mumu
            # (15m'de 24 saat). Aynı test: 24 saat +0.267R / 78.9R, 48 saat +0.298R, 72 saat +0.346R,
            # 96 saat +0.361R / 98.3R (iki yılda da daha iyi), 168 saat +0.368R, sınırsız +0.348R.
            self.mus_tetik_saat = float(os.getenv("MUSTAFA_TETIK_SAAT", "96"))
            if self.mus_giris in ("kenar", "ic", "ic2") and os.getenv("MUSTAFA_ML_KENAR", "0") != "1":
                self.mus_ml = False
            # confirme zaman dilimi: orantili = çiftteki büyük formasyona göre (30m..4h -> 15m, 6h/12h/1d -> 1h,
            # 1w -> 4h); 15m = hepsi 15 dk. Dokunuş/tetik/geri test süreleri confirme mumu sayısıyla ölçülür.
            # Geri test (ilk 100 / yeni 100 coin, TP 1/2/3R): 6h-1d çakışmaları 1h confirme ile +0.07/+0.07R,
            # 15m confirme ile +0.03/+0.01R; 30m-4h çakışmaları 15m confirme ile +0.09/+0.08R.
            self.mus_conf = os.getenv("MUSTAFA_CONF", "orantili").lower()  # 📌 plan mesajları (200 coinde günde ~35)
            self.htfs = ["15m"]
            self.ltf_map["15m"] = "15m"
            # MUSTAFA_FORMASYON=durbun: sadece dürbün. Geri test, taze doji şartıyla: eski 40 coin dürbün
            # +0.50R / dürbün+at nalı +0.44R; görülmemiş yeni 40 coin +0.09R / +0.01R. At nalı iki sette de ortalamayı düşürüyor.
            # "durbun,nal" ile at nalı da taranır.
            # 2026-12-22: varsayılan ikisi de (kullanıcı kararı); ayar artık taramada gerçekten uygulanıyor.
            self.formasyonlar = [f for f in csv("MUSTAFA_FORMASYON", "durbun,nal,doji") if f in AD] or list(AD)

    def kutu_bekle(self, htf: str) -> int:
        """Kutuya dönüş için beklenen üst-TF mum sayısı (1d: 10 gün, 1w: 6 hafta, diğerleri 12 mum)."""
        return {"1d": 10, "3d": 8, "1w": 6}.get(htf, 12)

    def params(self, ltf: str, htf: str = "") -> Params:
        """Alt zaman dilimine göre parametreler (en fazla 30 gün pozisyonda kalınır)."""
        p = Params(**{**self.p.__dict__})
        gun = self.kutu_gun if self.model in ("kutu", "mtf", "mustafa") else 30
        if self.model == "kutu":  # büyük zaman diliminde pozisyon daha uzun tutulur
            gun = {"1d": max(gun, 30), "3d": max(gun, 45), "1w": max(gun, 60)}.get(htf, gun)
        p.max_hold_bars = int(gun * 86_400_000 / data.INTERVAL_MS[ltf])
        p.ltf_ms = data.INTERVAL_MS[ltf]
        return p

    def tf_text(self) -> str:
        return ", ".join(f"{h}→{self.ltf_map[h]}" for h in self.htfs)

    def when(self, ms: int) -> str:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(self.tz).strftime("%d.%m %H:%M")


# ---------------------------------------------------------------- durum
def load_state() -> dict:
    eski_tmp_temizle(STATE_FILE.parent, STATE_FILE.name)
    try:
        st = json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        st = {}
    st.setdefault("started_at", now_ms())
    st.setdefault("last_scan", 0)
    st.setdefault("seen", {})
    st.setdefault("boxes", {})
    st.setdefault("scan_count", 0)
    st.setdefault("setups", {})
    st.setdefault("used_choch", [])
    return st


def save_state(st: dict) -> bool:
    """Durumu atomik yaz. Windows'ta dosya kilitliyse (panel/antivirüs) tekrar dener; olmazsa False döner,
    tur çökmez, bir sonraki turda yeniden yazılır (durum bellekte kalır)."""
    st["used_choch"] = st["used_choch"][-5000:]
    old = now_ms() - 30 * 86_400_000
    st["seen"] = {k: v for k, v in st["seen"].items() if v > old}
    if "mus_kullanilan" in st:
        st["mus_kullanilan"] = {k: v for k, v in st["mus_kullanilan"].items() if v > old}
    try:
        atomik_yaz(STATE_FILE, json.dumps(st, indent=1))
        return True
    except OSError as e:
        log.warning("Durum dosyası yazılamadı (%s); sonraki turda tekrar denenecek", e)
        return False


class _Sessiz:
    """Gölge kurulumlar için hiçbir şey göndermeyen Telegram."""

    def send(self, text: str) -> None:
        pass

    send_sahip = send


_SESSIZ = _Sessiz()


def to_dict(s: Setup) -> dict:
    d = asdict(s)
    d.pop("choch")
    return d


def from_dict(d: dict) -> Setup:
    return Setup(**{k: v for k, v in d.items() if k in Setup.__dataclass_fields__})


def draco_dosya() -> Path:
    """D8: Draco sonuçları ayrı dosyada (ana istatistik, cüzdan şartı ve ML verisi bozulmasın)."""
    return TRADES_FILE.with_name("draco_" + TRADES_FILE.name if "islemler" not in TRADES_FILE.name
                                 else TRADES_FILE.name.replace("islemler", "draco"))


def draco_ozet() -> str:
    rows = read_trades(draco_dosya())
    if not rows:
        return "Draco: henüz kapanan işlem yok"
    rs, n = [float(r["r"]) for r in rows], len(rows)
    st = sum(r["sonuc"] == STOP for r in rows)
    return (f"Draco (kâğıt): {n} işlem · isabet %{100 * sum(r > 0 for r in rs) / n:.0f} · stop %{100 * st / n:.0f} · "
            f"toplam {sum(rs):+.2f}R (başabaş için ~%{DRACO_BASABAS} isabet gerekir)")


def read_trades(dosya: Path | None = None) -> list[dict]:
    dosya = dosya or TRADES_FILE
    if not dosya.exists():
        return []
    with open(dosya, encoding="utf-8") as f:
        return list(csvmod.DictReader(f))


def stats_line() -> str:
    rows = read_trades()
    if not rows:
        return "Henüz kapanan işlem yok."
    n = len(rows)
    w = sum(basarili(r) for r in rows)
    kar = sum(float(r["r"]) > 0 for r in rows)
    tot = sum(float(r["r"]) for r in rows)
    return (f"Toplam {n} işlem · <b>{tot:+.2f}R</b> (işlem başı {tot / n:+.2f}R) · "
            f"kârda kapanan %{100 * kar / n:.0f} · TP1 gören %{100 * w / n:.0f} (grubun başarı tanımı)")


def basarili(r: dict) -> bool:
    """Hedefli çıkışta HEDEF; kademeli çıkışta grubun tanımı: en az TP1."""
    return r["sonuc"] == HEDEF or r["sonuc"].startswith("TP") or float(r["r"]) > 0


# ---------------------------------------------------------------- mesajlar
def sup_tfleri(txt: str) -> dict:
    """MUSTAFA_SUPURME_TFS ("15m:5m,1h:15m") -> {kutu_tf: onay_tf}. Hatalı parça atlanır (uyarı yazılır);
    hiçbiri geçerli değilse {} (süpürme girişi kapalı: yanlış ayarla yanlış emir verilmez)."""
    out = {}
    for x in (txt or "").split(","):
        x = x.strip()
        if not x:
            continue
        a, _, b = x.partition(":")
        if a in data.INTERVAL_MS and b in data.INTERVAL_MS and data.INTERVAL_MS[b] < data.INTERVAL_MS[a]:
            out[a] = b
        else:
            log.warning("MUSTAFA_SUPURME_TFS: '%s' geçersiz (örnek 15m:5m), atlandı", x)
    return out


def sayi(txt, varsayilan: float, alt: float, ust: float) -> float:
    """Ayar sayısı: okunamazsa ya da aralık dışındaysa varsayılan (uyarıyla)."""
    try:
        v = float(txt)
        if alt <= v <= ust:
            return v
    except (TypeError, ValueError):
        pass
    log.warning("ayar değeri '%s' geçersiz (%g..%g), %g kullanılıyor", txt, alt, ust, varsayilan)
    return varsayilan


def label(rec: dict) -> str:
    if rec.get("tur") == "draco":
        return f"Draco ({rec.get('tfler', '')} kutu, kâğıt)"
    if rec.get("tur") == "rover":
        return f"rover ({rec.get('tfler', '')} kutu + 15m momentum)"
    if rec.get("tur") == "guclu":
        return "güçlü 4h mumu"
    if rec.get("tur") == "supurme":
        return f"{rec.get('tfler', '')} eşit {'dip' if rec.get('setup', {}).get('direction') == 'UP' else 'tepe'} süpürme"
    if MODEL_ADI == "mustafa":
        tf = rec.get('tfler', '')
        return f"{tf} çakışma" if "+" in tf else f"{tf} {AD.get(rec.get('formasyon'), 'formasyon')} kutusu"
    if MODEL_ADI == "mtf":
        return f"MTF #{rec.get('no', 0)}"
    return f"{rec.get('htf', '4h')} {AD[rec.get('formasyon', 'durbun')]}" + (" [kutu]" if MODEL_ADI == "kutu" else "")


def tv(symbol: str) -> str:
    return f"<a href=\"https://www.tradingview.com/chart/?symbol=BINANCE:{symbol}\">grafik</a>"


def limit_price(s: Setup, p: Params) -> float:
    """Limit emir fiyatı (strategy ile aynı): Fibonacci modunda seviyenin kendisi,
    aksi halde ChoCh seviyesi ± dokunuş toleransı."""
    if p.fib > 0:
        return s.H
    return s.H * (1 + p.touch_tol) if s.up else s.H * (1 - p.touch_tol)


def msg_order(rec: dict, s: Setup, cfg: Cfg, p: Params) -> str:
    """ChoCh oluştu: geri test için limit emir talimatı."""
    set_tick(rec['symbol'])
    lim = limit_price(s, p)
    risk = abs(lim - s.stop)
    tp = lambda r: lim + r * risk if s.up else lim - r * risk
    sure = p.retest_bars * data.INTERVAL_MS[rec["ltf"]] // 60000
    sure_txt = f"{sure // 60} saat {sure % 60} dk" if sure >= 60 else f"{sure} dk"
    yon = "LONG 🟢" if s.up else "SHORT 🔴"
    if cfg.p.exit == "mustafa":
        tps = "".join(f"TP {k} 🟢 {px(tp(r))}$ ({r:g}R)\n" for k, r in enumerate(cfg.p.hedefler, 1))
    elif cfg.p.exit == "kademeli":
        tps = "".join(f"TP {k} 🟢 {px(tp(k * cfg.p.tp_adim))}$\n" for k in range(1, 5))
    else:
        tps = f"TP 🟢 {px(tp(cfg.p.tp_r))}$\n"
    yonetim = (("TP1-TP3'te 1/4 kapat, TP2'de stop girişe, son 1/4 kaydırmalı stopla taşınır\n"
                if cfg.p.kosu else "Her TP'de 1/4 kapat, TP2'de stop girişe\n")
               if cfg.p.exit == "kademeli" else
               f"Her TP'de 1/{len(cfg.p.hedefler)} kapat, TP1 ({cfg.p.hedefler[0]:g}R) gelince stopu girişe çek\n"
               if cfg.p.exit == "mustafa" else "")
    nerede = (f"onay hareketinin %{p.fib * 100:g} geri çekilmesi (Fibonacci)" if p.fib > 0
              else "geri test limiti")
    return (f"📝 <b>#{rec['symbol']}.P {yon} limit emir.</b>\n"
            f"Giriş {px(lim)}$\n"
            f"Stop 🔴 {px(s.stop)}$ %{100 * risk / lim:.2f}\n"
            + tps + yonetim +
            f"\n{label(rec)} → {rec['ltf']} ChoCh · {nerede}\n"
            f"⏱ {sure_txt} içinde dolmazsa emri sil (iptal mesajı da gelir).\n"
            f"{tv(rec['symbol'])} · <i>yatırım tavsiyesi değildir</i>")


def px(x: float) -> str:
    """Fiyat: paritenin fiyat adımına yuvarlanır; binlik ayırıcı yok, gereksiz sıfır yok."""
    d = _decimals(x)
    s = f"{_round(x):.{d}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def boyut_satiri(s: Setup, cfg: "Cfg") -> str:
    """KASA ayarlıysa: işlem başı RISK_YUZDE risk için pozisyon büyüklüğü (USDT) ve gereken kaldıraç."""
    if not cfg.kasa or not s.entry or s.entry == s.stop:
        return ""
    risk_usdt = cfg.kasa * cfg.risk_yuzde / 100
    stop_orani = abs(s.entry - s.stop) / s.entry
    poz = risk_usdt / stop_orani
    return (f"\n💰 Pozisyon: {poz:,.0f} USDT ({poz / s.entry:.6g} adet) · stop olursa kayıp ≈ {risk_usdt:,.0f} USDT "
            f"(kasanın %{cfg.risk_yuzde:g}'i) · en az {max(1, poz / cfg.kasa):.1f}x kaldıraç")


_TF_MS = {"30m": 1_800_000, "45m": 2_700_000, "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000,
          "6h": 21_600_000, "12h": 43_200_000, "1d": 86_400_000, "1w": 604_800_000}


def mus_conf_tf(tfa: str, tfb: str, mod: str) -> str:
    """Mustafa modeli: confirme zaman dilimi, çakışan iki formasyondan büyüğüne göre."""
    if mod != "orantili":
        return "15m"
    big = max(_TF_MS.get(tfa, 0), _TF_MS.get(tfb, 0))
    if big <= 14_400_000:
        return "15m"   # 30m, 45m, 1h, 2h, 4h
    if big <= 86_400_000:
        return "1h"    # 6h, 12h, 1d
    return "4h"        # 1w


def topla(m: list, step: int) -> list:
    """Kısa mumları step uzunluğunda (epoch'a hizalı) mumlara toplar; sadece tam (kapanmış) mumlar."""
    from pattern import Candle
    out, grup = [], []
    for c in m:
        if grup and c.time // step != grup[0].time // step:
            out.append(grup)
            grup = []
        grup.append(c)
    if grup:
        out.append(grup)
    adim = (m[1].time - m[0].time) if len(m) > 1 else step
    tam = [g for g in out if len(g) == step // adim]  # eksik (başı kesik ya da henüz bitmemiş) mumları at
    return [Candle(g[0].time // step * step, g[0].open, max(x.high for x in g), min(x.low for x in g), g[-1].close,
                   sum(x.volume for x in g)) for g in tam]


def gunluk_yon(d: list) -> int:
    """Son kapanmış günlük mumda trend: kapanış EMA50'nin üstünde ve EMA50 5 günde yükselmiş: +1;
    tersi -1; aksi 0 (mtf_test.py ile aynı)."""
    if len(d) < 60:
        return 0
    e, a, es = d[0].close, 2 / 51, []
    for c in d:
        e = e + a * (c.close - e)
        es.append(e)
    yan = (d[-1].close > es[-1]) - (d[-1].close < es[-1])
    egim = (es[-1] > es[-6]) - (es[-1] < es[-6])
    return yan if yan == egim else 0


def too_tight(symbol: str, price: float, stop: float, min_pct: float) -> str:
    """Anlamsız kurulum: stop fiyat adımına ya da komisyona göre çok yakın mı? Sebep döner."""
    risk = abs(price - stop)
    tick = TICKS.get(symbol, 0.0)
    if price <= 0 or risk / price < min_pct:
        return f"stop %{100 * risk / price:.2f} (en az %{100 * min_pct:.1f} olmalı)"
    if tick and risk < 10 * tick:
        return f"stop sadece {risk / tick:.0f} fiyat adımı uzakta"
    return ""


IPTAL_NEDEN = {
    "geri_test_yok": "geri test süresi içinde gelmedi ya da fiyat hedefe kaçtı",
    "geri_test_bozuldu": "geri test bozuldu",
    "risk_buyuk": "stop mesafesi çok büyük",
    "iptal": "formasyon bozuldu",
}


def iptal_nedeni(s: Setup) -> str:
    """İptal nedenini somut yaz: süre mi doldu, fiyat mı kaçtı (eski kayıtlarda neden yoksa genel cümle)."""
    n = (s.extra or {}).get("iptal_neden")
    if s.stage == GERI_TEST_YOK and n == "kacti":
        return ("fiyat limite gelmeden lehimize 1R gitti (geç girip kötü fiyattan almamak için emir silinir)"
                + (f" · limit {px(s.H)}$" if s.H else ""))
    if s.stage == GERI_TEST_YOK and n == "sure":
        return (f"limit fiyatı {s.extra.get('test_mum', 24)} mum içinde gelmedi (süre doldu)"
                + (f" · limit {px(s.H)}$" if s.H else ""))
    return IPTAL_NEDEN.get(s.stage, s.stage)


def msg_cancel(rec: dict, s: Setup) -> str:
    return (f"❎ <b>#{rec['symbol']}.P {'long' if s.up else 'short'} limit emri SİL</b>\n"
            f"Dolmadı: {iptal_nedeni(s)}. ({label(rec)})")


def msg_choch(rec: dict, s: Setup, cfg: Cfg) -> str:
    set_tick(rec['symbol'])
    up = s.up
    plan_risk = abs(s.H - s.stop)
    plan_tp = s.H + cfg.p.tp_r * plan_risk if up else s.H - cfg.p.tp_r * plan_risk
    return (f"⏳ <b>{rec['symbol']}</b> {'YÜKSELİŞ' if up else 'DÜŞÜŞ'} · {label(rec)} → {rec['ltf']} ChoCh\n"
            f"Geri test bekleniyor: <code>{fmt(s.H)}</code>\n"
            + (f"Stop: <code>{fmt(s.stop)}</code> · Hedef ≈ <code>{fmt(plan_tp)}</code> ({cfg.p.tp_r:g}R)\n"
               if cfg.p.exit != "kademeli" else
               f"Stop: <code>{fmt(s.stop)}</code> · TP1 ≈ <code>{fmt(s.H + (1 if up else -1) * cfg.p.tp_adim * plan_risk)}</code>"
               f" … TP4 ≈ <code>{fmt(s.H + (1 if up else -1) * 4 * cfg.p.tp_adim * plan_risk)}</code>\n")
            + f"{tv(rec['symbol'])} · <i>kâğıt üstünde test</i>")


def msg_kutu_dokunus(rec: dict, s: Setup, cfg: Cfg) -> str:
    set_tick(rec['symbol'])
    alt, ust = kutu_kenarlari(s)
    return (f"📦 <b>#{rec['symbol']}.P</b> {label(rec)} kutusuna döndü · "
            f"{'LONG' if s.up else 'SHORT'} için {rec['ltf']} ChoCh bekleniyor\n"
            f"Kutu {px(alt)}$ – {px(ust)}$ · {cfg.when(s.extra.get('dokunus', now_ms()))}\n"
            f"{tv(rec['symbol'])} · <i>henüz işlem yok</i>")


def msg_kutu_giris(rec: dict, s: Setup, cfg: Cfg) -> str:
    alt, ust = kutu_kenarlari(s)
    risk = abs(s.entry - s.stop)
    yon = "LONG 🟢" if s.up else "SHORT 🔴"
    return (f"🎯 <b>#{rec['symbol']}.P {yon} piyasa emri (kutu + ChoCh)</b>\n"
            f"Giriş ≈ {px(s.entry)}$\n"
            f"Stop 🔴 {px(s.stop)}$ %{100 * risk / s.entry:.2f} ("
            + (f"dönüşün {'dibi' if s.up else 'tepesi'}" if cfg.kutu_stop == "dip" else f"kutunun {'dibi' if s.up else 'tepesi'}")
            + ")\n"
            + ("".join(f"TP {k} 🟢 {px(tp_price(s, r))}$ ({r:g}R)\n" for k, r in enumerate(cfg.p.hedefler, 1))
               + f"Her TP'de 1/{len(cfg.p.hedefler)} kapat, TP1 gelince stopu girişe çek\n"
               if cfg.p.exit == "mustafa" else
               f"TP1 🟢 {px(s.entry + (1 if s.up else -1) * s.height)}$ (1× formasyon boyu ≈ {s.height / risk:.1f}R): %50 kapat, stopu girişe çek\n"
               f"TP2 🟢 {px(s.entry + (1 if s.up else -1) * cfg.p.boy_kat * s.height)}$ ({cfg.p.boy_kat:g}× formasyon boyu): kalanı kapat\n"
               if cfg.p.exit == "boyhedef" else
               f"Hedef 🟢 {px(s.target)}$ (formasyon boyunun {cfg.p.boy_kat:g} katı ≈ {abs(s.target - s.entry) / risk:.1f}R)\n"
               f"+1R: {px(tp_price(s, 1))}$ · +2R: {px(tp_price(s, 2))}$\n") +
            f"\n{label(rec)} kutusu {px(alt)}–{px(ust)}$ → kutuya dönüş → kutu içinde {rec['ltf']} confirme (ChoCh) "
            f"({cfg.when(s.entry_time)})\n"
            + ("trend yönünde, BTC aynı yönde, geri çekilme sonrası\n" if rec.get("htf") in cfg.kutu_kalite_tf else "")
            + f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")


def msg_draco(rec: dict, s: Setup) -> str:
    set_tick(rec["symbol"])
    risk = abs(s.entry - s.stop)
    return (f"🐉 <b>#{rec['symbol']}.P {'LONG 🟢' if s.up else 'SHORT 🔴'} Draco girişi (kâğıt).</b>\n"
            f"Giriş {px(s.entry)}$ (piyasa; {rec.get('tfler', '')} {AD.get(rec.get('kutu'), 'formasyon')} kutusunun içinde "
            f"{rec.get('ltf_tetik', '15m')} {rec.get('kirilim') or 'kırılım'})\n"
            f"Stop 🔴 {px(s.stop)}$ %{100 * risk / s.entry:.1f} · Hedef 🟢 {px(s.target)}$ ({rec['hedef_r']:g}R, tamamı kapanır)\n"
            f"Trend: coin ve BTC 4h EMA200 {'üstünde' if s.up else 'altında'}, coinlerin %{100 * rec.get('genislik', 0):.0f} kadarı "
            f"1h EMA200 {'üstünde' if s.up else 'altında'}\n"
            f"Uzaklık: 4h EMA50 %{100 * rec.get('uzak4h', 0):.1f}, günlük EMA50 %{100 * rec.get('uzak1d', 0):.1f} · "
            f"piyasa ısısı {rec.get('isi', 0):.2f} (sınır {DRACO_ISI:g})\n"
            f"Geniş stop: 1 stop yaklaşık {1 / rec['hedef_r']:.0f} kazancı siler. Borsaya emir gitmez.\n"
            f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")


def _rover_tps(s: Setup, giris: float) -> str:
    risk, d = abs(giris - s.stop), (1 if s.up else -1)
    return "".join(f"TP {k} 🟢 {px(giris + d * r * risk)}$ ({r:g}R)\n" for k, r in enumerate(ROVER_HEDEF, 1))


def _mus_tps(s: Setup, cfg: "Cfg", giris: float) -> str:
    risk = abs(giris - s.stop)
    d = 1 if s.up else -1
    if cfg.p.exit == "yarim" and cfg.p.kar_r and cfg.p.ilk_oran > 0:
        o = f"%{100 * cfg.p.ilk_oran:.0f}"
        sv = kar_seviyeleri(s, cfg.p, giris)
        ad = [f"{k:g}× formasyon boyu, " for k in cfg.p.kar_boy] if cfg.p.kar_boy and len(sv) == len(cfg.p.kar_boy) \
            and s.height > 0 else [""] * len(sv)
        return ("".join(f"TP {k} 🟢 {px(giris + d * r * risk)}$ ({ad[k - 1]}{r:.1f}R): {o} kapat\n"
                        for k, r in enumerate(sv, 1))
                + (f"Genel hedef 🏁 {px(giris + d * cfg.p.son_r * risk)}$ ({cfg.p.son_r:g}R): kalan {o} kapat. " if cfg.p.son_r
                   else f"Kalan {o}: hedefsiz. ")
                + f"Stop: 1R'de {1 - cfg.p.iz_geri:+g}R, 2R'de {2 - cfg.p.iz_geri:+g}R, 3R'de {3 - cfg.p.iz_geri:+g}R... "
                  f"(en iyi seviyenin {cfg.p.iz_geri:g}R gerisinde). En fazla {cfg.kutu_gun:g} gün.\n")
    if cfg.p.exit == "yarim":
        return (f"Hedef yok, iz süren stop: 1R ({px(giris + d * risk)}$) gelince stop girişe, sonra her +1R'de "
                f"stop 1R kayar (2R'de +1R, 3R'de +2R...). En fazla {cfg.kutu_gun:g} gün.\n")
    return "".join(f"TP {k} 🟢 {px(giris + d * r * risk)}$ ({r:g}R)\n" for k, r in enumerate(cfg.p.hedefler, 1))


def msg_mustafa_plan(rec: dict, s: Setup, cfg: "Cfg") -> str:
    """Bölgeye dokunuldu: Mustafa'nın paylaşım biçiminde plan + alarm seviyesi."""
    set_tick(rec["symbol"])
    lo, hi = s.extra.get("bolge", [0, 0])
    yon = "SHORT" if not s.up else "LONG"
    return (f"📌 <b>#{rec['symbol']}.P {yon} planı</b>\n"
            + (f"{rec.get('tfler', '')} formasyon kutuları çakışıyor" if "+" in rec.get("tfler", "")
               else f"{rec.get('tfler', '')} tek {AD.get(rec.get('formasyon', 'durbun'), 'dürbün')} kutusu")
            + f": bölge {px(lo)}–{px(hi)}$ (fiyat bölgeye geldi)\n"
            + (f"Bölgede {'tepe' if not s.up else 'dip'} oluştuktan sonra fiyatı bölgeye iten son {'dip' if not s.up else 'tepe'} "
               f"{rec.get('ltf', '15m')} kapanışla kırılır ve PULLBACK gelirse {'short' if not s.up else 'long'}lanacak "
               f"(kırılım seviyesi emir mesajında). Alarm: {px(s.H)}$ (bölge kenarı)\n" if cfg.mus_giris in ("ic", "ic2") else
               f"{rec.get('ltf', '15m')}'de <b>{px(s.H)}$ {'altında' if not s.up else 'üstünde'}</b> kapanış verir ve PULLBACK gelirse "
               f"{'short' if not s.up else 'long'}lanacak. Alarm: {px(s.H)}$\n") +
            f"{tv(rec['symbol'])} · <i>henüz işlem yok</i>")


def msg_mustafa_emir(rec: dict, s: Setup, cfg: "Cfg") -> str:
    set_tick(rec["symbol"])
    risk = abs(s.H - s.stop)
    yon = "LONG 🟢" if s.up else "SHORT 🔴"
    if rec.get("tur") == "rover":
        return (f"📝 <b>#{rec['symbol']}.P {yon} limit emir (rover, kâğıt).</b>\n"
                f"Giriş {px(s.H)}$ (15m momentum kapanışı; {rec.get('tfler', '')} kutusunun içinde)\n"
                f"Stop 🔴 {px(s.stop)}$ %{100 * risk / s.H:.2f} (6 × ATR 15m)\n"
                + _rover_tps(s, s.H)
                + "Her TP'de 1/4 kapat, stop girişe çekilmez\n"
                f"Piyasa genişliği {rec.get('genislik', 0):.2f} (coinlerin EMA200 altı oranı) → sadece "
                f"{'long' if s.up else 'short'}\n"
                f"⏱ 30 dk içinde dolmazsa emri sil.\n"
                f"⚠️ Bu kurgu 2020-2026 testinde zararda (−0.02R): sadece kâğıt üstünde izleniyor, borsaya emir gitmez.\n"
                f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")
    return (f"📝 <b>#{rec['symbol']}.P {yon} limit emir.</b>\n"
            + (f"Giriş {px(s.H)}$ (güçlü 4h mumunun ortası; coin ve BTC 4h trendi {'yukarı' if s.up else 'aşağı'})\n"
               if rec.get("tur") == "guclu" else
               f"Giriş {px(s.H)}$ (süpürülen eşit {'dip' if s.up else 'tepe'} seviyesine geri test)\n"
               if rec.get("tur") == "supurme" else
               f"Giriş {px(s.H)}$ (onay hareketinin {s.extra['fib']:g} Fibonacci geri çekilmesi, kutunun içinde)\n"
               if s.extra.get("fib") else f"Giriş {px(s.H)}$ (kırılan seviyeye pullback)\n") +
            f"Stop 🔴 {px(s.stop)}$ %{100 * risk / s.H:.2f} "
            + (f"(güçlü mumun {'dibinin altı' if s.up else 'tepesinin üstü'})\n" if rec.get("tur") == "guclu" else
               f"(süpürme ucunun {'altı' if s.up else 'üstü'}: {px(s.extra['uc'])}$)\n"
               if rec.get("tur") == "supurme" and s.extra.get("uc") and not s.extra.get("genis") else
               f"(%{100 * cfg.p.min_stop:g}'e genişletildi: bölgedeki {'dip' if s.up else 'tepe'} çok yakındı)\n" if s.extra.get("genis")
               else f"(bölgedeki {'dibin altı' if s.up else 'tepenin üstü'}, safe stop)\n" if cfg.mus_giris in ("kenar", "ic", "ic2")
               else f"(bölgenin {'altı' if s.up else 'üstü'})\n")
            + _mus_tps(s, cfg, s.H)
            + (f"⚠️ <b>BTC {'düşen' if s.up else 'yükselen'} trendde</b> (4h EMA200 {'altında' if s.up else 'üstünde'}): "
               f"coin formasyonu, kendi trendi ve {'alıcı' if s.up else 'satıcı'} dengesi yüzünden girildi, risk daha yüksek\n"
               if rec.get("btc_ters") else "")
            + (f"⚖️ Alıcı/satıcı dengesi (24 saat): {'alıcılar' if (rec['denge'] > 0) == s.up else 'satıcılar'} baskın "
               f"({rec['denge']:+.2f})\n" if rec.get("denge") is not None else "")
            + (f"🧭 Bias (yol): {BIAS_AD.get(rec['bias'][1], rec['bias'][1])} → "
               f"{'LONG' if rec['bias'][0] > 0 else 'SHORT'}\n" if rec.get("bias") and rec["bias"][0] else "")
            + (f"📊 Kutu hacmi ortalamanın {rec['kutu_hacim']:.1f} katı\n" if rec.get("kutu_hacim") else "")
            + ("🕯 Kutudan dönüş mumu doji\n" if s.extra.get("uc_doji") and cfg.mus_donus_doji != "0" else "")
            + (f"✳️ Bölgede taze doji: {', '.join(rec['doji'])}\n" if rec.get("doji") else "")
            + (f"💧 Likidite (taze eşit {'dip' if s.up else 'tepe'}): {', '.join(rec['esit'])}"
               + (f" · uç mum hacmi {s.extra['uc_hacim']:.1f}x" if s.extra.get("uc_hacim") else "") + "\n" if rec.get("esit") else "")
            + (f"🧲 Bölgede taze at nalı seviyesi: {', '.join(rec['nal_seviye'])} (güçlü kurulum)\n" if rec.get("nal_seviye")
               else "▫️ Bölgede taze at nalı seviyesi yok (daha zayıf kurulum)\n" if rec.get("nal_seviye") == [] else "")
            + ("" if cfg.p.exit == "yarim" else f"TP1 gelince stopu girişe çek, her TP'de 1/{len(cfg.p.hedefler)} kapat\n") +
            f"\n{label(rec)} · {rec.get('ltf', '15m')} kapanış {px(s.extra.get('kirilan', s.H))}$ {'üstünde' if s.up else 'altında'} geldi"
            + (f" · {s.extra['kirilim']}" if s.extra.get("kirilim") else "")
            + (f" (hacim {rec['hacim']:g}x)" if rec.get("hacim") else "")
            + (f" · 🤖 ML puanı {rec['ml']}/100" if rec.get("ml") is not None else "") + "\n"
            f"⏱ {24 * data.INTERVAL_MS.get(rec.get('ltf', '15m'), 900_000) // 3_600_000} saat içinde dolmazsa emri sil (iptal mesajı da gelir).\n"
            f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")


def msg_mtf_giris(rec: dict, s: Setup, cfg: Cfg) -> str:
    """Gruptaki altın botlarıyla aynı biçim."""
    yon = "🟢" if s.up else "🔴"
    tps = "".join(f"🎯 TP{k}: {px(tp_price(s, k * cfg.p.tp_adim))}\n" for k in range(1, 5))
    risk = abs(s.entry - s.stop)
    return (f"{yon} <b>MTF #{rec.get('no', 0)} – {rec['symbol']} – {'BUY' if s.up else 'SELL'} – 15DK</b>\n\n"
            f"📍 Giriş: {px(s.entry)}\n"
            f"🛑 Stop: {px(s.stop)} (%{100 * risk / s.entry:.2f})\n\n"
            + tps +
            f"\nHer TP'de 1/4 kapat, TP2'de stopu girişe çek.\n"
            f"Günlük trend + BTC aynı yönde · 15m dürbün · stop son {cfg.mtf_stop_mum} adet {cfg.mtf_stop_tf} mumunun "
            f"{'dibi' if s.up else 'tepesi'}\n"
            f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")


def msg_entry(rec: dict, s: Setup, cfg: Cfg) -> str:
    set_tick(rec['symbol'])
    up = s.up
    if cfg.p.model == "mtf":
        return msg_mtf_giris(rec, s, cfg)
    if cfg.p.model == "cakisma":
        risk = abs(s.entry - s.stop)
        return (f"🎯 <b>#{rec['symbol']}.P {'LONG 🟢' if up else 'SHORT 🔴'} limit emir doldu</b>\n"
                f"Giriş {px(s.entry)}$ · Stop 🔴 {px(s.stop)}$ %{100 * risk / s.entry:.2f}\n"
                + (_rover_tps(s, s.entry) + "Her TP'de 1/4 kapat, stop girişe çekilmez (rover, kâğıt)\n"
                   if rec.get("tur") == "rover" else _mus_tps(s, cfg, s.entry) + "TP1 gelince stopu girişe çek\n")
                + f"{label(rec)}\n"
                f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")
    if cfg.p.model == "kutu":
        return msg_kutu_giris(rec, s, cfg)
    if cfg.p.model in ("hemen", "test"):
        test = cfg.p.model == "test"
        risk = abs(s.entry - s.stop)
        yon = "LONG 🟢" if up else "SHORT 🔴"
        kapanis = (f"Stop {cfg.p.stop_kapanis // 60 if cfg.p.stop_kapanis >= 60 else cfg.p.stop_kapanis}"
                   f"{'s' if cfg.p.stop_kapanis >= 60 else 'dk'} KAPANIŞLA çalışır (iğneye stop olma), "
                   f"acil stop {px(tp_price(s, -cfg.p.acil_stop))}$ (-{cfg.p.acil_stop:g}R)\n"
                   if cfg.p.stop_kapanis else "")
        if cfg.p.exit != "kaydir":
            kapanis = ""  # kapanış stopu sadece kaydırmalı stopta kullanılır
        boy = s.height
        if cfg.p.exit == "boy":
            yon_txt = (f"Hedef 🟢 {px(s.target)}$ ({'gövde çizgisinden ' if test else ''}formasyon boyunun "
                       f"{cfg.p.boy_kat:g} katı ≈ {abs(s.target - s.entry) / risk:.1f}R)\n")
        elif cfg.p.exit == "boyhedef":
            t1 = s.entry + (1 if up else -1) * boy
            t2 = s.entry + (1 if up else -1) * cfg.p.boy_kat * boy
            yon_txt = (f"TP1 🟢 {px(t1)}$ (1× formasyon boyu): %50 kapat, stopu girişe çek\n"
                       f"TP2 🟢 {px(t2)}$ ({cfg.p.boy_kat:g}× formasyon boyu): kalanı kapat\n")
        else:
            yon_txt = None
        yon_txt = yon_txt or (f"TP1 🟢 {px(tp_price(s, cfg.p.ilk_tp))}$ ({cfg.p.ilk_tp:g}R): %{100 * cfg.p.ilk_oran:.0f} kapat, stopu girişe çek\n"
                   f"Kalanı hedefsiz taşı: her +1R'de stopu 1R kaydır\n" if cfg.p.exit == "yarim" else
                   "Hedef yok: +1R'de stopu girişe çek, sonra her +1R'de stopu 1R kaydır\n" if cfg.p.exit == "kaydir"
                   else "".join(f"TP {k} 🟢 {px(tp_price(s, r))}$ ({r:g}R)\n" for k, r in enumerate(cfg.p.hedefler, 1))
                   + f"Her TP'de 1/{len(cfg.p.hedefler)} kapat, TP1 gelince stopu girişe çek\n"
                   if cfg.p.exit == "mustafa" else f"TP 🟢 {px(tp_price(s, cfg.p.tp_r))}$ ({cfg.p.tp_r:g}R)\n")
        baslik = ("limit emir doldu (dürbün testi)" if test and cfg.p.entry == "limit"
                  else "dürbün testi tuttu, piyasa emri" if test else "piyasa emri")
        stop_txt = (f"{'dürbünün dibinin altı' if up else 'dürbünün tepesinin üstü'}, alıcıların altı" if test and up
                    else "dürbünün tepesinin üstü, satıcıların üstü" if test else f"{cfg.p.stop_atr:g} ATR")
        return (f"🎯 <b>#{rec['symbol']}.P {yon} {baslik}</b>\n"
                f"Giriş ≈ {px(s.entry)}$\n"
                f"Stop 🔴 {px(s.stop)}$ %{100 * risk / s.entry:.2f} ({stop_txt})\n"
                + ("" if cfg.p.exit == "mustafa" else f"+1R: {px(tp_price(s, 1))}$ · +2R: {px(tp_price(s, 2))}$\n")
                + kapanis + yon_txt +
                f"\n{label(rec)} · trend yönünde, BTC aynı yönde, geri çekilme sonrası, hacimli"
                + (" · gövde çizgisine test edip tuttu" if test else "") + "\n"
                f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")
    return (f"🎯 <b>{'LİMİT EMİR DOLDU' if cfg.p.entry == 'limit' else 'GİRİŞ'} — "
            f"{rec['symbol']} {'LONG 🟢' if up else 'SHORT 🔴'}</b>\n"
            f"{label(rec)} → {rec['ltf']} ChoCh → geri test ({cfg.when(s.entry_time)})\n"
            f"Giriş: <code>{fmt(s.entry)}</code>\n"
            f"Stop: <code>{fmt(s.stop)}</code> (−%{risk_pct(s):.2f})\n"
            + ("".join(f"TP{k}: <code>{fmt(tp_price(s, r))}</code> ({r:g}R)\n" for k, r in enumerate(cfg.p.hedefler, 1))
               + f"Her TP'de 1/{len(cfg.p.hedefler)} kapat, TP1 gelince stopu girişe çek\n"
               if cfg.p.exit == "mustafa" else
               f"Hedef: <code>{fmt(s.target)}</code> ({cfg.p.tp_r:g}R)\n" if cfg.p.exit != "kademeli" else
               "".join(f"TP{k}: <code>{fmt(tp_price(s, k * cfg.p.tp_adim))}</code> ({k * cfg.p.tp_adim:g}R)\n"
                       for k in range(1, 5)) + ("TP1-TP3'te 1/4 kapat, TP2'de stopu girişe çek, son 1/4'ü kaydırmalı stopla taşı\n"
                  if cfg.p.kosu else "Her TP'de 1/4 kapat, TP2'de stopu girişe çek\n"))
            + f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, gerçek işlem değil</i>")


def tp_price(s: Setup, r: float) -> float:
    risk = abs(s.entry - s.stop)
    return s.entry + r * risk if s.up else s.entry - r * risk


def msg_update(rec: dict, s: Setup, old: float, p: Params) -> str:
    set_tick(rec['symbol'])
    risk = abs(s.H - s.stop)
    return (f"🔁 <b>#{rec['symbol']}.P limit emri GÜNCELLE</b>\n"
            f"Fiyat yeni {'tepe' if s.up else 'dip'} yaptı, Fibonacci seviyesi değişti.\n"
            f"Giriş {px(old)}$ → <b>{px(s.H)}$</b> · Stop aynı {px(s.stop)}$ (%{100 * risk / s.H:.2f})\n"
            f"TP seviyeleri yeni girişe göre: "
            + " / ".join(px(s.H + (1 if s.up else -1) * r * risk) for r in p.hedefler))


def msg_test_order(rec: dict, s: Setup, cfg: Cfg, p: Params, lim: float) -> str:
    """Mustafa yöntemi, limit: dürbün oluştu, gövde çizgisine geri dönüşe limit emir."""
    set_tick(rec['symbol'])
    risk = abs(lim - s.stop)
    sure = p.expire_bars * s.htf_step // 3_600_000
    return (f"📝 <b>#{rec['symbol']}.P {'LONG 🟢' if s.up else 'SHORT 🔴'} limit emir (dürbün testi)</b>\n"
            f"Giriş {px(lim)}$ (gövde çizgisi)\n"
            f"Stop 🔴 {px(s.stop)}$ %{100 * risk / lim:.2f} ({'dürbünün dibinin altı' if s.up else 'dürbünün tepesinin üstü'})\n"
            f"Hedef 🟢 {px(s.line + (1 if s.up else -1) * p.boy_kat * s.height)}$ (formasyon boyunun {p.boy_kat:g} katı)\n"
            f"\n{label(rec)} · trend yönünde, BTC aynı yönde, geri çekilme sonrası, hacimli\n"
            f"⏱ {sure} saat içinde dolmazsa emri sil (iptal mesajı da gelir).\n"
            f"{tv(rec['symbol'])} · <i>kâğıt üstünde test, yatırım tavsiyesi değildir</i>")


def boy_hedefleri(s: Setup, p: Params) -> Params:
    """exit=boyhedef: hedefler 1× ve boy_kat× formasyon boyu (R'ye çevrilmiş)."""
    pp = Params(**{**p.__dict__})
    risk = abs(s.entry - s.stop)
    pp.hedefler = tuple(k * s.height / risk for k in (1.0, p.boy_kat))
    return pp


def msg_tp(rec: dict, s: Setup, k: int, cfg: Cfg) -> str:
    set_tick(rec['symbol'])
    if rec.get("tur") == "rover":
        return (f"🎉 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP{k} ✅ "
                f"({ROVER_HEDEF[k - 1]:g}R) · 1/4 kapat, stop yerinde")
    if cfg.p.exit == "boyhedef":
        return (f"🎉 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP{k} ✅ "
                f"({'1' if k == 1 else f'{cfg.p.boy_kat:g}'}× formasyon boyu)"
                + (" · %50 kapat, stopu girişe çek" if k == 1 else ""))
    if cfg.model == "mustafa" and cfg.p.exit == "yarim":
        n = int(s.extra.get("best", 1))
        tr = float(s.extra.get("trail", n - 1))
        return (f"📈 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · +{n}R görüldü · stopu "
                + ("girişe çek" if tr == 0 else f"{tr:+g}R'ye çek ({px(tp_price(s, tr))}$)")
                + (f" · genel hedef {cfg.p.son_r:g}R" if cfg.p.son_r else " · hedef yok, taşınıyor"))
    if cfg.p.exit == "yarim":
        return (f"🎉 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP1 ✅ ({cfg.p.ilk_tp:g}R) · "
                f"%{100 * cfg.p.ilk_oran:.0f} kapat, stopu girişe çek, kalanı taşı")
    if cfg.p.exit == "mustafa":
        r = cfg.p.hedefler[k - 1]
        return (f"🎉 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP{k} ✅ ({r:g}R)"
                + (" · stopu girişe çek" if k == 1 else ""))
    return (f"🎉 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP{k} ✅ "
            f"({k * cfg.p.tp_adim:g}R)" + (" · stop girişe çekildi" if k == 2 else "")
            + (" · son 1/4 koşucu olarak taşınıyor (her +1R'de stop 1R kayar)" if k == 4 and cfg.p.kosu else ""))


def msg_kar(rec: dict, s: Setup, k: int, cfg: Cfg) -> str:
    """Kademeli kâr: k. seviye görüldü, pozisyonun bir kısmı kapandı."""
    set_tick(rec['symbol'])
    sv = s.extra.get("kar_seviye") or list(cfg.p.kar_r) or [cfg.p.ilk_tp]
    r = sv[k - 1] if k <= len(sv) else cfg.p.ilk_tp
    kalan = max(0.0, 1 - k * cfg.p.ilk_oran)
    return (f"💰 <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · TP{k} ✅ {r:.1f}R "
            f"({px(tp_price(s, r))}$) · %{100 * cfg.p.ilk_oran:.0f} kâr alındı"
            + (f" · stop {float(s.extra.get('trail', 0)):+g}R" if k == 1 else "")
            + f" · kalan %{100 * kalan:.0f} kayan stopla taşınıyor")


def msg_result(rec: dict, s: Setup, cfg: Cfg) -> str:
    set_tick(rec['symbol'])
    icon = {"HEDEF": "✅ HEDEF", "STOP": "❌ STOP", "SURE": "⌛ SÜRE DOLDU",
            "KAYDIRMA": "✅ KAYDIRMALI STOP" if s.r > 0 else "➖ GİRİŞTE KAPANDI"}.get(
        s.stage, f"✅ KAPANDI ({s.stage} görüldü)")
    if rec.get("tur") == "draco" and s.stage.startswith("TP"):
        icon = f"✅ HEDEF ({rec['hedef_r']:g}R)"
    elif rec.get("tur") == "rover" and s.stage.startswith("TP"):
        k = int(s.stage[2:] or 0)
        icon = (f"✅ {s.stage} — tamamı kapandı" if k >= len(ROVER_HEDEF)
                else f"✅ {s.stage} görüldü, kalanı stop oldu")
    elif cfg.p.model == "mtf" and s.stage.startswith("TP"):
        icon = ("🎉 TP – İŞLEM BAŞARILI (TP4)" if s.stage == "TP4"
                else f"✅ {s.stage} görüldü, kalanı girişte kapandı" if s.stage in ("TP2", "TP3")
                else "➖ TP1 görüldü, kalanı stop oldu")
    elif cfg.model == "mustafa" and cfg.p.exit == "yarim" and s.stage.startswith("TP"):
        icon = ("✅ İZ SÜREN STOP" if s.r > 0.05 else "➖ GİRİŞTE KAPANDI") + \
               (f" ({s.stage}: kısmi kâr alındı)" if cfg.p.ilk_oran > 0 else "")
    elif cfg.p.exit in ("mustafa", "boyhedef") and s.stage.startswith("TP"):
        k = int(s.stage[2:] or 0)
        icon = (f"✅ {s.stage} — tamamı kapandı" if k >= (2 if cfg.p.exit == "boyhedef" else len(cfg.p.hedefler))
                else f"✅ {s.stage} görüldü, kalanı girişte kapandı")
    return (f"{icon} — <b>{rec['symbol']}</b> {label(rec)} {'LONG' if s.up else 'SHORT'} · {s.r:+.2f}R\n"
            f"Giriş <code>{fmt(s.entry)}</code> → çıkış <code>{fmt(s.exit_price)}</code> ({cfg.when(s.exit_time)})\n"
            f"📊 {draco_ozet() if rec.get('tur') == 'draco' else stats_line()}")


# ---------------------------------------------------------------- motor
class Live:
    def __init__(self, cfg: Cfg, tg: Telegram, st: dict):
        self.cfg, self.tg, self.st = cfg, tg, st
        self._lock = threading.Lock()
        self._uni: list[str] = []
        self._uni_at = 0.0

    def universe(self) -> list[str]:
        if self._uni and time.time() - self._uni_at < 6 * 3600:
            return self._uni
        if [s.upper() for s in self.cfg.symbols] == ["ALL"]:
            try:
                self._uni = data.binance_universe(self.cfg.quote, self.cfg.top_n)
                TICKS.update(data.binance_ticks())
            except Exception as e:
                log.error("Parite listesi alınamadı: %s", e)
                return self._uni
        else:
            self._uni = [s.upper() for s in self.cfg.symbols]
        self._uni_at = time.time()
        log.info("Taranan parite: %d", len(self._uni))
        return self._uni

    # 1) tarama: tüm zaman dilimleri ve formasyonlar, SCAN_EVERY_MINUTES'te bir
    def scan(self) -> None:
        buckets = {h: now_ms() // data.INTERVAL_MS[h] for h in self.cfg.htfs}
        yeni_mum = buckets != self.st.get("htf_bucket")
        if now_ms() - self.st["last_scan"] < self.cfg.scan_ms and not yeni_mum:
            return
        self.st["htf_bucket"] = buckets
        if self.cfg.model == "mustafa":
            try:
                b = data.fetch("binance", "BTCUSDT", "4h", limit=600)
                e, a = b[0].close, 2 / 201
                for c in b:
                    e = e + a * (c.close - e)
                self._btc_up = b[-1].close > e
            except Exception as ex:
                log.error("BTC 4h verisi alınamadı: %s", ex)
        if self.cfg.model == "mtf":
            try:
                self._btc_yon = gunluk_yon(data.fetch("binance", "BTCUSDT", "1d", limit=120))
            except Exception as ex:
                log.error("BTC günlük verisi alınamadı: %s", ex)
                self._btc_yon = 0
        if self.cfg.p.kalite:
            self._btc = {}
            for h in self.cfg.htfs:
                try:
                    b = data.fetch("binance", "BTCUSDT", h, limit=600)
                    e, a, mp = b[0].close, 2 / 201, {}
                    for k, c in enumerate(b):
                        e = c.close if k == 0 else e + a * (c.close - e)
                        if k >= 200:
                            mp[c.time] = c.close > e
                    self._btc[h] = mp
                except Exception as ex:
                    log.error("BTC verisi alınamadı: %s", ex)
                    self._btc[h] = {}
        syms = self.universe()
        if not syms:
            self.st["last_scan"] = now_ms() - self.cfg.scan_ms + 60_000  # 1 dk sonra tekrar dene
            return
        if self.cfg.model == "mustafa" and (self.cfg.mus_rover or self.cfg.mus_draco):
            self._genislik = self._genislik_hesapla(syms)
        t0 = time.time()
        jobs = [(s, h) for h in self.cfg.htfs for s in syms]
        self._errors: list[str] = []
        with ThreadPoolExecutor(self.cfg.workers) as ex:
            found = list(ex.map(lambda j: self._scan_symbol(*j), jobs))
        new = {}
        for (_, h), (d, n, b) in zip(jobs, found):
            for name, v in (("dürbün", d), ("at nalı", n), ("kutuya dönüş", b)):
                if v:
                    new.setdefault(name, {}).setdefault(h, 0)
                    new[name][h] += v
        self.st["last_scan"] = now_ms()
        self.st["scan_count"] += 1
        errs = len(self._errors)
        summary = (f"{self.cfg.when(now_ms())} · {len(syms)} parite × {len(self.cfg.htfs)} zaman dilimi "
                   f"({time.time() - t0:.0f} sn)\n"
                   + ("".join(f"  yeni {k}: " + ", ".join(f"{h} {v}" for h, v in d.items()) + "\n"
                              for k, d in new.items()) or "  yeni formasyon yok\n")
                   + f"  takipte {len(self.st['setups'])} kurulum, {len(self.st['boxes'])} at nalı kutusu"
                   + (f"\n  ⚠️ {errs}/{len(jobs)} veri alınamadı: {self._errors[0]}" if errs else ""))
        log.info("TARAMA #%d %s", self.st["scan_count"], summary.replace("\n", " |"))
        if errs > len(jobs) // 2:
            log.error("Verilerin çoğu alınamadı. Binance bağlantısını kontrol et "
                      "(.env içine BINANCE_BASE=https://data-api.binance.vision eklemeyi dene). Örnek: %s",
                      self._errors[0])
        ilk = not getattr(self, "_ilk_tarama_bildirildi", False)
        cok_hata = errs > len(jobs) // 2
        if self.cfg.scan_notify in ("0", "hayir", "hayır") and not cok_hata:
            return
        if (self.cfg.scan_notify == "her" or ilk
                or (self.cfg.scan_notify == "hata" and cok_hata
                    and now_ms() - self.st.get("hata_bildirim", 0) > 3_600_000)):
            if cok_hata:
                self.st["hata_bildirim"] = now_ms()
            self.tg.send(f"🔎 <b>Tarama #{self.st['scan_count']}</b> · {summary}")
            self._ilk_tarama_bildirildi = True

    def _scan_mtf(self, symbol: str):
        """MTF modeli: günlük trend (coin ve BTC aynı yönde) + son kapanan 15m'de trend yönünde dürbün.
        Stop son N adet 4h mumunun tepesi/dibi ötesi. (yeni sinyal, 0, 0) döner."""
        yon = getattr(self, "_btc_yon", 0)
        if yon == 0:
            return 0, 0, 0
        try:
            m = data.fetch("binance", symbol, "15m", limit=10)
            if len(m) < 4 or now_ms() - (m[-1].time + 900_000) > 30 * 60_000:
                return 0, 0, 0  # son kapanan mum eski (veri gecikmesi)
            sig = detect(m[-4:], strict_wicks=self.cfg.strict)
            if not sig or (1 if sig.direction == "UP" else -1) != yon:
                return 0, 0, 0
            if gunluk_yon(data.fetch("binance", symbol, "1d", limit=120)) != yon:
                return 0, 0, 0
            h4 = data.fetch("binance", symbol, self.cfg.mtf_stop_tf, limit=self.cfg.mtf_stop_mum + 2)[-self.cfg.mtf_stop_mum:]
        except Exception as e:
            with self._lock:
                self._errors.append(f"{symbol} mtf: {str(e)[:120]}")
            return 0, 0, 0
        up = yon > 0
        stop = min(c.low for c in h4) * 0.999 if up else max(c.high for c in h4) * 1.001
        t_son = m[-1].time
        key = f"mtf:{symbol}:{t_son}"
        with self._lock:
            son = self.st.setdefault("mtf_son", {}).get(symbol, 0)
            if key in self.st["seen"] or t_son - son < self.cfg.mtf_bekle_ms:
                return 0, 0, 0
            acik = [r for r in self.st["setups"].values()]
            if len(acik) >= self.cfg.mtf_max or any(r["symbol"] == symbol for r in acik):
                return 0, 0, 0  # en fazla MTF_MAX_ACIK pozisyon, coin başına bir
            self.st["seen"][key] = t_son
            self.st["mtf_son"][symbol] = t_son
            self.st["mtf_no"] = self.st.get("mtf_no", 0) + 1
            s = Setup(direction=sig.direction, htf_step=900_000, start=t_son + 900_000,
                      invalid=stop, height=0.0, line=m[-1].close, stop=stop)
            self.st["setups"][key] = {
                "symbol": symbol, "htf": "15m", "ltf": "15m", "formasyon": "durbun", "no": self.st["mtf_no"],
                "durbun": t_son, "notified": [], "last": 0, "setup": to_dict(s)}
            log.info("MTF %s %s stop %s", symbol, sig.direction, fmt(stop))
        return 1, 0, 0

    def _scan_mustafa(self, symbol: str):
        """Mustafa modeli: son oluşan hacimli dürbün / at nalı / doji kutularının her biri tek başına kurulumdur (H1-H3)."""
        # Not: bekleyen kurulumlar yeni bölge aramayı ENGELLEMEZ (her bölge ayrı izlenir; aynı hareketin
        # iki kez sayılması mus_tetik ile önlenir). Eskiden engelliyordu: uzun bekleyen bir 1h-confirmeli
        # kurulum coinin taramasını günlerce durduruyordu (HBAR 02.12 kaçırıldı).
        forms = []
        try:
            m15 = None
            for tf in self.cfg.mus_tfs:
                if tf == "45m":  # Binance'te 45 dk yok: 15 dk mumlardan üretilir (gün başına hizalı)
                    step = 2_700_000
                    if m15 is None:
                        m15 = data.fetch_artimli(symbol, "15m", 500)
                    hc = topla(m15, step)
                else:
                    step = data.INTERVAL_MS[tf]
                    hc = data.fetch_artimli(symbol, tf, max(70, min(250, 120 * 3_600_000 // step + 8)))
                for i in range(3, len(hc)):
                    w = hc[i - 3:i + 1]
                    for ad, sig in (("durbun", detect(w, strict_wicks=self.cfg.strict)), ("nal", detect_nal(w, tanim=self.cfg.nal_tanim))):
                        if not sig:
                            continue
                        lo, hi = min(q.low for q in w), max(q.high for q in w)
                        if ad == "nal":
                            a_, u_ = nal_box(sig)
                        else:
                            a_, u_ = (lo, sig.line) if sig.direction == "UP" else (sig.line, hi)
                        ort = (sum(q.volume for q in hc[i - 23:i - 3]) / 20) if i >= 23 else 0
                        hv = (hc[i].volume / ort) if ort > 0 else float("nan")  # formasyon mumu hacmi / önceki 20
                        forms.append((w[-1].time + step, tf, sig.direction, a_, u_, ad, hv, kutu_hacmi(hc, i)))
                if "doji" in self.cfg.formasyonlar:   # H1b
                    for t0, yon, a_, u_, dh in doji_formasyonlari(hc, step, self.cfg.mus_doji or 0.1):
                        forms.append((t0, tf, yon, a_, u_, "doji", float("nan") if dh is None else dh, dh))
        except Exception as e:
            with self._lock:
                self._errors.append(f"{symbol} mustafa: {str(e)[:120]}")
            return 0, 0, 0
        forms.sort(key=lambda f: f[:6])
        simdi = now_ms()
        yeni = 0
        with self._lock:
            mt = self.st.setdefault("mus_tetik", {})
            kullanilan = self.st.setdefault("mus_kullanilan", {})
            # tek hacimli kutu (H1-H3; iki kutunun çakışması aranmaz)
            for ta, tfa, da, la, ua, fa, hva, khv in forms:
                if (tfa not in self.cfg.mus_tek_tfs or da not in self.cfg.directions or ua <= la
                        or fa not in self.cfg.formasyonlar):
                    continue
                if self.cfg.mus_kutu_hacim > 0 and (khv is None or khv < self.cfg.mus_kutu_hacim):
                    continue   # hacimsiz ya da hacmi bilinmeyen kutu (katalog 73)
                cf = mus_conf_tf(tfa, tfa, self.cfg.mus_conf)
                ek = ":doji" if fa == "doji" else ""   # aynı anda doğan dürbün/at nalı kutusuyla karışmasın
                if (simdi - ta > 192 * data.INTERVAL_MS[cf] or ta <= mt.get(symbol, 0)
                        or f"{symbol}:{tfa}:{ta}{ek}" in kullanilan):
                    continue
                key = f"mus:{symbol}:{ta}:{tfa}{ek}"
                if key in self.st["seen"]:
                    continue
                self.st["seen"][key] = ta
                up = da == "UP"
                s = Setup(direction=da, htf_step=900_000, start=ta, invalid=la if up else ua,
                          height=ua - la, line=ua if up else la)
                self.st["setups"][key] = {
                    "symbol": symbol, "htf": tfa, "ltf": cf, "formasyon": fa, "tfler": tfa,
                    "ilk": f"{symbol}:{tfa}:{ta}{ek}", "ta": ta, "hv_a": hva, "hv_b": hva, "kutu_hacim": khv,
                    "durbun": ta, "notified": [], "last": 0, "setup": to_dict(s)}
                log.info("MUSTAFA %s %s tek kutu %s-%s (%s)", symbol, da, fmt(la), fmt(ua), tfa)
                yeni += 1
        return yeni + self._scan_supurme(symbol) + self._scan_guclu(symbol) + self._scan_rover(
            symbol, [f for f in forms if f[5] != "doji"]), 0, 0

    def _genislik_hesapla(self, syms) -> float | None:
        """Piyasa genişliği (R1, D3): 1h kapanışı EMA200 altındaki coin oranı, saatte bir hesaplanır.
        Hata / az coin → None (rover ve Draco kurulumu açılmaz)."""
        kova = now_ms() // 3_600_000
        eski = getattr(self, "_gen_ob", None)
        if eski and eski[0] == kova:
            return eski[1]

        def al(s):
            try:
                return s, data.fetch_artimli(s, "1h", 350)   # 14 gün + pay (ısı); EMA200 için de yeter
            except Exception as e:  # noqa: BLE001
                log.debug("%s 1h (genişlik) alınamadı: %s", s, e)
                return s, []
        with ThreadPoolExecutor(self.cfg.workers) as ex:
            kap = dict(ex.map(al, list(syms)))
        g = rover_genislik({s: [c.close for c in m] for s, m in kap.items()}, min_coin=ROVER_MIN_COIN)
        if g is None:
            log.warning("Piyasa genişliği hesaplanamadı (geçerli coin < %d), rover/Draco kurulumu yok", ROVER_MIN_COIN)
        else:
            log.info("Piyasa genişliği %.2f (EMA200 altı) → %s", g, rover_rejim(g) or "işlem yok")
        if getattr(self.cfg, "mus_draco", False):   # D3b: piyasa ısısı (hesaplanamazsa None → Draco işlem açmaz)
            self._isi_ob = (kova, {y: piyasa_isisi(kap, now_ms(), y == "UP") for y in ("UP", "DOWN")})
            log.info("Piyasa ısısı (sınır %g): %s", DRACO_ISI, ", ".join(
                f"{y} {'?' if v is None else format(v, '.2f')}" for y, v in self._isi_ob[1].items()))
        self._gen_ob = (kova, g) if g is not None else None   # başarısızsa sonraki turda tekrar dene
        return g

    def _ema_uzak(self, symbol: str, tf: str, n: int, en_az: int, d: int) -> float:
        """D3/D3b: kapanışın EMA(n)'den işlem yönündeki uzaklığı (d = +1/-1). Veri yok / az / bayat → nan (şart sağlanmaz)."""
        try:
            u = ema_uzaklik(data.fetch_artimli(symbol, tf, 300 if tf == "1d" else 600), now_ms(), data.INTERVAL_MS[tf], n, en_az)
        except Exception as e:  # noqa: BLE001
            log.debug("%s %s (Draco trendi) alınamadı: %s", symbol, tf, e)
            u = None
        return float("nan") if u is None else d * u

    def _draco_dene(self, key: str, rec: dict, s: Setup, m: list, tt: int | None, ltf_ms: int) -> bool:
        """D1-D6: kutu kurulumunun kırılımından bağımsız bir kâğıt işlem açar. Şüphede işlem yok; ana kurulumu etkilemez."""
        if not getattr(self.cfg, "mus_draco", False) or rec.get("tur") or not tt or not s.extra.get("uc"):
            return False
        sym, up, simdi = rec["symbol"], s.up, now_ms()
        dkey = f"drc:{sym}:{tt}:{s.direction}"
        if dkey in self.st["seen"] or simdi - (tt + ltf_ms) > DRACO_GEC_MS or simdi < tt + ltf_ms:
            return False
        # D2: kutu ve kırılım hacmi
        j = next((i for i, c in enumerate(m) if c.time == tt), None)
        ort = (sum(c.volume for c in m[j - 96:j]) / 96) if j is not None and j >= 96 else 0
        if (rec.get("kutu_hacim") or 0) < DRACO_HACIM or ort <= 0 or m[j].volume / ort < DRACO_HACIM:
            return False
        # D3: güçlü trend (piyasa, BTC, coin); ucuzdan pahalıya
        kova, gen = getattr(self, "_gen_ob", None) or (0, None)
        if gen is None or simdi // 3_600_000 - kova > 1 or rover_rejim(gen) != s.direction:
            return False
        d = 1 if up else -1
        # nan ile her karşılaştırma False: veri yoksa işlem yok
        if not (self._ema_uzak("BTCUSDT", "4h", 200, 200, d) > 0 and self._ema_uzak(sym, "4h", 200, 200, d) > 0):
            return False
        # D3b: trend yürüyor ama fiyat kaçmamış, piyasa ısınmamış
        isi_kova, isi = getattr(self, "_isi_ob", None) or (0, {})
        isi = isi.get(s.direction) if simdi // 3_600_000 - isi_kova <= 1 else None
        u4, u1 = self._ema_uzak(sym, "4h", 50, 200, d), self._ema_uzak(sym, "1d", 50, 32, d)
        if isi is None or not (isi < DRACO_ISI and u4 >= DRACO_4H_EN_AZ and u1 < DRACO_1D_EN_COK):
            log.info("%s: Draco elendi (ısı %s, 4h EMA50 %%%.1f, günlük EMA50 %%%.1f)", dkey,
                     "?" if isi is None else f"{isi:.2f}", 100 * u4, 100 * u1)
            return False
        # D4: portföy sınırı (sadece Draco işlemleri sayılır)
        acik = [(r["symbol"], r["setup"]["direction"] == "UP") for r in self.st["setups"].values()
                if r.get("tur") == "draco" and r["setup"].get("stage") == POZISYONDA]
        neden = draco_yer(acik, sym, up, DRACO_ACIK, DRACO_AYNI, DRACO_FARK)
        if neden:
            log.info("%s: Draco atladı: %s", dkey, neden)
            self.st["seen"][dkey] = tt
            self.st["draco_atlanan"] = self.st.get("draco_atlanan", 0) + 1
            return False
        # D5-D6: giriş, stop, hedef
        m1 = self._fetch_ltf(sym, "1m")
        if not m1 or simdi - (m1[-1].time + 60_000) > 180_000:
            return False   # taze fiyat yok: giriş fiyatı bilinmiyor, işlem yok
        giris = m1[-1].close
        oran = draco_stop(giris, s.H, s.extra["uc"], DRACO_STOP, DRACO_STOP_MAX)
        self.st["seen"][dkey] = tt
        if oran is None:
            log.info("%s: Draco atladı: stop mesafesi uygun değil", dkey)
            return False
        n = Setup(direction=s.direction, htf_step=900_000, start=tt + ltf_ms, invalid=giris * (1 - d * oran),
                  height=s.height, line=giris, stage=POZISYONDA, H=giris, stop=giris * (1 - d * oran), entry=giris,
                  entry_time=simdi, target=giris * (1 + d * DRACO_HEDEF * oran))
        n.extra["tetik"] = tt
        yeni = {"symbol": sym, "htf": rec["htf"], "ltf": "15m", "formasyon": "draco", "tfler": rec.get("tfler", rec["htf"]),
                "tur": "draco", "kutu": rec.get("formasyon"), "ltf_tetik": rec["ltf"], "kirilim": s.extra.get("kirilim"),
                "hedef_r": DRACO_HEDEF, "ta": tt, "durbun": rec.get("durbun", tt),
                "genislik": round(1 - gen if up else gen, 2), "isi": round(isi, 3), "uzak4h": round(u4, 4),
                "uzak1d": round(u1, 4), "notified": ["emir"],
                # 1m takipte girişten sonraki mumlar; 15m takipte girişin içinde olduğu mum da izlenir
                "last": m1[-1].time if self.cfg.yonetim_1m else simdi - simdi % 900_000 - 1, "setup": to_dict(n)}
        self.st["setups"][dkey] = yeni
        log.info("DRACO %s %s giriş %s stop %s hedef %s", sym, s.direction, fmt(giris), fmt(n.stop), fmt(n.target))
        self.tg.send(msg_draco(yeni, n))
        return True

    def _scan_rover(self, symbol: str, forms: list) -> int:
        """Rover kurulumları (R2-R5). Genişlik yok / rejim arada / veri yok → kurulum yok (fail-closed)."""
        if not self.cfg.mus_rover:
            return 0
        yon = rover_rejim(getattr(self, "_genislik", None))
        if yon is None or yon not in self.cfg.directions:
            return 0
        up = yon == "UP"
        step, simdi = data.INTERVAL_MS["15m"], now_ms()
        try:
            c = [x for x in data.fetch_artimli(symbol, "15m", 300) if x.time + step <= simdi]
        except Exception as e:  # noqa: BLE001
            with self._lock:
                self._errors.append(f"{symbol} rover 15m: {str(e)[:100]}")
            return 0
        tfs = tuple(tf for tf in ROVER_TFS if tf in self.cfg.mus_tfs)
        yeni = 0
        for i in range(max(0, len(c) - 2), len(c)):
            kapanis = c[i].time + step
            if simdi - kapanis > ROVER_GEC_MS or not rover_tetik(c, i, up):
                continue
            kutu = rover_kutu(forms, kapanis, c[i].close, yon, tfs, ROVER_KUTU_SAAT)
            atr = atr14(c, i)
            if kutu is None or atr is None:
                continue
            key = f"rov:{symbol}:{c[i].time}:{yon}"
            giris = c[i].close
            stop = giris - ROVER_STOP_ATR * atr if up else giris + ROVER_STOP_ATR * atr
            with self._lock:
                if key in self.st["seen"]:
                    continue
                self.st["seen"][key] = c[i].time
                s = Setup(direction=yon, htf_step=step, start=kapanis, invalid=stop,
                          height=abs(kutu[2] - kutu[1]), line=giris)
                self.st["setups"][key] = {
                    "symbol": symbol, "htf": kutu[0], "ltf": "15m", "formasyon": "rover", "tfler": kutu[0],
                    "tur": "rover", "ilk": f"{symbol}:rov:{c[i].time}", "ta": c[i].time, "hv_a": 0.0, "hv_b": 0.0,
                    "durbun": c[i].time, "genislik": round(self._genislik, 2), "notified": [], "last": 0,
                    "setup": to_dict(s)}
            log.info("ROVER %s %s %s kutu %s-%s, limit %s stop %s", symbol, yon, kutu[0], fmt(kutu[1]),
                     fmt(kutu[2]), fmt(giris), fmt(stop))
            yeni += 1
        return yeni

    def _scan_supurme(self, symbol: str) -> int:
        """Likidite süpürme kurulumları: eşit dipler (long) / eşit tepeler (short). Sadece oluştuğundan beri hiç
        süpürülmemiş (taze) seviyeler takibe alınır: geçmişte süpürülmüş seviyeden geç sinyal çıkmaz.
        Veri alınamayan zaman dilimi bu tur atlanır (kurulum açılmaz)."""
        if not self.cfg.mus_sup:
            return 0
        simdi, yeni = now_ms(), 0
        for tf, cf in self.cfg.mus_sup_tfs.items():
            step = data.INTERVAL_MS[tf]
            try:
                hc = data.fetch_artimli(symbol, tf, 300)
            except Exception as e:  # noqa: BLE001
                with self._lock:
                    self._errors.append(f"{symbol} süpürme {tf}: {str(e)[:100]}")
                continue
            if len(hc) < 20:
                continue
            for t0, yon, lo, hi in esit_seviyeler(hc, step):
                if yon not in self.cfg.directions or simdi - t0 > SUP_SURE_MS:
                    continue
                up = yon == "UP"
                sev = lo if up else hi
                if any(c.time >= t0 and ((c.low < sev) if up else (c.high > sev)) for c in hc):
                    continue   # zaten süpürülmüş (bayat likidite)
                key = f"sup:{symbol}:{tf}:{t0}:{yon}"
                with self._lock:
                    if key in self.st["seen"]:
                        continue
                    self.st["seen"][key] = t0
                    s = Setup(direction=yon, htf_step=step, start=t0, invalid=hi if up else lo,
                              height=hi - lo, line=sev)
                    self.st["setups"][key] = {
                        "symbol": symbol, "htf": tf, "ltf": cf, "formasyon": "esit", "tfler": tf, "tur": "supurme",
                        "ilk": f"{symbol}:sup{tf}:{t0}", "ta": t0, "hv_a": 0.0, "hv_b": 0.0, "durbun": t0,
                        "esit": [f"{tf} {fmt(lo)}-{fmt(hi)}"], "notified": [], "last": 0, "setup": to_dict(s)}
                log.info("SÜPÜRME %s %s eşit %s %s-%s (%s, onay %s)", symbol, yon, "dip" if up else "tepe",
                         fmt(lo), fmt(hi), tf, cf)
                yeni += 1
        return yeni

    def _scan_guclu(self, symbol: str) -> int:
        """Güçlü 4h mumu kurulumları (G1-G5). Sadece kapanmış ve kapanışı GUCLU_SURE_MS içinde olan son 3 mum
        değerlendirilir; coin ya da BTC verisi yoksa / trendler uymazsa kurulum açılmaz (fail-closed)."""
        if not self.cfg.mus_guclu:
            return 0
        step, simdi, yeni = data.INTERVAL_MS["4h"], now_ms(), 0
        try:
            c4 = [c for c in data.fetch_artimli(symbol, "4h", 300) if c.time + step <= simdi]
            b4 = [c for c in data.fetch_artimli("BTCUSDT", "4h", 300) if c.time + step <= simdi]
        except Exception as e:  # noqa: BLE001
            with self._lock:
                self._errors.append(f"{symbol} güçlü mum 4h: {str(e)[:100]}")
            return 0
        for i in range(max(0, len(c4) - 3), len(c4)):
            x = c4[i]
            kapanis = x.time + step
            if simdi - kapanis > GUCLU_SURE_MS:
                continue
            yon = guclu_mum(c4, i, self.cfg.mus_guclu_govde, self.cfg.mus_guclu_hacim)
            if yon is None or yon not in self.cfg.directions:
                continue
            d = 1 if yon == "UP" else -1
            bt = [c.close for c in b4 if c.time <= x.time]
            if ema_trend([c.close for c in c4[:i + 1]]) != d or not bt or b4[len(bt) - 1].time != x.time \
                    or ema_trend(bt) != d:
                log.info("GÜÇLÜ MUM %s %s: coin/BTC 4h trendi uymuyor ya da BTC verisi eksik, alınmadı", symbol, yon)
                continue
            key = f"guc:{symbol}:{x.time}:{yon}"
            up = yon == "UP"
            orta = (x.high + x.low) / 2
            with self._lock:
                if key in self.st["seen"]:
                    continue
                self.st["seen"][key] = x.time
                s = Setup(direction=yon, htf_step=step, start=kapanis, invalid=x.low * 0.999 if up else x.high * 1.001,
                          height=x.high - x.low, line=orta)
                self.st["setups"][key] = {
                    "symbol": symbol, "htf": "4h", "ltf": "5m", "formasyon": "guclu", "tfler": "4h", "tur": "guclu",
                    "ilk": f"{symbol}:guc:{x.time}", "ta": x.time, "hv_a": 0.0, "hv_b": 0.0, "durbun": x.time,
                    "notified": [], "last": 0, "setup": to_dict(s)}
            log.info("GÜÇLÜ MUM %s %s 4h %s-%s, limit %s", symbol, yon, fmt(x.low), fmt(x.high), fmt(orta))
            yeni += 1
        return yeni

    def _ml(self):
        if not hasattr(self, "_ml_p"):
            from mustafa_ml import Puanlayici
            self._ml_p = Puanlayici()
            if self._ml_p.hazir:
                log.info("ML filtresi açık (eşik: en iyi %%%d)", int(100 * self._ml_p.meta["ust_oran"]))
            else:
                log.warning("ML filtresi kapalı (lightgbm ya da model dosyası yok): %s", self._ml_p.hata)
        return self._ml_p

    def _coin_trend(self, symbol: str, up: bool):
        """Coinin 4h trendi işlem yönünde mi: kapanış EMA50'nin doğru tarafında ve EMA50 10 mumda aynı yönde.
        Veri alınamazsa None."""
        try:
            c4 = data.fetch("binance", symbol, "4h", limit=300)
            e, a_, es = c4[0].close, 2 / 51, []
            for c in c4:
                e = e + a_ * (c.close - e)
                es.append(e)
            return int((c4[-1].close > es[-1] and es[-1] > es[-11]) if up else
                       (c4[-1].close < es[-1] and es[-1] < es[-11]))
        except Exception as ex:  # noqa: BLE001
            log.debug("%s 4h trend alınamadı: %s", symbol, ex)
            return None

    def _bias(self, symbol: str):
        """Coinin bias'ı (yol): (yön +1/-1/0, kaynak "bos"/"yapi"). Veri alınamazsa None."""
        try:
            if self.cfg.mus_bias == "yapi15":
                return yapi_yonu(data.fetch_artimli(symbol, "15m", 300), 2), "yapi15"
            g = data.fetch_artimli(symbol, "1d", 150)
            b = bosaltilmis_bolge(g, self.cfg.mus_bos_k, self.cfg.mus_bos_gun)
            if b or self.cfg.mus_bias == "bos":
                return b, "bos"
            return yapi_yonu(data.fetch_artimli(symbol, "4h", 300), 3), "yapi"
        except Exception as ex:  # noqa: BLE001
            log.debug("%s bias alınamadı: %s", symbol, ex)
            return None

    def _denge(self, symbol: str, up: bool, tt: int):
        """Tetik mumu dahil son 97 adet 15m mumun (24 saat) taker alış-satış farkı / hacim, işlem yönünde (+ = lehte).
        Veri yoksa None."""
        try:
            ms = [c for c in data.fetch_artimli(symbol, "15m", 120) if c.time <= tt][-97:]
        except Exception as ex:  # noqa: BLE001
            log.debug("%s denge verisi alınamadı: %s", symbol, ex)
            return None
        if len(ms) < 90 or any(c.taker < 0 for c in ms):
            return None
        v = sum(c.volume for c in ms)
        return ((1 if up else -1) * sum(2 * c.taker - c.volume for c in ms) / v) if v > 0 else None

    def _taze_nal(self, symbol: str, up: bool, bolge: list, dokunus: int, ltf_ms: int):
        """Bölgede taze at nalı seviyesi olan zaman dilimleri; veri alınamazsa None."""
        lo, hi = bolge
        out = []
        try:
            for tf in self.cfg.mus_nal_tfs:
                tf_ms = data.INTERVAL_MS[tf]
                ms = self._mumlar(symbol, tf, dokunus)
                if taze_nallar(ms, tf_ms, "UP" if up else "DOWN", lo, hi, dokunus, ltf_ms,
                               en_eski=dokunus - 32 * 86_400_000):
                    out.append(tf)
        except Exception as ex:  # noqa: BLE001
            log.warning("%s at nalı verisi alınamadı (%s); at nalı kontrolü bu kurulumda atlandı", symbol, ex)
            return None
        return out

    def _mumlar(self, symbol: str, tf: str, end: int):
        """Aynı kurulum için doji / eşit seviye kontrolleri aynı mumları bir kez çeker (küçük önbellek)."""
        ob = self.__dict__.setdefault("_mum_onbellek", {})
        k = (symbol, tf, end)
        if k not in ob:
            if len(ob) > 40:
                ob.clear()
            # Geri testteki gibi son 32 günü kapsa (5m/15m/30m için birkaç sayfa çekilir)
            tf_ms = data.INTERVAL_MS[tf]
            mum = data.fetch_binance(symbol, tf, limit=1000, end=end)
            sayfa = 0
            while mum and mum[0].time > end - 32 * 86_400_000 and sayfa < 9:
                once = data.fetch_binance(symbol, tf, limit=1000, end=mum[0].time - 1)
                once = [c for c in once if c.time < mum[0].time]
                if not once:
                    break
                mum = once + mum
                sayfa += 1
            ob[k] = mum
        return ob[k]

    def _taze_esit(self, symbol: str, up: bool, bolge: list, dokunus: int, ltf_ms: int):
        """Bölgede taze eşit tepe/dip (likidite) sayısı ve zaman dilimleri; veri alınamazsa None."""
        lo, hi = bolge
        say, tfs = 0, []
        try:
            for tf in self.cfg.mus_esit_tfs:
                n = taze_esitler(self._mumlar(symbol, tf, dokunus), data.INTERVAL_MS[tf], "UP" if up else "DOWN",
                                 lo, hi, dokunus, ltf_ms, en_eski=dokunus - 32 * 86_400_000)
                if n:
                    say += n
                    tfs.append(f"{tf}×{n}" if n > 1 else tf)
        except Exception as ex:  # noqa: BLE001
            log.warning("%s eşit tepe/dip verisi alınamadı (%s)", symbol, ex)
            return None
        return say, tfs

    def _taze_doji(self, symbol: str, up: bool, bolge: list, dokunus: int, ltf_ms: int):
        """Bölgede taze doji olan zaman dilimleri (ör. ["15m", "1h"]); veri alınamazsa None."""
        lo, hi = bolge
        out = []
        try:
            for tf in self.cfg.mus_doji_tfs:
                tf_ms = data.INTERVAL_MS[tf]
                ms = self._mumlar(symbol, tf, dokunus)
                if taze_dojiler(ms, tf_ms, "UP" if up else "DOWN", lo, hi, dokunus, ltf_ms,
                                oran=self.cfg.mus_doji, en_eski=dokunus - 32 * 86_400_000):
                    out.append(tf)
        except Exception as ex:  # noqa: BLE001
            log.warning("%s doji verisi alınamadı (%s)", symbol, ex)
            return None
        return out

    def _ml_ozellik(self, rec: dict, s: Setup, tt: int) -> dict:
        """mustafa_ml.OZ ile aynı özellikler (geri testteki tanımlar)."""
        from mustafa_ml import TFK
        up = s.up
        tfs = rec.get("tfler", "").split("+")
        coin_ayni = self._coin_trend(rec["symbol"], up)
        coin_ayni = float("nan") if coin_ayni is None else coin_ayni
        btc = getattr(self, "_btc_up", None)
        hva, hvb = rec.get("hv_a"), rec.get("hv_b")
        hvs = [x for x in (hva, hvb) if x is not None and x == x]
        t = datetime.fromtimestamp(tt / 1000, tz=timezone.utc)
        return {"yon": 1 if up else -1, "tf_kucuk": min(TFK.get(x, 9) for x in tfs), "tf_buyuk": max(TFK.get(x, 9) for x in tfs),
                "cf1h": int(rec.get("ltf") != "15m"), "risk": abs(s.H - s.stop) / s.H,
                "btc_ayni": float("nan") if btc is None else int(btc == up), "coin_ayni": coin_ayni,
                "yas": (tt - s.start) / 3.6e6, "ara": (s.start - rec.get("ta", s.start)) / 3.6e6,
                "saat": t.hour, "gun": t.weekday(), "hv_form": max(hvs) if hvs else float("nan"),
                "hv_tetik": rec.get("hacim", float("nan"))}

    def _mus_ilk_kullanildi(self, key: str, rec: dict) -> None:
        """Bu kurulumun ilk formasyonu tetiklendi: aynı formasyonla kurulmuş diğer (henüz emir verilmemiş)
        kurulumlar silinir ve bu formasyon yeni çiftlerde kullanılmaz (geri testteki gibi)."""
        ilk = rec.get("ilk")
        if not ilk:
            return
        self.st.setdefault("mus_kullanilan", {})[ilk] = now_ms()
        for k2 in [k for k, r in self.st["setups"].items()
                   if k != key and r.get("ilk") == ilk and "emir" not in r["notified"]
                   and r["setup"].get("stage") != POZISYONDA]:
            del self.st["setups"][k2]

    def _scan_symbol(self, symbol: str, htf: str):
        """(yeni dürbün, yeni at nalı, kutuya dönen) sayıları."""
        if self.cfg.model == "mustafa":
            return self._scan_mustafa(symbol)
        if self.cfg.model == "mtf":
            return self._scan_mtf(symbol)
        look = self.cfg.p.expire_bars  # süresi dolmamış son dürbünleri de yakala
        try:
            need = look + 4 + max(25, 3 * self.cfg.p.trend, 300 if self.cfg.p.kalite else 0)  # göstergeler için geçmiş
            h = data.fetch("binance", symbol, htf, limit=min(1000, need))
        except Exception as e:
            with self._lock:
                self._errors.append(f"{symbol} {htf}: {str(e)[:120]}")
            return 0, 0, 0
        step = data.INTERVAL_MS[htf]
        ltf = self.cfg.ltf_map[htf]
        nd = nn = nb = 0
        with self._lock:
            flow = cmf(h) if self.cfg.p.denge >= 0 else None
            ema = None
            if self.cfg.p.trend:
                ema, a = [], 2 / (self.cfg.p.trend + 1)
                for c in h:
                    ema.append(c.close if not ema else ema[-1] + a * (c.close - ema[-1]))

            e50, A4 = [], []
            if self.cfg.p.kalite or self.cfg.p.model == "hemen":
                for k, c in enumerate(h):
                    e50.append(c.close if k == 0 else e50[-1] + 2 / 51 * (c.close - e50[-1]))
                    pc = h[k - 1].close if k else c.close
                    tr = max(c.high - c.low, abs(c.high - pc), abs(c.low - pc))
                    A4.append(tr if k == 0 else A4[-1] + (tr - A4[-1]) / 14)
            btc = getattr(self, "_btc", {}).get(htf, {})

            def kalite(sig, i):
                """T+B+P+H: coin trendi, BTC, ılımlı geri çekilme, hacim (backtest.py ile aynı)."""
                if i < 60:
                    return False
                d = 1 if sig.direction == "UP" else -1
                T = d * (h[i].close - e50[i]) > 0 and d * (e50[i] - e50[i - 10]) > 0
                B = h[i].time in btc and btc[h[i].time] == (d > 0)
                P = -1 <= d * (h[i - 4].close - h[i - 24].close) / A4[i] <= 2
                Hh = volume_ratio(h, i) >= 1.0 if self.cfg.kalite_hacim else True
                return T and B and P and Hh

            def uygun(sig, i):
                """Alıcı/satıcı dengesi ve trend işlem yönünde mi? (i = 4. mumun sırası)"""
                up = sig.direction == "UP"
                if self.cfg.p.kalite and not (self.cfg.model == "kutu" and htf not in self.cfg.kutu_kalite_tf) \
                        and not kalite(sig, i):
                    return False
                if flow is not None and ((flow[i] <= self.cfg.p.denge) if up else (flow[i] >= -self.cfg.p.denge)):
                    return False
                if ema is not None and ((h[i].close < ema[i]) if up else (h[i].close > ema[i])):
                    return False
                return True

            for end in range(max(4, len(h) - look + 1), len(h) + 1):
                win = h[end - 4:end]
                if "durbun" in self.cfg.formasyonlar:
                    sig = detect(win, strict_wicks=self.cfg.strict)
                    if sig and sig.direction in self.cfg.directions and uygun(sig, end - 1):
                        key = f"{symbol}:{htf}:{sig.candles[-1].time}"
                        if key not in self.st["seen"]:
                            self.st["seen"][key] = sig.candles[-1].time
                            self.st["setups"][key] = {
                                "symbol": symbol, "htf": htf, "ltf": ltf, "formasyon": "durbun",
                                "durbun": sig.candles[-1].time, "notified": [], "last": 0,
                                "atr": A4[end - 1] if A4 else 0.0,
                                "setup": to_dict(new_setup(sig, step))}
                            log.info("DÜRBÜN %s %s %s", symbol, htf, sig.direction)
                            nd += 1
                if "nal" in self.cfg.formasyonlar:
                    sig = detect_nal(win, tanim=self.cfg.nal_tanim)
                    if sig and sig.direction in self.cfg.directions and uygun(sig, end - 1):
                        key = f"nal:{symbol}:{htf}:{sig.candles[-1].time}"
                        if key not in self.st["seen"]:
                            self.st["seen"][key] = sig.candles[-1].time
                            if self.cfg.nal_mod == "hemen":
                                self.st["setups"][key] = {
                                    "symbol": symbol, "htf": htf, "ltf": ltf, "formasyon": "nal",
                                    "durbun": sig.candles[-1].time, "notified": [], "last": 0,
                                    "atr": A4[end - 1] if A4 else 0.0,
                                    "setup": to_dict(new_setup(sig, step))}
                                log.info("AT NALI %s %s %s", symbol, htf, sig.direction)
                                nn += 1
                                continue
                            lo, hi = nal_box(sig)
                            formed = sig.candles[-1].time + step
                            self.st["boxes"][key] = {
                                "symbol": symbol, "htf": htf, "ltf": ltf, "dir": sig.direction,
                                "lo": lo, "hi": hi, "formed": formed, "t": sig.candles[-1].time,
                                "expires": formed + self.cfg.nal_gun * 86_400_000}
                            log.info("AT NALI %s %s %s kutu %s-%s", symbol, htf, sig.direction, fmt(lo), fmt(hi))
                            nn += 1
            # at nalı kutularına dönüş (bu parite ve zaman dilimi için)
            for key, bx in list(self.st["boxes"].items()):
                if bx["symbol"] != symbol or bx["htf"] != htf:
                    continue
                if now_ms() > bx["expires"]:
                    del self.st["boxes"][key]
                    continue
                up = bx["dir"] == "UP"
                touch = next((c for c in h if c.time >= bx["formed"] and
                              ((c.low <= bx["hi"]) if up else (c.high >= bx["lo"]))), None)
                if touch is None:
                    continue
                del self.st["boxes"][key]
                s = box_setup(bx["dir"], bx["lo"], bx["hi"], step, touch.time)
                self.st["setups"][key] = {
                    "symbol": symbol, "htf": htf, "ltf": ltf, "formasyon": "nal", "durbun": bx["t"],
                    "notified": [], "last": 0, "refine": True, "box": [bx["lo"], bx["hi"]],
                    "setup": to_dict(s)}
                log.info("KUTUYA DÖNÜŞ %s %s %s", symbol, htf, bx["dir"])
                nb += 1
        return nd, nn, nb

    # 2) kurulumları ilerlet (her turda; aynı parite+zaman dilimi tek sefer indirilir)
    def update(self) -> None:
        items = list(self.st["setups"].items())
        if not items:
            return
        for _, rec in items:
            rec.setdefault("htf", "4h"), rec.setdefault("ltf", "15m")
        need = {(rec["symbol"], rec["ltf"]) for _, rec in items}
        if self.cfg.yonetim_1m:
            need |= {(rec["symbol"], "1m") for _, rec in items if rec["setup"].get("stage") == POZISYONDA}
        need = sorted(need)
        with ThreadPoolExecutor(self.cfg.workers) as ex:
            got = dict(zip(need, ex.map(lambda j: self._fetch_ltf(*j), need)))
        for key, rec in items:
            if key not in self.st["setups"]:
                continue  # bu turda başka bir kurulum tarafından silindi
            candles = got.get((rec["symbol"], rec["ltf"]))
            if candles is None:
                continue
            gercek_tg = self.tg
            try:
                if rec.get("golge"):
                    self.tg = _SESSIZ  # gölge kurulum: Telegram'a hiçbir şey gitmez
                self._step(key, rec, candles, got.get((rec["symbol"], "1m")))
            except Exception:
                log.exception("%s işlenemedi", key)
            finally:
                self.tg = gercek_tg

    def _fetch_ltf(self, symbol: str, ltf: str):
        """Alt TF mumları. Yeni mum kapanmadıysa önceki dakikadaki veri yeniden kullanılır (Binance istek
        sınırı: 200 coin x her dakika 1000 mum, dakikalık ağırlık sınırına yaklaşıyordu)."""
        kova = now_ms() // data.INTERVAL_MS[ltf]
        onbellek = self.__dict__.setdefault("_ltf_cache", {})
        eski = onbellek.get((symbol, ltf))
        if eski and eski[0] == kova:
            return eski[1]
        try:
            m = data.fetch_artimli(symbol, ltf, 300 if ltf == "1m" else 1000)
        except Exception as e:
            log.debug("%s %s alınamadı: %s", symbol, ltf, e)
            return eski[1] if eski else None
        onbellek[(symbol, ltf)] = (kova, m)
        return m

    @staticmethod
    def _kural_sabitle(rec: dict, p: Params) -> None:
        """H6b: kırılımı kabul edilmiş kurulum, ayar ya da sürüm değişse de kabul edildiği kuralla hesaplanır
        (giriş/stop kaymaz, borsadaki emirle uyuşur). Eski sürüm kaydında kural yok: kayıtlı fib + yalnız ChoCh."""
        if rec.get("tur") or "tetik" not in rec["notified"]:
            return
        fib = (rec["setup"].get("extra") or {}).get("fib", 0.0)
        k = rec.get("kural") or {"mus_fib": fib, "fib_ici": False, "kirilim": "choch"}
        p.mus_fib, p.fib_ici, p.kirilim = k["mus_fib"], k["fib_ici"], k["kirilim"]
        if "min_stop" in k:
            p.min_stop = k["min_stop"]
        else:   # 2026-12-22c öncesi emir: kayıtlı stop neyse o kalır (genişletilmişse oranı kayıttan çıkar)
            h, st = rec["setup"].get("H") or 0.0, rec["setup"].get("stop") or 0.0
            genis = (rec["setup"].get("extra") or {}).get("genis")
            p.min_stop = abs(h - st) / h / 1.0001 if genis and h > 0 and st > 0 else 0.0

    def _kutu_kurali_eski(self, key: str, rec: dict) -> bool:
        """H7: emri verilmemiş eski kural kurulumunu siler. Çakışma çifti tamamen gider; hacmi bilinmeyen ya da
        yetersiz tek kutunun 'görüldü' kaydı da silinir ki tarama onu hacmiyle yeniden değerlendirsin."""
        if rec.get("tur") or "emir" in rec["notified"] or rec["setup"].get("stage") == POZISYONDA:
            return False
        esik = self.cfg.mus_kutu_hacim
        cift = "+" in rec.get("tfler", "")
        if not cift and (esik <= 0 or (rec.get("kutu_hacim") or 0) >= esik):
            return False
        if not cift:
            self.st["seen"].pop(key, None)
        del self.st["setups"][key]
        log.info("%s: eski kural kurulumu (%s) silindi", key, "çakışma" if cift else "kutu hacmi yok/düşük")
        return True

    def _step(self, key: str, rec: dict, m: list, m1: list | None = None) -> None:
        cfg = self.cfg
        if cfg.model == "mustafa" and self._kutu_kurali_eski(key, rec):
            return
        p = cfg.params(rec["ltf"], rec.get("htf", ""))
        if rec.get("tur") == "rover":   # R7: kendi çıkışı (0.5/1/1.5/2R çeyrek, BE yok)
            p.exit, p.hedefler, p.hedef_be = "mustafa", ROVER_HEDEF, False
        if rec.get("tur") == "draco":   # D7: kendi çıkışı; ayar kapansa da açık işlem kayıttaki hedefle sürer
            p.exit, p.hedefler, p.hedef_be = "mustafa", (rec["hedef_r"],), False
            p.max_hold_bars = DRACO_GUN * 86_400_000 // data.INTERVAL_MS[rec["ltf"]]
            if m and m[0].time > rec["last"] + data.INTERVAL_MS[rec["ltf"]]:
                log.warning("%s: Draco işleminde veri boşluğu, sonuç doğrulanamıyor, sayılmadan silindi", key)
                self.tg.send(f"⚠️ {rec['symbol']} Draco işlemi sayılmadan silindi: bot uzun süre kapalı kalmış, "
                             "aradaki fiyat görülemiyor.")
                del self.st["setups"][key]
                return
        if cfg.model == "mustafa":
            self._kural_sabitle(rec, p)
        s = from_dict(rec["setup"])
        ltf_ms = data.INTERVAL_MS[rec["ltf"]]

        if rec.get("refine"):
            # kutuya dönüş üst TF mumunda görüldü; alt TF'de tam dokunuş anını bul
            lo, hi = rec["box"]
            t = next((c.time for c in m if c.time >= s.start and
                      ((c.low <= hi) if s.up else (c.high >= lo))), None)
            if t is None:
                return
            s.start = t
            rec["refine"] = False
        if s.stage != POZISYONDA:
            base = Setup(direction=s.direction, htf_step=s.htf_step, start=s.start, invalid=s.invalid,
                         height=s.height, line=s.line)
            if p.model == "cakisma":
                # süpürme kurulumu: yönü süpürmenin kendisi verir; bias/denge/doji/eşit/at nalı/hacim/ML
                # filtreleri kutu kurulumları içindir, burada uygulanmaz (BTC uyarısı ve limitler aynen geçerli)
                # güçlü mum kurulumu da aynı: kendi kuralı (coin + BTC 4h trendi) taramada uygulandı
                guc = rec.get("tur") in ("guclu", "rover")   # rover da kendi kuralıyla (R8) güçlü mum yolundan girer
                sup = rec.get("tur") == "supurme" or guc
                if rec.get("tur") == "rover":
                    s = guclu_entry(base, m, p, test_mum=ROVER_TEST_MUM)
                elif guc:
                    s = guclu_entry(base, m, p, test_mum=max(1, GUCLU_SURE_MS // ltf_ms))
                elif sup:
                    s = supurme_entry(base, m, p, dokunus_ms=SUP_SURE_MS,
                                      tetik_mum=max(1, int(cfg.mus_sup_saat * 3_600_000 // ltf_ms)),
                                      denge=cfg.mus_sup_denge, denge_mum=max(1, 900_000 // ltf_ms))
                else:
                    s = cakisma_entry(base, m, p, dokunus_ms=192 * ltf_ms, giris=cfg.mus_giris,
                                      tetik_mum=max(4, int(cfg.mus_tetik_saat * 3_600_000 // ltf_ms)))
                if s.stage == CHOCH_BEKLENIYOR and "plan" not in rec["notified"]:
                    rec["notified"].append("plan")
                    if cfg.notify_plan:
                        self.tg.send(msg_mustafa_plan(rec, s, cfg))
                tt = s.extra.get("tetik")
                tkey = rec["symbol"]
                onceki = self.st.setdefault("mus_tetik", {}).get(tkey, 0)
                if "emir" not in rec["notified"] and not guc and (s.start <= onceki or (tt and tt <= onceki)
                                                       or rec.get("ilk") in self.st.get("mus_kullanilan", {})):
                    log.info("%s: aynı coinde başka bir bölge zaten tetiklendi, atlandı", key)
                    del self.st["setups"][key]
                    return
                if "tetik" not in rec["notified"]:   # coin kilidinden sonra, ana modelin filtrelerinden önce (D1)
                    try:
                        self._draco_dene(key, rec, s, m, tt, ltf_ms)
                    except Exception:  # noqa: BLE001  (Draco hatası ana modelin emrini engellemesin)
                        log.exception("%s: Draco denemesi başarısız", key)
                if (s.stage in (GERI_TEST_BEKLENIYOR, POZISYONDA, STOP) and "emir" not in rec["notified"]
                        and s.up and cfg.mus_btc_long and not guc and not getattr(self, "_btc_up", False)):
                    log.info("%s: BTC düşüşte (4h EMA200 altı), long emri verilmedi", key)
                    self.st["mus_tetik"][tkey] = tt
                    self._mus_ilk_kullanildi(key, rec)
                    del self.st["setups"][key]
                    return
                if s.stage in (GERI_TEST_BEKLENIYOR, POZISYONDA, STOP) and "emir" not in rec["notified"]:
                    acik = [r for k2, r in self.st["setups"].items()
                            if k2 != key and r["setup"].get("stage") == POZISYONDA and not r.get("golge")
                            and r.get("tur") != "draco"]
                    if sum(r["symbol"] == rec["symbol"] for r in acik) >= cfg.coin_max or len(acik) >= cfg.max_acik:
                        log.info("%s: açık işlem sınırı / aynı coinde açık işlem, emir verilmedi", key)
                        self.st["atlanan"] = self.st.get("atlanan", 0) + 1
                        self._mus_ilk_kullanildi(key, rec)
                        self.st["mus_tetik"][tkey] = tt
                        del self.st["setups"][key]
                        return
                if s.stage in (GERI_TEST_BEKLENIYOR, POZISYONDA, STOP) and "tetik" not in rec["notified"]:
                    # tetik görüldü (emir aynı mumda dolmuş da olabilir): aynı hareket başka bölgeden sayılmasın
                    oran = None
                    if cfg.mus_hacim > 0 and not sup:
                        jj = next((i for i, c in enumerate(m) if c.time == tt), None)
                        ort = (sum(c.volume for c in m[jj - 96:jj]) / 96) if jj is not None and jj >= 96 else 0
                        oran = (m[jj].volume / ort) if ort > 0 else 0
                        rec["hacim"] = round(oran, 1)
                        if oran < cfg.mus_hacim:
                            # hacimsiz kırılım hareketi "kullanmaz": coindeki sonraki kurulumları engellemesin
                            # (STRK 05.12: 1.1x'lik 2h+12h tetiği sonraki long kurulumlarını kilitliyordu)
                            log.info("%s: kırılım mumu hacmi %.1fx (< %.1fx), emir verilmedi", key, oran, cfg.mus_hacim)
                            del self.st["setups"][key]
                            return
                    rec["notified"].append("tetik")
                    rec["kural"] = {"mus_fib": p.mus_fib, "fib_ici": p.fib_ici, "kirilim": p.kirilim, "min_stop": p.min_stop}
                    if not guc:   # güçlü mum kutu kurulumlarının "coinde hareket kullanıldı" kilidine girmez
                        self.st["mus_tetik"][tkey] = tt
                    self._mus_ilk_kullanildi(key, rec)
                    btc = getattr(self, "_btc_up", None)
                    rec["btc_ters"] = btc is not None and btc != s.up and not guc   # güçlü mumda BTC trendi zaten şart
                    dng = self._denge(rec["symbol"], s.up, tt)
                    if dng is not None:
                        rec["denge"] = round(dng, 3)
                    if sup:
                        pass   # süpürme: denge filtresi yok
                    elif cfg.mus_trend == "coin" and rec["btc_ters"]:
                        if dng is not None and dng < cfg.mus_denge_ters:
                            log.info("%s: BTC ters ve alıcı/satıcı dengesi %+.3f (< %+.2f), emir verilmedi", key, dng,
                                     cfg.mus_denge_ters)
                            del self.st["setups"][key]
                            return
                    elif cfg.mus_denge is not None and dng is not None and dng <= cfg.mus_denge:
                        log.info("%s: alıcı/satıcı dengesi %+.3f (<= %+.2f), emir verilmedi", key, dng, cfg.mus_denge)
                        del self.st["setups"][key]
                        return
                    if cfg.mus_trend and not sup:
                        btc_kotu = cfg.mus_trend == "ikisi" and (btc is None or btc != s.up)
                        if cfg.mus_bias == "ema":
                            ct_ = self._coin_trend(rec["symbol"], s.up)
                            ct_txt = "?" if ct_ is None else ("aynı yönde" if ct_ else "ters/yatay")
                        else:
                            bi = self._bias(rec["symbol"])
                            ct_ = None if bi is None else int(bi[0] == (1 if s.up else -1))
                            if bi is not None:
                                rec["bias"] = list(bi)
                            ct_txt = "?" if bi is None else (
                                f"{BIAS_AD.get(bi[1], bi[1])} "
                                f"{'yukarı' if bi[0] > 0 else 'aşağı' if bi[0] < 0 else 'yok'}")
                        if btc_kotu or not ct_:
                            log.info("%s: bias/trend tersi (BTC %s, coin %s), emir verilmedi", key,
                                     "?" if btc is None else ("yükselişte" if btc else "düşüşte"), ct_txt)
                            del self.st["setups"][key]
                            return
                    if not sup and cfg.mus_doji > 0 and s.extra.get("dokunus") and s.extra.get("bolge"):
                        dj = self._taze_doji(rec["symbol"], s.up, s.extra["bolge"], s.extra["dokunus"], ltf_ms)
                        if dj is None:  # veri yoksa şart doğrulanamaz: güvenli tarafta kal (az ama doğru işlem)
                            log.info("%s: doji verisi alınamadı, şart doğrulanamadı, emir verilmedi", key)
                            del self.st["setups"][key]
                            return
                        if dj is not None:
                            rec["doji"] = dj
                            if not dj:
                                log.info("%s: bölgede taze doji yok, emir verilmedi", key)
                                del self.st["setups"][key]
                                return
                            eksik = [x for x in cfg.mus_doji_zorunlu if x not in dj]
                            if eksik:
                                log.info("%s: bölgede %s taze doji yok (var: %s), emir verilmedi", key,
                                         "/".join(eksik), ", ".join(dj))
                                del self.st["setups"][key]
                                return
                    if not sup and cfg.mus_donus_doji == "sart" and not s.extra.get("uc_doji"):
                        log.info("%s: kutudan dönüş mumu doji değil, emir verilmedi", key)
                        del self.st["setups"][key]
                        return
                    uh = s.extra.get("uc_hacim")
                    if not sup and cfg.mus_uc_hacim > 0 and uh is not None and uh < cfg.mus_uc_hacim:
                        log.info("%s: uç mum hacmi %.2fx (en az %.2fx gerekli; likidite hacimle alınmadı), emir verilmedi",
                                 key, uh, cfg.mus_uc_hacim)
                        del self.st["setups"][key]
                        return
                    if not sup and cfg.mus_esit > 0 and s.extra.get("dokunus") and s.extra.get("bolge"):
                        es = self._taze_esit(rec["symbol"], s.up, s.extra["bolge"], s.extra["dokunus"], ltf_ms)
                        if es is None:
                            log.info("%s: eşit tepe/dip verisi alınamadı, likidite şartı doğrulanamadı, emir verilmedi", key)
                            del self.st["setups"][key]
                            return
                        if es is not None:
                            rec["esit"] = es[1]
                            if es[0] < cfg.mus_esit:
                                log.info("%s: bölgede taze eşit tepe/dip %d (en az %d gerekli), emir verilmedi",
                                         key, es[0], cfg.mus_esit)
                                del self.st["setups"][key]
                                return
                    if not sup and cfg.mus_nal_seviye in ("isaret", "sart") and s.extra.get("dokunus") and s.extra.get("bolge"):
                        ns = self._taze_nal(rec["symbol"], s.up, s.extra["bolge"], s.extra["dokunus"], ltf_ms)
                        if ns is not None:
                            rec["nal_seviye"] = ns
                            if not ns and cfg.mus_nal_seviye == "sart":
                                log.info("%s: bölgede taze at nalı seviyesi yok, emir verilmedi", key)
                                del self.st["setups"][key]
                                return
                    if cfg.mus_ml and not sup and self._ml().hazir:
                        oz = self._ml_ozellik(rec, s, tt)
                        r_tah, yuzde = self._ml().puan(oz)
                        rec["oz"], rec["ml"] = oz, yuzde
                        if r_tah < self._ml().meta["esik"]:
                            log.info("%s: ML puanı %d (tahmini %.3fR < eşik), emir verilmedi; sonucu gölge "
                                     "kayıtta izlenecek (ML'nin öğrenmesi için)", key, yuzde, r_tah)
                            self.st["ml_elenen"] = self.st.get("ml_elenen", 0) + 1
                            rec["golge"] = True
                            self.tg = _SESSIZ  # bu turda da hiçbir mesaj gitmesin (update() geri alır)
                if s.stage == GERI_TEST_BEKLENIYOR and "emir" not in rec["notified"] and rec.get("golge"):
                    rec["notified"].append("emir")  # gölge: mesaj ve borsa emri yok, sadece sonucu kaydedilir
                if s.stage == GERI_TEST_BEKLENIYOR and "emir" not in rec["notified"]:
                    neden = too_tight(rec["symbol"], s.H, s.stop, cfg.min_risk)
                    if neden:
                        log.info("%s atlandı: %s", key, neden)
                        del self.st["setups"][key]
                        return
                    rec["notified"].append("emir")
                    self.tg.send(msg_mustafa_emir(rec, s, cfg))
                    if getattr(self, "cuzdan", None) and rec.get("tur") != "rover":   # rover: sadece kâğıt (katalog 70)
                        s.extra["tps"] = [s.H + (1 if s.up else -1) * r * abs(s.H - s.stop) for r in cfg.p.hedefler]
                        self.cuzdan.emir_ver(key, rec, s)
                    self._grafik(rec, s, m)
            elif p.model == "mtf":
                base.stop = s.stop
                s = mtf_entry(base, m, p)
                if s.stage == POZISYONDA:
                    neden = too_tight(rec["symbol"], s.entry, s.stop, cfg.min_risk)
                    if neden:
                        log.info("%s atlandı: %s", key, neden)
                        del self.st["setups"][key]
                        return
            elif p.model == "kutu":
                s = kutu_entry(base, m, structure_events(m, p.lb, p.rb, "close"), p, stop_tipi=cfg.kutu_stop,
                               bekle_mum=cfg.kutu_bekle(rec.get("htf", "4h")), ic_confirme=cfg.kutu_ic)
                if s.stage == CHOCH_BEKLENIYOR and "dokunus" not in rec["notified"]:
                    rec["notified"].append("dokunus")
                    if cfg.notify_choch and cfg.notify_kutu:
                        self.tg.send(msg_kutu_dokunus(rec, s, cfg))
            elif p.model == "hemen":
                s = market_entry(base, m, p, rec.get("atr", 0.0))
            elif p.model == "test":
                s = advance_test_entry(base, m, p, ltf_ms)
                if (s.stage == GERI_TEST_BEKLENIYOR and p.entry == "limit" and "emir" not in rec["notified"]
                        and cfg.notify_choch):
                    lim = s.line * (1 + p.touch_tol) if s.up else s.line * (1 - p.touch_tol)
                    neden = too_tight(rec["symbol"], lim, s.stop, cfg.min_risk)
                    if neden:
                        log.info("%s atlandı: %s", key, neden)
                        del self.st["setups"][key]
                        return
                    rec["notified"].append("emir")
                    self.tg.send(msg_test_order(rec, s, cfg, p, lim))
            else:
                s = advance_to_entry(base, m, structure_events(m, p.lb, p.rb, "close"), p, ltf_ms)
            if s.choch is not None:
                ck = f"{rec['symbol']}:{rec['ltf']}:{s.choch.time}:{s.direction}"
                if ck in self.st["used_choch"] and "choch" not in rec["notified"]:
                    log.info("%s: aynı ChoCh başka kurulumda kullanıldı, atlandı", key)
                    del self.st["setups"][key]  # aynı ChoCh başka dürbünle zaten takipte
                    return
                if ck not in self.st["used_choch"]:
                    self.st["used_choch"].append(ck)
                if s.stage in (GERI_TEST_BEKLENIYOR, POZISYONDA) and "choch" not in rec["notified"]:
                    ref = limit_price(s, p) if s.stage == GERI_TEST_BEKLENIYOR else s.entry
                    neden = too_tight(rec["symbol"], ref, s.stop, cfg.min_risk)
                    if neden:
                        log.info("%s atlandı: %s", key, neden)
                        del self.st["setups"][key]
                        return
                    rec["notified"].append("choch")
                    if cfg.notify_choch and s.stage == GERI_TEST_BEKLENIYOR:
                        self.tg.send(msg_order(rec, s, cfg, p) if p.entry == "limit" else msg_choch(rec, s, cfg))
                        rec["emir"] = limit_price(s, p)
                elif (s.stage == GERI_TEST_BEKLENIYOR and p.fib > 0 and rec.get("emir")
                      and abs(s.H - rec["emir"]) / rec["emir"] > 0.0025 and cfg.notify_choch):
                    self.tg.send(msg_update(rec, s, rec["emir"], p))
                    rec["emir"] = s.H
            if s.entry_time and (s.stage == POZISYONDA or s.stage == STOP):
                # STOP: limit emir dolduğu mumda stop da görüldü
                if s.entry_time < self.st["started_at"]:
                    log.info("%s: giriş bot başlamadan önce olmuş, sayılmadı", key)
                    del self.st["setups"][key]
                    return
                neden = too_tight(rec["symbol"], s.entry, s.stop, cfg.min_risk) if s.choch is None else ""
                if neden:
                    log.info("%s atlandı: %s", key, neden)
                    del self.st["setups"][key]
                    return
                acilis = p.model in ("mtf", "hemen")  # giriş mumun açılışında mı (yoksa kapanışında mı)
                sinyal_ani = s.entry_time + ltf_ms  # girişin fark edilebileceği an (mum kapanışı)
                if now_ms() - sinyal_ani > cfg.gec_dk * 60_000:
                    log.info("%s: sinyal %d dk geç fark edildi (bot kapalı/bağlantı yok), işleme alınmadı",
                             key, (now_ms() - sinyal_ani) // 60_000)
                    del self.st["setups"][key]
                    return
                acik = [r for k2, r in self.st["setups"].items()
                        if k2 != key and r["setup"].get("stage") == POZISYONDA and not r.get("golge")
                        and r.get("tur") != "draco"]
                if sum(r["symbol"] == rec["symbol"] for r in acik) >= cfg.coin_max:
                    log.info("%s: %s'de en fazla %d açık işlem sınırı, atlandı", key, rec["symbol"], cfg.coin_max)
                    self.st["atlanan"] = self.st.get("atlanan", 0) + 1
                    del self.st["setups"][key]
                    return
                if len(acik) >= cfg.max_acik:
                    log.info("%s: en fazla %d açık işlem sınırı, atlandı", key, cfg.max_acik)
                    self.st["atlanan"] = self.st.get("atlanan", 0) + 1
                    del self.st["setups"][key]
                    return
                self.tg.send(msg_entry(rec, s, cfg) + boyut_satiri(s, cfg))
                if not rec.get("grafik"):   # emir aynı mumda doldu: emir mesajı ve resmi hiç gitmemişti
                    self._grafik(rec, s, m)
                # pozisyon takibi girişten itibaren: açılış girişlerinde giriş mumunun kendisi de izlenir
                rec["last"] = s.entry_time - 1 if acilis else s.entry_time + ltf_ms - 1
                if p.entry == "limit":
                    pass  # limitte giriş mumu stop kontrolü advance_to_entry içinde yapıldı
            elif s.stage not in ACTIVE and s.stage not in (HEDEF, STOP):
                log.info("%s bitti: %s", key, s.stage)
                if ("choch" in rec["notified"] or "emir" in rec["notified"]) and cfg.notify_choch:
                    self.tg.send(msg_cancel(rec, s))
                if getattr(self, "cuzdan", None) and not rec.get("golge"):
                    self.cuzdan.iptal(key)
                del self.st["setups"][key]
                return

        if s.stage == POZISYONDA:
            if m1:
                # 1 dakikalık mumlar: TP/stop en geç ~1 dk içinde görülür. 1m verisinin kapsamadığı
                # eski kısım (bot kapalıydıysa) alt TF mumlarıyla tamamlanır.
                bas = m1[0].time
                new = [c for c in m if c.time > rec["last"] and c.time + ltf_ms <= bas] + \
                      [c for c in m1 if c.time > rec["last"]]
            else:
                new = [c for c in m if c.time > rec["last"]]
            if p.exit in ("kademeli", "mustafa"):
                for k in (manage_hedefler if p.exit == "mustafa" else manage_kademeli)(s, new, p):
                    if rec.get("tur") != "draco":   # tek hedef: sonuç mesajı yeter
                        self.tg.send(msg_tp(rec, s, k, cfg))
            elif p.exit == "kaydir":
                manage_trail(s, new, p)
            elif p.exit == "yarim":
                once = s.extra.get("best", 0)
                olay = manage_yarim(s, new, p)
                if cfg.model == "mustafa":
                    for k in olay:
                        if p.ilk_oran > 0:
                            self.tg.send(msg_kar(rec, s, k, cfg))   # kısmi kâr alındı
                    if s.stage == POZISYONDA and s.extra.get("best", 0) > once:
                        self.tg.send(msg_tp(rec, s, 1, cfg))   # yeni +nR: stop kaydırma bildirimi
                else:
                    for _ in olay:
                        self.tg.send(msg_tp(rec, s, 1, cfg))
            elif p.exit == "boyhedef":
                pp = boy_hedefleri(s, p)
                for k in manage_hedefler(s, new, pp):
                    self.tg.send(msg_tp(rec, s, k, cfg))
            else:
                manage_position(s, new, p)
            if new:
                rec["last"] = new[-1].time
            if s.stage == POZISYONDA and now_ms() - s.entry_time > p.max_hold_bars * ltf_ms and m:
                if p.exit == "yarim":
                    kalan_kapat(s, SURE, m[-1].close, m[-1].time, p)   # alınan kısmi kârlar da sayılır
                else:
                    close_trade(s, SURE, m[-1].close, m[-1].time, p)

        if s.stage in (HEDEF, STOP, SURE, "KAYDIRMA") or s.stage.startswith("TP"):
            rec["key"] = key
            if s.stage == SURE and getattr(self, "cuzdan", None) and not rec.get("golge"):
                self.cuzdan.sure_doldu(key)
            self._record(rec, s)
            self.tg.send(msg_result(rec, s, cfg))
            self._grafik(rec, s, m)
            self._ders_kaydet(rec, s)
            del self.st["setups"][key]
            return
        rec["setup"] = to_dict(s)

    def _grafik(self, rec: dict, s: Setup, m: list) -> None:
        """C1: kurulumun kopyasını çizim kuyruğuna koyar. Beklemez, hata fırlatmaz (katalog 93, 95)."""
        try:
            if not getattr(self.cfg, "grafik", False) or rec.get("golge") or rec.get("tur") or not s.extra.get("tetik"):
                return
            set_tick(rec["symbol"])
            dok = s.extra.get("dokunus") or s.extra["tetik"]
            ob = dict(self.__dict__.get("_mum_onbellek", {}))
            is_ = {"rec": dict(rec), "s": from_dict(json.loads(json.dumps(to_dict(s)))), "m": list(m), "tg": self.tg,
                   "hane": _decimals(s.entry or s.H), "hazir": {k[1]: v for k, v in ob.items() if k[0] == rec["symbol"] and k[2] == dok}}
            if "_grafik_kuyruk" not in self.__dict__:
                self._grafik_kuyruk = queue.Queue(maxsize=20)
                threading.Thread(target=self._grafik_isci, daemon=True, name="grafik").start()
            self._grafik_kuyruk.put_nowait(is_)
            rec["grafik"] = 1
        except queue.Full:
            log.warning("%s: grafik kuyruğu dolu, resim atlandı", rec.get("symbol"))
        except Exception as e:  # noqa: BLE001
            log.warning("%s: grafik hazırlanamadı (%s)", rec.get("symbol"), e)

    def _grafik_isci(self) -> None:
        while True:
            is_ = self._grafik_kuyruk.get()
            try:
                self._grafik_yap(**is_)
            except Exception as e:  # noqa: BLE001
                log.warning("%s: grafik çizilemedi (%s: %s)", is_["rec"].get("symbol"), type(e).__name__, str(e)[:120])
            finally:
                self._grafik_kuyruk.task_done()

    def _grafik_yap(self, rec, s, m, tg, hane, hazir) -> None:
        """C2-C6: formasyonları topla, çiz, gönder. Resim olmazsa açıklama yazı olarak gider."""
        import grafik
        cfg, ex = self.cfg, s.extra
        dok, ms_ = ex.get("dokunus") or ex["tetik"], {**data.INTERVAL_MS, "45m": 2_700_000}
        ayar = {"formasyon_tfs": list(cfg.mus_tfs), "doji_tfs": list(cfg.mus_doji_tfs), "esit_tfs": list(cfg.mus_esit_tfs),
                "nal_tfs": list(cfg.mus_nal_tfs), "doji": cfg.mus_doji, "nal": cfg.nal_tanim, "strict": cfg.strict}
        tfs = sorted({rec["htf"], *(x for k in ("formasyon_tfs", "doji_tfs", "esit_tfs", "nal_tfs") for x in ayar[k])}, key=ms_.get)
        mum, eksik = {}, []
        for tf in tfs:
            try:
                c = hazir.get(tf)
                if c is None and tf == "45m":
                    c = topla(data.fetch_binance(rec["symbol"], "15m", limit=1000, end=dok), ms_["45m"])
                elif c is None:
                    c = data.fetch_binance(rec["symbol"], tf, limit=1000, end=dok)
                mum[tf] = [q for q in c if q.time + ms_[tf] <= dok + ms_[rec["ltf"]]]   # sonradan doğan yok (katalog 96)
            except Exception as e:  # noqa: BLE001
                log.debug("%s %s grafik verisi yok: %s", rec["symbol"], tf, e)
                eksik.append(tf)
        ad = rec.get("formasyon", "durbun")
        ek = grafik.ek_formasyonlar(mum, ms_, s.up, *ex["bolge"], dok, ms_[rec["ltf"]], ayar, (ad, rec["htf"], s.start)) \
            if ex.get("bolge") else []
        v = grafik.veri(rec, s, cfg.p, m, mum.get(rec["htf"], []), ek, eksik, ms_, cfg.when, hane,
                        ex.get("kar_seviye") or kar_seviyeleri(s, cfg.p), cfg.kutu_gun)
        if v is None:
            return
        yazi, png = grafik.aciklama(v), None
        try:
            png = grafik.ciz(v)
        except Exception as e:  # noqa: BLE001
            log.warning("%s: çizim hatası (%s: %s)", rec["symbol"], type(e).__name__, str(e)[:120])
        if not (png and hasattr(tg, "send_photo") and tg.send_photo(png, yazi)):
            tg.send(yazi)

    def _ders_kaydet(self, rec: dict, s: Setup) -> None:
        """Gerçek (gölge olmayan) işlemin BTC yönü istatistiği; stop olduysa DERS_SAAT sonra incelenmek üzere sıraya."""
        if rec.get("golge") or rec.get("tur") == "draco" or self.cfg.model != "mustafa" or os.getenv("DERS", "1") != "1":
            return
        ist = self.st.setdefault("ders_ist", {"kat": {}, "gerekli1": [], "btc": {}})
        b = ist["btc"].setdefault("ters" if rec.get("btc_ters") else "ayni", [0, 0.0])
        b[0] += 1
        b[1] = round(b[1] + s.r, 3)
        if s.stage != STOP or not s.entry_time:
            return
        self.st.setdefault("ders_bekle", []).append({
            "symbol": rec["symbol"], "up": s.up, "entry": s.entry, "stop": s.stop, "t0": s.entry_time,
            "t1": s.exit_time, "btc_ters": bool(rec.get("btc_ters"))})

    def ders_isle(self) -> None:
        """Stoptan DERS_SAAT saat sonra: giriş/stop/çıkış ne olmalıydı, sahibine '📚 Ders' mesajı."""
        import ders
        saat = int(os.getenv("DERS_SAAT", "24"))
        kalan = []
        for d in self.st.get("ders_bekle", []):
            if now_ms() - d["t1"] < saat * 3_600_000:
                kalan.append(d)
                continue
            try:
                n = min(1000, int((now_ms() - d["t0"]) / 900_000) + 4)
                ms = data.fetch("binance", d["symbol"], "15m", limit=n)
                ms = [c for c in ms if c.time <= d["t1"] + saat * 3_600_000]
                a = ders.analiz(ms, d["up"], d["entry"], d["stop"], d["t0"], d["t1"], tuple(self.cfg.p.hedefler))
            except Exception as ex:  # noqa: BLE001
                log.warning("%s ders analizi yapılamadı: %s", d["symbol"], ex)
                if now_ms() - d["t1"] < (saat + 24) * 3_600_000:
                    kalan.append(d)
                continue
            if not a:
                continue
            ist = self.st.setdefault("ders_ist", {"kat": {}, "gerekli1": [], "btc": {}})
            ist["kat"][a["kat"]] = ist["kat"].get(a["kat"], 0) + 1
            g1 = a["gerekli"].get(self.cfg.p.hedefler[0])
            if g1 is not None:
                ist["gerekli1"] = (ist["gerekli1"] + [g1])[-200:]
            set_tick(d["symbol"])
            self.tg.send_sahip(ders.ders_mesaji(d["symbol"], d["up"], a, fmt=px, btc_ters=d["btc_ters"], saat=saat))
        self.st["ders_bekle"] = kalan

    def _record(self, rec: dict, s: Setup) -> None:
        dosya = TRADES_FILE.with_name(TRADES_FILE.name.replace("islemler", "golge")) if rec.get("golge") else TRADES_FILE
        if rec.get("tur") == "draco":
            dosya = draco_dosya()
        new = not dosya.exists()
        with open(dosya, "a", newline="", encoding="utf-8") as f:
            w = csvmod.writer(f)
            if new:
                w.writerow(FIELDS)
            w.writerow([rec["symbol"], s.direction, self.cfg.when(rec["durbun"]), self.cfg.when(s.entry_time),
                        s.entry, s.stop, s.target, round(risk_pct(s), 2), s.stage, round(s.r, 3),
                        self.cfg.when(s.exit_time), rec["htf"], rec.get("formasyon", "durbun"), rec.get("key", ""),
                        rec.get("ml", ""), json.dumps(rec.get("oz", {}))])

    def tick(self) -> None:
        self.telegram_dinle()
        self.scan()
        self.update()
        if getattr(self, "cuzdan", None):
            self.cuzdan.tick(self.st["setups"])
        if self.cfg.model == "mustafa":
            self.ders_isle()
        self.gunluk_ozet()
        if save_state(self.st):
            self._kayit_hata = 0
        else:
            self._kayit_hata = getattr(self, "_kayit_hata", 0) + 1
            if self._kayit_hata == 3:   # tek sefer uyar; düzelince sayaç sıfırlanır
                self.tg.send_sahip("⚠️ Durum dosyası 3 turdur yazılamıyor (dosya kilitli). Bot çalışmaya devam ediyor. "
                                   "Aynı klasörde iki bot açık mı, ya da klasör OneDrive/antivirüs taramasında mı? "
                                   "Botu kapatmadan önce bu düzelmeli, yoksa son durum kaybolur.")
        if getattr(self, "web", None):
            self.web.gonder(self.st, SURUM)

    def telegram_dinle(self) -> None:
        """/start yazanları abone yapar. Birden fazla pencere açıksa sadece biri dinler (kilit dosyası;
        dinleyen pencere 3 dakika sessiz kalırsa başka pencere devralır)."""
        if not hasattr(self.tg, "dinle"):
            return
        kilit = HERE / "telegram_dinleyici.json"
        try:
            k = json.loads(kilit.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            k = {}
        benim = f"{os.getpid()}:{MODEL_ADI or 'kalite'}"
        if k.get("kim") not in (None, benim) and time.time() - k.get("t", 0) < 180:
            return
        kilit.write_text(json.dumps({"kim": benim, "t": time.time()}))
        if not getattr(self, "_tanitim_yapildi", False):
            self.tg.tanitim_ayarla()
            self._tanitim_yapildi = True
        self.tg.dinle(os.getenv("ABONE_SIFRE", "").strip())

    def gunluk_ozet(self) -> None:
        """Yerel saatle gün değişince önceki günün kapanan işlemlerini ve açık işlemleri gönder."""
        if not self.cfg.gunluk:
            return
        bugun = datetime.now(self.cfg.tz).date()
        onceki = self.st.get("gun")
        self.st["gun"] = bugun.isoformat()
        if onceki is None or onceki == bugun.isoformat():
            return
        dun = datetime.fromisoformat(onceki).strftime("%d.%m")
        rows = [r for r in read_trades() if (r.get("cikis_zamani") or "").startswith(dun)]
        acik = [r for r in self.st["setups"].values() if r["setup"].get("stage") == POZISYONDA and not r.get("golge")]
        draco = [r for r in acik if r.get("tur") == "draco"]
        acik = [r for r in acik if r.get("tur") != "draco"]
        satir = "".join(f"  {r['sembol']} {r.get('periyot', '')} {'LONG' if r['yon'] == 'UP' else 'SHORT'}: "
                        f"{r['sonuc']} {float(r['r']):+.2f}R\n" for r in rows) or "  kapanan işlem yok\n"
        acik_txt = ", ".join(f"{r['symbol']} {'L' if r['setup']['direction'] == 'UP' else 'S'}" for r in acik) or "yok"
        top = sum(float(r["r"]) for r in rows)
        self.tg.send(f"🗓 <b>Günlük özet {dun}</b> · {'mehmet' if MODEL_ADI == 'mustafa' else MODEL_ADI or 'kalite'} modeli\n"
                     f"Kapanan {len(rows)} işlem, toplam <b>{top:+.2f}R</b>\n{satir}"
                     f"Açık işlemler ({len(acik)}): {acik_txt}\n"
                     + (f"⚠️ Açık işlem sınırı yüzünden atlanan sinyal: {self.st.get('atlanan', 0)}\n" if self.st.get("atlanan") else "")
                     + (f"🤖 ML filtresinin elediği kurulum: {self.st.get('ml_elenen', 0)}\n" if self.st.get("ml_elenen") else "")
                     + f"📊 {stats_line()}"
                     + (f"\n🐉 {draco_ozet()} · açık {len(draco)} · yer olmadığı için atlanan "
                        f"{self.st.get('draco_atlanan', 0)}" if draco or getattr(self.cfg, "mus_draco", False) else ""))
        if self.cfg.model == "mustafa":
            import ders
            o = ders.ozet(self.st.get("ders_ist", {}))
            if o:
                self.tg.send_sahip(o)
        self.st["atlanan"] = 0
        self.st["draco_atlanan"] = 0
        self.st["ml_elenen"] = 0

    def summary(self) -> str:
        by = {}
        for rec in self.st["setups"].values():
            by[rec["setup"]["stage"]] = by.get(rec["setup"]["stage"], 0) + 1
        names = {KUTU_BEKLENIYOR: "kutuya dönüş bekleyen", CHOCH_BEKLENIYOR: "ChoCh bekleyen", GERI_TEST_BEKLENIYOR: "geri test bekleyen",
                 POZISYONDA: "açık pozisyon"}
        return ", ".join(f"{v} {names.get(k, k)}" for k, v in by.items()) or "takipte kurulum yok"


def _dosyalar() -> None:
    """.env okunduktan sonra modele göre durum/işlem dosyalarını seç."""
    global MODEL_ADI, STATE_FILE, TRADES_FILE
    MODEL_ADI = os.getenv("MODEL", "").strip().lower().replace("mehmet", "mustafa")
    ek = f"_{MODEL_ADI}" if MODEL_ADI in ("kutu", "mtf", "mustafa") else ""
    STATE_FILE = HERE / f"canli_state{ek}.json"
    TRADES_FILE = HERE / f"canli_islemler{ek}.csv"


AYAR_GOC = "20261222c"
_GOC_NOTU: list = []


def ayar_goc() -> None:
    """Tek seferlik: panelin eskiden .env'e yazdığı eski varsayılanları yenisine çevirir (kullanıcının sonradan
    bilerek seçtiği değerlere dokunmaz: geçiş bir kez yapılır ve AYAR_GOC ile işaretlenir)."""
    yol = HERE / ".env"
    if not yol.exists() or os.getenv("AYAR_GOC", "") >= AYAR_GOC:
        return
    once = os.getenv("AYAR_GOC", "")
    # (sürüm, ayar, eski değerler, yeni değer, sadece bu sürümlerden gelenlere): her adım yalnızca o sürümden ÖNCEKİ
    # .env'lere bir kez uygulanır; kullanıcının sonradan bilerek seçtiği değer bir sonraki güncellemede bozulmaz.
    adimlar = [("20261207", "MUSTAFA_GIRIS", ("kenar",), "ic2", None),
               ("20261207", "MUSTAFA_CIKIS", ("mustafa",), "iz", None),
               ("20261208", "SCAN_NOTIFY", ("1",), "hata", None),
               ("20261211", "MUSTAFA_TREND", ("1", "ikisi"), "serbest", None),
               ("20261211", "MUSTAFA_FORMASYON", ("durbun,nal",), "durbun", None),
               ("20261212", "MUSTAFA_GIRIS", ("kenar", "ic2"), "ic", None),
               # 2026-12-13c bosyapi'yi bos'a, 13b/13c panel varsayılanı uç hacmini 1.0'a çevirmişti: geri al
               ("20261214", "MUSTAFA_BIAS", ("bos",), "bosyapi", ("20261213",)),
               ("20261214", "MUSTAFA_UC_HACIM", ("1.0", "1"), "0", ("20261212", "20261213")),
               ("20261215", "MUSTAFA_TFS", ("30m,45m,1h,2h,4h,6h,12h,1d,1w",), "30m,1h,2h,4h,6h,12h,1d,1w", None),
               # 2026-12-15b: çıkış kademeli kâr (1R ve 2R'de 1/3 kâr al, kalan kayan stop); eski varsayılan iz
               ("20261215b", "MUSTAFA_CIKIS", ("iz",), "kademe", None),
               # 2026-12-18: bias 15m yapı (Mustafa'nın yönü); eski varsayılan bosyapi
               ("20261218", "MUSTAFA_BIAS", ("bosyapi",), "yapi15", None),
               # 2026-12-22: tek hacimli kutu kuralı: fib 0.5, dürbün + at nalı
               ("20261222", "MUSTAFA_FIB", ("0.618",), "0.5", None),
               ("20261222", "MUSTAFA_FORMASYON", ("durbun",), "durbun,nal", None),
               # 2026-12-22b: doji kutuları da aranır
               ("20261222b", "MUSTAFA_FORMASYON", ("durbun,nal",), "durbun,nal,doji", None),
               # 2026-12-22c: stop en az %2 (stop çalışması)
               ("20261222c", "MUSTAFA_MIN_RISK", ("0.01",), "0.02", None)]
    satirlar = yol.read_text(encoding="utf-8").splitlines()
    for surum, ad, eskiler, yeni, kaynak in adimlar:
        if once >= surum or (kaynak and once not in kaynak):
            continue
        for i, s in enumerate(satirlar):
            k, _, v = s.partition("=")
            if k.strip() == ad and not s.lstrip().startswith("#") and v.strip().lower() in eskiler:
                satirlar[i] = f"{ad}={yeni}"
                os.environ[ad] = yeni
                _GOC_NOTU.append(f"{ad}: {v.strip()} → {yeni}")
    satirlar = [x for x in satirlar if x.partition("=")[0].strip() != "AYAR_GOC"] + [f"AYAR_GOC={AYAR_GOC}"]
    os.environ["AYAR_GOC"] = AYAR_GOC
    yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")


def main() -> None:
    load_env()
    if os.getenv("MODEL", "").strip().lower() in ("mustafa", "mehmet"):
        ayar_goc()
    _dosyalar()
    # kayıt hem pencereye hem dosyaya (canli_log_<model>.txt, 5 MB x 3 dosya): sorun olursa bu dosyayı gönder
    from logging.handlers import RotatingFileHandler
    dosya = RotatingFileHandler(HERE / f"canli_log{STATE_FILE.stem.replace('canli_state', '')}.txt",
                                maxBytes=5_000_000, backupCount=2, encoding="utf-8")
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), dosya])
    ap = argparse.ArgumentParser(description="Dürbün + ChoCh canlı kâğıt üstünde test")
    ap.add_argument("--rapor", action="store_true", help="kapanan işlemlerin özeti")
    ap.add_argument("--once", action="store_true", help="tek tur çalış ve çık")
    args = ap.parse_args()

    if args.rapor:
        print(stats_line())
        if read_trades(draco_dosya()):
            print(draco_ozet())
        for f, ad in AD.items():
            rows = [r for r in read_trades() if (r.get("formasyon") or "durbun") == f]
            if rows:
                w = sum(basarili(r) for r in rows)
                print(f"  {ad}: {len(rows)} işlem, başarı %{100 * w / len(rows):.1f}, "
                      f"{sum(float(r['r']) for r in rows):+.2f}R")
        periods = sorted({r.get("periyot") or "4h" for r in read_trades()})
        for per in periods:
            rows = [r for r in read_trades() if (r.get("periyot") or "4h") == per]
            w = sum(basarili(r) for r in rows)
            print(f"  {per:>4} dürbün: {len(rows)} işlem, başarı %{100 * w / len(rows):.1f}, "
                  f"{sum(float(r['r']) for r in rows):+.2f}R")
        for d, name in (("UP", "Yükseliş"), ("DOWN", "Düşüş")):
            rows = [r for r in read_trades() if r["yon"] == d]
            if rows:
                w = sum(basarili(r) for r in rows)
                print(f"  {name}: {len(rows)} işlem, başarı %{100 * w / len(rows):.1f}, "
                      f"{sum(float(r['r']) for r in rows):+.2f}R")
        return

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chats = csv("TELEGRAM_CHAT_ID")
    if not token or not chats:
        sys.exit("TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID .env dosyasında olmalı (bkz. README).")
    cfg = Cfg()
    tg = Telegram(token, chats)
    live = Live(cfg, tg, load_state())
    if _GOC_NOTU:
        tg.send_sahip("⚙️ Ayarlar yeni sürüme göre güncellendi (eski varsayılanlar): " + ", ".join(_GOC_NOTU)
                      + ". Eskiye dönmek için panelden seçebilirsin.")
    if cfg.model == "mustafa":
        import cuzdan
        live.cuzdan = cuzdan.Uygulayici(tg, live.st)
        import web_yayin
        live.web = web_yayin.Yayinci()
        if live.web.acik:
            log.info("Web sayfası açık: %s", live.web.url)
        tg.send_sahip(live.cuzdan.durum())

    if args.once:
        live.tick()
        print(live.summary())
        return

    if cfg.model == "mustafa":
        if cfg.mus_ml:
            mp = live._ml()
            ml_txt = (f"🤖 Makine öğrenmesi filtresi: <b>AÇIK</b> (sadece en iyi %{int(100 * mp.meta['ust_oran'])} kurulum, "
                      f"emir mesajında ML puanı yazar)\n" if mp.hazir else
                      f"⚠️ Makine öğrenmesi filtresi: <b>KAPALI</b> ({mp.hata[:120]}). "
                      f"Çözüm: DurbunBot'u kapatıp yeniden aç (ya da BASLAT_MEHMET.bat; lightgbm kurulur).\n")
        else:
            ml_txt = ("🤖 Makine öğrenmesi filtresi: kapalı (Mustafa girişi için yeniden eğitilene kadar)\n"
                      if cfg.mus_giris in ("kenar", "ic", "ic2") else "🤖 Makine öğrenmesi filtresi: kapalı (MUSTAFA_ML=0)\n")
        tg.send(f"🧪 Canlı kâğıt üstünde test başladı · <b>MEHMET modeli</b> (dürbün + doji + kırılım) · sürüm {SURUM}\n" + ml_txt +
                f"{'/'.join(AD[f] for f in cfg.formasyonlar)} kutusu ({', '.join(cfg.mus_tek_tfs)})"
                + (f" · kutu hacmi ortalamanın en az {cfg.mus_kutu_hacim:g} katı" if cfg.mus_kutu_hacim > 0 else "")
                + (" · bölgede taze doji kutusu şart" if cfg.mus_doji > 0 else "")
                + {"sart": " · bölgede taze at nalı seviyesi şart", "isaret": " · at nalı seviyesi mesajda gösterilir"}.get(cfg.mus_nal_seviye, "")
                + " → bölgeye dönüş → "
                + ("fiyat bölgeye girer, " + {"ikisi": "ChoCh ya da BOS", "bos": "BOS"}.get(cfg.p.kirilim, "ChoCh") + " kutunun içinde: "
                   "bölgenin içindeki son dip/tepe kapanışla kırılınca "
                   + (f"onay hareketinin {cfg.p.mus_fib:g} Fibonacci geri çekilmesine limit (kutunun içinde)\n" if cfg.p.mus_fib > 0
                      else "o seviyeye pullback limiti\n") if cfg.mus_giris == "ic" else
                   "fiyat bölgeye girer, bölgedeki tepeden/dipten önceki son dip/tepe (fiyatı bölgeye iten swing) "
                   + (f"kapanışla kırılınca onay hareketinin {cfg.p.mus_fib:g} Fibonacci geri çekilmesine limit\n"
                      if cfg.p.mus_fib > 0 else "kapanışla kırılınca o seviyeye pullback limiti\n") if cfg.mus_giris == "ic2" else
                   "fiyat bölgeye girip yakın kenarın dışında kapanınca kenara pullback limiti\n"
                   if cfg.mus_giris in ("kenar", "ic", "ic2") else
                   f"son 24 saatin {'dibi' if cfg.directions == {'DOWN'} else 'dibi/tepesi'} 15m kapanışla kırılınca pullback'e limit emir\n")
                + f"Yön formasyondan: {'sadece SHORT' if cfg.directions == {'DOWN'} else 'LONG ve SHORT'}"
                + (" (long için BTC de yükselişte olmalı)" if cfg.mus_btc_long and 'UP' in cfg.directions else "")
                + {"coin": f" · coinin kendi 4h trendi yönünde (BTC tersse alıcı/satıcı dengesi ≥ {cfg.mus_denge_ters:g} şart)",
                   "ikisi": " · sadece BTC ve coinin 4h trendi yönünde",
                   "serbest": " · coinin kendi yolunda (bias), BTC'den bağımsız (BTC ters ise uyarı)"}.get(cfg.mus_trend, " · trend filtresi yok (BTC ters ise uyarı)")
                + ({"yapi15": " · bias: 15m piyasa yapısı (son kırılım yönü)",
                    "bosyapi": " · bias: günlük boşaltılmış bölge, yoksa 4h piyasa yapısı",
                    "bos": " · bias: sadece günlük boşaltılmış bölge yönünde", "yapi": " · bias: 4h piyasa yapısı",
                    "ema": " · bias: 4h EMA50 trendi"}.get(cfg.mus_bias, "") if cfg.mus_trend else "")
                + (f" · alıcı/satıcı dengesi (24s) işlem yönünde > {cfg.mus_denge:g}" if cfg.mus_denge is not None else "")
                + f" · stop en az %{100 * cfg.min_risk:g}" + (" (darsa genişletilir)" if cfg.p.min_stop else "")
                + (" · stop bölgedeki en uç iğnenin ötesi · " if cfg.mus_giris in ("kenar", "ic", "ic2") else " · stop bölgenin öbür ucu · ")
                + f"TP {'/'.join(f'{r:g}R' for r in cfg.p.hedefler)}, TP1'de stop girişe\n📊 {stats_line()}"
                + (f"\n🐉 Draco modu açık (sadece kâğıt): güçlü trendde kutu içi kırılım, kaçmış fiyat elenir, stop en az %{100 * DRACO_STOP:g}, "
                   f"hedef {DRACO_HEDEF:g}R, en fazla {DRACO_ACIK} işlem. {draco_ozet()}" if cfg.mus_draco else ""))
    elif cfg.model == "mtf":
        tg.send(f"🧪 Canlı kâğıt üstünde test başladı · <b>MTF modeli</b> (altın botlarının mantığı)\n"
                f"Yön: günlük trend + BTC aynı yönde · giriş: 15m dürbün · stop: son {cfg.mtf_stop_mum} adet "
                f"{cfg.mtf_stop_tf} mumunun tepesi/dibi\n"
                f"TP 0.5/1/1.5/2R, her TP'de 1/4 kapat, TP2'de stop girişe · tarama 15 dk'da bir\n"
                f"📊 {stats_line()}")
    elif cfg.model == "kutu":
        tg.send(f"🧪 Canlı kâğıt üstünde test başladı · <b>KUTU modeli</b>\n"
                f"{', '.join(cfg.htfs)} {', '.join(AD[f] for f in cfg.formasyonlar)} (kalite filtresi) → "
                f"kutuya dönüş → {cfg.ltf_map[cfg.htfs[0]]} ChoCh → giriş\n"
                f"Stop {'dönüşün dibi' if cfg.kutu_stop == 'dip' else 'kutunun dibi'}, "
                + (f"Mustafa yönetimi: TP {'/'.join(f'{r:g}R' for r in cfg.p.hedefler)}, TP1'de stop girişe"
                   if cfg.p.exit == "mustafa" else
                   f"TP1 1× formasyon boyu (%50, stop girişe), TP2 {cfg.p.boy_kat:g}× formasyon boyu"
                   if cfg.p.exit == "boyhedef" else f"hedef {cfg.p.boy_kat:g}× formasyon boyu")
                + (" · confirme kutu içinde" if cfg.kutu_ic else "") + f" · tarama {cfg.scan_ms // 60000} dk'da bir\n"
                f"📊 {stats_line()}")
    else:
        tg.send(f"🧪 Canlı kâğıt üstünde test başladı\n"
                f"Formasyonlar: {', '.join(AD[f] for f in cfg.formasyonlar)}\n"
                f"Zaman dilimleri (formasyon → ChoCh): {cfg.tf_text()}\n"
                f"Tarama: {cfg.scan_ms // 60000} dakikada bir · giriş: {cfg.p.entry} · "
                + (f"çıkış: TP1-TP4 ({cfg.p.tp_adim:g}R aralıkla, grubun yönetimi"
                   + (", son 1/4 koşucu" if cfg.p.kosu else "") + ")\n"
                   + ("alıcı/satıcı dengesi filtresi: açık\n" if cfg.p.denge >= 0 else "")
                   + (f"trend filtresi: EMA{cfg.p.trend}\n" if cfg.p.trend else "")
                   if cfg.p.exit == "kademeli"
                   else f"Mustafa yönetimi: TP {'/'.join(f'{r:g}R' for r in cfg.p.hedefler)}, her TP'de 1/{len(cfg.p.hedefler)} kapat, TP1'de stop girişe\n"
                   if cfg.p.exit == "mustafa"
                   else f"hedef {cfg.p.tp_r:g}R\n")
                + f"📊 {stats_line()}")
    log.info("Zaman dilimleri: %s · tarama %d dk'da bir", cfg.tf_text(), cfg.scan_ms // 60000)
    while True:
        try:
            live.tick()
        except Exception:
            log.exception("Tur hatası")
        # bir sonraki dakika başının 3 sn sonrasına hizalan: mum kapanışları gecikmeden görülür
        time.sleep(cfg.every - (time.time() % cfg.every) + 3)


if __name__ == "__main__":
    main()
