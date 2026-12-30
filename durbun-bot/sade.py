"""Dürbün Bot motoru: hacimli kutu → çıkış → kutuya dönüş → ChoCh → BoS → giriş. 99 dilimde kutu, her coin, beş ayrı yer.

Kurallar ve hata kataloğu: SADE_ALGORITMA.md (A1-A11, G1-G5). Çalıştırma: DurbunBot.exe / PANEL.bat / BASLAT.bat
"""
from __future__ import annotations

import csv as csvmod
import itertools
import json
import logging
import os
import sys
import time
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import data
import kume
from bot import Postaci, Telegram, csv, load_env
from guvenli_dosya import atomik_yaz, eski_tmp_temizle

SURUM = "2026-12-31a"
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
DURUM = HERE / "canli_state_sade.json"
ISLEM = HERE / "canli_islemler_sade.csv"
LOG = HERE / "canli_log_sade.txt"
log = logging.getLogger("sade")

DK5_MS, DK15_MS, SAAT_MS, DORT_MS, GUN_MS = 300_000, 900_000, 3_600_000, 14_400_000, 86_400_000
# A2: Binance'ten yalnız bu beş dilim istenir, kutu dilimlerinin hepsi bunlardan toplanır (katalog 78, 106): {temel: (kaç mum, kutu dilimleri)}
BES = tuple(f"{m}m" for m in range(20, 240, 5) if m % 15)      # A2: 5 dakikanın katları (15'in katı olmayanlar)
TEMEL = {"5m": (2200, BES),
         "15m": (1000, ("15m", "30m", "45m", "1h", "75m", "90m", "105m", "2h", "135m", "150m", "165m", "3h", "195m", "210m", "225m")),
         "1h": (2900, ("4h", "5h", "6h", "7h", "8h", "9h", "10h", "11h", "12h", "13h", "14h", "15h", "16h", "17h", "18h", "19h", "21h", "22h", "23h", "25h", "26h", "27h",
                       "29h", "30h", "33h", "34h", "36h", "38h", "42h", "46h")),
         "4h": (2900, ("20h", "28h", "32h", "40h", "44h", "52h", "56h", "60h", "64h", "68h")),
         "1d": (870, ("1d", "2d", "3d", "4d", "5d", "6d", "1w", "8d", "9d", "10d", "11d", "12d", "13d", "2w"))}
ARA = {*BES, "7h", "11h", "13h", "14h", "15h", "17h", "19h", "20h", "21h", "22h", "23h", "25h", "26h", "27h", "28h", "29h", "30h", "32h", "33h", "34h", "38h", "40h", "42h",
       "44h", "46h", "52h", "56h", "60h", "64h", "68h", "8d", "9d", "11d", "12d", "13d"}      # A7b: 8R ve küçük kutu yerine girmez
KUTU = {tf: ("durbun", "nal") if data.INTERVAL_MS[tf] < GUN_MS else ("durbun", "nal", "engulf", "doji+engulf")
        for _, dilimler in TEMEL.values() for tf in dilimler}
GENIS_TF = {tf for tf in KUTU if data.INTERVAL_MS[tf] >= DORT_MS} - ARA | {"45m", "90m", "1h", "2h", "3h"}                            # G1
KAYMA = {"3d": GUN_MS, "1w": 4 * GUN_MS, "2w": 4 * GUN_MS}      # başlangıç günü: 3d Binance'inkiyle aynı, haftalıklar pazartesi
AD = {"durbun": "dürbün", "nal": "at nalı", "engulf": "engulf", "doji+engulf": "doji+engulf", "doji": "doji"}
ON_AD = "kirik ", "geri "        # formasyon adının başı: kırılan kutu (A4c), geri dönüşlü yol (A4d)
UST_MUM = 60             # üst dilimden kaç mum istenir (kutunun 16 + kırılınca 16 mumluk ömrü + 20 mumluk hacim ortalaması + 4)
HACIM = 1.5              # A3: son iki mumun büyüğü / önceki 20 mum ortalaması
OMUR = 16                # A4: kutu kaç üst mum yaşar
PIVOT = {"5m": 9, "15m": 9, "1h": 9, "4h": 3, "1d": 3}       # A4: belirgin tepenin solunda ve sağında kaç mum
GERI_PIVOT, GERI_PAY, GERI_NEFES = {"1h": 5, "4h": 3, "1d": 3}, 0.25, 0.25      # A4d: tepenin iki yanı; ChoCh ve geri dönüş kenara en çok kaç kutu boyu uzakta; dipten kaç ATR öte
ONCE, UZAK = 60, 3       # kutudan en çok 60 mum önceki tepe sayılır; en çok 3 kutu boyu uzaklaşma
DENGE, DENGE_SAAT, DENGE_NORMAL = 0.06, 4, 720       # A4b: son 4 saatin alıcı payı, son 720 saatinkinden bu kadar yüksek olmalı
NEFES, KUCUK_NEFES, DAR_NEFES = 1.0, 2.0, 4.0    # A5: ChoCh mumunun dibinden kaç ATR öte: 4 saat ve üstü, 30m-3h45, 15m kutuda
STOP_AZ, STOP_COK = 0.003, 0.15                  # A5: en yakın ve en uzak stop
OYNAK_SAAT, OYNAK_AZ, SAKIN = 168, 100, 0.5
ANA, GENIS, KUCUK, HER, KIRIK = "ana", "genis", "kucuk", "her", "kirik"
KURGULAR = {ANA: "8R", GENIS: "Geniş stop", KUCUK: "Küçük kutu", HER: "Her coin", KIRIK: "Kırılan kutu"}      # A8: aynı anda gelen adaylarda sıra da bu
YER = {ANA: 10, GENIS: 5, KUCUK: 5, HER: 5, KIRIK: 5}      # A8: aynı anda en çok açık işlem
KACTI, KACTI_GENIS = 0.25, 0.1                   # A9: fiyat giriş mumunun kapanışından bu kadar R uzaklaştıysa girilmez
HEDEF, UZUN, HEDEF_GENIS = (8.0, 14), (16.0, 30), (0.5, 14)      # A9, A5b, G5: (son hedef R, en uzun süre gün)
TP1, TP1_PAY = 1.0, 0.25                         # A9b: 1R'de dörtte biri kapanır, kalanın stopu girişe çekilir (geniş stopta yok)
IC_KAT, IC_PAY = 4, 0.5                          # A5b: büyük kutu en az 4 kat dilimde, küçüğün en az yarısını kaplar
IYI, AZ, PAY_GENIS = 0.5, 0.25, 0.8              # A7b, G5: temel risk payı (kasa × risk % bununla çarpılır)
KARSI_YAKIN, KARSI_UZAK = 1.0, 2.0               # A5c: girişten 1R-2R uzakta karşı kutu varsa yol kapalı
PUAN, GUCLU, ZAYIF = 3, 1.45, 0.48               # A7c: dört sorudan en az üçü evetse temel pay büyür, değilse küçülür
RISK_SINIR = 10.0        # A8: açık işlemlerin toplam payı; risk %1 iken kasanın %10'u
DURMA = (91, 54.0), (183, 69.0)                  # yol haritası: (ilk kaç gün, tepeden en çok düşüş); 1 = kasa × risk %
DURMA_TOPLAM = (183, -33.0), (365, 0.0)          # (kaçıncı gün, toplam en az)
IYI_SAKIN = 0.25         # A7b: en sakin çeyrek
GENIS_STOP, GENIS_OMUR = 0.12, 9 * GUN_MS    # G5 stop mesafesi, G1 kutunun en çok yaşı
GENISLIK, COIN_AZ = 0.6, 50                  # G2: coinlerin en az bu kadarı işlem yönünde; en az kaç coin ölçülmeli
YURUYOR, KACMIS = 0.04, 0.20                 # G3: 4h EMA50'den en az, günlük EMA50'den en çok uzaklık
ISI, ISI_AZ = 0.22, 500                      # G4: piyasa ısısı üst sınırı, en az sanal işlem
MASRAF, FONLAMA = 0.0015, 0.0003      # gidiş-dönüş komisyon ve kayma; long'da günlük
BEKLEYEN = 5             # panelde coin başına en çok bu kadar bekleyen kutu (katalog 109)
BORSA_PAY, BORSA_DK = 0.003, 15       # B4: borsa emri fiyatın en çok bu kadar ötesine yazılır, bu kadar dakika bekler
ESKI_GUN = 20            # önceki kuraldan kalan açık işlemlerin süresi
ELENEN_GUN = 7           # "neden almadık" listesi kaç gün geriye gider
VERISIZ_TUR = 3 * 1440   # bu kadar dakikalık turda hiç veri gelmeyen kayıt silinir
DENEME = 15              # verisi gelmeyen coin aynı taramada kaç kez (dakikada bir) yeniden denenir; 5 dakika sonra yeni tarama başlar
ASAMA = "denge", "bos", "geri", "choch"      # bekleyen kutular, girişe en yakın önce
EMIR, ACIK = "geri_test_bekleniyor", "pozisyonda"    # panel, web ve cüzdan bu adları bekler
KURGU = "kutu_13"         # kural değişince değişir: eski sonuç yenisiyle toplanmaz (katalog 24). model_kur() MODEL ayarına göre yazar
KARMA, KUTU_AD, ETH_AD = ("karma_2", "karma_1"), "Kutudan kutuya", "ETH kurgusu"      # KUTUDAN_KUTUYA.md: eski model ve ETH kurgusu birlikte
KUTUDAN, ETH = (*KARMA, "kutudan_3", "kutudan_2"), (*KARMA, "kutudan_3")      # kutudan kutuya açan kurallar; ETH şartlarını arayanlar      # KUTUDAN_KUTUYA.md
ESKI_MODEL = KURGU, KURGULAR, YER
K_YER_KARMA = 10          # M8: karmada kutudan kutuyanın yeri, eski modelin 30 yerine ek
K_YER, K_PAY, K_GUN, K_YARIM = 30, 0.25, 30, 0.5      # M8, M12, M10
K_KOY, K_SIL, K_BAYAT = 1.0, 2.0, SAAT_MS             # M7: emir mesafesi (R); Y2: doğrulanamayan emrin ömrü
K_DILIM = {data.INTERVAL_MS[tf]: tf for tf in ("15m", "30m", "45m", "1h", "2h", "3h", "4h", "6h", "8h", "12h", "1d", "2d", "3d", "1w", "2w")}      # M3: grafikteki bütün dilimler
K_OLCEK = kume.olcekler(K_DILIM)                      # M5


def dilim_ad(ms: int) -> str:
    """12h → 12s, 45m → 45dk, 1w → 1hf."""
    tf = K_DILIM[ms]
    return tf[:-1] + {"m": "dk", "h": "s", "d": "g", "w": "hf"}[tf[-1]]
ALANLAR = ["sembol", "yon", "giris_zamani", "giris", "stop", "hedef", "risk_yuzde", "sonuc", "r", "cikis_zamani",
           "periyot", "formasyon", "tip", "key", "kurgu", "pay", "trend", "destek"]      # yeni sütun hep sona: sutun_ekle
DESTEK_AZ = 4 * 3_600_000      # FIB_YONTEMI.md D1


def now_ms() -> int:
    return data._now_ms()        # Binance saatiyle (katalog 63)


# ---------------------------------------------------------------- saf kurallar (ağ yok)
def dortlu(c) -> list[tuple]:
    """A2, dört mumluk formasyonlar: [(son mum indisi, ad, yön(+1/-1), alt, üst)]."""
    out = []
    for i in range(3, len(c)):
        w = c[i - 3:i + 1]
        lo, hi = min(x.low for x in w), max(x.high for x in w)
        g, k = [x.green for x in w], [x.red for x in w]
        if k[0] and k[1] and g[2] and g[3]:
            u = min(w[0].body_top, w[3].body_top)
            if w[1].body_top <= u and w[2].body_top <= u:
                out.append((i, "durbun", 1, lo, u))
        elif g[0] and g[1] and k[2] and k[3]:
            a = max(w[0].body_bottom, w[3].body_bottom)
            if w[1].body_bottom >= a and w[2].body_bottom >= a:
                out.append((i, "durbun", -1, a, hi))
        elif (all(x.body_top - x.body_bottom >= 0.15 * max(x.high - x.low, 1e-12) for x in w)
              and w[3].body_top >= w[2].body_top and w[3].body_bottom <= w[2].body_bottom):
            if k[0] and g[1] and k[2] and g[3]:
                out.append((i, "nal", 1, lo, max(w[1].body_top, w[2].body_top)))
            elif g[0] and k[1] and g[2] and k[3]:
                out.append((i, "nal", -1, min(w[1].body_bottom, w[2].body_bottom), hi))
    return out


def kutular(c, adlar) -> list[tuple]:
    """A2: [(son mum indisi, ad, yön, alt, üst)], eskiden yeniye. Aynı kutu iki adla gelirse ilki kalır."""
    out = dortlu(c)
    boy = [x.body_top - x.body_bottom for x in c]
    doji = [x.high > x.low and b <= 0.1 * (x.high - x.low) for x, b in zip(c, boy)]
    doji[:3] = [False] * len(doji[:3])
    for i in range(1, len(c)):
        p, x = c[i - 1], c[i]
        y = 1 if x.green else -1 if x.red else 0
        if (y and (p.red if y > 0 else p.green) and all(b >= 0.15 * max(z.high - z.low, 1e-12) for z, b in ((p, boy[i - 1]), (x, boy[i])))
                and x.body_top >= p.body_top and x.body_bottom <= p.body_bottom):
            k = (y, min(x.low, p.low), p.body_top) if y > 0 else (y, p.body_bottom, max(x.high, p.high))
            out.append((i, "engulf", *k))
        if y and doji[i - 1] and boy[i] >= 0.5 * (x.high - x.low) and (x.close > p.high if y > 0 else x.close < p.low):
            k = (y, min(x.low, p.low), p.high) if y > 0 else (y, p.low, max(x.high, p.high))
            out.append((i, "doji+engulf", *k))
    tek: dict = {}
    for f in sorted(out, key=lambda x: (x[0], list(AD).index(x[1]))):        # ölçüm koduyla aynı sıra (katalog 69)
        if f[1] in adlar and f[4] > f[3]:
            tek.setdefault((f[0], *f[2:]), f)
    return list(tek.values())


def birlestir(c, tf: str, an: int) -> list:
    """A2: temel mumlardan tf dilimi; `an`da süresi dolmamış grup atılır (katalog 77)."""
    ms, kay, out = data.INTERVAL_MS[tf], KAYMA.get(tf, 0), []
    for x in c:
        t = (x.time - kay) // ms * ms + kay
        if out and out[-1].time == t:
            o = out[-1]
            out[-1] = type(x)(t, o.open, max(o.high, x.high), min(o.low, x.low), x.close, o.volume + x.volume, -1.0)
        else:
            out.append(type(x)(t, x.open, x.high, x.low, x.close, x.volume, -1.0))
    return [x for x in out if x.time + ms <= an]


def temel_dilim(tf: str) -> str:
    return next(t for t, (_, dilimler) in TEMEL.items() if tf in dilimler)


def ust_mum(tf: str) -> int:
    """5 dakikanın katlarında kırılan kutu aranmaz (A4c), ikinci ömür kadar mum gerekmez."""
    return UST_MUM - OMUR if tf in BES else UST_MUM


def dilim(c, tf: str, an: int, n: int = 0) -> list:
    """Temel mumlardan tf'nin kapanmış son n (verilmezse kutu aramaya yeten sayıda) mumu. Baştaki yarım grup, bir grup fazlası alınarak dışarıda kalır."""
    n, kat = n or ust_mum(tf), data.INTERVAL_MS[tf] // data.INTERVAL_MS[temel_dilim(tf)]
    return birlestir(c[-(n + 2) * kat:], tf, an)[-n:]


def temel_mumlar(sym: str, t: str, an: int) -> list:
    """Beş temel dilimden biri; beklenen son mum gelmemişse hata (coin yeniden denenir)."""
    adim = data.INTERVAL_MS[t]
    son = an // adim * adim
    c = data.fetch_artimli(sym, t, TEMEL[t][0], taze=son)
    if c and c[-1].time + adim < son:
        raise RuntimeError(f"{t} mumu bayat")
    return c


def kirilim(tf: str) -> str:
    """A4: kutunun ChoCh ve BoS'u hangi mumda aranır (geniş stopta hep 15m)."""
    ms = data.INTERVAL_MS[tf]
    return "5m" if ms < 2 * DK15_MS else "15m" if ms < DORT_MS else "1h" if ms < 3 * GUN_MS else "4h" if ms < 7 * GUN_MS else "1d"


def hacim_orani(c, i: int) -> float:
    """A3: formasyonun son iki mumundan büyüğü / önceki 20 mumun ortalaması; 8 mumdan azı varsa 0."""
    once = [x.volume for x in c[max(0, i - 20):i]]
    o = sum(once) / len(once) if len(once) >= 8 else 0.0
    return max(c[i].volume, c[i - 1].volume) / o if o > 0 else 0.0


class Seri:
    """Bir coinin tek dilimdeki kırılım mumları. Short'ta fiyatlar eksiyle çarpılır, long gibi çözülür."""
    def __init__(self, m: list, dilim_: str):
        self.m, self.adim, self.pv = m, data.INTERVAL_MS[dilim_], PIVOT[dilim_]
        self.t = [x.time for x in m]
        self._yon: dict = {}

    def yon(self, y: int, pv: int = 0) -> tuple:
        """(tepeler, dipler, kapanışlar, T): T[j] = j mumunun kapanışıyla belli olan belirgin tepe (iki yanında `pv` mum), yoksa None."""
        p = pv or self.pv
        if (y, p) not in self._yon:
            H, L, C = ([x.high for x in self.m], [x.low for x in self.m], [x.close for x in self.m]) if y > 0 else \
                ([-x.low for x in self.m], [-x.high for x in self.m], [-x.close for x in self.m])
            T = [H[k] if (k := j - p) >= p and H[k] >= max(H[k - p:k]) and H[k] > max(H[k + 1:j + 1]) else None for j in range(len(H))]
            self._yon[y, p] = H, L, C, T
        return self._yon[y, p]


def izle(yon: int, lo: float, hi: float, ta: int, son: int, s: Seri, denge=None) -> tuple:
    """A4-A4b: kırılım mumlarında kutunun durumu → (aşama, mum, dip). Aşama: cikis, donus, choch, bos, denge (bekleniyor), giris (bu mumda),
    bitti. dip: ChoCh mumunun dibi. `denge(kapanış anı)`: alıcı dengesi (+ alıcı); verilmezse BoS'ta girilir."""
    A, U = (lo, hi) if yon > 0 else (-hi, -lo)
    H, L, C, T = s.yon(yon)
    j0 = bisect_left(s.t, ta)
    a = max(0, j0 - ONCE)
    tepe, asama, dip = float("inf"), "cikis", float("inf")
    for j in range(a, len(H)):
        if s.t[j] + s.adim > son:
            return "bitti", j, dip
        if T[j] is not None and j - 2 * s.pv >= a:
            tepe = T[j]
        if j < j0:
            continue
        if C[j] < A:
            return "bitti", j, dip                  # uzak kenarın ötesinde kapandı
        if asama == "cikis":
            if C[j] > U:
                asama = "donus"
            continue
        if asama == "donus":
            if H[j] - U > UZAK * (U - A):
                return "bitti", j, dip              # dönmeden çok uzaklaştı
            if L[j] > U:
                continue
            asama = "choch"
        if asama == "denge" or C[j] > tepe:
            if asama == "choch":
                asama, tepe, dip = "bos", float("inf"), L[j]       # ChoCh; BoS için yeni bir belirgin tepe gerekir
            elif denge is None or yon * denge(s.t[j] + s.adim) > DENGE:
                return "giris", j, dip * yon
            else:
                asama = "denge"
    return asama, len(H) - 1, dip * yon


def izle_geri(yon: int, lo: float, hi: float, ta: int, son: int, s: Seri, pv: int, denge) -> tuple:
    """A4d: çıkış → dönüş → kutunun içinde ChoCh → kutuya geri dönüş → BoS → denge. (aşama, mum, dip) `izle` gibi; dip: geri dönüşün dibi."""
    A, U = (lo, hi) if yon > 0 else (-hi, -lo)
    H, L, C, T = s.yon(yon, pv)
    j0, yakin = bisect_left(s.t, ta), U + GERI_PAY * (U - A)
    a = max(0, j0 - ONCE)
    tepe = derin = zirve = dip = float("inf")
    asama = "cikis"
    for j in range(a, len(H)):
        if s.t[j] + s.adim > son:
            return "bitti", j, dip
        if T[j] is not None and j - 2 * pv >= a:
            tepe = T[j]
        if j < j0:
            continue
        if C[j] < A:
            return "bitti", j, dip
        if asama == "cikis":
            if C[j] > U:
                asama = "donus"
            continue
        if asama == "donus":
            if H[j] - U > UZAK * (U - A):
                return "bitti", j, dip
            if L[j] > U:
                continue
            asama = "choch"
        if asama == "choch":
            derin = min(derin, L[j])
            if C[j] > tepe:
                if tepe <= yakin:
                    asama, zirve, dip = "geri", H[j], float("inf")
                tepe = float("inf")                 # kutunun uzağındaki tepe ChoCh sayılmaz (katalog 151)
            continue
        if L[j] < (dip if asama == "denge" else derin):
            if asama == "denge":
                return "bitti", j, dip              # beklerken stop yeri kırıldı (katalog 155)
            asama, derin = "choch", L[j]            # en derin dip kırıldı: ChoCh bozuldu (katalog 153)
            continue
        if asama == "geri":
            zirve = max(zirve, H[j])
            if L[j] <= yakin:
                asama, dip = "bos", L[j]
            continue
        dip = min(dip, L[j])
        if asama == "denge" or C[j] > zirve:
            if yon * denge(s.t[j] + s.adim) > DENGE:
                return "giris", j, dip * yon
            asama = "denge"
    return asama, len(H) - 1, dip * yon


def kirilma(yon: int, lo: float, hi: float, ta: int, son: int, s: Seri) -> int | None:
    """A4c: kutunun ömrü sürerken uzak kenarın ötesinde kapanan ilk kırılım mumunun açılışı; kırılmadıysa None."""
    C, uzak = s.yon(yon)[2], lo if yon > 0 else -hi
    return next((s.t[j] for j in range(bisect_left(s.t, ta), bisect_right(s.t, son - s.adim)) if C[j] < uzak), None)


def denge_olcer(m: list, adim: int):
    """A4b: an → coinin alıcı dengesi: son 4 saatin alıcı payı eksi son 720 saatinki. `m`: 1h ya da 4h mumlar; `an`a kadar kapanmış son mum
    kullanılır (katalog 84). Alıcı hacmi yoksa hata: işlem yok, coin yeniden denenir (katalog 81). 720 saatlik geçmişi olmayan yeni
    coinde sonuç nan: şart sağlanmaz."""
    t, top = [x.time for x in m], []
    kisa, uzun = DENGE_SAAT * SAAT_MS // adim, DENGE_NORMAL * SAAT_MS // adim

    def denge(an: int) -> float:
        if not top:
            top.extend(list(itertools.accumulate(v, initial=0.0)) for v in ([x.volume for x in m], [x.taker for x in m], [x.taker < 0 for x in m]))
        n = bisect_right(t, an - adim)
        V, B, eksik = top
        if n < uzun or an - (t[n - 1] + adim) >= adim:
            return float("nan")
        if eksik[n] > eksik[n - uzun]:
            raise RuntimeError("alıcı hacmi eksik")
        pay = lambda k: 2 * (B[n] - B[n - k]) / max(V[n] - V[n - k], 1e-12) - 1      # noqa: E731
        return pay(kisa) - pay(uzun)
    return denge


def atr(alt, j: int, n: int = 14) -> float:
    r = [max(x.high, p.close) - min(x.low, p.close) for p, x in itertools.pairwise(alt[max(0, j - n):j + 1])]
    return sum(r) / len(r) if r else 0.0


def stop_yeri(giris: float, dip: float, nefes: float, y: int):
    """A5: ChoCh mumunun dibinden nefes kadar öte. Çok yakın, çok uzak ya da dip çoktan kırılmışsa None (katalog 68)."""
    risk = y * (giris - dip) + nefes
    return giris - y * risk if y * (giris - dip) > 0 and STOP_AZ * giris <= risk <= STOP_COK * giris else None


def ema_uzaklik(m, simdi: int, adim: int, n: int, en_az: int):
    """Son kapanışın EMA(n)'den uzaklığı (oran, + üstünde). < en_az mum / son mum 2 periyottan eski / bozuk fiyat → None."""
    c = [x for x in m if x.time + adim <= simdi]
    if len(c) < en_az or simdi - (c[-1].time + adim) > 2 * adim:
        return None
    e, a = c[0].close, 2 / (n + 1)
    for x in c[1:]:
        e += a * (x.close - e)
    return c[-1].close / e - 1 if e > 0 and c[-1].close > 0 else None


def oynaklik(m):
    """A7: son 168 saatin ortalama mum boyu (tepe − dip, kapanışa oranı); 100 mumdan azsa None."""
    b = [(x.high - x.low) / x.close for x in m[-OYNAK_SAAT:] if x.close > 0]
    return sum(b) / len(b) if len(b) >= OYNAK_AZ else None


def sira(o: dict, sym: str) -> float:
    """Coinin oynaklık sırası, 0-1 (küçük = sakin)."""
    v = o[sym]
    return (sum(x < v for x in o.values()) + (sum(x == v for x in o.values()) + 1) / 2) / len(o)


def canli_kutular(c, tf: str, an: int) -> list[tuple]:
    """A2-A3: `an`da ömrü sürmekte ya da kırılmışsa ters yönde sürebilecek olan hacimli kutular: [(formasyon, hacim oranı, bitiş anı)]."""
    ms = data.INTERVAL_MS[tf]
    return [(f, h, c[f[0]].time + ms) for f in kutular(c, KUTU[tf])
            if an <= c[f[0]].time + (2 * OMUR + 1) * ms and (h := hacim_orani(c, f[0])) > HACIM]


def yapi_yonu(m: list, pv: int = 9) -> int:
    """A7b: son kırılan yapı: kapanış son belirgin tepeyi geçtiyse +1, son belirgin dibin altına indiyse −1, hiçbiri yoksa 0."""
    tepe, taban, yon = float("inf"), float("-inf"), 0
    H, L = [x.high for x in m], [x.low for x in m]
    for j, x in enumerate(m):
        if (k := j - pv) >= pv:
            if H[k] >= max(H[k - pv:k]) and H[k] > max(H[k + 1:j + 1]):
                tepe = H[k]
            if L[k] <= min(L[k - pv:k]) and L[k] < min(L[k + 1:j + 1]):
                taban = L[k]
        if x.close > tepe:
            yon, tepe = 1, float("inf")
        elif x.close < taban:
            yon, taban = -1, float("-inf")
    return yon


def isi_payi(m: list, an: int) -> list:
    """G4: bir coinin piyasa ısısına katkısı: [long (toplam R, adet), short (toplam R, adet)]. 4 saatte bir, kapanıştan iki yöne sanal giriş
    (stop %12, hedef 0,35R, en çok 336 saat); son 336 saatte girilip son 168 saatte kapananlar sayılır."""
    top = [[0.0, 0], [0.0, 0]]
    O = [(x.high, x.low) for x in m]
    for i in range(max(200, bisect_left(m, an - 337 * SAAT_MS, key=lambda x: x.time)), len(m) - 1):
        if m[i].time // SAAT_MS % 4:
            continue
        e = m[i].close
        for q, (stop, hedef) in enumerate(((e * 0.88, e * 1.042), (e * 1.12, e * 0.958))):
            r = None
            for k in range(i + 1, min(len(m), i + 337)):
                h, l = O[k]
                if l <= stop if q == 0 else h >= stop:
                    r = -1.0
                elif h >= hedef if q == 0 else l <= hedef:
                    r = 0.35
                elif k == i + 336:
                    r = (1 - 2 * q) * (m[k].close / e - 1) / 0.12
                if r is not None:
                    if m[k].time + SAAT_MS > an - 168 * SAAT_MS and m[k].time + SAAT_MS <= an:
                        top[q][0] += r - 0.0125
                        top[q][1] += 1
                    break
    return top


def icinde(canli: dict, seri: dict, tf: str, y: int, lo: float, hi: float, t: int) -> str:
    """A5b: `t` anında küçük kutuyu içine alan büyük kutunun dilimi (birden çoksa en büyüğü), yoksa ""."""
    for b in sorted(canli, key=data.INTERVAL_MS.get, reverse=True):
        ms = data.INTERVAL_MS[b]
        if ms < max(DORT_MS, IC_KAT * data.INTERVAL_MS[tf]):
            break
        s = seri[kirilim(b)]
        for (_, _, yon, a, u), _, ta in canli[b]:
            if yon != y or not ta <= t <= ta + OMUR * ms or min(u, hi) - max(a, lo) < IC_PAY * (hi - lo):
                continue
            C, uzak = s.yon(y)[2], a if y > 0 else -u
            if all(C[k] >= uzak for k in range(bisect_left(s.t, ta), bisect_right(s.t, t - s.adim))):      # uzak kenarın ötesinde kapanış yok
                return b
    return ""


def karsi_kutu(canli: dict, mumlar: dict, seri: dict, k: dict) -> float | None:
    """A5c: girişin önündeki en yakın karşı kutuya uzaklık, stop mesafesi cinsinden; yoksa sonsuz, ölçülemezse None.
    Yalnız giriş anına (`t`) kadar oluşmuş ve o ana kadar kapanmış 1h mumla kırılmamış kutular sayılır (katalog 141, 142)."""
    if not mumlar["1d"] or not mumlar["1h"]:
        return None
    y, t, giris, r, s = k["yon"], k["t"], k["giris"], abs(k["giris"] - k["stop"]), seri["1h"]
    C, son = s.yon(-y)[2], bisect_right(s.t, t - s.adim)
    en = float("inf")
    for tf, liste in canli.items():
        ms = data.INTERVAL_MS[tf]
        if tf in BES or not max(SAAT_MS, data.INTERVAL_MS[k["tf"]]) <= ms <= 7 * GUN_MS:
            continue
        for (_, _, yon, lo, hi), _, ta in liste:
            u = round(y * ((lo if y > 0 else hi) - giris) / r, 6)      # yuvarlama: tam 1R ondalık hatasıyla 0,9999R sayılmasın
            if yon == -y and ta <= t < ta + OMUR * ms and KARSI_YAKIN <= u < en:
                uzak = -hi if y > 0 else lo
                if all(c >= uzak for c in C[bisect_left(s.t, ta):son]):
                    en = u
    return en


def durma(rows: list[dict], simdi: datetime, birim: float) -> str:
    """Yol haritası, katalog 148: Demo'nun durma sınırlarından aşılan varsa açıklaması. Süre ilk işlemden sayılır."""
    z, u = lambda x: datetime.strptime(x, "%d.%m.%Y %H:%M"), []      # noqa: E731
    for q in rows:
        try:
            u.append((z(q["cikis_zamani"]), z(q["giris_zamani"]), float(q["r"]) * float(q["pay"])))
        except (KeyError, TypeError, ValueError):
            continue
    if not u:
        return ""
    bas = min(x[1] for x in u)
    for gun, sinir in DURMA:
        top = tepe = 0.0
        for cikis, _, r in sorted(u):
            if cikis > bas + timedelta(days=gun):
                break
            top += r
            tepe = max(tepe, top)
            if tepe - top > sinir:
                return f"ilk {gun // 30} ayda tepeden düşüş {(tepe - top) * birim:,.0f} USDT oldu (sınır {sinir * birim:,.0f})"
    for gun, sinir in DURMA_TOPLAM:
        son = bas + timedelta(days=gun)
        top = sum(x[2] for x in u if x[0] <= son)
        if simdi >= son and top < sinir:
            return f"{gun // 30}. ay sonunda toplam {top * birim:+,.0f} USDT (en az {sinir * birim:+,.0f} olmalıydı)"
    return ""


def kurulumlar(canli: dict, mumlar: dict, an: int, once: int = 0) -> tuple[list, list]:
    """A4-A5b, G1, G5: canli {dilim: canli_kutular}, mumlar {"5m", "15m", "1h", "4h", "1d": liste} → (giriş mumu yeni kapananlar, girişe en yakın
    bekleyen kutular). Yeni: `once` anından sonra kapanan mum (verilmezse son 5 dakika); eskisi önceki taramada görülmüştür (katalog 80).
    Aynı yerde aynı yönde birden çok kutu aynı anda giriş verirse stopu geçerli olanlardan en hacimlisi kalır."""
    once = once or an - DK5_MS
    seri = {d: Seri(mumlar[d], d) for d in PIVOT}
    saatlik, dort = denge_olcer(mumlar["1h"], SAAT_MS), denge_olcer(mumlar["4h"], DORT_MS)
    giris, bekleyen = {}, {}
    for tf, liste in canli.items():
        ms = data.INTERVAL_MS[tf]
        kucuk = ms < DORT_MS
        d = kirilim(tf)
        for sira_no, ((_, ad, y, lo, hi), h, ta) in enumerate(liste):
            isler = [(yer := HER if tf in ARA else KUCUK if kucuk else ANA, ad, y, d, ta, OMUR * ms)]
            if tf in GENIS_TF:
                isler.append((GENIS, ad, y, "15m", ta, min(OMUR * ms, GENIS_OMUR)))
            if not kucuk:
                isler.append((yer, "geri " + ad, y, d, ta, OMUR * ms))      # A4d
            kt = None if tf in BES else kirilma(y, lo, hi, ta, ta + OMUR * ms, seri[d])
            if kt is not None:
                isler.append((KIRIK, "kirik " + ad, -y, d, kt, OMUR * ms))
            for kurgu, ad_, yon, kir, bas, sure in isler:
                if an - bas > sure:
                    continue                                  # ömrü bitti; G1: eski kutunun 15m geçmişi zaten yetmez (katalog 95)
                genis, geri, s, denge = kurgu == GENIS, ad_.startswith("geri "), seri[kir], dort if kir in ("4h", "1d") else saatlik
                asama, j, dip = izle_geri(yon, lo, hi, bas, bas + sure, s, GERI_PIVOT[kir], denge) if geri else izle(yon, lo, hi, bas, bas + sure, s, None if genis else denge)
                if asama == "giris" and s.t[j] + s.adim > once:
                    g, t = s.m[j].close, s.t[j] + s.adim
                    nefes = GERI_NEFES if geri else DAR_NEFES if kir == "5m" else KUCUK_NEFES if kucuk else NEFES
                    k = {"kurgu": kurgu, "tf": tf, "kir": kir, "ad": ad_, "yon": yon, "alt": lo, "ust": hi, "ta": ta, "hacim": h, "t": t, "dip": dip, "giris": g,
                         "stop": g * (1 - yon * GENIS_STOP) if genis else stop_yeri(g, dip, nefes * atr(s.m, j), yon)}
                    sira_ = lambda k: (k["stop"] is not None, k["hacim"])      # noqa: E731
                    if (kurgu, yon) not in giris or sira_(k) > sira_(giris[kurgu, yon]):
                        giris[kurgu, yon] = k
                elif not genis and asama in ASAMA:            # iki yol da bekliyorsa kutu bir kez, girişe yakın aşamasıyla yazılır (katalog 159)
                    z = bekleyen.get((tf, sira_no, yon))
                    if z is None or ASAMA.index(asama) < ASAMA.index(z[6]):
                        bekleyen[tf, sira_no, yon] = [tf, ad_, yon, lo, hi, round(h, 1), asama]
    for k in giris.values():
        k["ic"] = icinde(canli, seri, k["tf"], k["yon"], k["alt"], k["ust"], k["t"]) if k["kurgu"] != GENIS and data.INTERVAL_MS[k["tf"]] < DORT_MS else ""
        k["karsi"] = karsi_kutu(canli, mumlar, seri, k) if k["kurgu"] != GENIS and k["stop"] is not None else None
        k["hedef"], k["gun"] = HEDEF_GENIS if k["kurgu"] == GENIS else UZUN if k["ic"] else HEDEF
    return list(giris.values()), sorted(bekleyen.values(), key=lambda x: (ASAMA.index(x[6]), -x[5]))[:BEKLEYEN]


def tarama_ani(simdi: int) -> int:
    """Son tarama anı: son 5m kapanışı (katalog 79)."""
    return simdi // DK5_MS * DK5_MS


# --- A9b
def hedefler(kurgu: str, hedef: float) -> dict:
    """İşlemin kendi kaydına yazılan kapanış kuralı: hedefler (R), kapanan paylar, TP1'den sonra stop girişe çekilir mi."""
    if kurgu == GENIS:
        return {"tps_r": [hedef], "paylar": [1.0], "girise": False}
    return {"tps_r": [TP1, hedef], "paylar": [TP1_PAY, 1 - TP1_PAY], "girise": True}


def simdiki_stop(s: dict) -> float:
    """A9b: TP1 görüldüyse giriş fiyatı, yoksa ilk stop. s["stop"] hiç değişmez, 1R onunla ölçülür (katalog 168)."""
    return s["extra"].get("iz") or (s["H"] if s["extra"].get("girise") and s["extra"].get("tp_n") else s["stop"])


def model_kur() -> None:
    """M1: .env MODEL; karma (varsayılan), eth, kutudan ya da kutu_13. Gerçek hesap onayı da kural adına bağlıdır."""
    global KURGU, KURGULAR, YER, K_OLCEK
    import cuzdan
    KURGU = cuzdan.kural_sec(os.getenv("MODEL"), os.getenv("TREND_FILTRE"))
    KURGULAR, YER = ESKI_MODEL[1:]
    if KURGU in KARMA:
        KURGULAR, YER = {**KURGULAR, "kutu": ETH_AD}, {**YER, "kutu": K_YER_KARMA}
    elif KURGU in KUTUDAN:
        KURGULAR, YER = {"kutu": KUTU_AD}, {"kutu": K_YER}
    K_OLCEK = [x for x in kume.olcekler(K_DILIM) if KURGU not in ETH or x >= kume.ETH_OLCEK]      # M5b


def emir_ilerlet(s: dict, m, adim: int) -> list[tuple]:
    """M9: bekleyen limit emri. Dönen olaylar: ("doldu",) ya da ("düştü", neden). Dolduran mum yeniden okunur, orada yalnız stop sayılır."""
    y, e, risk, ex = 1 if s["direction"] == "UP" else -1, s["H"], abs(s["H"] - s["stop"]), s["extra"]
    for x in m:
        if x.time < s["son"]:
            continue
        kotu, iyi = (x.low, x.high) if y > 0 else (x.high, x.low)
        if ex.get("degdi") and x.time >= ex["degdi"] + kume.EMIR_OMUR:
            return [("düştü", "kutuya değdi, 4 saatte dolmadı")]
        if y * (kotu - e * (1 - y * kume.ASMA)) <= 0:
            emir_doldu(s, x.time)
            return [("doldu",)]
        s["son"] = x.time + adim
        if y * (kotu - e) <= 0:
            ex.setdefault("degdi", x.time)
        if ex.get("degdi") and y * (iyi - e) >= risk:
            return [("düştü", "kutuya değip dolmadan 1R uzaklaştı")]
    return []


def emir_doldu(s: dict, t: int) -> None:
    s["stage"], s["entry_time"], s["son"] = ACIK, t, t
    s["extra"].update(dolum=t, biter=max(t, now_ms()) + BORSA_DK * 60_000)


# --- A10
def ilerlet(s: dict, m, adim: int) -> list[tuple]:
    """Açık işlemi kapanmış mumlarla ilerlet. Dönen olaylar: ("tp", n), ("bitti",). Paylar kayıtta yoksa
    (önceki kuraldan kalan işlem) hedefler eşit paylıdır ve stop taşınmaz (katalog 167)."""
    out, y, ex = [], 1 if s["direction"] == "UP" else -1, s["extra"]
    e, risk, tps = s["H"], abs(s["H"] - s["stop"]), ex["tps_r"]
    for x in m:
        if x.time < s["son"]:
            continue
        s["son"] = x.time + adim
        kotu, iyi = (x.low, x.high) if y > 0 else (x.high, x.low)
        stop = simdiki_stop(s)
        if y * (kotu - stop) <= 0:                            # aynı mumda önce stop
            _bitir(s, stop, x.time + adim, "STOP" if not ex["tp_n"] else f"TP{ex['tp_n']}+{'KUTU' if ex.get('iz') else 'GİRİŞ' if ex.get('girise') else 'STOP'}")
            return out + [("bitti",)]
        while ex["tp_n"] < len(tps) and x.time != ex.get("dolum") and y * (iyi - e) >= tps[ex["tp_n"]] * risk:
            ex["tp_n"] += 1
            out.append(("tp", ex["tp_n"]))
        if ex.get("surer") and ex["tp_n"] and (x.time + adim) % DK15_MS == 0:                 # M11
            if yeni := kume.kirilan(ex["karsi"], y, x.close, simdiki_stop(s)):
                ex["iz"], ex["iz_n"], ex["iz_kutu"] = yeni[0], ex.get("iz_n", 0) + 1, yeni[1]
                out.append(("kutu",))
        if ex["tp_n"] == len(tps) and not ex.get("surer"):
            _bitir(s, e + y * tps[-1] * risk, x.time + adim, "HEDEF")
            return out + [("bitti",)]
        if x.time + adim >= s["entry_time"] + ex.get("gun", ESKI_GUN) * GUN_MS:
            _bitir(s, x.close, x.time + adim, "SÜRE")
            return out + [("bitti",)]
    return out


def _bitir(s: dict, fiyat: float, t: int, sonuc: str) -> None:
    y, e, tps, n = 1 if s["direction"] == "UP" else -1, s["H"], s["extra"]["tps_r"], s["extra"]["tp_n"]
    pay = s["extra"].get("paylar") or [1 / len(tps)] * len(tps)
    risk, kalan = abs(e - s["stop"]), sum(pay[n:])
    masraf = MASRAF + (FONLAMA * (t - s["entry_time"]) / GUN_MS if y > 0 else 0.0)
    s["r"] = round(sum(p * r for p, r in zip(pay[:n], tps)) + kalan * y * (fiyat - e) / risk - masraf * e / risk, 4)
    s["stage"], s["exit_time"], s["sonuc"] = "bitti", t, sonuc


# ---------------------------------------------------------------- ayar
def _sayi(ad: str, vars_: float, az: float, cok: float) -> float:
    ham = os.getenv(ad, "").strip().replace(",", ".")
    try:
        x = float(ham) if ham else vars_
        if az <= x <= cok:
            return x
    except ValueError:
        pass
    log.warning("Ayar %s geçersiz (%s), %g kullanılıyor", ad, ham, vars_)
    return vars_


class Ayar:
    """Kuralın sayıları ayarlanmaz: eski .env'deki TP ve dilim satırları okunmaz (katalog 62)."""
    def __init__(self) -> None:
        self.top_n = int(_sayi("TOP_N", 200, 50, 600))   # azı: oynaklık sırası anlamsız olur (katalog 55)
        self.grafik = os.getenv("GRAFIK", "1") == "1"
        self.kasa = _sayi("KASA", 1000, 10, 1e9)
        self.risk = _sayi("RISK_YUZDE", 1, 0.01, 10)
        try:
            from zoneinfo import ZoneInfo
            self.tz = ZoneInfo(os.getenv("TIMEZONE", "Europe/Istanbul"))
        except Exception:  # noqa: BLE001  Windows'ta tzdata yoksa ya da ad yanlışsa
            self.tz = timezone(timedelta(hours=3))

    def saat(self, ms) -> str:
        return datetime.fromtimestamp(ms / 1000, self.tz).strftime("%d.%m.%Y %H:%M") if ms else ""


# ---------------------------------------------------------------- dosyalar
def durum_oku() -> tuple[dict, str]:
    """(durum, uyarı). Bozuk dosya silinmez, yedeğe alınır."""
    bos = {"setups": {}, "gorulen": {}, "elenen": []}
    for deneme in range(10):      # katalog 126: antivirüs ya da OneDrive bir an kilitlemiş olabilir
        try:
            ham = DURUM.read_bytes()
            break
        except FileNotFoundError:
            return bos, ""
        except OSError as e:
            hata = type(e).__name__
            time.sleep(1)
    else:
        sys.exit(f"{DURUM.name} açılamadı ({hata}). Açık işlemlerin kaydı bu dosyada, bot onsuz başlamaz. OneDrive ya da antivirüs "
                 "tutuyor olabilir: birkaç dakika sonra yeniden başlat.")
    try:
        st = json.loads(ham.decode("utf-8"))
        if not isinstance(st, dict) or not isinstance(st.get("setups"), dict):
            raise ValueError("beklenmeyen içerik")
        return {**bos, **st}, ""
    except ValueError as e:
        yedek = DURUM.with_name(f"canli_state_sade_bozuk_{int(time.time())}.json")
        try:
            os.replace(DURUM, yedek)
        except OSError as e2:
            sys.exit(f"{DURUM.name} bozuk ve yedeklenemedi ({type(e2).__name__}). Üstüne yazılmasın diye bot başlamadı: birkaç dakika sonra yeniden başlat.")
        return bos, f"⚠️ Durum dosyası okunamadı ({type(e).__name__}), {yedek.name} adıyla saklandı ve boş başlandı."


def islemler() -> list[dict]:
    try:
        with open(ISLEM, encoding="utf-8") as f:
            return list(csvmod.DictReader(f))
    except OSError:
        return []


def sutun_ekle(yol, alanlar: list) -> None:
    """D3, Z33: başlığı `alanlar`ın başı olan eski dosyaya eksik sütunları boş ekler; başka dosyaya dokunmaz. OSError çağırana kalır."""
    try:
        with open(yol, encoding="utf-8", newline="") as f:
            satir = list(csvmod.reader(f))
    except FileNotFoundError:
        return
    if not satir or not satir[0] or len(satir[0]) >= len(alanlar) or satir[0] != alanlar[:len(satir[0])]:
        return
    gecici = yol.with_name(yol.name + ".tmp")
    with open(gecici, "w", newline="", encoding="utf-8") as f:
        csvmod.writer(f).writerows([alanlar] + [r + [""] * (len(alanlar) - len(r)) for r in satir[1:] if r])
        f.flush()
        os.fsync(f.fileno())
    os.replace(gecici, yol)


def destek_ozet(rows: list[dict], pay: bool = True) -> str:
    """D4: etiketi bilinen işlemler etikete göre. pay: R risk payıyla çarpılır (kurguların 1R'si farklı)."""
    out = []
    for d in ("engulf", "at nalı", "engulf + at nalı", "yok"):
        r = [float(x["r"]) * (float(x["pay"]) if pay else 1) for x in rows if x.get("destek") == d]
        if r:
            out.append(f"{'desteksiz' if d == 'yok' else d}: {len(r)} işlem, kârda %{100 * sum(v > 0 for v in r) / len(r):.0f}, {sum(r):+.2f}{'' if pay else 'R'}")
    return " · ".join(out)


def sonuc_arsivle() -> str:
    """Katalog 24: önceki kuralın sonuçlarını kenara al, sayaç sıfırdan başlasın."""
    try:
        sutun_ekle(ISLEM, ALANLAR)
        with open(ISLEM, encoding="utf-8", newline="") as f:
            oku = csvmod.DictReader(f)
            satir, basliklar = list(oku), oku.fieldnames
        if basliklar == ALANLAR and all(x["kurgu"] == KURGU for x in satir):
            return ""
        yeni = ISLEM.with_name(f"{ISLEM.stem}_eski_{int(time.time())}.csv")
        os.replace(ISLEM, yeni)
        return f"ℹ️ Kural değişti: önceki sonuçlar {yeni.name} dosyasına alındı, sayaç sıfırdan başlıyor."
    except FileNotFoundError:
        return ""
    except OSError as e:
        sys.exit(f"{ISLEM.name} açılamadı ({type(e).__name__}). Excel'de açıksa kapatıp yeniden başlat.")


def ozet(rows: list[dict], a: Ayar) -> str:
    """Kurgular ayrı sayılır (1R'leri farklı); ortak toplam risk payıyla dolara çevrilir (katalog 92)."""
    if not rows:
        return "Henüz kapanan işlem yok"
    out, dolar = [], sum(float(q["r"]) * float(q["pay"]) for q in rows) * a.kasa * a.risk / 100
    for kurgu, ad in KURGULAR.items():
        r = [float(q["r"]) for q in rows if q["tip"] == kurgu]
        out.append(f"{ad}: {len(r)} işlem, kârda %{100 * sum(v > 0 for v in r) / len(r):.0f}, {sum(r):+.2f}R" if r else f"{ad}: kapanan yok")
    return " · ".join(out) + f"\n💵 Kâğıtta toplam {dolar:+,.2f} USDT (kasa {a.kasa:g}, risk %{a.risk:g})"


class TokenGizle(logging.Formatter):
    """requests hata metinlerinde (hata dökümü dahil) bot adresi olabilir: yazılacak son metinden silinir."""
    def format(self, rec):
        tok, m = os.getenv("TELEGRAM_BOT_TOKEN", ""), super().format(rec)
        return m.replace(tok, "***") if tok else m


def uyku_engelle() -> None:
    """Katalog 48: bot çalışırken Windows kendiliğinden uyumasın (kapak kapatma ve elle uyutma engellenmez)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


_KILIT = [None]


def tek_bot() -> bool:
    """Aynı klasörde ikinci bot açılmasın: kilit işletim sisteminde tutulur, çökmede kendiliğinden kalkar."""
    f = open(HERE / "canli_kilit_sade.lock", "a+")
    try:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return False
    _KILIT[0] = f
    return True


class _S:
    """Cüzdan modülünün beklediği kurulum görünümü."""
    def __init__(self, d: dict):
        self.direction, self.H, self.stop, self.extra = d["direction"], d["H"], d["stop"], d["extra"]


# ---------------------------------------------------------------- bot
class Bot:
    def __init__(self, ayar: Ayar, tg, st: dict):
        self.a, self.tg, self.st = ayar, tg, st
        self.semboller: list = []
        self.sembol_t = 0.0
        self.adim: dict = {}
        self.uyari_t = 0.0
        self.tarama_an = 0            # hangi saatin mumları taranıyor
        self.kalan: list = []         # o saatte daha taranamamış coinler
        self.deneme = 0
        self.oynak: dict = {}
        self.ust: dict = {}           # G2: coin → 1h EMA200'ün üstünde mi (bu taramada)
        self.isi: dict = {}           # G4: coin → (saat, isi_payi)
        self.tarandi: dict = {}       # coin → en son hangi ana kadar tarandı
        self.kutular: dict = {}       # (coin, dilim) → (son kapanan mumun saati, kutular): mum değişmeden yeniden hesaplanmaz (katalog 107)
        self.taze: dict = {}          # M3-M4: coin → (15m sınırı, taze kutular, kırılım)
        self.kutu2s: dict = {}        # M3: coin → {dilim: (son kapanış, kutular)}
        self.cuzdan = self.web = self.kagit = self.fib = self.golge = None

    # --- fiyat yazımı
    def f(self, sym: str, x: float) -> str:
        t = self.adim.get(sym, 0)
        if t > 0:
            from decimal import Decimal
            q = Decimal(str(t)).normalize()
            return f"{(Decimal(str(x)) / q).quantize(Decimal(1)) * q:f}"
        return f"{x:.5g}"

    # --- A1
    def coinler(self) -> list:
        if not self.semboller or time.time() - self.sembol_t > 6 * 3600:
            try:
                yeni = [s for s in data.binance_universe("USDT", self.a.top_n + 10) if not s[:-4].endswith("USD")][:self.a.top_n]   # dolar coinleri
                self.semboller = yeni or self.semboller
                self.adim = data.binance_ticks() or self.adim
                self.sembol_t = time.time()
                self.st["coinler"] = self.semboller      # panel "bu coin taranmıyor" diyebilsin
                self._unut()
            except Exception as e:  # noqa: BLE001
                log.warning("Coin listesi alınamadı, eski liste kullanılıyor (%d coin): %s", len(self.semboller), e)
        return self.semboller

    def _unut(self) -> None:
        """Katalog 137: listede ve açık işlemde olmayan coinler bellekten silinir."""
        kalan = {*self.semboller, "BTCUSDT", *(r["symbol"] for r in self.st["setups"].values()), *(self.fib.coinler() if self.fib else ())}
        for d in (self.tarandi, self.isi, self.taze, self.kutu2s):
            for s in d.keys() - kalan:
                del d[s]
        self.kutular = {k: v for k, v in self.kutular.items() if k[0] in kalan}
        data.unut(kalan)

    @staticmethod
    def _paralel(liste: list, is_) -> list:
        """Her öğe için is_(öğe); hata olan None döner, hız sınırı hepsini durdurur."""
        def bir(x):
            try:
                return is_(x)
            except data.HizSiniri:
                raise
            except Exception as e:  # noqa: BLE001
                log.debug("%s verisi alınamadı: %s", x, e)
        with ThreadPoolExecutor(8) as h:
            return list(h.map(bir, liste))

    # --- A2-A9
    def tara(self) -> None:
        """5m mum kapanınca. Verisi gelmeyen coin bir sonraki taramaya kadar dakikada bir yeniden denenir."""
        an = tarama_ani(now_ms())
        if an == self.tarama_an and (not self.kalan or self.deneme >= DENEME):
            return
        liste = self.coinler()
        if not liste:
            self._uyar("⚠️ Binance'ten coin listesi alınamıyor, tarama yapılamıyor. İnternet ya da Binance erişimini kontrol et.")
            return
        if an != self.tarama_an:
            self.tarama_an, self.kalan, self.deneme, self.oynak, self.ust, self.st["izlenen"] = an, list(liste), 0, {}, {}, []
        if KURGU not in KARMA:
            return self._tara_kutudan(an, liste) if KURGU in KUTUDAN else self._tara_eski(an, liste)
        once = self.kalan, self.deneme                    # M2: iki model aynı coinlere sırayla bakar; hız sınırına takılan tarama baştan denenir
        self._tara_eski(an, liste)
        if self.deneme == once[1]:
            return
        eksik, (self.kalan, self.deneme) = self.kalan, once
        self._tara_kutudan(an, liste)
        if self.deneme != once[1]:
            self.kalan = eksik + [s for s in self.kalan if s not in eksik]

    def _tara_eski(self, an: int, liste: list) -> None:
        ilk, tekrar, aday, bas = self.deneme == 0, [], [], time.monotonic()
        try:
            for i in range(0, len(self.kalan), 20):
                parca = self.kalan[i:i + 20]
                veri = self._paralel(parca, lambda s: self._mumlar(s, an))
                if len(parca) > 5 and not any(veri):      # bağlantı yok: kalanlarla vakit kaybetme, takip aksamasın
                    tekrar += self.kalan[i:]
                    break
                for sym, v in zip(parca, veri):
                    if not v:
                        tekrar.append(sym)
                        continue
                    try:
                        canli, mumlar = v
                        self._olc(sym, mumlar["1h"], an)
                        if self.golge:
                            self.golge.bak(sym, an)
                        if self.kagit and not self.kagit.dur:
                            self.kagit.kume_bak(sym, mumlar, an)     # KAGIT_KOLLAR.md B: istek göndermez, hatası buraya geçmez
                        # kopukluk ya da uzun tarama yüzünden atlanan son bir saatin girişi de yenidir (katalog 61, 96)
                        giris, bekleyen = kurulumlar(canli, mumlar, an, max(self.tarandi.get(sym, an - DK15_MS), an - SAAT_MS))
                        self.tarandi[sym] = an
                        aday += [(sym, k) for k in giris]
                        self.st["izlenen"] = [x for x in self.st["izlenen"] if x[0] != sym] + [[sym, *x] for x in bekleyen]
                    except Exception as e:  # noqa: BLE001
                        tekrar.append(sym)
                        log.debug("%s taranamadı: %s", sym, e)
                if self.cuzdan:      # uzun taramada dolan borsa emri korumasız beklemesin
                    self.cuzdan.tick(self._borsadakiler(), tarama=True)
            hata, acilan = len(tekrar), 0
            if self.kagit and not self.kagit.dur:
                self.kagit.kume_yerles(an)
            if self.kagit and not self.kagit.dur and aday:
                self.kagit.short_adaylar(aday)
                self.kagit.genis_adaylar(self, aday)         # KAGIT_KOLLAR.md: borsaya emir göndermez, hatası buraya geçmez
            for sym, k in aday:
                self._yerles(sym, k)                         # A7b: sıralamadan önce (katalog 102)
            for sym, k in sorted(aday, key=lambda x: (list(KURGULAR).index(x[1]["kurgu"]), -x[1]["hacim"])):      # A8
                sonuc = self._aday(sym, k)
                acilan += sonuc == "acildi"
                if sonuc == "veri":
                    self.tarandi[sym] = k["t"] - 1       # yeniden denenince giriş hâlâ yeni sayılsın
                    if sym not in tekrar:
                        tekrar.append(sym)
        except data.HizSiniri as e:
            log.warning("Tarama kesildi: %s", e)
            for sym, k in aday:
                self.tarandi[sym] = min(self.tarandi.get(sym, an), k["t"] - 1)
            return   # sınır kalkınca aynı coinler yeniden taranır
        self.kalan, self.deneme = tekrar, self.deneme + 1
        if ilk or acilan:
            log.info("Tarama bitti (%.0f sn): %d coin, %d hata, %d kutu ChoCh/BoS bekliyor, %d aday, %d işlem açıldı · %s",
                     time.monotonic() - bas, len(liste), hata, len(self.st["izlenen"]), len(aday), acilan, self.sayim())
        if hata > 0.2 * len(liste):
            self._uyar(f"⚠️ Taramada {hata}/{len(liste)} coinin verisi alınamadı, dakikada bir yeniden deneniyor. İnternet ya da Binance erişimini kontrol et.")

    # --- KUTUDAN_KUTUYA.md M2-M8
    def _tara_kutudan(self, an: int, liste: list) -> None:
        ilk, tekrar, aday, bas = self.deneme == 0, [], [], time.monotonic()
        try:
            for i in range(0, len(self.kalan), 20):
                parca = self.kalan[i:i + 20]
                veri = self._paralel(parca, lambda s: self._plan(s, an))
                if len(parca) > 5 and not any(veri):
                    tekrar += self.kalan[i:]
                    break
                for sym, v in zip(parca, veri):
                    if not v:
                        tekrar.append(sym)
                        continue
                    if z := self._emir_bak(sym, an, *v):
                        aday.append((sym, z))
                    if self.fib:
                        self.fib.bak(sym, an)
                if self.cuzdan:
                    self.cuzdan.tick(self._borsadakiler(), tarama=True)
            for key, rec in list(self.st["setups"].items()):      # Y2: verisi gelmeyen ya da listeden çıkan coinin emri
                if rec["setup"]["stage"] == EMIR and rec["tip"] == "kutu" and not rec["setup"]["extra"].get("degdi") and an - rec.get("bakis", 0) > K_BAYAT:
                    self._emir_sil(key, "bir saattir doğrulanamıyor")
            acilan = sum([self._emir_koy(sym, z) for sym, z in sorted(aday, key=lambda x: (-x[1]["S"], x[1]["uzak"]))])
            if self.fib:
                self.fib.yerles(an)      # FIB_YONTEMI.md F7: Karma'dan sonra
        except data.HizSiniri as e:
            log.warning("Tarama kesildi: %s", e)
            return
        self.kalan, self.deneme = tekrar, self.deneme + 1
        if ilk or acilan:
            log.info("Tarama bitti (%.0f sn): %d coin, %d hata, kutudan kutuya: %d kurulum bekliyor, %d yeni emir · %s", time.monotonic() - bas,
                     len(liste), len(tekrar), sum(x[-1] == "limit" for x in self.st["izlenen"]), acilan, self.sayim())
        if len(tekrar) > 0.2 * len(liste):
            self._uyar(f"⚠️ Taramada {len(tekrar)}/{len(liste)} coinin verisi alınamadı, dakikada bir yeniden deneniyor. İnternet ya da Binance erişimini kontrol et.")

    def _plan(self, sym: str, an: int) -> tuple:
        """M2-M6: (her ölçeğin kurulumu, büyük ölçek önce; son 5m mumlar). Eksik veri hatadır."""
        m = {}
        for t in ("5m", "15m", "1h"):
            ms = data.INTERVAL_MS[t]
            m[t] = kume.dizi([x for x in temel_mumlar(sym, t, an)[-120 if t == "5m" else 0:] if x.time + ms <= an])
        m5, T = m["5m"], an // DK15_MS * DK15_MS
        if not len(m5) or int(m5[-1, 0]) + DK5_MS != an or (abs(m5[1:, 0] - m5[:-1, 0] - DK5_MS) > 0).any():
            raise ValueError("5m mumu bayat ya da boşluklu")
        if self.taze.get(sym, (0,))[0] != T:
            x = kume.seri(m["1h"], m["15m"], T)
            if x is None:
                raise ValueError("mumlar eksik ya da boşluklu")
            eski, yeni = self.kutu2s.get(sym, {}), {}
            for ms, tf in K_DILIM.items():                        # M3: yalnız yeni mumu kapanan dilim yeniden okunur
                kay = KAYMA.get(tf, 0)
                son = (T - kay) // ms * ms + kay
                yeni[ms] = eski[ms] if ms in eski and eski[ms][0] == son else (son, kume.oku(m["15m" if ms % SAAT_MS else "1h"], ms, T, kay))
            self.kutu2s[sym] = yeni
            m15 = m["15m"]
            self.taze[sym] = T, kume.tazeler(np.vstack([k for _, k in yeni.values()]), *x), kume.choch(m15[m15[:, 0] + DK15_MS <= T])
        _, k, kirilim = self.taze[sym]
        bu = m5[m5[:, 0] >= T]
        degdi = ((k[:, 1] > 0) & (bu[:, 3].min() <= k[:, 3])) | ((k[:, 1] < 0) & (bu[:, 2].max() >= k[:, 2])) if len(bu) and len(k) else None
        saatlik = None
        if KURGU in ETH:
            saatlik = np.array([(x.time, x.open, x.high, x.low, x.close, x.volume, x.taker) for x in temel_mumlar(sym, "1h", an) if x.time + SAAT_MS <= T], float).reshape(-1, 7)
        return kume.planlar(k, T, float(m5[-1, 4]), kirilim, K_OLCEK, degdi, saatlik), m5

    def _emir_bak(self, sym: str, an: int, zler: list[dict], m5) -> dict | None:
        """M7: coindeki emri doğrular, bozulduysa siler; yeni emir verilecekse kurulumu döndürür (büyük ölçek önce)."""
        key, rec = next(((k, r) for k, r in self.st["setups"].items() if r["symbol"] == sym), (None, None))
        for z in zler:
            z["uzak"] = z["y"] * (float(m5[-1, 4]) - z["e"]) / (z["e"] * z["u"])
        yakin = [z for z in zler if z["uzak"] <= K_KOY]
        if rec:
            s = rec["setup"]
            if s["stage"] != EMIR or s["extra"].get("sil"):
                return None
            rec["bakis"], y, ex = an, 1 if s["direction"] == "UP" else -1, s["extra"]
            son = m5[m5[:, 0] + DK5_MS > ex["kondu"]]
            if ex.get("degdi") or len(son) and y * ((son[:, 3].min() if y > 0 else son[:, 2].max()) - s["H"]) <= 0:
                return None                                       # Y12: değen emrin sonucuna takip karar verir
            ayni = next((z for z in zler if z["y"] == y and abs(z["e"] / s["H"] - 1) < 1e-9 and abs(z["stop"] / s["stop"] - 1) < 1e-9), None)
            buyuk = ayni and next((z for z in yakin if z["S"] > ayni["S"]), None)
            if ayni and ayni["uzak"] <= K_SIL and not buyuk:
                if ayni["karsi"] != ex["karsi"]:
                    self._hedef_yaz(ex, ayni)
                    if self.cuzdan:
                        self.cuzdan.hedef_guncelle(key, ex["tps"])
                return None
            neden = "daha büyük dilimin kurulumu geldi" if buyuk else "fiyat uzaklaştı" if ayni else "ChoCh ters döndü ya da kutular değişti"
            if not self._emir_sil(key, neden):
                return None
        if yakin:
            return yakin[0]
        if zler:
            z = min(zler, key=lambda z: z["uzak"])
            self.st["izlenen"] = [x for x in self.st["izlenen"] if x[0] != sym or x[-1] != "limit"] + [[sym, K_DILIM[z["ms"]], z["ad"], z["y"], z["alt"], z["ust"], round(z["uzak"], 2), "limit"]]
        return None

    @staticmethod
    def _hedef_yaz(ex: dict, z: dict) -> None:
        ex.update(tps_r=[z["hd"]], tps=[z["karsi"][0][0 if z["y"] > 0 else 1]], karsi=z["karsi"])

    @staticmethod
    def _kutu_ad(b: list) -> str:
        return f"{dilim_ad(b[2])} {b[3]}"

    def _emir_koy(self, sym: str, z: dict) -> bool:
        """M7-M8."""
        y, e, an = z["y"], z["e"], now_ms()
        dolu, yer, neden = self._acik("kutu") if KURGU in KARMA else len(self.st["setups"]), YER["kutu"], ""
        if any(r["symbol"] == sym for r in self.st["setups"].values()):      # Y34: bu taramada eski model açmış olabilir
            return False
        if dolu >= yer:
            neden = f"yer yok ({yer} emir ve işlem açık)"
        elif self._acik_risk() + K_PAY > self._risk_siniri() + 1e-9:
            neden = "toplam risk sınırı dolu"
        if neden:
            g = f"{sym}|kutu|{y}|{e:.8g}"
            if g not in self.st["gorulen"]:
                self.st["gorulen"][g] = an
                self.st["elenen"].append([an, sym, K_DILIM[z["ms"]], z["ad"], y, "kutu", neden])
            return False
        try:
            f = data.son_fiyat(sym)
        except data.HizSiniri:
            raise
        except Exception as h:  # noqa: BLE001
            log.warning("%s fiyatı alınamadı, emir sonraki taramada: %s", sym, h)
            return False
        if not y * (f - e) > 0:                                   # Y6
            return False
        ex = {"gun": K_GUN, "paylar": [K_YARIM, 1 - K_YARIM], "girise": True, "surer": True, "tp_n": 0, "iz_n": 0, "kondu": an, "borsa_fiyat": e}
        self._hedef_yaz(ex, z)
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": EMIR, "H": e, "stop": z["stop"], "entry": e, "entry_time": 0, "exit_time": 0, "r": 0.0,
             "son": -(-an // 60_000) * 60_000, "extra": ex}
        rec = {"symbol": sym, "htf": K_DILIM[z["ms"]], "kir": "15m", "formasyon": z["ad"], "tur": "sade", "kurgu": KURGU, "tip": "kutu", "pay": K_PAY,
               "kutu": [z["alt"], z["ust"]], "form_t": z["bilindi"] - z["ms"], "bakis": self.tarama_an, "setup": s,
               "olcu": [" + ".join(f"{dilim_ad(ms)} {ad}" for ms, ad in z["dayanak"][:8]), f"15m ChoCh {self.a.saat(z['choch'])}",
                        *([f"kutudan güçlü çıkış {self.a.saat(z['guc'][3])}: gövde {z['guc'][0]:.1f} ATR, hacim {z['guc'][1]:.1f} kat, {'alıcı' if y > 0 else 'satıcı'} %{100 * z['guc'][2]:.0f}"] if z.get("guc") else []), f"hedef {self._kutu_ad(z['karsi'][0])} kutusu"]}
        key = f"{sym}|kutu|{y}|{an}"
        self.st["setups"][key] = rec
        log.info("LİMİT EMİR %s: %s", key, " · ".join(rec["olcu"]))
        if self.fib:
            self.fib.yol_ver(sym)
        if self.cuzdan:
            self.cuzdan.niyet(key, rec)
        self.kaydet()
        if self.cuzdan:
            self.cuzdan.emir_ver(key, rec, _S(s))
            self.kaydet()
        rec["destek"] = self.destek(sym, y, e * .999, e * 1.001, (z["ms"], z["alt"], z["ust"]))
        self._mesaj_emir(rec)
        return True

    def _emir_sil(self, key: str, neden: str) -> bool:
        """M7, Y8: borsada kaydı duran emir silinmiş sayılmaz; False dönerse sonraki tur yeniden denenir."""
        rec = self.st["setups"][key]
        if self.cuzdan:
            self.cuzdan.iptal(key, neden)
            if key in self.cuzdan.k or key in self.cuzdan.belirsiz:
                rec["setup"]["extra"]["sil"] = neden
                return False
        del self.st["setups"][key]
        log.info("EMİR SİLİNDİ %s: %s", key, neden)
        self.tg.send(f"🗑 <b>{rec['symbol']}</b> limit emri silindi: {neden}")
        return True

    def _mesaj_emir(self, rec: dict) -> None:
        s, sym, ex = rec["setup"], rec["symbol"], rec["setup"]["extra"]
        y, f, r = 1 if s["direction"] == "UP" else -1, lambda x: self.f(sym, x), abs(s["H"] - s["stop"]) / s["H"]
        b, sonra = ex["karsi"][0], ex["karsi"][1:3]
        yazi = (f"📝 <b>{sym}</b> {'🟢 LONG' if y > 0 else '🔴 SHORT'} limit emri\n"
                f"Giriş: <code>{f(s['H'])}</code>\nStop: <code>{f(s['stop'])}</code> (%{100 * r:.1f})\n"
                f"Hedef: <code>{f(ex['tps'][0])}</code> ({ex['tps_r'][0]:.1f}R), {'satıcı' if y > 0 else 'alıcı'} kutusu {f(b[0])}-{f(b[1])} ({self._kutu_ad(b)}): yarısı kapanır, stop girişe gelir\n"
                + (f"Bu kutu kırılırsa stop onun {'altına' if y > 0 else 'üstüne'} geçer, işlem sürer. Sıradaki: {', '.join(f'{f(k[0])}-{f(k[1])}' for k in sonra)}\n" if sonra else "Bu kutu kırılırsa stop onun arkasına geçer, işlem sürer.\n")
                + f"<i>Neden: {' · '.join(rec['olcu'])}</i>" + self.destek_satiri(rec))
        if not (self.cuzdan and self.cuzdan.acik):
            risk = self.a.kasa * self.a.risk / 100 * rec["pay"]
            yazi += f"\nKasa {self.a.kasa:g} USDT ile risk {risk:,.2f} USDT: {risk / r:,.0f} USDT pozisyon"
        self._resimli(rec, yazi)

    def _olc(self, sym: str, m: list, an: int) -> None:
        """A7, G2, G4: bütün coinlerden toplanan ölçüler."""
        o = oynaklik(m)
        if o is not None:
            self.oynak[sym] = o
        u = ema_uzaklik(m, an, SAAT_MS, 200, 202)
        if u is not None:
            self.ust[sym] = u >= 0
        s = an // (2 * SAAT_MS) * 2 * SAAT_MS                 # ısı 2 saatte bir yenilenir
        if self.isi.get(sym, (0,))[0] != s:
            self.isi[sym] = s, isi_payi(m[:bisect_right(m, s - SAAT_MS, key=lambda x: x.time)], s)

    def _uyar(self, metin: str) -> None:
        """Aynı sorun için saatte en çok bir mesaj."""
        if time.time() - self.uyari_t > 3600:
            self.uyari_t = time.time()
            self.tg.send_sahip(metin)

    def _mumlar(self, sym: str, an: int) -> tuple:
        """({dilim: canlı kutular}, {"5m", "15m", "1h", "4h", "1d": mumlar}), hepsi `an`a kadar kapanmış mumlardan."""
        c = {t: temel_mumlar(sym, t, an) for t in TEMEL}
        if not c["1h"]:
            raise RuntimeError("1h mumu gelmedi")
        c = {t: m[:bisect_right(m, an - data.INTERVAL_MS[t], key=lambda x: x.time)] for t, m in c.items()}      # tarama uzarken kapanan mum sonraki taramanındır
        return {tf: self._kutular(sym, tf, c[t], an) for t, (_, dilimler) in TEMEL.items() for tf in dilimler}, c

    def _kutular(self, sym: str, tf: str, c: list, an: int) -> list:
        """A2-A3, hafızalı. Anahtar: dilimin son kapanışı ile oraya kadar elde olan temel mumların sonu ve sayısı (katalog 107, 108)."""
        ms, kay, z = data.INTERVAL_MS[tf], KAYMA.get(tf, 0), lambda x: x.time
        son = (an - kay) // ms * ms + kay
        j = bisect_left(c, son, key=z)
        anahtar = son, c[j - 1].time if j else 0, j - bisect_left(c, son - (ust_mum(tf) + 2) * ms, key=z)
        if self.kutular.get((sym, tf), (None,))[0] != anahtar:
            self.kutular[sym, tf] = anahtar, canli_kutular(dilim(c, tf, an), tf, son)
        return self.kutular[sym, tf][1]

    def _aday(self, sym: str, k: dict) -> str:
        """Giriş mumu kapanan kutu: "acildi", "elendi" ya da "veri" (eksik veri: kaybolmaz, yeniden denenir)."""
        key = f"{sym}|{GENIS if k['kurgu'] == GENIS else '8r'}|{k['tf']}|{k['ad']}|{k['yon']}|{k['t']}"
        if key in self.st["gorulen"]:
            return "elendi"
        try:
            red = self.ele(sym, k)
            neden = red or self._yer(sym, k)
        except data.HizSiniri:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("%s adayının verisi eksik, yeniden denenecek: %s", sym, e)
            return "veri"
        self.st["gorulen"][key] = now_ms()
        if self.golge and not red and KURGU == KARMA[0]:
            self.golge.aday(key, sym, k)
        if neden:
            self.st["elenen"].append([k["t"], sym, k["tf"], k["ad"], k["yon"], k["kurgu"], neden])
            log.info("ELENDİ %s: %s", key, neden)
            return "elendi"
        self._ac(key, sym, k)
        return "acildi"

    def ele(self, sym: str, k: dict) -> str:
        """A5-A7b ya da G2-G4: geçtiyse "", geçmediyse nedeni. Veri eksikse hata yükseltir."""
        y, t, dort = k["yon"], k["t"], data.INTERVAL_MS["4h"]
        if k["stop"] is None:
            return f"{'geri dönüşün' if k['ad'].startswith('geri ') else 'ChoCh mumunun'} dibi girişten önce kırılmış" if y * (k["giris"] - k["dip"]) <= 0 else \
                "stop çok yakın ya da çok uzak (%0,3-15 dışında)"
        c = temel_mumlar(sym, "4h", t)
        u = ema_uzaklik(c, t, dort, 200, 200)
        filtre = KURGU != KARMA[0]                            # FIB_YONTEMI.md T2
        if u is None and not (c and len(c) < 200 and t - c[-1].time < 2 * dort):
            raise RuntimeError("4h trend hesaplanamadı")
        if u is None and filtre:
            return "coin çok yeni (4h EMA200 için 200 mum yok)"
        k["trend"] = "yeni" if u is None else "uygun" if y * u > 0 else "ters"
        if filtre and k["trend"] == "ters":
            return f"coin trendi ters (4h EMA200), %{100 * y * u:+.1f}"
        k["olcu"] = [f"kutu hacmi {k['hacim']:.1f}x", *([f"{k['ic']} kutunun içinde"] if k["ic"] else []),
                     "coin yeni, trendi ölçülemedi" if u is None else f"coin 4h EMA200 %{100 * y * u:+.1f}" + (" (trende ters)" if k["trend"] == "ters" else "")]   # katalog 47
        return self._ele_genis(sym, k, c) if k["kurgu"] == GENIS else self._ele_8r(sym, k)

    def _yerles(self, sym: str, k: dict) -> None:
        """A7-A7c: 8R türü girişin yeri ve risk payı. Oynaklık ölçülemediyse olduğu gibi kalır, `ele` nedenini söyler."""
        if k["kurgu"] == GENIS or sym not in self.oynak:
            return
        try:
            b = [x for x in temel_mumlar("BTCUSDT", "1h", k["t"]) if x.time + SAAT_MS <= k["t"]]
            btc = k["yon"] * yapi_yonu(b)
        except data.HizSiniri:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("BTC verisi yok, %s küçük riskle değerlendiriliyor: %s", sym, e)      # katalog 89
            btc = 0
        s = sira(self.oynak, sym)
        iyi = s <= IYI_SAKIN and btc > 0
        if k["kurgu"] == ANA and s <= SAKIN:
            k["pay"] = IYI if iyi else AZ
        else:
            k["kurgu"], k["pay"] = KIRIK if k["kurgu"] == KIRIK else KUCUK if k["kurgu"] == KUCUK and iyi else HER, AZ
        kk = k["karsi"]      # A7c, katalog 143: cevapsız soru 0 puan
        puan = sum((bool(k["ic"]), kk is not None and kk >= KARSI_UZAK, btc > 0, s <= SAKIN))
        k["pay"] = round(k["pay"] * (GUCLU if puan >= PUAN else ZAYIF), 4)
        k["yer_olcu"] = [f"oynaklık sırası %{100 * s:.0f}", "BTC 1h yapısı " + ("aynı yönde" if btc > 0 else "ters" if btc < 0 else "belirsiz"),
                         "karşı kutu ölçülemedi" if kk is None else "önü açık" if kk >= KARSI_UZAK else f"karşı kutu {kk:.1f}R ötede",
                         f"güç {puan}/4, risk {'büyük' if puan >= PUAN else 'küçük'}"]

    def _ele_8r(self, sym: str, k: dict) -> str:
        """A7."""
        if len(self.oynak) < 0.5 * len(self.semboller):
            raise RuntimeError(f"oynaklık yalnız {len(self.oynak)} coinde ölçüldü")
        if "pay" not in k:
            return "coin çok yeni, oynaklığı ölçülemiyor"
        k["olcu"] += k["yer_olcu"]
        return ""

    def _ele_genis(self, sym: str, k: dict, c: list) -> str:
        """G2-G4."""
        y, t, dort = k["yon"], k["t"], data.INTERVAL_MS["4h"]
        b = ema_uzaklik(temel_mumlar("BTCUSDT", "4h", t), t, dort, 200, 200)
        if b is None:
            raise RuntimeError("BTC trendi hesaplanamadı")
        if not y * b > 0:
            return f"BTC trendi ters (4h EMA200), %{100 * y * b:+.1f}"
        if len(self.ust) < 0.5 * len(self.semboller):
            raise RuntimeError(f"piyasa genişliği yalnız {len(self.ust)} coinde ölçüldü")
        if len(self.ust) < COIN_AZ:
            return f"piyasa genişliği için coin az ({len(self.ust)}, en az {COIN_AZ})"
        g = sum(self.ust.values()) / len(self.ust)
        g = g if y > 0 else 1 - g
        if g < GENISLIK:
            return f"piyasa yönsüz (coinlerin %{100 * g:.0f}'i işlem yönünde, en az %{100 * GENISLIK:.0f})"
        e, gunluk = ema_uzaklik(c, t, dort, 50, 50), temel_mumlar(sym, "1d", t)
        ed = ema_uzaklik(gunluk, t, GUN_MS, 50, 32)
        if ed is None and len(gunluk) < 32:
            return "coin çok yeni (günlük EMA50 için 32 mum yok)"
        if e is None or ed is None:
            raise RuntimeError("EMA50 hesaplanamadı")
        if y * e < YURUYOR:
            return f"trend zayıf (4h EMA50'den %{100 * y * e:+.1f}, en az %{100 * YURUYOR:.0f})"
        if y * ed > KACMIS:
            return f"fiyat kaçmış (günlük EMA50'den %{100 * y * ed:+.0f}, en çok %{100 * KACMIS:.0f})"
        s = max((x[0] for x in self.isi.values()), default=0)
        w = [x[1][0 if y > 0 else 1] for x in self.isi.values() if x[0] == s]
        n = sum(x[1] for x in w)
        if n < ISI_AZ:
            return f"piyasa ısısı ölçülemedi (yalnız {n} sanal işlem)"
        isi = sum(x[0] for x in w) / n
        if isi >= ISI:
            return f"piyasa aşırı ısınmış ({isi:.2f}, en çok {ISI:g})"
        k["pay"] = PAY_GENIS
        k["olcu"] += [f"BTC 4h EMA200 %{100 * y * b:+.1f}", f"coinlerin %{100 * g:.0f}'i işlem yönünde", f"4h EMA50 %{100 * y * e:+.1f}",
                      f"günlük EMA50 %{100 * y * ed:+.0f}", f"piyasa ısısı {isi:.2f}"]
        return ""

    def _acik(self, kurgu: str, d: dict | None = None) -> int:
        """d: hangi kayıtlar; verilmezse botun kendi işlemleri."""
        return sum(r.get("kurgu") == KURGU and r["tip"] == kurgu for r in (self.st["setups"] if d is None else d).values())

    def _acik_risk(self, d: dict | None = None) -> float:
        """A8, katalog 145: açık işlemlerin toplam payı, eski kuraldan kalanlar dahil."""
        return sum(min(1.0, float(r.get("pay") or AZ)) for r in (self.st["setups"] if d is None else d).values())

    def _risk_siniri(self) -> float:
        """Katalog 146: risk %1'den büyük yazıldıysa sınır küçülür, toplam yine kasanın %10'unu geçmez."""
        return RISK_SINIR / max(1.0, self.a.risk)

    def _yer(self, sym: str, k: dict, d: dict | None = None) -> str:
        """A8-A9: yer var mı, toplam risk sınırı aşılıyor mu, fiyat kaçtı mı. Kayıt mum kapanışına değil, o anki gerçek fiyata yazılır."""
        kurgu = k["kurgu"]
        if any(r["symbol"] == sym for r in (self.st["setups"] if d is None else d).values()):
            return "bu coinde zaten açık işlem var"
        if self._acik(kurgu, d) >= YER[kurgu]:
            return f"yer yok ({KURGULAR[kurgu]}: {YER[kurgu]} işlem açık)"
        if (acik := self._acik_risk(d)) + k["pay"] > (sinir := self._risk_siniri()) + 1e-9:
            return f"toplam risk sınırı dolu (şu an %{acik * self.a.risk:.1f}, en çok %{sinir * self.a.risk:.0f})"
        if "giris_t" in k:                    # fiyat az önce bakıldı (golge.py aynı girişi kullanır)
            return ""
        f = data.son_fiyat(sym)
        if not abs(f - k["giris"]) <= (KACTI_GENIS if kurgu == GENIS else KACTI) * abs(k["giris"] - k["stop"]):
            return f"fiyat kapanıştan uzaklaştı ({self.f(sym, f)})"
        k["giris"], k["giris_t"] = f, now_ms() // 60_000 * 60_000
        if kurgu == GENIS:
            k["stop"] = f * (1 - k["yon"] * GENIS_STOP)          # G5 (katalog 93)
        return ""

    def destek(self, sym: str, y: int, lo: float, hi: float, kendi: tuple | None = None) -> str:
        """D1: yalnız bilgi. Emir gittikten sonra çağrılır, hata vermez; bilinmiyorsa ""."""
        try:
            an = now_ms() // DK5_MS * DK5_MS
            T = an // DK15_MS * DK15_MS
            m1, m15 = (kume.dizi([x for x in temel_mumlar(sym, t, an) if x.time + data.INTERVAL_MS[t] <= an]) for t in ("1h", "15m"))
            x = kume.seri(m1, m15, T)
            if x is None:
                return ""
            k = np.vstack([kume.oku(m1, ms, T, KAYMA.get(tf, 0)) for ms, tf in K_DILIM.items() if ms >= DESTEK_AZ])
            return kume.destek(k, x[0], y, min(lo, hi), max(lo, hi), kendi)
        except Exception as e:  # noqa: BLE001  Z32
            log.warning("%s destek etiketi hesaplanamadı: %s", sym, e)
            return ""

    @staticmethod
    def destek_satiri(rec: dict) -> str:
        return f"\nDestek (4 saat ve üstü): <b>{rec['destek']}</b>" if rec.get("destek") else ""

    def _kayit(self, k: dict, sym: str) -> dict:
        e, y, hedef = k["giris"], k["yon"], k["hedef"]
        risk, h = abs(e - k["stop"]), hedefler(k["kurgu"], hedef)
        fiyatlar = [e + y * r * risk for r in h["tps_r"]]
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": ACIK, "H": e, "stop": k["stop"], "entry": e, "entry_time": k["giris_t"],
             "exit_time": 0, "r": 0.0, "son": k["giris_t"],
             "extra": {"tetik": k["t"], "biter": k["giris_t"] + BORSA_DK * 60_000, "gun": k["gun"], **h,
                       "tps": [x if x > 0 else 0.0 for x in fiyatlar], "tp_n": 0, "borsa_fiyat": e + y * min(BORSA_PAY * e, 0.1 * risk)}}
        return {"symbol": sym, "htf": k["tf"], "kir": k["kir"], "formasyon": k["ad"], "tur": "sade", "kurgu": KURGU, "tip": k["kurgu"], "pay": k["pay"], "trend": k.get("trend", ""),
               "kutu": [k["alt"], k["ust"]], "form_t": k["ta"] - data.INTERVAL_MS[k["tf"]], "olcu": k.get("olcu") or [], "setup": s}

    def _ac(self, key: str, sym: str, k: dict) -> None:
        self.st["setups"][key] = rec = self._kayit(k, sym)
        s = rec["setup"]
        log.info("GİRİŞ %s", key)
        if self.fib:
            self.fib.yol_ver(sym)
        if self.cuzdan:
            self.cuzdan.niyet(key, rec)   # açılışta "emir gitti mi?" diye bu kimlikle sorulur
        self.kaydet()                # borsaya emir gitmeden önce: kapanırsa ikinci emir verilmesin (katalog 30)
        if self.cuzdan:
            self.cuzdan.emir_ver(key, rec, _S(s))
            self.kaydet()
        rec["destek"] = self.destek(sym, k["yon"], k.get("dip", k["giris"]), k["giris"], (data.INTERVAL_MS[k["tf"]], k["alt"], k["ust"]))
        self._mesaj_giris(rec)

    def eski_emirleri_sil(self) -> int:
        """Katalog 24: önceki kuralın dolmamış emirleri. Dolmuş olanlar sonuna kadar izlenir, sayılmaz."""
        eski = [(k, r) for k, r in self.st["setups"].items() if r["setup"]["stage"] == EMIR and (r.get("kurgu") != KURGU or KURGU not in KUTUDAN)]
        for k, r in eski:
            del self.st["setups"][k]
            self._borsa_kapat(k, r["setup"])
        return len(eski)

    # --- A10-A11
    def takip(self) -> None:
        for key, rec in list(self.st["setups"].items()):
            s, sym = rec["setup"], rec["symbol"]
            once = s["son"]
            acik = now_ms() - once
            if s["stage"] == EMIR and self.cuzdan and self.cuzdan.k.get(key, {}).get("faz") == "pozisyon":      # Y8, Y9: borsa doldurdu
                s["extra"].pop("sil", None)
                emir_doldu(s, once)
                self._olay(key, rec, ("doldu",))
            if s["stage"] == EMIR and s["extra"].get("sil"):
                self._emir_sil(key, s["extra"]["sil"])
                continue
            if acik < 60_000:
                continue
            tf = "1m" if acik < 900 * 60_000 else "15m"      # uzun ara: 15m mumlar (katalog 7, 58)
            adim = data.INTERVAL_MS[tf]
            try:
                s["son"] = once // adim * adim
                m = data.fetch_beri(sym, tf, s["son"])
                olay = emir_ilerlet(s, m, adim) if s["stage"] == EMIR else []
                if s["stage"] != EMIR:
                    olay += ilerlet(s, m, adim)
            except data.HizSiniri:
                return
            except Exception as e:  # noqa: BLE001
                log.debug("%s takip edilemedi: %s", sym, e)
                olay = []
            if olay or s["son"] > once:
                rec.pop("verisiz", None)
            else:       # yalnız botun çalıştığı turlar sayılır: kapalı kaldığı süre "veri yok" demek değil (katalog 21)
                rec["verisiz"] = rec.get("verisiz", 0) + 1
            if rec.get("verisiz", 0) >= VERISIZ_TUR:
                del self.st["setups"][key]
                self._borsa_kapat(key, s)
                self.tg.send_sahip(f"⚠️ {sym}: 3 gündür veri gelmiyor, kayıt silindi (sonuca sayılmadı).")
                continue
            for o in olay:
                self._olay(key, rec, o)

    def _borsa_kapat(self, key: str, s: dict) -> None:
        if self.cuzdan:
            (self.cuzdan.iptal if s["stage"] in (EMIR, "sure_doldu") else self.cuzdan.sure_doldu)(key)

    def _olay(self, key: str, rec: dict, o: tuple) -> None:
        s, sym = rec["setup"], rec["symbol"]
        bas = f"<b>{sym}</b> {'LONG' if s['direction'] == 'UP' else 'SHORT'}"
        f = lambda x: self.f(sym, x)      # noqa: E731
        if o[0] == "doldu":
            self.tg.send(f"🎯 {bas} · limit emir doldu, giriş <code>{f(s['H'])}</code> · stop <code>{f(s['stop'])}</code> · hedef <code>{f(s['extra']['tps'][0])}</code>")
        elif o[0] == "düştü":
            self._emir_sil(key, o[1])
        elif o[0] == "kutu":
            b = s["extra"]["iz_kutu"]
            self.tg.send(f"🛡 {bas} · {f(b[0])}-{f(b[1])} {'satıcı' if s['direction'] == 'UP' else 'alıcı'} kutusu ({self._kutu_ad(b)}) kırıldı. "
                         f"Yeni stop <code>{f(s['extra']['iz'])}</code>, işlem sürüyor.")
        elif o[0] == "tp" and s["extra"].get("surer"):
            self.tg.send(f"🎉 {bas} · karşı kutuya geldi ({s['extra']['tps_r'][0]:.1f}R): yarısı kapandı, kalanın stopu girişe çekildi (<code>{f(s['H'])}</code>)")
        elif o[0] == "tp" and o[1] < len(s["extra"]["tps_r"]):
            self.tg.send(f"🎉 {bas} · TP{o[1]} alındı ({s['extra']['tps_r'][o[1] - 1]:g}R)"
                         + (f": %{100 * s['extra']['paylar'][o[1] - 1]:.0f} kapandı, kalanın stopu girişe çekildi (<code>{self.f(sym, s['H'])}</code>)" if s["extra"].get("girise") else ""))
        elif o[0] == "bitti":
            del self.st["setups"][key]
            if s["sonuc"] == "SÜRE":
                self._borsa_kapat(key, s)
            eski = rec.get("kurgu") != KURGU
            if not eski:
                self._kaydet(key, rec)
                self.kaydet()        # kapanırsa aynı sonuç ikinci kez yazılmasın
            self.tg.send(f"{'✅' if s['r'] > 0 else '❌'} {bas} · {s['sonuc']} · <b>{s['r']:+.2f}R</b>{' (eski kural, sayılmadı)' if eski else ''}\n📊 {ozet(islemler(), self.a)}")

    def _kaydet(self, key: str, rec: dict) -> None:
        s = rec["setup"]
        if any(r.get("key") == key for r in islemler()):      # katalog 44
            return
        yeni, satir = not ISLEM.exists(), self._satir(key, rec)
        for deneme in range(5):
            try:
                with open(ISLEM, "a", newline="", encoding="utf-8") as f:
                    w = csvmod.writer(f)
                    if yeni:
                        w.writerow(ALANLAR)
                    w.writerow(satir)
                return
            except OSError:      # Excel açık tutuyor olabilir
                time.sleep(0.3 * (deneme + 1))
        log.error("İşlem dosyaya yazılamadı: %s", satir)
        self.tg.send_sahip(f"⚠️ {rec['symbol']} sonucu dosyaya yazılamadı ({ISLEM.name} Excel'de açık mı?): {s['r']:+.2f}R")

    def _satir(self, key: str, rec: dict) -> list:
        s = rec["setup"]
        return [rec["symbol"], s["direction"], self.a.saat(s["entry_time"]), s["H"], s["stop"], s["extra"]["tps"][-1],
                 round(100 * abs(s["H"] - s["stop"]) / s["H"], 2), s["sonuc"], s["r"], self.a.saat(s["exit_time"]),
                 rec["htf"], rec["formasyon"], rec["tip"], key, rec["kurgu"], rec["pay"], rec.get("trend", ""), rec.get("destek", "")]

    def _hedef_satiri(self, sym: str, ex: dict, i: int) -> str:
        son = i == len(ex["tps"]) - 1
        ad = ("Hedef" if i == 0 else "Son hedef") if son else f"TP{i + 1}"
        if ex["tps"][i] <= 0:          # katalog 140
            return f"{ad} ({ex['tps_r'][i]:g}R) sıfırın altına düşüyor: {'işlem' if i == 0 else 'kalan'} stopla ya da süre dolunca kapanır\n"
        pay = "hepsi" if len(ex["tps"]) == 1 else f"%{100 * ex['paylar'][i]:.0f}"
        return f"{ad} ({ex['tps_r'][i]:g}R, {pay}): <code>{self.f(sym, ex['tps'][i])}</code>\n"

    def _mesaj_giris(self, rec: dict) -> None:
        s, sym = rec["setup"], rec["symbol"]
        y = 1 if s["direction"] == "UP" else -1
        r = abs(s["H"] - s["stop"]) / s["H"]
        genis, geri, kir, ad = rec["tip"] == GENIS, rec["formasyon"].startswith("geri "), rec["kir"], rec["formasyon"]
        stop = "geniş" if genis else f"{'geri dönüş dibinin' if y > 0 else 'geri dönüş tepesinin'} {'altı' if y > 0 else 'üstü'}" if geri else f"{kir} ChoCh mumunun {'altı' if y > 0 else 'üstü'}"
        for on in ON_AD:
            ad = ad.removeprefix(on)
        yazi = (f"📝 <b>{sym}</b> {'🟢 LONG' if y > 0 else '🔴 SHORT'} · {KURGULAR[rec['tip']]}\n"
                f"{rec['htf']} {AD[ad]} kutusu{' ters yönde kırıldı' if rec['tip'] == KIRIK else ''} → dönüş → {kir} ChoCh{' (kutuda) → kutuya geri dönüş' if geri else ''} → {kir} BoS{'' if genis else ' → alıcı-satıcı dengesi'}\n"
                f"Giriş (piyasadan): <code>{self.f(sym, s['H'])}</code>\n"
                f"Stop ({stop}): <code>{self.f(sym, s['stop'])}</code> (%{100 * r:.1f})\n"
                + "".join(self._hedef_satiri(sym, s["extra"], i) for i in range(len(s["extra"]["tps"]))) +
                f"En geç {self.a.saat(s['entry_time'] + s['extra']['gun'] * GUN_MS)} kapanır, {'TP1 gelince stop girişe çekilir' if s['extra'].get('girise') else 'stop taşınmaz'}"
                + (f"\n<i>Neden (yüzdeler işlem yönünde): {' · '.join(rec['olcu'])}</i>" if rec.get("olcu") else "") + self.destek_satiri(rec))
        if not (self.cuzdan and self.cuzdan.acik):   # borsadaki adedi cüzdan yazar
            risk = self.a.kasa * self.a.risk / 100 * rec["pay"]
            yazi += f"\nKasa {self.a.kasa:g} USDT ile risk {risk:,.2f} USDT: {risk / r:,.0f} USDT pozisyon"
        self._resimli(rec, yazi)

    def _resimli(self, rec: dict, yazi: str) -> None:
        sym, png = rec["symbol"], None
        if self.a.grafik:
            try:
                import sade_grafik
                png = sade_grafik.ciz(rec, dilim(temel_mumlar(sym, temel_dilim(rec["htf"]), an := now_ms()), rec["htf"], an, 40), data.INTERVAL_MS[rec["htf"]], self.a.tz)
            except Exception as e:  # noqa: BLE001
                log.warning("%s grafiği çizilemedi (%s)", sym, type(e).__name__)
        if not (png and self.tg.send_photo(png, yazi)):
            self.tg.send(yazi)

    # --- tur
    def sayim(self) -> str:
        eski = sum(r.get("kurgu") != KURGU for r in self.st["setups"].values())
        if KURGU in KUTUDAN and KURGU not in KARMA:
            emir = sum(r["setup"]["stage"] == EMIR for r in self.st["setups"].values())
            return f"{KUTU_AD}: {self._acik('kutu') - emir} açık, {emir} limit emri bekliyor (en çok {K_YER})" + (f" · eski modelden {eski}" if eski else "") + \
                f" · toplam risk %{self._acik_risk() * self.a.risk:.1f} (en çok %{self._risk_siniri() * self.a.risk:.0f})"
        return " · ".join(f"{ad} {self._acik(k)}/{YER[k]} açık" for k, ad in KURGULAR.items()) + (f" · eski kuraldan {eski}" if eski else "") + \
            f" · toplam açık risk %{self._acik_risk() * self.a.risk:.1f} (en çok %{self._risk_siniri() * self.a.risk:.0f})"

    def gunluk(self) -> None:
        bugun = datetime.fromtimestamp(now_ms() / 1000, self.a.tz).date().isoformat()
        once, self.st["gun"] = self.st.get("gun"), bugun
        if once in (None, bugun):
            return
        g = datetime.fromisoformat(once).strftime("%d.%m.%Y")
        rows = islemler()
        dun = [r for r in rows if r["cikis_zamani"].startswith(g)]
        dur = durma(rows, datetime.fromtimestamp(now_ms() / 1000, self.a.tz).replace(tzinfo=None), self.a.kasa * self.a.risk / 100)
        self.tg.send(f"🗓 <b>Günlük özet {g[:5]}</b>\n" + ("".join(
            f"{r['sembol']} {'LONG' if r['yon'] == 'UP' else 'SHORT'} ({KURGULAR.get(r['tip'], '')}): {r['sonuc']} {float(r['r']):+.2f}R\n"
            for r in dun) or "Kapanan işlem yok\n") + f"{self.sayim()} · bekleyen kutu {len(self.st.get('izlenen') or [])} · "
                     f"elenen {self._elenen(once)}\n📊 {ozet(rows, self.a)}"
                     + (f"\n⛔ Durma sınırı aşıldı: {dur}. Plan, bu durumda botu durdurup sonuca bakmaktı." if dur else ""))
        ek = [x for x in (self.fib and self.fib.satir(), KURGU == KARMA[0] and self.golge and self.golge.satir(rows)) if x]
        if d := destek_ozet([r for r in rows if r["tip"] != "kutu"]):
            ek.append(f"🧱 Eski model, desteğe göre (kasanın %'si, risk %1 iken): {d}")
        if ek:
            self.tg.send_sahip("\n".join(ek))

    def _elenen(self, gun: str) -> str:
        """O gün elenen kurulum sayısı ve en sık nedeni."""
        n = [e[6].split(" (")[0].split(",")[0] for e in self.st["elenen"]
             if datetime.fromtimestamp(e[0] / 1000, self.a.tz).date().isoformat() == gun]
        return f"{len(n)} (en çok: {max(set(n), key=n.count)})" if n else "0"

    @staticmethod
    def _saat() -> None:
        once = data._SAAT[0]
        try:
            data.saat_kontrol()
        except Exception as e:  # noqa: BLE001  veri de gelmiyordur; sonraki tur yeniden dener
            log.debug("Saat farkı ölçülemedi: %s", e)
        if abs(data._SAAT[0] - once) > 2000:
            log.warning("Bilgisayarın saati Binance'ten %.1f sn farklı, hesaba katıldı", data._SAAT[0] / 1000)

    def tur(self) -> None:
        """Katalog 132: bir adımın hatası ötekileri atlatmaz. Takip hata verdiyse yeni işlem aranmaz."""
        hatali = []

        def adim(ad: str, is_, *a) -> bool:
            try:
                is_(*a)
                return True
            except Exception:
                log.exception("Tur hatası (%s)", ad)
                hatali.append(ad)
                return False
        adim("saat", self._saat)
        adim("kimlik", self._kimlik)
        adim("ara", self._ara)
        adim("mesaj kuyruğu", self.tg.sahip_kuyrugu)
        adim("Telegram", self.tg.dinle, os.getenv("ABONE_SIFRE", "").strip())
        for kol in (self.fib, self.golge):      # hatası dışarı çıkmaz
            if kol:
                kol.takip()
        if self.fib:
            self.fib.secimler()
        if adim("takip", self.takip):
            adim("tarama", self.tara)
        if self.cuzdan:
            adim("cüzdan", self.cuzdan.tick, self._borsadakiler())
        adim("özet", self.gunluk)
        if self.kagit:
            adim("kâğıt kollar", self.kagit.tur, self)
        adim("temizlik", self._temizle)
        adim("kayıt", self.kaydet)
        if self.web:
            adim("web", self.web.gonder, self.st, SURUM)
        self._tur_hatasi(hatali)

    def _borsadakiler(self) -> dict:
        """Cüzdanın izlediği bütün işlemler; burada olmayanın pozisyonunu cüzdan kapatır."""
        return {**self.st["setups"], **(self.fib.yerdekiler() if self.fib else {})}

    def _temizle(self) -> None:
        eski = now_ms() - 2 * GUN_MS          # sinyal zaten bir saatte bayatlar
        self.st["gorulen"] = {k: t for k, t in self.st["gorulen"].items() if t > eski}
        self.st["elenen"] = [e for e in self.st["elenen"] if e[0] > now_ms() - ELENEN_GUN * GUN_MS]

    def _tur_hatasi(self, hatali: list) -> None:
        """Katalog 133: 3 tur üst üste hata sahibine yazılır, düzelince de söylenir."""
        n, self._hatali_tur = getattr(self, "_hatali_tur", 0), 0
        if hatali:
            self._hatali_tur = n + 1
            if n + 1 == 3:
                self.tg.send_sahip(f"🚨 Bot 3 turdur hata veriyor ({', '.join(hatali)}). Borsadaki işlemlerin stopu Binance'te durur. "
                                   "Botu Durdur → Başlat yap; sürerse panel > Kayıt sekmesindeki son satırları gönder.")
        elif n >= 3:
            self.tg.send_sahip("✅ Bot yeniden hatasız çalışıyor.")

    def _ara(self) -> None:
        """Katalog 48: bot 10 dakikadan uzun çalışmadıysa (kapalı, uyku) sahibine söyle."""
        dk, self.st["son_tur"] = (time.time() - (self.st.get("son_tur") or time.time())) / 60, time.time()
        if dk > 10:
            self.tg.send_sahip(f"⏸ Bot {f'{dk / 60:.0f} saat' if dk >= 90 else f'{dk:.0f} dakika'} çalışmadı (kapalı ya da bilgisayar uykudaydı). "
                               "Bu arada doğan kurulumlar kaçtı, açık işlemler kaldığı yerden izleniyor.")

    def _kimlik(self) -> None:
        try:   # Telegram sekmesindeki kontrol bu dosyaya bakar
            (HERE / "telegram_dinleyici.json").write_text(json.dumps({"kim": f"{os.getpid()}:sade", "t": time.time()}))
        except OSError:
            pass

    def kaydet(self) -> None:
        try:
            atomik_yaz(DURUM, json.dumps(self.st, ensure_ascii=False))
            self._kayit_hata = 0
        except OSError as e:
            self._kayit_hata = getattr(self, "_kayit_hata", 0) + 1
            log.warning("Durum dosyası yazılamadı: %s", e)
            if self._kayit_hata == 3:
                self.tg.send_sahip("⚠️ Durum dosyası 3 turdur yazılamıyor. Klasör OneDrive ya da antivirüs taramasında olabilir.")


def eski_pozisyonlar() -> str:
    """Katalog 18: eski motorun borsada bıraktığı kayıtlar (bot dokunmaz, sahibine söyler)."""
    try:
        b = json.loads((HERE / "canli_state_mustafa.json").read_text(encoding="utf-8")).get("borsa") or {}
        return ", ".join(sorted({k["sym"] for k in b.values()}))
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return ""


def kur():
    load_env()
    model_kur()
    from logging.handlers import RotatingFileHandler
    yazicilar = [logging.StreamHandler(), RotatingFileHandler(LOG, maxBytes=5_000_000, backupCount=2, encoding="utf-8")]
    for h in yazicilar:
        h.setFormatter(TokenGizle("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), handlers=yazicilar)
    if "--rapor" in sys.argv:
        print(ozet(islemler(), Ayar()))
        return
    token, chats = os.getenv("TELEGRAM_BOT_TOKEN"), csv("TELEGRAM_CHAT_ID")
    if not token or not chats:
        sys.exit("Telegram token ve chat ID eksik (panel → Ayarlar).")
    if not tek_bot():
        sys.exit("Bu klasörde bot zaten çalışıyor. Önce diğer pencereyi kapat.")
    eski_tmp_temizle(HERE, DURUM.name)
    yasak = data.yasak_dosyasi(HERE / "canli_yasak.json")
    uyku_engelle()
    a, tg = Ayar(), Postaci(Telegram(token, chats))
    st, uyari = durum_oku()
    uyari = "\n".join(x for x in (uyari, sonuc_arsivle()) if x)
    if uyari:
        tg.send_sahip(uyari)
    if yasak:
        tg.send_sahip(f"⏳ Binance bu bilgisayarı {yasak / 60:.0f} dakika daha bekletiyor. Bot süre bitince kendiliğinden başlar.")
    b = Bot(a, tg, st)
    import cuzdan
    import fib
    import golge
    import kagit
    import web_yayin
    b.kagit = kagit.Kagit()
    b.kagit.dur = KURGU in KUTUDAN
    b.cuzdan, b.web = cuzdan.Uygulayici(tg, st), web_yayin.Yayinci()
    if st.get("borsa") is not None and not st.get("eski_soruldu"):
        st["eski_soruldu"] = True
        e = eski_pozisyonlar()
        if e:
            tg.send_sahip(f"ℹ️ Eski sürümün borsada takip ettiği coinler: {e}. Yeni bot bunlara dokunmaz, Binance'ten kontrol et.")
    b.fib, b.golge = fib.Fib(b, KURGU in KARMA), golge.Golge(b)
    n = b.eski_emirleri_sil()
    if n:
        tg.send_sahip(f"ℹ️ Kural değişti: önceki kuralın dolmamış {n} emri silindi.")
    tg.tanitim_ayarla()
    tg.send_sahip(b.cuzdan.durum())
    birim = a.kasa * a.risk / 100
    if KURGU in KARMA:
        tg.send(f"▶️ <b>Bot başladı</b> · {SURUM} · model: <b>Karma</b>\n"
                f"• <b>Eski model</b>: hacimli kutu → ChoCh → BoS → giriş; coin trendi filtresi {'kapalı' if KURGU == KARMA[0] else 'açık'}; {sum(ESKI_MODEL[2].values())} yer.\n"
                f"• <b>{ETH_AD}</b>: 12 saat ve üstü dizilimde taze kutular üst üste, yapıyı kıran güçlü hareket o kutudan başlamış (gövde 2 ATR, hacim 2 kat, işlem yönündeki pay %54) → kutuya limit emir. Stop kutuların arkasında; karşı kutuda yarısı kapanır, kutu kırılırsa stop onun arkasına geçer. {YER['kutu']} yer.\n"
                f"• <b>{fib.AD}</b>: ChoCh/BoS → bacağın 0,618'ine limit, stop dibin arkasında, kâr karşı kutuda; dipte hacim en az {fib.HACIM:g} kat. {fib.YER} ayrı yer, yalnız Demo ve kâğıt, sonucu ayrı sayılır.\n"
                f"{a.top_n} coin 5 dakikada bir, 15 dakikadan 2 haftaya bütün dilimlerde taranır. Bir coinde tek işlem. Açık işlemlerin toplam riski kasanın en çok %{min(RISK_SINIR * a.risk, RISK_SINIR):g}'i.\n📊 {ozet(islemler(), a)}")
        return b
    if KURGU in KUTUDAN:
        tg.send(f"▶️ <b>Bot başladı</b> · {SURUM} · model: <b>{KUTU_AD}</b>\n"
                f"Üst üste taze kutular (15 dakikadan 2 haftaya {len(K_DILIM)} dilim; en az 4 dilim, büyükte engulf, küçükte doji) → 15m ChoCh → kutuya limit emir → fiyat gelirse giriş. Long ve short.\n"
                + ("ETH kurgusu: dizilim 12 saat ve üstünde, yapıyı kıran hareket o kutudan başlamış ve güçlü (gövde 2 ATR, hacim 2 kat, işlem yönündeki pay %54).\n" if KURGU in ETH else "Bütün ölçekler: 2 saatten 2 haftaya.\n")
                + f"Stop kutuların arkasında, hedef karşı kutu. Karşı kutuda yarısı kapanır; kutu kırılırsa stop onun arkasına geçer, işlem sürer.\n"
                f"{a.top_n} coin, en çok {K_YER} emir ve işlem, işlem başına risk {birim * K_PAY:g} USDT. Eski model yeni işlem açmaz, açık olanlar kendi kuralıyla biter.\n📊 {ozet(islemler(), a)}")
        return b
    az = f"{birim * AZ * ZAYIF:.1f} ya da {birim * AZ * GUCLU:.1f}"
    tg.send(f"▶️ <b>Bot başladı</b> · {SURUM}\n15 dakikadan 2 haftaya {len(KUTU)} zaman diliminde hacimli kutu → kutuya dönüş → ChoCh → BoS → giriş. {a.top_n} coin 5 dakikada bir taranır, hiçbiri baştan elenmez.\n"
            f"• {KURGULAR[ANA]}: 4 saat ve üstü kutu, sakin coin; hedef {HEDEF[0]:g}R, risk {birim * AZ * ZAYIF:.1f}-{birim * IYI * GUCLU:.1f} USDT, {YER[ANA]} yer\n"
            f"• {KURGULAR[GENIS]}: stop %{100 * GENIS_STOP:.0f}, hedef %{100 * GENIS_STOP * HEDEF_GENIS[0]:.0f}, risk {birim * PAY_GENIS:g} USDT, {YER[GENIS]} yer\n"
            f"• {KURGULAR[KUCUK]}: 4 saatten küçük kutu, en sakin coinler; büyük kutunun içindeyse hedef {UZUN[0]:g}R, değilse {HEDEF[0]:g}R, risk {az} USDT, {YER[KUCUK]} yer\n"
            f"• {KURGULAR[HER]}: kalan bütün coin ve kutular; hedef {HEDEF[0]:g}R ya da {UZUN[0]:g}R, risk {az} USDT, {YER[HER]} yer\n"
            f"• {KURGULAR[KIRIK]}: ters yönde kırılan kutu, kırıldığı yönde işlem; hedef {HEDEF[0]:g}R ya da {UZUN[0]:g}R, risk {az} USDT, {YER[KIRIK]} yer\n"
            f"TP1: geniş stop dışındaki işlemlerde {TP1:g}R'de %{100 * TP1_PAY:.0f} kapanır, kalanın stopu girişe çekilir.\n"
            f"4 saat ve üstü kutuda ikinci bir yol daha var: ChoCh kutunun içinde, fiyat kutuya geri döner, sonra BoS; stop geri dönüşün dibinin ötesinde.\n"
            f"Risk işleme göre değişir: büyük kutunun içinde mi, önü açık mı, BTC aynı yönde mi, coin sakin mi. En az üçü evetse büyük, değilse küçük. "
            f"Açık işlemlerin toplam riski en çok kasanın %{b._risk_siniri() * a.risk:.0f} kadarı.\n"
            f"🧪 Ayrıca üç kol yalnız kâğıtta deneniyor, borsaya emir göndermez; özeti her gün bot sahibine gelir.\n"
            f"Geçmişte günde ortalama 5-6 işlem çıktı.\n📊 {ozet(islemler(), a)}")
    return b


def main() -> None:
    b = kur()
    while b:
        try:
            b.tur()
        except Exception:
            log.exception("Tur hatası")
        time.sleep(63 - now_ms() / 1000 % 60)


if __name__ == "__main__":
    main()
