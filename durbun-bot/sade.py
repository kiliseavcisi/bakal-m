"""Dürbün Bot motoru: yön → kutu → kırılım → kutuya dönüş → giriş → stop → 3 TP.

Kurallar ve hata kataloğu: SADE_ALGORITMA.md (A1-A10). Çalıştırma: DurbunBot.exe / PANEL.bat / BASLAT.bat
"""
from __future__ import annotations

import csv as csvmod
import itertools
import json
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import data
from bot import Telegram, csv, load_env
from guvenli_dosya import atomik_yaz, eski_tmp_temizle

SURUM = "2026-12-25c"
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
DURUM = HERE / "canli_state_sade.json"
ISLEM = HERE / "canli_islemler_sade.csv"
LOG = HERE / "canli_log_sade.txt"
log = logging.getLogger("sade")

ALT = {"1h": "15m", "4h": "15m", "6h": "1h", "12h": "1h", "1d": "1h", "1w": "4h"}   # üst dilim → kırılım dilimi
AD = {"durbun": "dürbün", "nal": "at nalı", "doji": "doji"}
KAP = 6                  # kırılım formasyondan sonra en çok kaç üst mum beklenir
SAAT_MS = 3_600_000
EMIR_MUM = 10            # limit emir / kapanış onayı kaç üst mum beklenir
ELENEN_GUN = 7           # "neden almadık" listesi kaç gün geriye gider (günde ~700 kurulum)
GUN = 20                 # işlem en uzun kaç gün açık kalır
VERISIZ_TUR = 3 * 1440    # bu kadar dakikalık turda hiç veri gelmeyen kayıt silinir
GEC_MS = 15 * 60_000     # sinyal en çok bu kadar eski olabilir
STOP_PAY, STOP_AZ = 0.005, 0.02              # giriş 1: formasyon ucunun ötesi, en az
NEFES, STOP_AZ2 = 0.5, 0.01                  # giriş 2: iğnenin ötesi (alt dilim ATR14 katı), en az
STOP_COK = 0.12
KACTI = 0.25             # giriş 2: fiyat kapanıştan bu kadar R uzaklaştıysa girilmez
DOLUM_PAY = 0.0005       # fiyat kenarı %0.05 geçince dolmuş sayılır
KOMISYON = 0.001         # gidiş-dönüş
MAX_KAYIT = 20           # giriş türü başına emir + açık işlem
HACIM = 1.5              # eleme: kutu ve kırılım hacmi / önceki 20 mum ortalaması
UZAK_4H, UZAK_1D, ISI = 0.04, 0.20, 0.22
EMIR, ACIK = "geri_test_bekleniyor", "pozisyonda"    # panel, web ve cüzdan bu adları bekler
GIRIS = {"kenar": "Kutuya değince", "kapanis": "Mum kapanışı", "grup": "Grup kurgusu"}   # A6a, A6b, A6c
ALANLAR = ["sembol", "yon", "giris_zamani", "giris", "stop", "hedef", "risk_yuzde", "sonuc", "r", "cikis_zamani",
           "periyot", "formasyon", "tip", "key", "borsa", "kurgu"]   # borsa=1: cüzdan yerine sığan işlem
KURGU = "yol_1"          # kural değişince değişir: eski sonuçlar yenisiyle toplanmaz (katalog 24)


def now_ms() -> int:
    return int(time.time() * 1000)


# ---------------------------------------------------------------- saf kurallar (ağ yok)
def formasyonlar(c) -> list[tuple]:
    """A2: [(son mum indisi, ad, yön(+1/-1/0), alt, üst)]. Doji yönsüzdür, yönü kırılım verir."""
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
        x = c[i]
        if x.high > x.low and x.body_top - x.body_bottom <= 0.1 * (x.high - x.low):
            out.append((i, "doji", 0, x.low, x.high))
    return out


def kirilim(f: tuple, c, alt, ust_ms: int, alt_ms: int):
    """A3: formasyondan sonra kutunun dışındaki ilk alt dilim kapanışı → (yön, mum indisi, an) ya da None."""
    i, _, yon, lo, hi = f
    ta = c[i].time + ust_ms
    bas = ta if yon == 0 else ta - ust_ms
    for j, x in enumerate(alt):
        if x.time < bas:
            continue
        if x.time > bas + KAP * ust_ms:
            return None
        an = x.time + alt_ms
        y = 1 if x.close > hi and yon >= 0 else -1 if x.close < lo and yon <= 0 else 0
        if y:
            return y, j, max(an, ta)
        if an > ta and ((yon > 0 and x.close < lo) or (yon < 0 and x.close > hi)):
            return None                                     # ters taraftan kapandı: kutu bitti
    return None


def kapanis(f: tuple, c, y: int, an: int, ust_ms: int):
    """A6b: kırılımdan sonra kutuya iğne atıp kutunun dışında kapanan ilk üst mum → (indis, iğne) ya da None."""
    _, _, _, lo, hi = f
    yakin, uzak = (hi, lo) if y > 0 else (lo, hi)
    igne = None
    for j, x in enumerate(c):
        if x.time < an:
            continue
        if x.time + ust_ms > an + EMIR_MUM * ust_ms or y * (x.close - uzak) < 0:
            return None
        uc = x.low if y > 0 else x.high
        igne = uc if igne is None or y * (uc - igne) < 0 else igne
        if y * (igne - yakin) <= 0 and y * (x.close - yakin) > 0:
            return j, igne
    return None


def donus_kirilimi(f: tuple, c, alt, ust_ms: int, alt_ms: int) -> list[tuple]:
    """A6c: kutudan çıkış → kutuya dönüş → son küçük tepenin (short'ta dibin) ötesinde kapanış: [(yön, alt mum indisi, iğne)]."""
    i, _, yon, lo, hi = f
    ta = c[i].time + ust_ms
    x = [m for m in enumerate(alt) if ta <= m[1].time <= ta + (KAP + EMIR_MUM) * ust_ms]
    cik = next((n for n, (_, m) in enumerate(x) if not lo <= m.close <= hi), None)
    if cik is None:
        return []
    y = 1 if x[cik][1].close > hi else -1
    if yon and y != yon:
        return []
    yakin, uzak = (hi, lo) if y > 0 else (lo, hi)
    igne = tepe = ilk = None
    for j, m in x[cik + 1:]:
        if y * (m.close - uzak) < 0:
            break
        uc = m.low if y > 0 else m.high
        if y * (uc - yakin) <= 0:
            ilk = j if ilk is None else ilk
            igne = uc if igne is None or y * (uc - igne) < 0 else igne
        if ilk is None:
            continue
        if j - 4 >= max(0, ilk - 8):
            a, b, t, d, e = (y * (q.high if y > 0 else q.low) for q in alt[j - 4:j + 1])
            if t >= max(a, b) and t > max(d, e):
                tepe = t if t > y * uzak else None
        if tepe is not None and y * m.close > tepe:
            return [(y, j, igne)]
    return []


def atr(alt, j: int, n: int = 14) -> float:
    r = [max(x.high, p.close) - min(x.low, p.close) for p, x in itertools.pairwise(alt[max(0, j - n):j + 1])]
    return sum(r) / len(r) if r else 0.0


def stop_yeri(giris: float, uc: float, pay: float, en_az: float, y: int):
    """Uç noktanın pay kadar ötesi, en az en_az, en çok STOP_COK uzakta; olmuyorsa None."""
    if giris <= 0:
        return None
    risk = max(y * (giris - uc) + pay, en_az * giris)
    return None if risk > STOP_COK * giris else giris - y * risk


def _oran(x: float, once: list) -> float:
    o = sum(once) / len(once) if once else 0.0
    return x / o if o > 0 else 0.0


def hacimler(f: tuple, c, alt, j: int) -> tuple[float, float]:
    """A7: (kutu hacmi, kırılım hacmi) / önceki 20 mum ortalaması. Yeterli mum yoksa 0 (elemeden geçmez)."""
    i, ad = f[0], f[1]
    v = [x.volume for x in c]
    if ad == "doji":
        kutu = _oran(v[i], v[i - 20:i]) if i >= 20 else 0.0
    else:
        kutu = _oran(sum(v[i - 3:i + 1]) / 4, v[i - 23:i - 3]) if i >= 23 else 0.0
    return kutu, _oran(alt[j].volume, [x.volume for x in alt[j - 20:j]]) if j >= 20 else 0.0


def sinyaller(c, alt, ust_ms: int, alt_ms: int, simdi: int) -> list[dict]:
    """A2-A6: son GEC_MS içinde doğmuş girişler (üç tür). "neden" doluysa giriş yok, sebebi odur."""
    c = [x for x in c if x.time + ust_ms <= simdi]
    alt = [x for x in alt if x.time + alt_ms <= simdi]
    out = []
    if not alt:
        return out
    taze = lambda t: 0 <= simdi - t < GEC_MS                                   # noqa: E731
    for f in formasyonlar(c):
        i, ad, _, lo, hi = f
        if c[i].time + (KAP + EMIR_MUM + 3) * ust_ms < simdi:
            continue
        bul = []
        for y, j, igne in donus_kirilimi(f, c, alt, ust_ms, alt_ms):
            if taze(t := alt[j].time + alt_ms):
                giris = alt[j].close
                bul.append(("grup", y, j, giris, stop_yeri(giris, igne, NEFES * atr(alt, j), STOP_AZ2, y), t, ""))
        k = kirilim(f, c, alt, ust_ms, alt_ms) if ust_ms > SAAT_MS else None       # 1h kutu yalnız grup kurgusunda
        y, j, an = k or (0, 0, 0)
        if not k:
            pass
        elif taze(an):
            giris, w = (hi if y > 0 else lo), c[i - 3:i + 1]
            uc = min(x.low for x in w) if y > 0 else max(x.high for x in w)
            bul.append(("kenar", y, j, giris, stop_yeri(giris, uc, STOP_PAY * giris, STOP_AZ, y), an,
                        "" if y * (alt[-1].close - giris) > 0 else "fiyat emirden önce kutuya döndü"))
        elif (o := kapanis(f, c, y, an, ust_ms)) and taze(t := c[o[0]].time + ust_ms):
            giris = c[o[0]].close
            n = max(q for q, x in enumerate(alt) if x.time + alt_ms <= t)
            bul.append(("kapanis", y, j, giris, stop_yeri(giris, o[1], NEFES * atr(alt, n), STOP_AZ2, y), t, ""))
        for tip, y, j, giris, stop, t, neden in bul:
            if stop is None:
                neden = f"stop çok uzak (en çok %{100 * STOP_COK:g})"
            kh, bh = hacimler(f, c, alt, j)
            out.append({"tip": tip, "ad": ad, "yon": y, "giris": giris, "stop": stop, "alt": lo, "ust": hi, "t": t,
                        "form_t": c[i].time, "kutu_hacim": kh, "kir_hacim": bh, "neden": neden})
    return out


def buyuk_yon(c, alt, ust_ms: int, alt_ms: int, simdi: int, fiyat: float):
    """A4: fiyatı kapsayan en yeni sağlam kutunun yönü: +1/-1, daha kırılmadıysa 0, böyle bir kutu yoksa None."""
    c = [x for x in c if x.time + ust_ms <= simdi]
    alt = [x for x in alt if x.time + alt_ms <= simdi]
    for f in sorted(formasyonlar(c), key=lambda f: (f[0], abs(f[2])), reverse=True):
        i, _, yon, lo, hi = f
        ta = c[i].time + ust_ms
        if ta + KAP * ust_ms < simdi or not lo <= fiyat <= hi:
            continue
        k = kirilim(f, c, alt, ust_ms, alt_ms)
        z = yon or (k[0] if k else 0)
        bas = ta if yon else alt[k[1]].time + alt_ms if k else 0
        if z and any(x.time >= bas and z * (x.close - (lo if z > 0 else hi)) < 0 for x in alt):
            continue                                        # yönünün tersindeki kenar kırılmış: kutu bozuldu
        return k[0] if k else 0
    return None


# --- A5 ölçüleri
def ema_uzaklik(m, simdi: int, adim: int, n: int, en_az: int):
    """Son kapanışın EMA(n)'den uzaklığı (oran, + üstünde). < en_az mum / son mum 2 periyottan eski / bozuk fiyat → None."""
    c = [x for x in m if x.time + adim <= simdi]
    if len(c) < en_az or simdi - (c[-1].time + adim) > 2 * adim:
        return None
    e, a = c[0].close, 2 / (n + 1)
    for x in c[1:]:
        e += a * (x.close - e)
    return c[-1].close / e - 1 if e > 0 and c[-1].close > 0 else None


def sanal_sonuclar(m, simdi: int, up: bool, stop: float = 0.12, hedef: float = 0.35) -> list:
    """Isı için bir coinin sanal işlemleri: 1h mumlarda 4 saatte bir (UTC) açılıştan giriş; son 14 günde girilip son
    7 günde kapananların R'leri. Aynı mumda önce stop; sonuçlanmayan sayılmaz."""
    saat = 3_600_000
    q = simdi // saat * saat
    c = [x for x in m if x.time + saat <= q]
    out, d = [], 1 if up else -1
    for i, x in enumerate(c):
        if x.time // saat % 4 or x.time <= q - 336 * saat or x.open <= 0:
            continue
        s, h = x.open * (1 - d * stop), x.open * (1 + d * stop * hedef)
        for z in c[i:]:
            r = (-1.0 if ((z.low <= s) if up else (z.high >= s)) else hedef if ((z.high >= h) if up else (z.low <= h)) else None)
            if r is not None:
                if z.time + saat > q - 168 * saat:
                    out.append(r)
                break
    return out


def piyasa_isisi(mumlar: dict, simdi: int, up: bool, en_az: int = 500):
    """Sanal işlemlerin ortalama R'si. Yüksek = o yönde herkes kazandı, hareket kaçmış. < en_az işlem → None."""
    r = [x for m in mumlar.values() for x in sanal_sonuclar(m, simdi, up)]
    return sum(r) / len(r) if len(r) >= en_az else None


# --- A9
def ilerlet(s: dict, m, adim: int) -> list[tuple]:
    """Kaydı kapanmış mumlarla ilerlet. Dönen olaylar: ("doldu",), ("tp", n), ("bitti", sonuç), ("sil",)."""
    out, y = [], 1 if s["direction"] == "UP" else -1
    e, risk = s["H"], abs(s["H"] - s["stop"])
    tps = s["extra"]["tps_r"]
    for x in m:
        if x.time < s["son"]:
            continue
        s["son"] = x.time + adim
        kotu, iyi = (x.low, x.high) if y > 0 else (x.high, x.low)
        yeni = False
        if s["stage"] == EMIR:
            if x.time >= s["extra"]["biter"]:
                s["stage"] = "sure_doldu"
                out.append(("sil",))
                break
            if y * (kotu - e) > -DOLUM_PAY * e:
                continue
            s["stage"], s["entry"], s["entry_time"], yeni = ACIK, e, x.time, True
            out.append(("doldu",))
        if y * (kotu - s["stop"]) <= 0:                       # aynı mumda önce stop
            _bitir(s, s["stop"], x.time + adim, "STOP" if not s["extra"]["tp_n"] else f"TP{s['extra']['tp_n']}+STOP")
            out.append(("bitti",))
            break
        while not yeni and s["extra"]["tp_n"] < len(tps) and y * (iyi - e) >= tps[s["extra"]["tp_n"]] * risk:
            s["extra"]["tp_n"] += 1
            out.append(("tp", s["extra"]["tp_n"]))
        if s["extra"]["tp_n"] == len(tps):
            _bitir(s, e + y * tps[-1] * risk, x.time + adim, "HEDEF")
            out.append(("bitti",))
            break
        if x.time + adim >= s["entry_time"] + GUN * 86_400_000:
            _bitir(s, x.close, x.time + adim, "SÜRE")
            out.append(("bitti",))
            break
    return out


def _bitir(s: dict, fiyat: float, t: int, sonuc: str) -> None:
    y, e, tps, n = 1 if s["direction"] == "UP" else -1, s["H"], s["extra"]["tps_r"], s["extra"]["tp_n"]
    risk = abs(e - s["stop"])
    kalan = 1 - n / len(tps)
    s["r"] = round(sum(tps[:n]) / len(tps) + kalan * y * (fiyat - e) / risk - KOMISYON * e / risk, 4)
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
    def __init__(self) -> None:
        self.top_n = int(_sayi("TOP_N", 200, 50, 600))   # azı: ısı hesaplanamaz (katalog 45)
        tfs = [x for x in csv("SADE_DILIM", ",".join(ALT)) if x in ALT]
        eski = tfs == ["4h", "6h", "12h", "1d", "1w"]      # önceki .env.example'daki varsayılan: 1h eklenir (katalog 54)
        self.tfs = list(ALT) if eski or not tfs else tfs
        try:
            self.tps = tuple(float(x) for x in os.getenv("SADE_TP", "1,2,3").split(","))
        except ValueError:
            self.tps = ()
        if len(self.tps) != 3 or not 0 < self.tps[0] <= self.tps[1] <= self.tps[2] <= 20:
            log.warning("Ayar SADE_TP geçersiz, 1,2,3 kullanılıyor (üç artan sayı olmalı)")
            self.tps = (1.0, 2.0, 3.0)
        self.grafik = os.getenv("GRAFIK", "1") == "1"
        self.borsa_yer = int(_sayi("CUZDAN_MAX_POZ", 5, 1, 100))
        self.kasa = _sayi("KASA", 0, 0, 1e9)
        self.risk = _sayi("RISK_YUZDE", 1, 0.01, 10)
        try:
            from zoneinfo import ZoneInfo
            self.tz = ZoneInfo(os.getenv("TIMEZONE", "Europe/Istanbul"))
        except Exception:  # noqa: BLE001  Windows'ta tzdata yoksa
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
    """Katalog 24: başka bir kuralın sonuç dosyasını kenara al; yeni kuralın sayacı sıfırdan başlar."""
    try:
        with open(ISLEM, encoding="utf-8") as f:
            bas, *satir = f.read().splitlines() or [""]
        if bas.split(",") == ALANLAR and all(x.endswith("," + KURGU) for x in satir if x):
            return ""
        yeni = ISLEM.with_name(f"{ISLEM.stem}_eski_{int(time.time())}.csv")
        os.replace(ISLEM, yeni)
        return f"ℹ️ Kural değişti: önceki sonuçlar {yeni.name} dosyasına alındı, sayaç sıfırdan başlıyor."
    except FileNotFoundError:
        return ""
    except OSError as e:
        sys.exit(f"{ISLEM.name} açılamadı ({type(e).__name__}). Excel'de açıksa kapatıp yeniden başlat.")


def ozet(rows: list[dict]) -> str:
    def bir(ad, x):
        r = [float(q["r"]) for q in x]
        return f"{ad}: {len(r)} işlem, kârda %{100 * sum(v > 0 for v in r) / len(r):.0f}, toplam {sum(r):+.2f}R" if r \
            else f"{ad}: henüz kapanan yok"
    return "\n".join(bir(ad, [q for q in rows if q["tip"] == tip]) for tip, ad in GIRIS.items())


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
        self.tarama_kova = 0
        self.uyari_t = 0.0
        self.isi_ob = (0, {})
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

    # --- A7
    def isi(self, y: int):
        """Piyasa ısısı saatte bir hesaplanır; hesaplanamazsa None."""
        kova = now_ms() // 3_600_000
        if self.isi_ob[0] != kova:
            m = {s: c for s, c in zip(self.coinler(), self._paralel(self.coinler(), lambda s: data.fetch_artimli(s, "1h", 350))) if c}
            self.isi_ob = (kova, {d: piyasa_isisi(m, now_ms(), d > 0) for d in (1, -1)})
        return self.isi_ob[1].get(y)

    def _uzak(self, sym: str, tf: str, n: int, en_az: int, y: int):
        """EMA(n)'den işlem yönündeki uzaklık; veri yoksa None."""
        try:
            u = ema_uzaklik(data.fetch_artimli(sym, tf, 300 if tf == "1d" else 600), now_ms(), data.INTERVAL_MS[tf], n, en_az)
        except data.HizSiniri:
            raise
        except Exception as e:  # noqa: BLE001
            log.debug("%s %s alınamadı: %s", sym, tf, e)
            return None
        return None if u is None else y * u

    def ele(self, sym: str, k: dict) -> str:
        """A5: geçtiyse "", geçmediyse nedeni. Veri yoksa geçmez."""
        y, o = k["yon"], [f"kutu hacmi {k['kutu_hacim']:.1f}x", f"kırılım hacmi {k['kir_hacim']:.1f}x"]
        k["olcu"] = o                 # katalog 47: "neden aldık?"
        for ad, v in (("kutu", k["kutu_hacim"]), ("kırılım", k["kir_hacim"])):
            if not v >= HACIM:
                return f"{ad} hacmi zayıf ({v:.1f}x, en az {HACIM:g}x)"
        for ad, s, tf, n, az, sart in (
                ("coin trendi ters (4h EMA200)", sym, "4h", 200, 200, lambda u: u > 0),
                ("BTC trendi ters (4h EMA200)", "BTCUSDT", "4h", 200, 200, lambda u: u > 0),
                ("hareket zayıf (4h EMA50'ye yakın)", sym, "4h", 50, 200, lambda u: u >= UZAK_4H),
                ("hareket kaçmış (günlük EMA50'den uzak)", sym, "1d", 50, 32, lambda u: u < UZAK_1D)):
            u = self._uzak(s, tf, n, az, y)
            if u is None:
                return f"veri yetersiz ({s} {tf})"
            if not sart(u):
                return f"{ad}, %{100 * u:+.1f}"
            o.append(f"{'BTC' if ad.startswith('BTC') else 'coin'} "
                     f"{'günlük' if tf == '1d' else tf} EMA{n} %{100 * u:+.1f}")
        i = self.isi(y)
        if i is not None:
            o.append(f"piyasa ısısı {i:.2f}")
        return "piyasa ısısı hesaplanamadı" if i is None else "" if i < ISI else f"piyasa ısınmış ({i:.2f}, en çok {ISI:g})"

    # --- A2-A8
    def tara(self) -> None:
        kova = now_ms() // GEC_MS
        if kova == self.tarama_kova:
            return
        liste, hata, bulunan = self.coinler(), 0, 0
        if not liste:
            self._uyar("⚠️ Binance'ten coin listesi alınamıyor, tarama yapılamıyor. İnternet ya da Binance erişimini kontrol et.")
            return
        dilim = [tf for tf in self.a.tfs if now_ms() % data.INTERVAL_MS[ALT[tf]] < GEC_MS]  # yeni sinyal alt mum kapanışında doğar
        try:
            for i in range(0, len(liste), 20):
                parca = liste[i:i + 20]
                for sym, veri in zip(parca, self._paralel(parca, lambda s: self._mumlar(s, dilim))):
                    try:
                        veri = veri or self._mumlar(sym, dilim)      # anlık kopmada bir kez daha dene
                        bulunan += self._coin_tara(sym, veri)
                    except data.HizSiniri:
                        raise
                    except Exception as e:  # noqa: BLE001
                        hata += 1
                        log.debug("%s taranamadı: %s", sym, e)
                if self.cuzdan:      # uzun taramada dolan borsa emri stopsuz beklemesin
                    self.cuzdan.tick(self.st["setups"])
        except data.HizSiniri as e:
            log.warning("Tarama kesildi: %s", e)
            return   # kova işaretlenmez: sınır kalkınca bu tur yeniden denenir
        self.tarama_kova = kova
        log.info("Tarama bitti: %d coin, %d hata, %d yeni emir · %s", len(liste), hata, bulunan, self.sayim())
        if hata > 0.2 * len(liste):
            self._uyar(f"⚠️ Taramada {hata}/{len(liste)} coinin verisi alınamadı. İnternet ya da Binance erişimini kontrol et.")

    def _uyar(self, metin: str) -> None:
        """Aynı sorun için saatte en çok bir mesaj."""
        if time.time() - self.uyari_t > 3600:
            self.uyari_t = time.time()
            self.tg.send_sahip(metin)

    @staticmethod
    def _mumlar(sym: str, dilim: list) -> dict:
        return {tf: (data.fetch_artimli(sym, tf, 50),
                     data.fetch_artimli(sym, ALT[tf], (KAP + EMIR_MUM + 3) * data.INTERVAL_MS[tf] // data.INTERVAL_MS[ALT[tf]] + 25))
                for tf in sorted(dilim, key=lambda x: -data.INTERVAL_MS[x])}      # büyük önce: aynı alt mumlar bir kez iner

    def _coin_tara(self, sym: str, veri: dict) -> int:
        n = 0
        for tf, (c, alt) in sorted(veri.items(), key=lambda x: -data.INTERVAL_MS[x[0]]):
            for k in sinyaller(c, alt, data.INTERVAL_MS[tf], data.INTERVAL_MS[ALT[tf]], now_ms()):
                key = f"{sym}|{tf}|{k['ad']}|{k['yon']}|{k['form_t']}|{k['tip']}"
                if key in self.st["gorulen"]:
                    continue
                neden = k["neden"] or self._buyuk_kutu(sym, tf, k) or self.ele(sym, k) or self._yer(sym, k)      # veri hatası yukarı fırlar: işlem yok
                self.st["gorulen"][key] = now_ms()
                if neden:
                    self.st["elenen"].append([k["t"], sym, tf, k["ad"], k["yon"], k["tip"], neden])
                    log.debug("ELENDİ %s: %s", key, neden)
                    continue
                self._emir(key, sym, tf, k)
                n += 1
        return n

    def _buyuk_kutu(self, sym: str, tf: str, k: dict) -> str:
        """A4: en büyük kutu baz. İzin varsa "", yoksa neden."""
        for b in sorted((x for x in self.a.tfs if data.INTERVAL_MS[x] > data.INTERVAL_MS[tf]), key=lambda x: -data.INTERVAL_MS[x]):
            c, alt = self._mumlar(sym, [b])[b]
            y = buyuk_yon(c, alt, data.INTERVAL_MS[b], data.INTERVAL_MS[ALT[b]], now_ms(), k["giris"])
            if y is not None:
                return "" if y == k["yon"] else f"{b} kutusu ters yönde" if y else f"{b} kutusu daha yön vermedi"
        return ""

    def _yer(self, sym: str, k: dict) -> str:
        """A8 + A6b/c fiyat kontrolü. Giriş 2 ve 3'te kayıt mum kapanışına değil, o anki gerçek fiyata yazılır."""
        grup = [r["symbol"] for r in self.st["setups"].values() if r.get("tip") == k["tip"]]
        if sym in grup:
            return "bu coinde zaten kayıt var"
        if len(grup) >= MAX_KAYIT:
            return f"yer yok ({MAX_KAYIT} kayıt dolu)"
        if k["tip"] != "kenar":
            try:
                f = data.son_fiyat(sym)
            except data.HizSiniri:
                raise
            except Exception:  # noqa: BLE001
                return "anlık fiyat alınamadı"
            if not abs(f - k["giris"]) <= KACTI * abs(k["giris"] - k["stop"]):
                return f"fiyat kapanıştan uzaklaştı ({self.f(sym, f)})"
            k["giris"], k["giris_t"] = f, now_ms() // 60_000 * 60_000
        return ""

    def _emir(self, key: str, sym: str, tf: str, k: dict) -> None:
        risk, y, limit = abs(k["giris"] - k["stop"]), k["yon"], k["tip"] == "kenar"
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": EMIR if limit else ACIK, "H": k["giris"], "stop": k["stop"],
             "entry": None if limit else k["giris"], "entry_time": 0 if limit else k["giris_t"], "exit_time": 0, "r": 0.0,
             "son": k["t"] if limit else k["giris_t"],
             "extra": {"tetik": k["t"], "biter": k["t"] + EMIR_MUM * data.INTERVAL_MS[tf], "tps_r": list(self.a.tps),
                       "tps": [k["giris"] + y * r * risk for r in self.a.tps], "tp_n": 0}}
        rec = {"symbol": sym, "htf": tf, "formasyon": k["ad"], "tur": "sade", "kurgu": KURGU, "tip": k["tip"], "kutu": [k["alt"], k["ust"]],
               "form_t": k["form_t"], "olcu": k.get("olcu") or [], "setup": s}
        if limit:       # gerçek hesap şartı yalnız cüzdan yerine sığacak işlemleri sayar (katalog 46)
            rec["borsa"] = int(sum(r.get("borsa", 0) for r in self.st["setups"].values()) < self.a.borsa_yer)
        self.st["setups"][key] = rec
        log.info("EMİR %s", key)
        if self.cuzdan and limit:
            self.cuzdan.niyet(key, rec)   # açılışta "emir gitti mi?" diye bu kimlikle sorulur
        self.kaydet()                # borsaya emir gitmeden önce: kapanırsa ikinci emir verilmesin (katalog 30)
        if self.cuzdan and limit:    # yalnız testte iki dönemde de kazanan giriş
            self.cuzdan.emir_ver(key, rec, _S(s))
            self.kaydet()
        self._mesaj_emir(rec)

    def eski_emirleri_sil(self) -> int:
        """Katalog 24: önceki kuralın dolmamış emirleri. Dolmuş olanlar sonuna kadar izlenir, sayılmaz."""
        eski = [(k, r) for k, r in self.st["setups"].items() if r.get("kurgu") != KURGU and r["setup"]["stage"] == EMIR]
        for k, r in eski:
            del self.st["setups"][k]
            self._borsa_kapat(k, r["setup"])
        return len(eski)

    # --- A9-A10
    def takip(self) -> None:
        for key, rec in list(self.st["setups"].items()):
            s, sym = rec["setup"], rec["symbol"]
            try:
                once = s["son"]
                acik = now_ms() - once
                if acik < 60_000:
                    continue
                tf = "1m" if acik < 900 * 60_000 else "15m"
                adim = data.INTERVAL_MS[tf]
                if tf == "15m":      # uzun ara: 15m mumlar, en çok 1000 mum
                    s["son"] = s["son"] // adim * adim
                m = data.fetch("binance", sym, tf, limit=min(1000, acik // adim + 3))
                olay = ilerlet(s, m, adim)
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
        if o[0] == "doldu":
            self.tg.send(f"🎯 {bas} · emir doldu @ {self.f(sym, s['H'])} · stop {self.f(sym, s['stop'])}")
        elif o[0] == "tp" and o[1] < 3:
            self.tg.send(f"🎉 {bas} · TP{o[1]} alındı ({s['extra']['tps_r'][o[1] - 1]:g}R)")
        elif o[0] == "sil":
            del self.st["setups"][key]
            self._borsa_kapat(key, s)
            self.tg.send(f"❎ {bas} · emri sil, süresi doldu (dolmadı)")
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
                 rec["htf"], rec["formasyon"], rec["tip"], key, rec.get("borsa", 0), KURGU]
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

    def _mesaj_emir(self, rec: dict) -> None:
        s, sym = rec["setup"], rec["symbol"]
        y = 1 if s["direction"] == "UP" else -1
        r = abs(s["H"] - s["stop"]) / s["H"]
        tp = " / ".join(self.f(sym, x) for x in s["extra"]["tps"])
        yon = "🟢 LONG" if y > 0 else "🔴 SHORT"
        if rec["tip"] == "kenar":
            bas, son = "Giriş (limit, kutunun kenarı)", f"Emir geçerli: {self.a.saat(s['extra']['biter'])}"
        else:
            bas, son = "Giriş (piyasadan, mum kapandı)", "Sadece kâğıtta izlenir, borsaya gitmez"
        kir, don = f"{ALT[rec['htf']]} kırılım", "kutuya dönüş"
        yol = f"{don} → {kir}" if rec["tip"] == "grup" else f"{kir} → {don}"
        yazi = (f"📝 <b>{sym}</b> {yon} · {GIRIS[rec['tip']]}\n"
                f"{rec['htf']} {AD[rec['formasyon']]} → {yol}\n"
                f"{bas}: <code>{self.f(sym, s['H'])}</code>\n"
                f"Stop: <code>{self.f(sym, s['stop'])}</code> (%{100 * r:.1f})\n"
                f"TP: <code>{tp}</code> (her birinde 1/3)\n"
                f"{son}"
                + (f"\n<i>Neden (yüzdeler işlem yönünde): {' · '.join(rec['olcu'])}</i>" if rec.get("olcu") else ""))
        if self.a.kasa > 0 and not (self.cuzdan and self.cuzdan.acik and rec["tip"] == "kenar"):   # borsadaki adedi cüzdan yazar
            yazi += f"\nKasa {self.a.kasa:g} USDT, risk %{self.a.risk:g}: {self.a.kasa * self.a.risk / 100 / r:,.0f} USDT pozisyon"
        png = None
        if self.a.grafik:
            try:
                import sade_grafik
                png = sade_grafik.ciz(rec, data.fetch_artimli(sym, rec["htf"], 40), data.INTERVAL_MS[rec["htf"]], self.a.tz)
            except Exception as e:  # noqa: BLE001
                log.warning("%s grafiği çizilemedi (%s)", sym, type(e).__name__)
        if not (png and self.tg.send_photo(png, yazi)):
            self.tg.send(yazi)

    # --- tur
    def sayim(self) -> str:
        x = [r["setup"]["stage"] for r in self.st["setups"].values()]
        return f"{x.count(EMIR)} bekleyen emir, {x.count(ACIK)} açık işlem"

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
            for r in dun) or "Kapanan işlem yok\n") + f"{self.sayim()} · elenen kurulum {self._elenen(once)}\n📊 {ozet(rows)}")

    def _elenen(self, gun: str) -> str:
        """O gün elenen kurulum sayısı ve en sık nedeni."""
        n = [e[6].split(" (")[0].split(",")[0] for e in self.st["elenen"]
             if datetime.fromtimestamp(e[0] / 1000, self.a.tz).date().isoformat() == gun]
        return f"{len(n)} (en çok: {max(set(n), key=n.count)})" if n else "0"

    def tur(self) -> None:
        self._kimlik()
        self._ara()
        self.tg.sahip_kuyrugu()
        self.tg.dinle(os.getenv("ABONE_SIFRE", "").strip())
        self.takip()
        self.tara()
        if self.cuzdan:
            self.cuzdan.tick(self.st["setups"])
        self.gunluk()
        eski = now_ms() - 2 * 86_400_000          # sinyal zaten 15 dakikada bayatlar
        self.st["gorulen"] = {k: t for k, t in self.st["gorulen"].items() if t > eski}
        self.st["elenen"] = [e for e in self.st["elenen"] if e[0] > now_ms() - ELENEN_GUN * 86_400_000]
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
    uyku_engelle()
    a, tg = Ayar(), Telegram(token, chats)
    st, uyari = durum_oku()
    uyari = "\n".join(x for x in (uyari, sonuc_arsivle()) if x)
    if uyari:
        tg.send_sahip(uyari)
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
    tg.send_sahip(b.cuzdan.durum() + (f" · borsaya yalnız \"{GIRIS['kenar']}\" işlemleri gider" if b.cuzdan.acik else ""))
    tg.send(f"▶️ <b>Bot başladı</b> · {SURUM}\n{', '.join(a.tfs)} dürbün / at nalı / doji → kırılım → kutuya dönüş → "
            f"TP {'/'.join(f'{x:g}R' for x in a.tps)}\n{a.top_n} coin taranır, yalnız elemeden geçen işlemler yazılır · kâğıt üstünde\n📊 {ozet(islemler())}")
    while True:
        try:
            b.tur()
        except Exception:
            log.exception("Tur hatası")
        time.sleep(63 - time.time() % 60)


if __name__ == "__main__":
    main()
