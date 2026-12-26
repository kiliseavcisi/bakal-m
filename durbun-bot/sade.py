"""Dürbün Bot motoru: hacimli kutu → çıkış → kutuya dönüş → ChoCh → BoS → giriş → stop ChoCh mumunun dibinin altı → 8R.

Kurallar ve hata kataloğu: SADE_ALGORITMA.md (A1-A11). Çalıştırma: DurbunBot.exe / PANEL.bat / BASLAT.bat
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

import data
from bot import Telegram, csv, load_env
from guvenli_dosya import atomik_yaz, eski_tmp_temizle

SURUM = "2026-12-26e"
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
DURUM = HERE / "canli_state_sade.json"
ISLEM = HERE / "canli_islemler_sade.csv"
LOG = HERE / "canli_log_sade.txt"
log = logging.getLogger("sade")

DK15_MS, SAAT_MS, GUN_MS = 900_000, 3_600_000, 86_400_000
# A2: Binance'ten yalnız üç dilim istenir, kutu dilimlerinin hepsi bunlardan toplanır (katalog 78): {temel: (kaç mum, dilimler)}
TEMEL = {"15m": (320, ("45m", "90m")),
         "1h": (2000, ("1h", "2h", "3h", "4h", "5h", "6h", "8h", "9h", "10h", "12h", "16h", "18h", "36h")),
         "1d": (720, ("1d", "2d", "3d", "4d", "5d", "6d", "1w", "10d", "2w"))}
KUTU = {tf: ("durbun", "nal") if data.INTERVAL_MS[tf] < GUN_MS else ("durbun", "nal", "engulf", "doji+engulf")
        for _, dilimler in TEMEL.values() for tf in dilimler}
KAYMA = {"3d": GUN_MS, "1w": 4 * GUN_MS, "2w": 4 * GUN_MS}      # başlangıç günü: 3d Binance'inkiyle aynı, haftalıklar pazartesi
KISA = {"45m": 45 * 60_000}      # A4: ChoCh ve BoS'u 1h yerine kendi diliminde aranan kutu
AD = {"durbun": "dürbün", "nal": "at nalı", "engulf": "engulf", "doji+engulf": "doji+engulf", "doji": "doji"}
UST_MUM = 50             # üst dilimden kaç mum istenir (16 mumluk ömür + 20 mumluk hacim ortalaması + 4)
HACIM = 1.5              # A3: son iki mumun büyüğü / önceki 20 mum ortalaması
OMUR = 16                # A4: kutu kaç üst mum yaşar
PIVOT, ONCE, UZAK = 9, 60, 3     # belirgin tepe: 9 sol 9 sağ mum; kutudan en çok 60 mum önceki tepe sayılır; en çok 3 kutu boyu uzaklaşma
NEFES, STOP_AZ, STOP_COK = 1.0, 0.003, 0.15      # A5: ChoCh mumunun dibinden kaç ATR öte; en yakın ve en uzak stop
OYNAK_SAAT, OYNAK_AZ, SAKIN = 168, 100, 0.5
YER = 5                  # aynı anda en çok işlem
KACTI = 0.25             # fiyat BoS kapanışından bu kadar R uzaklaştıysa girilmez
HEDEF, GUN = 8.0, 14     # tek hedef (R), en uzun süre
MASRAF, FONLAMA = 0.0015, 0.0003      # gidiş-dönüş komisyon ve kayma; long'da günlük
BORSA_PAY, BORSA_DK = 0.003, 15       # B4: borsa emri fiyatın en çok bu kadar ötesine yazılır, bu kadar dakika bekler
ESKI_GUN = 20            # önceki kuraldan kalan açık işlemlerin süresi
ELENEN_GUN = 7           # "neden almadık" listesi kaç gün geriye gider
VERISIZ_TUR = 3 * 1440   # bu kadar dakikalık turda hiç veri gelmeyen kayıt silinir
DENEME = 15              # verisi gelmeyen coin aynı saat içinde kaç kez (dakikada bir) yeniden denenir
EMIR, ACIK = "geri_test_bekleniyor", "pozisyonda"    # panel, web ve cüzdan bu adları bekler
GIRIS = {"kutu": "Kutu + ChoCh + BoS"}
KURGU = "kutu_5"         # kural değişince değişir: eski sonuç yenisiyle toplanmaz (katalog 24)
ALANLAR = ["sembol", "yon", "giris_zamani", "giris", "stop", "hedef", "risk_yuzde", "sonuc", "r", "cikis_zamani",
           "periyot", "formasyon", "tip", "key", "kurgu"]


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


def dilim(c, tf: str, an: int, n: int = UST_MUM) -> list:
    """Temel mumlardan tf'nin kapanmış son n mumu. Baştaki yarım grup, bir grup fazlası alınarak dışarıda kalır."""
    kat = data.INTERVAL_MS[tf] // data.INTERVAL_MS[temel_dilim(tf)]
    return birlestir(c[-(n + 2) * kat:], tf, an)[-n:]


def temel_mumlar(sym: str, t: str, an: int, n: int = 0) -> list:
    """Üç temel dilimden biri; beklenen son mum gelmemişse hata (coin yeniden denenir)."""
    adim = data.INTERVAL_MS[t]
    son = an // KISA["45m"] * KISA["45m"] if t == "15m" else an // adim * adim      # 15m yalnız 45 dakikada bir istenir
    c = data.fetch_artimli(sym, t, max(n, TEMEL[t][0]), taze=son)
    if c and c[-1].time + adim < son:
        raise RuntimeError(f"{t} mumu bayat")
    return c


def hacim_orani(c, i: int) -> float:
    """A3: formasyonun son iki mumundan büyüğü / önceki 20 mumun ortalaması; 8 mumdan azı varsa 0."""
    once = [x.volume for x in c[max(0, i - 20):i]]
    o = sum(once) / len(once) if len(once) >= 8 else 0.0
    return max(c[i].volume, c[i - 1].volume) / o if o > 0 else 0.0


def izle(yon: int, lo: float, hi: float, ta: int, son: int, m, t: list, adim: int = SAAT_MS) -> tuple:
    """A4: kırılım mumlarında (1h, KISA kutuda 45m) kutunun durumu → (aşama, mum, dip). Aşama: cikis, donus, choch, bos (bekleniyor), giris (BoS bu
    mumda), bitti. dip: ChoCh mumunun dibi. `t`: mumların açılış zamanları. Short'ta fiyatlar eksiyle çarpılır, long gibi çözülür."""
    A, U = (lo, hi) if yon > 0 else (-hi, -lo)
    H, L, C = ([x.high for x in m], [x.low for x in m], [x.close for x in m]) if yon > 0 else \
        ([-x.low for x in m], [-x.high for x in m], [-x.close for x in m])
    j0 = bisect_left(t, ta)
    a = max(0, j0 - ONCE)
    tepe, asama, dip = float("inf"), "cikis", float("inf")
    for j in range(a, len(m)):
        if t[j] + adim > son:
            return "bitti", j, dip
        k = j - PIVOT
        if k - PIVOT >= a and H[k] >= max(H[k - PIVOT:k]) and H[k] > max(H[k + 1:j + 1]):
            tepe = H[k]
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
        if C[j] > tepe:
            if asama == "bos":
                return "giris", j, dip * yon
            asama, tepe, dip = "bos", float("inf"), L[j]       # ChoCh; BoS için yeni bir belirgin tepe gerekir
    return asama, len(m) - 1, dip * yon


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
    """A2-A3: `an`da ömrü sürmekte olan hacimli kutular: [(formasyon, hacim oranı, bitiş anı)]."""
    ms = data.INTERVAL_MS[tf]
    return [(f, h, c[f[0]].time + ms) for f in kutular(c, KUTU[tf])
            if an <= c[f[0]].time + (OMUR + 1) * ms and (h := hacim_orani(c, f[0])) > HACIM]


def kurulumlar(canli: dict, saatlik, kisa=()) -> tuple[list, list]:
    """A4-A5: canli {dilim: canli_kutular} → (şu anda kapanan mumda BoS olanlar, aşaması ilerleyen kutular). `kisa`: 45m mumlar.
    Aynı yönde birden çok kutu aynı anda BoS verirse en hacimlisi kalır. İki kırılım diliminden yalnız son kapananın BoS'u
    yenidir; ötekininki önceki taramada görülmüştür (katalog 80)."""
    yol = {adim: (m, [x.time for x in m]) for adim, m in ((SAAT_MS, saatlik), (KISA["45m"], kisa))}
    simdi = max((t[-1] + adim for adim, (_, t) in yol.items() if t), default=0)
    giris, bekleyen = {}, []
    for tf, liste in canli.items():
        adim = KISA.get(tf, SAAT_MS)
        m, t = yol[adim]
        for (_, ad, y, lo, hi), h, ta in liste:
            asama, j, dip = izle(y, lo, hi, ta, ta + OMUR * data.INTERVAL_MS[tf], m, t, adim)
            if asama == "giris" and t[j] + adim == simdi:
                g = m[j].close
                k = {"tf": tf, "ad": ad, "yon": y, "alt": lo, "ust": hi, "ta": ta, "hacim": h, "t": simdi, "dip": dip,
                     "giris": g, "stop": stop_yeri(g, dip, NEFES * atr(m, j), y)}
                if y not in giris or h > giris[y]["hacim"]:
                    giris[y] = k
            elif asama in ("choch", "bos"):
                bekleyen.append([tf, ad, y, lo, hi, round(h, 1), asama])
    return list(giris.values()), bekleyen


def tarama_ani(simdi: int) -> int:
    """Son tarama anı: 1h ya da 45m mumun kapandığı en yakın geçmiş an (katalog 79)."""
    an = simdi // DK15_MS * DK15_MS
    while an % SAAT_MS and an % KISA["45m"]:
        an -= DK15_MS
    return an


# --- A10
def ilerlet(s: dict, m, adim: int) -> list[tuple]:
    """Açık işlemi kapanmış mumlarla ilerlet. Dönen olaylar: ("tp", n), ("bitti",). Birden çok hedef yalnız önceki
    kuraldan kalan işlemlerde olur."""
    out, y, ex = [], 1 if s["direction"] == "UP" else -1, s["extra"]
    e, risk, tps = s["H"], abs(s["H"] - s["stop"]), ex["tps_r"]
    for x in m:
        if x.time < s["son"]:
            continue
        s["son"] = x.time + adim
        kotu, iyi = (x.low, x.high) if y > 0 else (x.high, x.low)
        if y * (kotu - s["stop"]) <= 0:                       # aynı mumda önce stop
            _bitir(s, s["stop"], x.time + adim, "STOP" if not ex["tp_n"] else f"TP{ex['tp_n']}+STOP")
            return out + [("bitti",)]
        while ex["tp_n"] < len(tps) and y * (iyi - e) >= tps[ex["tp_n"]] * risk:
            ex["tp_n"] += 1
            out.append(("tp", ex["tp_n"]))
        if ex["tp_n"] == len(tps):
            _bitir(s, e + y * tps[-1] * risk, x.time + adim, "HEDEF")
            return out + [("bitti",)]
        if x.time + adim >= s["entry_time"] + ex.get("gun", ESKI_GUN) * GUN_MS:
            _bitir(s, x.close, x.time + adim, "SÜRE")
            return out + [("bitti",)]
    return out


def _bitir(s: dict, fiyat: float, t: int, sonuc: str) -> None:
    y, e, tps, n = 1 if s["direction"] == "UP" else -1, s["H"], s["extra"]["tps_r"], s["extra"]["tp_n"]
    risk, kalan = abs(e - s["stop"]), 1 - n / len(tps)
    masraf = MASRAF + (FONLAMA * (t - s["entry_time"]) / GUN_MS if y > 0 else 0.0)
    s["r"] = round(sum(tps[:n]) / len(tps) + kalan * y * (fiyat - e) / risk - masraf * e / risk, 4)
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
        self.kasa = _sayi("KASA", 0, 0, 1e9)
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
    try:
        st = json.loads(DURUM.read_text(encoding="utf-8"))
        if not isinstance(st, dict) or not isinstance(st.get("setups"), dict):
            raise ValueError("beklenmeyen içerik")
        return {**bos, **st}, ""
    except FileNotFoundError:
        return bos, ""
    except (ValueError, OSError) as e:
        yedek = DURUM.with_name(f"canli_state_sade_bozuk_{int(time.time())}.json")
        try:
            os.replace(DURUM, yedek)
        except OSError:
            pass
        return bos, f"⚠️ Durum dosyası okunamadı ({type(e).__name__}), {yedek.name} adıyla saklandı ve boş başlandı."


def islemler() -> list[dict]:
    try:
        with open(ISLEM, encoding="utf-8") as f:
            return list(csvmod.DictReader(f))
    except OSError:
        return []


def sonuc_arsivle() -> str:
    """Katalog 24: önceki kuralın sonuçlarını kenara al, sayaç sıfırdan başlasın."""
    try:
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


def ozet(rows: list[dict]) -> str:
    r = [float(q["r"]) for q in rows]
    return f"{len(r)} işlem kapandı, kârda %{100 * sum(v > 0 for v in r) / len(r):.0f}, toplam {sum(r):+.2f}R" if r else "Henüz kapanan işlem yok"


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
        self.cuzdan = self.web = None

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
                yeni = [s for s in data.binance_universe("USDT", self.a.top_n) if not s[:-4].endswith("USD")]   # dolar coinleri
                self.semboller = yeni or self.semboller
                self.adim = data.binance_ticks() or self.adim
                self.sembol_t = time.time()
                self.st["coinler"] = self.semboller      # panel "bu coin taranmıyor" diyebilsin
            except Exception as e:  # noqa: BLE001
                log.warning("Coin listesi alınamadı, eski liste kullanılıyor (%d coin): %s", len(self.semboller), e)
        return self.semboller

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
        """1h ya da 45m mum kapanınca. Verisi gelmeyen coin bir sonraki taramaya kadar dakikada bir yeniden denenir."""
        an = tarama_ani(now_ms())
        if an == self.tarama_an and (not self.kalan or self.deneme >= DENEME):
            return
        liste = self.coinler()
        if not liste:
            self._uyar("⚠️ Binance'ten coin listesi alınamıyor, tarama yapılamıyor. İnternet ya da Binance erişimini kontrol et.")
            return
        if an != self.tarama_an:
            self.tarama_an, self.kalan, self.deneme, self.oynak, self.st["izlenen"] = an, list(liste), 0, {}, []
        ilk, tekrar, aday = self.deneme == 0, [], []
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
                        canli, saatlik, kisa = v
                        o = oynaklik(saatlik)
                        if o is not None:
                            self.oynak[sym] = o
                        giris, bekleyen = kurulumlar(canli, saatlik, kisa)
                        aday += [(sym, k) for k in giris]
                        self.st["izlenen"] = [x for x in self.st["izlenen"] if x[0] != sym] + [[sym, *x] for x in bekleyen]
                    except Exception as e:  # noqa: BLE001
                        tekrar.append(sym)
                        log.debug("%s taranamadı: %s", sym, e)
                if self.cuzdan:      # uzun taramada dolan borsa emri korumasız beklemesin
                    self.cuzdan.tick(self.st["setups"])
            hata, acilan = len(tekrar), 0
            for sym, k in sorted(aday, key=lambda x: -x[1]["hacim"]):    # A8: en hacimli kutu önce
                sonuc = self._aday(sym, k)
                acilan += sonuc == "acildi"
                if sonuc == "veri" and sym not in tekrar:
                    tekrar.append(sym)
        except data.HizSiniri as e:
            log.warning("Tarama kesildi: %s", e)
            return   # sınır kalkınca aynı coinler yeniden taranır
        self.kalan, self.deneme = tekrar, self.deneme + 1
        if ilk or acilan:
            log.info("Tarama bitti: %d coin, %d hata, %d kutu ChoCh/BoS bekliyor, %d aday, %d işlem açıldı · %s",
                     len(liste), hata, len(self.st["izlenen"]), len(aday), acilan, self.sayim())
        if hata > 0.2 * len(liste):
            self._uyar(f"⚠️ Taramada {hata}/{len(liste)} coinin verisi alınamadı, dakikada bir yeniden deneniyor. İnternet ya da Binance erişimini kontrol et.")

    def _uyar(self, metin: str) -> None:
        """Aynı sorun için saatte en çok bir mesaj."""
        if time.time() - self.uyari_t > 3600:
            self.uyari_t = time.time()
            self.tg.send_sahip(metin)

    @staticmethod
    def _mumlar(sym: str, an: int) -> tuple:
        """({dilim: canlı kutular}, 1h mumlar, 45m mumlar). Uzun kutular önce bulunur:
        1h geçmişi en eskisine yetecek kadar, tek seferde istenir."""
        kutu = lambda t, c: {tf: canli_kutular(dilim(c, tf, an), tf, an) for tf in TEMEL[t][1]}      # noqa: E731
        canli = kutu("1d", temel_mumlar(sym, "1d", an))
        gerek = max([0] + [(an - ta) // SAAT_MS + ONCE + 2 for x in canli.values() for _, _, ta in x])
        m = temel_mumlar(sym, "1h", an, next(x for x in (2000, 3000, 4000, 6000) if gerek <= x))
        if not m:
            raise RuntimeError("1h mumu gelmedi")
        k = temel_mumlar(sym, "15m", an)
        canli |= kutu("1h", m) | kutu("15m", k)
        m = m[:bisect_right(m, an - SAAT_MS, key=lambda x: x.time)]      # tarama uzarken kapanan mum sonraki taramanındır
        return canli, m, birlestir(k, "45m", an)

    def _aday(self, sym: str, k: dict) -> str:
        """BoS veren kutu: "acildi", "elendi" ya da "veri" (eksik veri: kaybolmaz, yeniden denenir)."""
        key = f"{sym}|{k['tf']}|{k['ad']}|{k['yon']}|{k['t']}"
        if key in self.st["gorulen"]:
            return "elendi"
        try:
            neden = self.ele(sym, k) or self._yer(sym, k)
        except data.HizSiniri:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("%s adayının verisi eksik, yeniden denenecek: %s", sym, e)
            return "veri"
        self.st["gorulen"][key] = now_ms()
        if neden:
            self.st["elenen"].append([k["t"], sym, k["tf"], k["ad"], k["yon"], "kutu", neden])
            log.info("ELENDİ %s: %s", key, neden)
            return "elendi"
        self._ac(key, sym, k)
        return "acildi"

    def ele(self, sym: str, k: dict) -> str:
        """A5-A7: geçtiyse "", geçmediyse nedeni. Veri eksikse hata yükseltir."""
        if k["stop"] is None:
            return "ChoCh mumunun dibi BoS'tan önce kırılmış" if k["yon"] * (k["giris"] - k["dip"]) <= 0 else \
                "stop çok yakın ya da çok uzak (%0,3-15 dışında)"
        c, adim = data.fetch_artimli(sym, "4h", 1000), data.INTERVAL_MS["4h"]
        u = ema_uzaklik(c, k["t"], adim, 200, 200)
        if u is None and c and len(c) < 200 and k["t"] - c[-1].time < 2 * adim:
            return "coin çok yeni (4h EMA200 için 200 mum yok)"
        if u is None:
            raise RuntimeError("4h trend hesaplanamadı")
        if not k["yon"] * u > 0:
            return f"coin trendi ters (4h EMA200), %{100 * k['yon'] * u:+.1f}"
        if len(self.oynak) < 0.5 * len(self.semboller):
            raise RuntimeError(f"oynaklık yalnız {len(self.oynak)} coinde ölçüldü")
        if sym not in self.oynak:
            return "coin çok yeni, oynaklığı ölçülemiyor"
        s = sira(self.oynak, sym)
        if s > SAKIN:
            return f"coin sakin değil (oynaklık sırası %{100 * s:.0f}, en çok %{100 * SAKIN:.0f})"
        k["olcu"] = [f"kutu hacmi {k['hacim']:.1f}x", f"coin 4h EMA200 %{100 * k['yon'] * u:+.1f}", f"oynaklık sırası %{100 * s:.0f}"]   # katalog 47
        return ""

    def _yer(self, sym: str, k: dict) -> str:
        """A8-A9: yer var mı, fiyat kaçtı mı. Kayıt mum kapanışına değil, o anki gerçek fiyata yazılır."""
        if any(r["symbol"] == sym for r in self.st["setups"].values()):
            return "bu coinde zaten açık işlem var"
        if sum(r.get("kurgu") == KURGU for r in self.st["setups"].values()) >= YER:
            return f"yer yok ({YER} işlem açık)"
        f = data.son_fiyat(sym)
        if not abs(f - k["giris"]) <= KACTI * abs(k["giris"] - k["stop"]):
            return f"fiyat kapanıştan uzaklaştı ({self.f(sym, f)})"
        k["giris"], k["giris_t"] = f, now_ms() // 60_000 * 60_000
        return ""

    def _ac(self, key: str, sym: str, k: dict) -> None:
        e, y = k["giris"], k["yon"]
        risk = abs(e - k["stop"])
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": ACIK, "H": e, "stop": k["stop"], "entry": e, "entry_time": k["giris_t"],
             "exit_time": 0, "r": 0.0, "son": k["giris_t"],
             "extra": {"tetik": k["t"], "biter": k["giris_t"] + BORSA_DK * 60_000, "gun": GUN, "tps_r": [HEDEF],
                       "tps": [max(e + y * HEDEF * risk, 0.01 * e)], "tp_n": 0, "borsa_fiyat": e + y * min(BORSA_PAY * e, 0.1 * risk)}}
        rec = {"symbol": sym, "htf": k["tf"], "formasyon": k["ad"], "tur": "sade", "kurgu": KURGU, "tip": "kutu",
               "kutu": [k["alt"], k["ust"]], "form_t": k["ta"] - data.INTERVAL_MS[k["tf"]], "olcu": k.get("olcu") or [], "setup": s}
        self.st["setups"][key] = rec
        log.info("GİRİŞ %s", key)
        if self.cuzdan:
            self.cuzdan.niyet(key, rec)   # açılışta "emir gitti mi?" diye bu kimlikle sorulur
        self.kaydet()                # borsaya emir gitmeden önce: kapanırsa ikinci emir verilmesin (katalog 30)
        if self.cuzdan:
            self.cuzdan.emir_ver(key, rec, _S(s))
            self.kaydet()
        self._mesaj_giris(rec)

    def eski_emirleri_sil(self) -> int:
        """Katalog 24: önceki kuralın dolmamış emirleri. Dolmuş olanlar sonuna kadar izlenir, sayılmaz."""
        eski = [(k, r) for k, r in self.st["setups"].items() if r["setup"]["stage"] == EMIR]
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
            if acik < 60_000:
                continue
            tf = "1m" if acik < 900 * 60_000 else "15m"      # uzun ara: 15m mumlar (katalog 7, 58)
            adim = data.INTERVAL_MS[tf]
            try:
                s["son"] = once // adim * adim
                olay = ilerlet(s, data.fetch_beri(sym, tf, s["son"]), adim)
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
        if o[0] == "tp" and o[1] < len(s["extra"]["tps_r"]):
            self.tg.send(f"🎉 {bas} · TP{o[1]} alındı ({s['extra']['tps_r'][o[1] - 1]:g}R)")
        elif o[0] == "bitti":
            del self.st["setups"][key]
            if s["sonuc"] == "SÜRE":
                self._borsa_kapat(key, s)
            eski = rec.get("kurgu") != KURGU
            if not eski:
                self._kaydet(key, rec)
                self.kaydet()        # kapanırsa aynı sonuç ikinci kez yazılmasın
            self.tg.send(f"{'✅' if s['r'] > 0 else '❌'} {bas} · {s['sonuc']} · <b>{s['r']:+.2f}R</b>{' (eski kural, sayılmadı)' if eski else ''}\n📊 {ozet(islemler())}")

    def _kaydet(self, key: str, rec: dict) -> None:
        s = rec["setup"]
        if any(r.get("key") == key for r in islemler()):      # katalog 44
            return
        yeni = not ISLEM.exists()
        satir = [rec["symbol"], s["direction"], self.a.saat(s["entry_time"]), s["H"], s["stop"], s["extra"]["tps"][-1],
                 round(100 * abs(s["H"] - s["stop"]) / s["H"], 2), s["sonuc"], s["r"], self.a.saat(s["exit_time"]),
                 rec["htf"], rec["formasyon"], rec["tip"], key, rec["kurgu"]]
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

    def _mesaj_giris(self, rec: dict) -> None:
        s, sym = rec["setup"], rec["symbol"]
        y = 1 if s["direction"] == "UP" else -1
        r = abs(s["H"] - s["stop"]) / s["H"]
        kir = rec["htf"] if rec["htf"] in KISA else "1h"
        yazi = (f"📝 <b>{sym}</b> {'🟢 LONG' if y > 0 else '🔴 SHORT'}\n"
                f"{rec['htf']} {AD[rec['formasyon']]} kutusu → dönüş → {kir} ChoCh → {kir} BoS\n"
                f"Giriş (piyasadan): <code>{self.f(sym, s['H'])}</code>\n"
                f"Stop ({kir} son {'dibin altı' if y > 0 else 'tepenin üstü'}): <code>{self.f(sym, s['stop'])}</code> (%{100 * r:.1f})\n"
                f"Hedef ({HEDEF:g}R, hepsi): <code>{self.f(sym, s['extra']['tps'][0])}</code>\n"
                f"En geç {self.a.saat(s['entry_time'] + GUN * GUN_MS)} kapanır, stop taşınmaz"
                + (f"\n<i>Neden (yüzdeler işlem yönünde): {' · '.join(rec['olcu'])}</i>" if rec.get("olcu") else ""))
        if self.a.kasa > 0 and not (self.cuzdan and self.cuzdan.acik):   # borsadaki adedi cüzdan yazar
            yazi += f"\nKasa {self.a.kasa:g} USDT, risk %{self.a.risk:g}: {self.a.kasa * self.a.risk / 100 / r:,.0f} USDT pozisyon"
        png = None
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
        return f"{len(self.st['setups'])} açık işlem"

    def gunluk(self) -> None:
        bugun = datetime.fromtimestamp(now_ms() / 1000, self.a.tz).date().isoformat()
        once, self.st["gun"] = self.st.get("gun"), bugun
        if once in (None, bugun):
            return
        g = datetime.fromisoformat(once).strftime("%d.%m.%Y")
        rows = islemler()
        dun = [r for r in rows if r["cikis_zamani"].startswith(g)]
        self.tg.send(f"🗓 <b>Günlük özet {g[:5]}</b>\n" + ("".join(
            f"{r['sembol']} {'LONG' if r['yon'] == 'UP' else 'SHORT'}: {r['sonuc']} {float(r['r']):+.2f}R\n"
            for r in dun) or "Kapanan işlem yok\n") + f"{self.sayim()} · ChoCh/BoS bekleyen kutu {len(self.st.get('izlenen') or [])} · "
                     f"elenen {self._elenen(once)}\n📊 {ozet(rows)}")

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
        self._saat()
        self._kimlik()
        self._ara()
        self.tg.sahip_kuyrugu()
        self.tg.dinle(os.getenv("ABONE_SIFRE", "").strip())
        self.takip()
        self.tara()
        if self.cuzdan:
            self.cuzdan.tick(self.st["setups"])
        self.gunluk()
        eski = now_ms() - 2 * GUN_MS          # sinyal zaten bir saatte bayatlar
        self.st["gorulen"] = {k: t for k, t in self.st["gorulen"].items() if t > eski}
        self.st["elenen"] = [e for e in self.st["elenen"] if e[0] > now_ms() - ELENEN_GUN * GUN_MS]
        self.kaydet()
        if self.web:
            self.web.gonder(self.st, SURUM)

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


def main() -> None:
    load_env()
    from logging.handlers import RotatingFileHandler
    yazicilar = [logging.StreamHandler(), RotatingFileHandler(LOG, maxBytes=5_000_000, backupCount=2, encoding="utf-8")]
    for h in yazicilar:
        h.setFormatter(TokenGizle("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), handlers=yazicilar)
    if "--rapor" in sys.argv:
        print(ozet(islemler()))
        return
    token, chats = os.getenv("TELEGRAM_BOT_TOKEN"), csv("TELEGRAM_CHAT_ID")
    if not token or not chats:
        sys.exit("Telegram token ve chat ID eksik (panel → Ayarlar).")
    if not tek_bot():
        sys.exit("Bu klasörde bot zaten çalışıyor. Önce diğer pencereyi kapat.")
    eski_tmp_temizle(HERE, DURUM.name)
    yasak = data.yasak_dosyasi(HERE / "canli_yasak.json")
    uyku_engelle()
    a, tg = Ayar(), Telegram(token, chats)
    st, uyari = durum_oku()
    uyari = "\n".join(x for x in (uyari, sonuc_arsivle()) if x)
    if uyari:
        tg.send_sahip(uyari)
    if yasak:
        tg.send_sahip(f"⏳ Binance bu bilgisayarı {yasak / 60:.0f} dakika daha bekletiyor. Bot süre bitince kendiliğinden başlar.")
    b = Bot(a, tg, st)
    import cuzdan
    import web_yayin
    b.cuzdan, b.web = cuzdan.Uygulayici(tg, st), web_yayin.Yayinci()
    if st.get("borsa") is not None and not st.get("eski_soruldu"):
        st["eski_soruldu"] = True
        e = eski_pozisyonlar()
        if e:
            tg.send_sahip(f"ℹ️ Eski sürümün borsada takip ettiği coinler: {e}. Yeni bot bunlara dokunmaz, Binance'ten kontrol et.")
    n = b.eski_emirleri_sil()
    if n:
        tg.send_sahip(f"ℹ️ Kural değişti: önceki kuralın dolmamış {n} emri silindi.")
    tg.tanitim_ayarla()
    tg.send_sahip(b.cuzdan.durum())
    tg.send(f"▶️ <b>Bot başladı</b> · {SURUM}\n45 dakikadan 2 haftaya hacimli kutu (24 zaman dilimi) → kutuya dönüş → ChoCh → BoS → giriş\n"
            f"Stop son dibin altı, tek hedef {HEDEF:g}R, en uzun {GUN} gün, aynı anda en çok {YER} işlem\n"
            f"{a.top_n} coin taranır. Ortalama iki üç günde bir işlem çıkar.\n📊 {ozet(islemler())}")
    while True:
        try:
            b.tur()
        except Exception:
            log.exception("Tur hatası")
        time.sleep(63 - now_ms() / 1000 % 60)


if __name__ == "__main__":
    main()
