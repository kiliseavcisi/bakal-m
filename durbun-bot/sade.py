"""Sade kurgu motoru: üst zaman diliminde formasyon → kutunun içinde alt dilim kırılımı → onay hareketinin fib 0.5'ine limit →
stop içerideki son iğnenin ötesi → 3 TP.

Kurallar ve hata kataloğu: SADE_ALGORITMA.md (A1-A10). Çalıştırma: DurbunBot.exe / PANEL.bat / BASLAT.bat
"""
from __future__ import annotations

import bisect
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
from strategy import ema_uzaklik, piyasa_isisi

SURUM = "2026-12-22j · Sade kurgu"
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
DURUM = HERE / "canli_state_sade.json"
ISLEM = HERE / "canli_islemler_sade.csv"
LOG = HERE / "canli_log_sade.txt"
log = logging.getLogger("sade")

ALT = {"4h": "15m", "6h": "1h", "12h": "1h", "1d": "1h", "1w": "4h"}   # üst dilim → kırılım dilimi
AD = {"durbun": "dürbün", "nal": "at nalı", "doji": "doji"}
KAP = 6                  # kırılım formasyondan sonra en çok kaç üst mum beklenir
EMIR_MUM = 10            # limit emir kaç üst mum geçerli
GUN = 20                 # işlem en uzun kaç gün açık kalır
GEC_MS = 15 * 60_000     # sinyal en çok bu kadar eski olabilir
NEFES, STOP_AZ, STOP_COK = 0.5, 0.01, 0.12   # nefes: alt dilim ATR14 katı
FIB = 0.5                # giriş: onay hareketinin (son iğne → kırılım ucu) bu geri çekilmesi
W = 2                    # swing tepe/dip: iki yanında bu kadar mum
DOLUM_PAY = 0.0005       # fiyat kenarı %0.05 geçince dolmuş sayılır
KOMISYON = 0.001         # gidiş-dönüş
MAX_KAYIT = 20           # grup (⭐ / ⭐'sız) başına emir + açık işlem
HACIM = 1.5              # ⭐: kutu ve kırılım hacmi / önceki 20 mum ortalaması
UZAK_4H, UZAK_1D, ISI = 0.04, 0.20, 0.22
EMIR, ACIK = "geri_test_bekleniyor", "pozisyonda"    # panel, web ve cüzdan bu adları bekler
ALANLAR = ["sembol", "yon", "giris_zamani", "giris", "stop", "hedef", "risk_yuzde", "sonuc", "r", "cikis_zamani",
           "periyot", "formasyon", "yildiz", "key", "kurgu"]


KURGU = "kutu_ici_fib05_buyuk"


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


def kirilim(f: tuple, c, alt, ust_ms: int, alt_ms: int, y: int):
    """A3: y yönünde kutu içi kırılım → (kırılım indisi, içerideki en uç iğne, iğneden sonraki en uç fiyat) ya da None."""
    i, _, _, lo, hi = f
    ta = c[i].time + ust_ms
    a = bisect.bisect_left(alt, ta, key=lambda x: x.time)
    ic = lambda x: lo < x <= hi if y > 0 else lo <= x < hi                    # noqa: E731
    uc = lambda x: x.high if y > 0 else x.low                                  # noqa: E731
    seviye = igne = tepe = None
    for j in range(a, len(alt)):
        x = alt[j]
        if x.time > ta + KAP * ust_ms:
            return None
        dip = x.low if y > 0 else x.high
        yeni = False
        if y * (dip - (hi if y > 0 else lo)) <= 0:          # kutuya değdi
            if igne is None or y * (dip - igne) < 0:
                yeni, igne, tepe = True, dip, x.close                   # iğne mumunun tepesi iğneden önce olabilir: kapanış alınır
        if y * (x.close - (lo if y > 0 else hi)) < 0:
            return None                                     # uzak kenar kapanışla kırıldı: formasyon bitti
        if igne is None:
            continue
        if not yeni:
            tepe = max(tepe, x.high) if y > 0 else min(tepe, x.low)
        k = j - W
        if k - W >= max(0, a - 8):
            s = uc(alt[k])
            if all(y * (s - uc(alt[k - m])) >= 0 and y * (s - uc(alt[k + m])) > 0 for m in range(1, W + 1)):
                seviye = s if ic(s) else None
        if seviye is not None and y * (x.close - seviye) > 0:
            return j, igne, tepe
    return None


def atr(alt, j: int, n: int = 14) -> float:
    r = [max(x.high, p.close) - min(x.low, p.close) for p, x in itertools.pairwise(alt[max(0, j - n):j + 1])]
    return sum(r) / len(r) if r else 0.0


def seviyeler(igne: float, tepe: float, lo: float, hi: float, oynak: float, y: int):
    """A4-A5: (giriş, stop) ya da None (fib seviyesi kutunun dışında / stop çok uzak / fiyat bozuk)."""
    seviye = tepe - FIB * (tepe - igne)
    if seviye <= 0 or not lo <= seviye <= hi:
        return None
    risk = max(y * (seviye - igne) + NEFES * oynak, STOP_AZ * seviye)
    return None if risk > STOP_COK * seviye else (seviye, seviye - y * risk)


def _oran(x: float, once: list) -> float:
    o = sum(once) / len(once) if once else 0.0
    return x / o if o > 0 else 0.0


def hacimler(f: tuple, c, alt, j: int) -> tuple[float, float]:
    """A7: (kutu hacmi, kırılım hacmi) / önceki 20 mum ortalaması. Yeterli mum yoksa 0 (⭐ verilmez)."""
    i, ad = f[0], f[1]
    v = [x.volume for x in c]
    if ad == "doji":
        kutu = _oran(v[i], v[i - 20:i]) if i >= 20 else 0.0
    else:
        kutu = _oran(sum(v[i - 3:i + 1]) / 4, v[i - 23:i - 3]) if i >= 23 else 0.0
    return kutu, _oran(alt[j].volume, [x.volume for x in alt[j - 20:j]]) if j >= 20 else 0.0


def sinyaller(c, alt, ust_ms: int, alt_ms: int, simdi: int) -> list[dict]:
    """A2-A5: son GEC_MS içinde doğmuş, fiyatı hâlâ kenarın doğru tarafında olan kurulumlar."""
    c = [x for x in c if x.time + ust_ms <= simdi]
    alt = [x for x in alt if x.time + alt_ms <= simdi]
    out = []
    if len(alt) < 15:
        return out
    for f in formasyonlar(c):
        if c[f[0]].time + (KAP + 2) * ust_ms < simdi:
            continue
        for y in ((1, -1) if f[2] == 0 else (f[2],)):       # doji yönsüz: yönü kırılım verir
            k = kirilim(f, c, alt, ust_ms, alt_ms, y)
            if not k or not 0 <= simdi - (alt[k[0]].time + alt_ms) < GEC_MS:
                continue
            j, igne, tepe = k
            s = seviyeler(igne, tepe, f[3], f[4], atr(alt, j), y)
            if not s or y * (alt[-1].close - s[0]) <= 0:
                continue
            kh, bh = hacimler(f, c, alt, j)
            out.append({"ad": f[1], "yon": y, "giris": s[0], "stop": s[1], "alt": f[3], "ust": f[4], "t": alt[j].time + alt_ms,
                        "form_t": c[f[0]].time, "kutu_hacim": round(kh, 2), "kir_hacim": round(bh, 2)})
    return out


def buyuk_yon(c, alt, ust_ms: int, alt_ms: int, simdi: int, fiyat: float):
    """A3b: fiyatı kapsayan geçerli kutunun yönü: +1/-1, daha kırılmadıysa 0, böyle bir kutu yoksa None."""
    c = [x for x in c if x.time + ust_ms <= simdi]
    alt = [x for x in alt if x.time + alt_ms <= simdi]
    for f in sorted(formasyonlar(c), key=lambda f: (f[0], abs(f[2])), reverse=True):      # en yeni kutu önce
        i, _, yon, lo, hi = f
        ta = c[i].time + ust_ms
        if ta + KAP * ust_ms < simdi or not lo <= fiyat <= hi:
            continue
        if yon and any(x.time >= ta and yon * (x.close - (lo if yon > 0 else hi)) < 0 for x in alt):
            continue                                        # uzak kenarı kırılmış: kutu bozuldu
        k = [(r[0], y) for y in ((yon,) if yon else (1, -1)) if (r := kirilim(f, c, alt, ust_ms, alt_ms, y))]
        return min(k)[1] if k else 0
    return None


def ilerlet(s: dict, m, adim: int) -> list[tuple]:
    """A9: kaydı kapanmış mumlarla ilerlet. Dönen olaylar: ("doldu",), ("tp", n), ("bitti", sonuç), ("sil",)."""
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
        self.top_n = int(_sayi("TOP_N", 200, 10, 600))
        tfs = [x for x in csv("SADE_DILIM", ",".join(ALT)) if x in ALT]
        self.tfs = tfs or list(ALT)
        self.yildizli = os.getenv("SADE_ISLEM", "hepsi").strip().lower() == "yildizli"
        try:
            self.tps = tuple(float(x) for x in os.getenv("SADE_TP", "1,2,3").split(","))
        except ValueError:
            self.tps = ()
        if len(self.tps) != 3 or not 0 < self.tps[0] <= self.tps[1] <= self.tps[2] <= 20:
            log.warning("Ayar SADE_TP geçersiz, 1,2,3 kullanılıyor (üç artan sayı olmalı)")
            self.tps = (1.0, 2.0, 3.0)
        self.grafik = os.getenv("GRAFIK", "1") == "1"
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
    bos = {"setups": {}, "gorulen": {}, "atlanan": 0}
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
    """Katalog 25: başka bir kuralın sonuç dosyasını kenara al; yeni kuralın sayacı sıfırdan başlar."""
    try:
        with open(ISLEM, encoding="utf-8") as f:
            bas, *satir = f.read().splitlines() or [""]
        if bas.split(",") == ALANLAR and all(x.endswith("," + KURGU) for x in satir if x):
            return ""
        yeni = ISLEM.with_name(f"{ISLEM.stem}_eski_{int(time.time())}.csv")
        os.replace(ISLEM, yeni)
        return f"ℹ️ Giriş kuralı değişti: önceki sonuçlar {yeni.name} dosyasına alındı, sayaç sıfırdan başlıyor."
    except FileNotFoundError:
        return ""
    except OSError as e:
        sys.exit(f"{ISLEM.name} açılamadı ({type(e).__name__}). Excel'de açıksa kapatıp yeniden başlat.")


def ozet(rows: list[dict]) -> str:
    def bir(ad, x):
        r = [float(q["r"]) for q in x]
        return f"{ad}: {len(r)} işlem, kârda %{100 * sum(v > 0 for v in r) / len(r):.0f}, toplam {sum(r):+.2f}R" if r \
            else f"{ad}: henüz kapanan yok"
    return bir("⭐ Elemeden geçen", [q for q in rows if q["yildiz"] == "1"]) + "\n" \
        + bir("Diğer", [q for q in rows if q["yildiz"] != "1"])


class TokenGizle(logging.Filter):
    """requests hata metinlerinde bot adresi (token) olabilir: kayda düşmeden sil."""
    def filter(self, rec):
        tok = os.getenv("TELEGRAM_BOT_TOKEN", "")
        m = rec.getMessage()
        if tok and tok in m:
            rec.msg, rec.args = m.replace(tok, "***"), ()
        return True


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

    def _uzak(self, sym: str, tf: str, n: int, en_az: int, y: int) -> float:
        """EMA(n)'den işlem yönündeki uzaklık; veri yoksa nan (her karşılaştırma False olur)."""
        try:
            u = ema_uzaklik(data.fetch_artimli(sym, tf, 300 if tf == "1d" else 600), now_ms(), data.INTERVAL_MS[tf], n, en_az)
        except data.HizSiniri:
            raise
        except Exception as e:  # noqa: BLE001
            log.debug("%s %s alınamadı: %s", sym, tf, e)
            u = None
        return float("nan") if u is None else y * u

    def yildiz(self, sym: str, k: dict) -> bool:
        y = k["yon"]
        if not (k["kutu_hacim"] >= HACIM and k["kir_hacim"] >= HACIM):
            return False
        if not (self._uzak(sym, "4h", 200, 200, y) > 0 and self._uzak("BTCUSDT", "4h", 200, 200, y) > 0
                and self._uzak(sym, "4h", 50, 200, y) >= UZAK_4H and self._uzak(sym, "1d", 50, 32, y) < UZAK_1D):
            return False
        i = self.isi(y)
        return i is not None and i < ISI

    # --- A2-A8
    def tara(self) -> None:
        kova = now_ms() // GEC_MS
        if kova == self.tarama_kova:
            return
        liste, hata, bulunan = self.coinler(), 0, 0
        if not liste:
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
        if hata > 0.2 * len(liste) and time.time() - self.uyari_t > 3600:
            self.uyari_t = time.time()
            self.tg.send_sahip(f"⚠️ Taramada {hata}/{len(liste)} coinin verisi alınamadı. İnternet ya da Binance erişimini kontrol et.")

    @staticmethod
    def _mumlar(sym: str, dilim: list) -> dict:
        return {tf: (data.fetch_artimli(sym, tf, 40),
                     data.fetch_artimli(sym, ALT[tf], (KAP + 3) * data.INTERVAL_MS[tf] // data.INTERVAL_MS[ALT[tf]] + 25))
                for tf in dilim}

    def _coin_tara(self, sym: str, veri: dict) -> int:
        n = 0
        for tf, (c, alt) in sorted(veri.items(), key=lambda x: -data.INTERVAL_MS[x[0]]):
            for k in sinyaller(c, alt, data.INTERVAL_MS[tf], data.INTERVAL_MS[ALT[tf]], now_ms()):
                if self._buyuk_izin(sym, tf, k):
                    n += self._emir(sym, tf, k)
        return n

    def _buyuk_izin(self, sym: str, tf: str, k: dict) -> bool:
        """A3b: en büyük kutu baz. Veri hatası yukarı fırlar: emir verilmez."""
        for b in sorted((x for x in self.a.tfs if data.INTERVAL_MS[x] > data.INTERVAL_MS[tf]), key=lambda x: -data.INTERVAL_MS[x]):
            c, alt = self._mumlar(sym, [b])[b]
            y = buyuk_yon(c, alt, data.INTERVAL_MS[b], data.INTERVAL_MS[ALT[b]], now_ms(), k["giris"])
            if y is not None:
                if y != k["yon"]:
                    log.info("%s %s sinyali alınmadı: %s kutusu %s", sym, tf, b, "ters yönde" if y else "daha yön vermedi")
                return y == k["yon"]
        return True

    def _emir(self, sym: str, tf: str, k: dict) -> int:
        key = f"{sym}|{tf}|{k['ad']}|{k['yon']}|{k['form_t']}"
        if key in self.st["gorulen"]:
            return 0
        yildiz = self.yildiz(sym, k)
        self.st["gorulen"][key] = now_ms()
        if self.a.yildizli and not yildiz:
            return 0
        grup = [r for r in self.st["setups"].values() if r["yildiz"] == yildiz]
        if any(r["symbol"] == sym for r in grup) or len(grup) >= MAX_KAYIT:
            self.st["atlanan"] += 1
            return 0
        risk, y = abs(k["giris"] - k["stop"]), k["yon"]
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": EMIR, "H": k["giris"], "stop": k["stop"], "entry": None,
             "entry_time": 0, "exit_time": 0, "r": 0.0, "son": k["t"],
             "extra": {"tetik": k["t"], "biter": k["t"] + EMIR_MUM * data.INTERVAL_MS[tf], "tps_r": list(self.a.tps),
                       "tps": [k["giris"] + y * r * risk for r in self.a.tps], "tp_n": 0}}
        rec = {"symbol": sym, "htf": tf, "formasyon": k["ad"], "tur": "sade", "kurgu": KURGU, "yildiz": yildiz, "kutu": [k["alt"], k["ust"]],
               "form_t": k["form_t"], "hacim": [k["kutu_hacim"], k["kir_hacim"]], "setup": s}
        self.st["setups"][key] = rec
        log.info("EMİR %s %s", key, "⭐" if yildiz else "")
        self._mesaj_emir(rec)
        if self.cuzdan and yildiz:
            self.cuzdan.emir_ver(key, rec, _S(s))
        return 1

    # --- A9-A10
    def takip(self) -> None:
        for key, rec in list(self.st["setups"].items()):
            s, sym = rec["setup"], rec["symbol"]
            try:
                acik = now_ms() - s["son"]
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
            if not olay and now_ms() - s["son"] > 3 * 86_400_000:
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
        bas = f"<b>{sym}</b> {'LONG' if s['direction'] == 'UP' else 'SHORT'}{' ⭐' if rec['yildiz'] else ''}"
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
            self.tg.send(f"{'✅' if s['r'] > 0 else '❌'} {bas} · {s['sonuc']} · <b>{s['r']:+.2f}R</b>{' (eski kural, sayılmadı)' if eski else ''}\n📊 {ozet(islemler())}")

    def _kaydet(self, key: str, rec: dict) -> None:
        s = rec["setup"]
        yeni = not ISLEM.exists()
        satir = [rec["symbol"], s["direction"], self.a.saat(s["entry_time"]), s["H"], s["stop"], s["extra"]["tps"][-1],
                 round(100 * abs(s["H"] - s["stop"]) / s["H"], 2), s["sonuc"], s["r"], self.a.saat(s["exit_time"]),
                 rec["htf"], rec["formasyon"], int(rec["yildiz"]), key, KURGU]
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
        yazi = (f"📝 <b>{sym}</b> {'🟢 LONG' if y > 0 else '🔴 SHORT'}{' ⭐' if rec['yildiz'] else ''}\n"
                f"{rec['htf']} {AD[rec['formasyon']]} → {ALT[rec['htf']]} kutu içi kırılım\n"
                f"Giriş (limit, fib {FIB:g}): <code>{self.f(sym, s['H'])}</code>\n"
                f"Stop: <code>{self.f(sym, s['stop'])}</code> (%{100 * r:.1f})\n"
                f"TP: <code>{tp}</code> (her birinde 1/3)\n"
                f"Emir geçerli: {self.a.saat(s['extra']['biter'])}")
        if self.a.kasa > 0:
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
            f"{'⭐ ' if r['yildiz'] == '1' else ''}{r['sembol']} {'LONG' if r['yon'] == 'UP' else 'SHORT'}: {r['sonuc']} {float(r['r']):+.2f}R\n"
            for r in dun) or "Kapanan işlem yok\n") + f"{self.sayim()} · yer olmadığı için atlanan {self.st['atlanan']}\n📊 {ozet(rows)}")
        self.st["atlanan"] = 0

    def tur(self) -> None:
        self._kimlik()
        self.tg.dinle(os.getenv("ABONE_SIFRE", "").strip())
        self.takip()
        self.tara()
        if self.cuzdan:
            self.cuzdan.tick(self.st["setups"])
        self.gunluk()
        eski = now_ms() - 90 * 86_400_000
        self.st["gorulen"] = {k: t for k, t in self.st["gorulen"].items() if t > eski}
        self.kaydet()
        if self.web:
            self.web.gonder(self.st, SURUM)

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
        h.addFilter(TokenGizle())
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s", handlers=yazicilar)
    if "--rapor" in sys.argv:
        print(ozet(islemler()))
        return
    token, chats = os.getenv("TELEGRAM_BOT_TOKEN"), csv("TELEGRAM_CHAT_ID")
    if not token or not chats:
        sys.exit("Telegram token ve chat ID eksik (panel → Ayarlar).")
    if not tek_bot():
        sys.exit("Bu klasörde bot zaten çalışıyor. Önce diğer pencereyi kapat.")
    eski_tmp_temizle(HERE, DURUM.name)
    a, tg = Ayar(), Telegram(token, chats)
    st, uyari = durum_oku()
    uyari = "\n".join(x for x in (uyari, sonuc_arsivle()) if x)
    if uyari:
        tg.send_sahip(uyari)
    b = Bot(a, tg, st)
    os.environ["MUSTAFA_CIKIS"] = "mustafa"   # cüzdan modülü: stop + 3 TP (kayan stop yok)
    import cuzdan
    import web_yayin
    b.cuzdan, b.web = cuzdan.Uygulayici(tg, st), web_yayin.Yayinci()
    if st.get("borsa") is not None and not st.get("eski_soruldu"):
        st["eski_soruldu"] = True
        e = eski_pozisyonlar()
        if e:
            tg.send_sahip(f"ℹ️ Eski sürümün borsada takip ettiği coinler: {e}. Yeni bot bunlara dokunmaz, Binance'ten kontrol et.")
    tg.tanitim_ayarla()
    tg.send_sahip(b.cuzdan.durum() + (" · borsaya sadece ⭐ işlemler gider" if b.cuzdan.acik else ""))
    tg.send(f"▶️ <b>Bot başladı</b> · {SURUM}\n{', '.join(a.tfs)} dürbün / at nalı / doji → fiyat kutuya döner → içeride alt dilim kırılımı → "
            f"onay hareketinin fib {FIB:g} seviyesine limit → stop içerideki son iğnenin ötesi → TP {'/'.join(f'{x:g}R' for x in a.tps)}\n"
            f"{'Sadece ⭐ işlemler' if a.yildizli else 'Bütün işlemler (⭐ = elemeden geçen)'} · kâğıt üstünde\n📊 {ozet(islemler())}")
    while True:
        try:
            b.tur()
        except Exception:
            log.exception("Tur hatası")
        time.sleep(63 - time.time() % 60)


if __name__ == "__main__":
    main()
