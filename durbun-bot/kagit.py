"""Kâğıt kollar (KAGIT_KOLLAR.md): zayıf coinde short formasyonu ve bütün girişlerde geniş stop. Borsaya emir göndermez, cüzdanı tanımaz."""
from __future__ import annotations

import csv
import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import requests

import data
from guvenli_dosya import atomik_yaz

log = logging.getLogger("kagit")
DK5, SAAT, GUN = 300_000, 3_600_000, 86_400_000
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
DURUM, ISLEM = HERE / "canli_kagit.json", HERE / "canli_kagit_islemler.csv"
MODEL = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "kagit_model.npz"
ALANLAR = ["kol", "sembol", "yon", "giris_ms", "giris", "stop", "hedef", "sonuc", "r", "cikis_ms", "anahtar", "formasyon"]
KOLLAR = {"short": "Zayıf coinde short formasyonu", "genis": "Geniş stop, bütün girişler"}
MASRAF = 0.0015
SAATLIK, PARCA = 2200, 25                    # S2
HACIM_ON, HACIM_AZ, YAS_AZ, OYNAK_AZ = 4.5e6, 5e6, 168, 0.0005     # S1, S4
TAM, COIN_AZ = 0.9, 50                       # S3
DILIM, PUAN_OMUR = 4 * SAAT, 4 * SAAT + 30 * 60_000    # S3, S6
S_STOP, S_HEDEF, S_GUN, S_PAY = 3.0, 0.35, 10, 0.2                 # S6, S7
G_STOP, G_HEDEF, G_GUN, G_YER, G_KACTI = 0.12, 0.5, 14, 20, 0.012  # G3, G4, S6
KAYIP = 3 * GUN                              # K14
SURUM = 2                                    # K21: 1 = yanlış veriyle eğitilmiş, formasyonsuz short
ETIKET, BOY = ("oyn1g", "R3", "R5"), 3
ORTANCA = ("r24", "r168", "f1", "sg24", "al24", "qa", "r4")


# ---------------------------------------------------------------- S4: özellikler (eğitim: arastirma/f3.py)
def izgara(m, T: int):
    """1h mum satırları (t, h, l, c, hacim USDT, alıcı hacmi USDT) → T'de biten SAATLIK uzunlukta diziler; boş saat nan."""
    import numpy as np
    m = np.asarray(m, float).reshape(-1, 6)
    i = ((m[:, 0] - (T - SAATLIK * SAAT)) // SAAT).astype(np.int64)
    x = np.full((5, SAATLIK), np.nan)
    al = (i >= 0) & (i < SAATLIK)            # T'de kapanmamış mum dışarıda (K9)
    x[:, i[al]] = m[al, 1:].T
    return x


def ozellikler(x, btc, ft, fr, T: int, ilk: int) -> dict:
    """x: izgara(coin), btc: BTC'nin log kapanışı (aynı ızgara), ft/fr: fonlama anı ve oranı, ilk: coinin ilk işlem anı."""
    import numpy as np
    h, l, c, q, b = x
    dolu = np.flatnonzero(~np.isnan(c))
    btc = btc.copy()
    btc[:dolu[0]] = np.nan
    L = np.log(c)
    fark = lambda a, n: a - np.r_[np.full(n, np.nan), a[:-n]]             # noqa: E731
    r, rb = fark(L, 1), fark(btc, 1)
    say = lambda a, n: np.count_nonzero(~np.isnan(a[-n:]))                # noqa: E731

    def son(f, a, n, az=0):
        w = a[-n:]
        w = w[~np.isnan(w)]
        return float(f(w)) if len(w) >= (az or n) and len(w) else np.nan

    def kayan(a, n, az):
        k = ~np.isnan(a)
        t, s = np.r_[0.0, np.cumsum(np.where(k, a, 0.0))], np.r_[0, np.cumsum(k)]
        i = np.arange(1, len(a) + 1)
        j = np.maximum(i - n, 0)
        m = s[i] - s[j]
        return np.where(m >= az, (t[i] - t[j]) / np.maximum(m, 1), np.nan)

    def carpiklik(w):
        n, d = len(w), w - w.mean()
        m2 = (d ** 2).mean()
        return np.sqrt(n * (n - 1)) / (n - 2) * (d ** 3).mean() / m2 ** 1.5 if n > 2 and m2 > 0 else np.nan

    def kor(a, d, n, az):
        a, d = a[-n:], d[-n:]
        k = ~np.isnan(a) & ~np.isnan(d)
        a, d = a[k], d[k]
        return float(np.corrcoef(a, d)[0, 1]) if len(a) >= az and a.std() > 0 and d.std() > 0 else np.nan
    f = {}
    with np.errstate(all="ignore"):
        sg = f["sig"] = np.sqrt(son(np.mean, r ** 2, 168, 100))
        bs = kayan(r * rb, 336, 168) / kayan(rb ** 2, 336, 168)
        be = f["beta"] = bs[-1]
        for n in (1, 4, 12, 24, 72, 168, 336, 720):
            d = L[-1] - L[-1 - n]
            f[f"r{n}"], f[f"e{n}"] = d / (sg * n ** .5), (d - be * (btc[-1] - btc[-1 - n])) / (sg * n ** .5)
        for n in (24, 168, 720):
            hi, lo = son(np.max, h, n, n // 2), son(np.min, l, n, n // 2)
            f[f"yer{n}"], f[f"tep{n}"] = np.divide(c[-1] - lo, hi - lo), np.log(c[-1] / hi) / (sg * n ** .5)
        q24, q30 = son(np.sum, q, 24), son(np.sum, q, 720, 200) / 30
        f["q24"], f["qa"] = np.log(np.maximum(q24, 1)), np.log(np.maximum(q24, 1) / np.maximum(q30, 1))
        f["q4"] = np.log(np.maximum(son(np.sum, q, 4), 1) * 6 / np.maximum(q24, 1))
        for n in (4, 24, 168):
            f[f"al{n}"] = np.divide(son(np.sum, b, n), son(np.sum, q, n)) - .5
        f["sg24"] = np.sqrt(son(np.mean, r ** 2, 24)) / sg
        f["am"] = np.log(son(np.mean, np.abs(r) / np.fmax(np.where(np.isnan(q), np.nan, q), np.where(np.isnan(q), np.nan, 1)), 168, 100) * 1e9)
        f["cev"] = son(np.mean, (h - l) / c, 24) / sg
        f["max"], f["min"] = son(np.max, r, 168, 100) / sg, son(np.min, r, 168, 100) / sg
        ft, fr = np.asarray(ft, np.int64), np.asarray(fr, float)
        top = lambda g: float(fr[(ft > T - g * GUN) & (ft < T)].sum())    # noqa: E731
        once = fr[ft < T]
        f["f1"], f["f3g"], f["f14g"] = once[-1] if len(once) else np.nan, top(3), top(14)
        f["yas"] = (T - ilk) / GUN
        for n in (1440, 2160):
            d = L[-1] - L[-1 - n]
            f[f"r{n}"], f[f"e{n}"] = d / (sg * n ** .5), (d - be * (btc[-1] - btc[-1 - n])) / (sg * n ** .5)
        ei, ss = r - bs * rb, lambda w: np.std(w, ddof=1)
        f["eis"], f["eis30"] = son(ss, ei, 168, 100) / sg, np.log(son(ss, ei, 720, 200))
        f["carp"], f["carp30"] = son(carpiklik, r, 168, 100), son(carpiklik, r, 720, 200)
        lq = np.log(np.where(q < 1, 1.0, q))
        f["kfh"], f["oto"] = kor(r, lq, 168, 100), kor(r, np.r_[np.nan, r[:-1]], 168, 100)
        f["sgsg"] = np.log(sg / np.sqrt(son(np.mean, r ** 2, 720, 200)))
        for ad, a, z, k in (("e24g", 24, 168, 12), ("e168g", 168, 720, 23.5)):
            f[ad] = (L[-1 - a] - L[-1 - z] - be * (btc[-1 - a] - btc[-1 - z])) / (sg * k)
        f["yukgun"] = son(np.mean, np.sign(fark(L, 24)), 720, 200)
        f["ayrik"] = np.sign(L[-1] - L[-721]) * son(np.mean, np.sign(r), 720, 200)
        f["fz"] = f["f3g"] - f["f14g"] * 3 / 14
        f["q7"] = np.log(np.maximum(son(np.sum, q, 168, 100) / 7, 1) / np.maximum(q30, 1))
    f = {k: float(np.float32(v)) if np.isfinite(v) else np.nan for k, v in f.items()}
    f["_q24"], f["_s24"], f["_sg"], f["_say"] = q24, sg * 24 ** .5, sg, say(c, SAATLIK)
    return f


def sira(a):
    """Küçükten büyüğe yüzde sıra, eşitler ortalama, nan sayılmaz (pandas rank(pct=True) ile aynı)."""
    import numpy as np
    k = np.flatnonzero(~np.isnan(a))
    o = np.full(len(a), np.nan)
    _, i, n = np.unique(a[k], return_inverse=True, return_counts=True)
    o[k] = (np.cumsum(n) - (n - 1) / 2)[i.ravel()] / max(len(k), 1)
    return o


# ---------------------------------------------------------------- S5: model
class Model:
    def __init__(self, yol: Path):
        import numpy as np
        with np.load(yol, allow_pickle=False) as z:
            self.adlar = [str(a) for a in z["ozellik"]]
            self.son = int(z["son"])
            self.ag = {(j, k): {a: z[f"{j}|{k}|{a}"] for a in ("oz", "es", "sol", "sag", "vs", "nan", "dg", "kok")} for j in range(BOY) for k in ETIKET}

    def matris(self, satirlar: list[dict]):
        import numpy as np
        X = np.array([[s[a] for a in self.adlar] for s in satirlar], float)
        Q = np.column_stack([sira(X[:, i]).astype(np.float32) for i, a in enumerate(self.adlar) if a != "yas"])
        with np.errstate(all="ignore"):
            M = np.array([np.float32(np.nanmedian(X[:, self.adlar.index(a)])) if not np.isnan(X[:, self.adlar.index(a)]).all() else np.nan for a in ORTANCA])
        return np.hstack([X, Q, np.tile(M, (len(X), 1))])

    @staticmethod
    def agac(a: dict, F):
        import numpy as np
        n, top = np.arange(len(F)), np.zeros(len(F))
        for kok in a["kok"]:
            i = np.full(len(F), kok)
            while True:
                oz = a["oz"][i]
                ic = oz >= 0
                if not ic.any():
                    break
                v = F[n, np.maximum(oz, 0)]
                bos = np.isnan(v)
                sol = np.where(bos & (a["nan"][i] == 1), a["vs"][i] == 1, np.where(bos, 0.0, v) <= a["es"][i])
                i = np.where(ic, np.where(sol, a["sol"][i], a["sag"][i]), i)
            top += a["dg"][i]
        return top

    def puanla(self, satirlar: list[dict]):
        """0-1 arası son sıra; en zayıf coin en küçük."""
        F = self.matris(satirlar)
        return sira(sum(sum(sira(self.agac(self.ag[j, k], F)) for k in ETIKET) / len(ETIKET) for j in range(BOY)) / BOY)


# ---------------------------------------------------------------- T1
def ilerlet(p: dict, mumlar) -> tuple | None:
    """Kapanmış 5m mumlar (t, o, h, l, c). Bittiyse (sonuç, fiyat, mum açılışı); ölçümün (arastirma/ortak.py oyna) aynısı."""
    y = p["y"]
    for t, o, h, l, c in mumlar:
        if t <= p["son"]:
            continue
        ilk = t == p["t0"]
        if y * ((l if y > 0 else h) - p["stop"]) <= 0:
            return "STOP", p["stop"] if ilk else (min if y > 0 else max)(p["stop"], o), t
        if y * ((h if y > 0 else l) - p["hedef"]) >= 0:
            return "HEDEF", p["hedef"], t
        if t + DK5 >= p["t0"] + p["gun"] * GUN:
            return "SÜRE", c, t
        p["son"], p["fiyat"] = t, c
    return None


def pozisyon(kol: str, sym: str, y: int, e: float, u: float, hedef: float, gun: int, an: int, anahtar: str, formasyon: str = "") -> dict:
    t0 = an // DK5 * DK5
    return {"kol": kol, "sym": sym, "y": y, "e": e, "u": u, "stop": e * (1 - y * u), "hedef": e * (1 + y * u * hedef), "gun": gun,
            "t0": t0, "son": t0 - 1, "fiyat": e, "anahtar": anahtar, "formasyon": formasyon}


def formasyon(k: dict) -> str:
    """K22: girişin dayandığı kutu."""
    return f"{k['ad']} {k['tf']} kutu {k['alt']:g}-{k['ust']:g}, {'long' if k['yon'] > 0 else 'short'}, BoS {k['giris']:g}"


# ---------------------------------------------------------------- Binance (açık piyasa verisi, anahtarsız)
def saatlik(sym: str, bas: int) -> list:
    """`bas`tan beri kapanmış 1h mumlar: (t, h, l, c, hacim USDT, alıcı hacmi USDT)."""
    out = []
    while bas < data._now_ms():
        n = min(1000, max(2, (data._now_ms() - bas) // SAAT + 2))
        r = data._get(f"{data._fbase()}/fapi/v1/klines", {"symbol": sym, "interval": "1h", "limit": int(n), "startTime": int(bas)})
        out += [(int(k[0]), float(k[2]), float(k[3]), float(k[4]), float(k[7]), float(k[10])) for k in r if int(k[0]) + SAAT <= data._now_ms()]
        if len(r) < n:
            break
        bas = int(r[-1][0]) + SAAT
    return out


def fonlama(sym: str, bas: int, son: int) -> list:
    return [(int(x["fundingTime"]), float(x["fundingRate"])) for x in data._get(f"{data._fbase()}/fapi/v1/fundingRate", {"symbol": sym, "startTime": int(bas), "endTime": int(son), "limit": 1000})]


def liste() -> dict:
    """S1: coin → ilk işlem anı."""
    bilgi = {s["symbol"]: s for s in data._get(f"{data._fbase()}/fapi/v1/exchangeInfo", timeout=30)["symbols"]}
    hac = {t["symbol"]: float(t["quoteVolume"]) for t in data._get(f"{data._fbase()}/fapi/v1/ticker/24hr", timeout=30)}
    return {s: max(int(b.get("onboardDate") or 0), 1_577_836_800_000) for s, b in bilgi.items()
            if b.get("contractType") == "PERPETUAL" and b.get("status") == "TRADING" and b.get("quoteAsset") == "USDT"
            and b.get("baseAsset") not in data.STABLES and not data.hisse_mi(b.get("baseAsset", ""), b)
            and (hac.get(s, 0) >= HACIM_ON or s == "BTCUSDT")}


# ---------------------------------------------------------------- yönetici
class Kagit:
    def __init__(self):
        self.kilit, self.is_, self.mesaj = threading.RLock(), None, []
        self.mum: dict = {}
        self.liste: dict = {}
        self.liste_t = 0
        self.puan: tuple = (0, {})             # (T, {coin: (sıra, stop oranı)})
        self.takip_t = 0
        self.st = self._oku()
        self.model = None
        try:
            self.model = Model(MODEL)
            log.info("Kâğıt kollar hazır, short modeli yüklendi (%d özellik)", len(self.model.adlar))
        except Exception as e:  # noqa: BLE001
            log.error("Kâğıt short modeli açılamadı: %s", e)
            self.mesaj.append("⚠️ Kâğıt short kolu kapalı: model dosyası açılamadı. Geniş kol ve asıl model etkilenmez.")
        if data.piyasa() != "futures":
            self.model = None
            self.mesaj.append("🧪 Kâğıt short kolu kapalı: spot veriyle çalışmaz. Geniş kol sürüyor.")

    def _oku(self) -> dict:
        bos = {"acik": [], "gorulen": {}, "surum": SURUM, "bas": data._now_ms(), "gun": None}
        try:
            st = json.loads(DURUM.read_text(encoding="utf-8"))
            if not isinstance(st.get("acik"), list):
                raise ValueError("beklenmeyen içerik")
            return self._gecis({**bos, "surum": 1, **st})
        except FileNotFoundError:
            return bos
        except (OSError, ValueError, AttributeError) as e:
            try:
                os.replace(DURUM, DURUM.with_name(f"canli_kagit_bozuk_{int(time.time())}.json"))
            except OSError:
                pass
            self.mesaj.append(f"⚠️ Kâğıt kolların durum dosyası okunamadı ({type(e).__name__}), kenara alındı; açık kâğıt işlemler sıfırlandı.")
            return bos

    def _gecis(self, st: dict) -> dict:
        """K21: eski sürümün short işlemleri ayıklanır, dosyası saklanır."""
        if st["surum"] == SURUM:
            return st
        st["acik"] = [p for p in st["acik"] if p["kol"] == "genis"]
        kalan = [x for x in self.islemler() if x["kol"] == "genis"]
        if ISLEM.exists():
            os.replace(ISLEM, ISLEM.with_name(f"canli_kagit_eski_{int(time.time())}.csv"))
        if kalan:
            with open(ISLEM, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, ALANLAR, restval="", extrasaction="ignore")
                w.writeheader()
                w.writerows(kalan)
        self.mesaj.append("🧪 Kâğıt short kolu yenilendi: artık yalnız short formasyonu olan zayıf coinde açılır. Eski short sonuçları ayrı dosyada, sayıma girmez.")
        return {k: v for k, v in st.items() if k not in ("sinyal", "atlanan")} | {"surum": SURUM, "bas": data._now_ms()}

    def kaydet(self) -> None:
        with self.kilit:
            atomik_yaz(DURUM, json.dumps(self.st, ensure_ascii=False))

    @staticmethod
    def islemler() -> list[dict]:
        try:
            with open(ISLEM, encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        except FileNotFoundError:
            return []

    # --- ana döngüden (beklemez)
    def tur(self, bot) -> None:
        with self.kilit:
            m, self.mesaj = self.mesaj, []
        for x in m:
            bot.tg.send_sahip(x)
        if self.is_ is None or not self.is_.is_alive():
            self.is_ = threading.Thread(target=self.calis, daemon=True, name="kagit")
            self.is_.start()
        self.gunluk(bot)

    def genis_adaylar(self, bot, aday: list) -> None:
        """G1-G4. Tarama bunu çağırır; buradaki hiçbir hata taramaya geçmez (K3)."""
        try:
            import sade
            for sym, k in sorted(aday, key=lambda x: -x[1]["hacim"]):
                anahtar = f"genis|{sym}|{k['yon']}|{k['t']}"
                with self.kilit:
                    acik = [p["sym"] for p in self.st["acik"] if p["kol"] == "genis"]
                    if anahtar in self.st["gorulen"] or sym in acik or len(acik) >= G_YER:
                        continue
                y, t, dort = k["yon"], k["t"], data.INTERVAL_MS["4h"]
                c = sade.temel_mumlar(sym, "4h", t)
                u = sade.ema_uzaklik(c, t, dort, 200, 200)
                if u is None or not y * u > 0 or bot._ele_genis(sym, {**k, "olcu": []}, c):
                    continue
                f = data.son_fiyat(sym)
                if not abs(f / k["giris"] - 1) <= G_KACTI:
                    continue
                with self.kilit:
                    self.st["gorulen"][anahtar] = data._now_ms()
                    self.st["acik"].append(pozisyon("genis", sym, y, f, G_STOP, G_HEDEF, G_GUN, data._now_ms(), anahtar, formasyon(k)))
                log.info("KÂĞIT GİRİŞ %s", anahtar)
            self.kaydet()
        except Exception as e:  # noqa: BLE001
            log.warning("Kâğıt geniş kol adaylara bakamadı: %s", e)

    def short_adaylar(self, aday: list) -> None:
        """S6. Tarama bunu çağırır; ağ hatası da taramaya geçmez (K3)."""
        try:
            T, puan = self.puan
            for sym, k in sorted(aday, key=lambda x: -x[1]["hacim"]):
                anahtar = f"short|{sym}|{k['yon']}|{k['t']}"
                if k["yon"] > 0 or sym not in puan or puan[sym][0] > S_PAY or not 0 <= k["t"] - T <= PUAN_OMUR:
                    continue
                with self.kilit:
                    if anahtar in self.st["gorulen"] or any(p["kol"] == "short" and p["sym"] == sym for p in self.st["acik"]):
                        continue
                f = data.son_fiyat(sym)
                if not abs(f / k["giris"] - 1) <= G_KACTI:
                    continue
                with self.kilit:
                    self.st["gorulen"][anahtar] = data._now_ms()
                    self.st["acik"].append(pozisyon("short", sym, -1, f, puan[sym][1], S_HEDEF, S_GUN, data._now_ms(), anahtar, formasyon(k)))
                log.info("KÂĞIT GİRİŞ %s", anahtar)
            self.kaydet()
        except Exception as e:  # noqa: BLE001
            log.warning("Kâğıt short kolu adaylara bakamadı: %s", e)

    # --- yan iş parçacığı
    def calis(self) -> None:
        for ad, f in (("takip", self.takip), ("puan", self.sinyal)):
            if ad != "takip" and self.model is None:
                continue
            try:
                f()
            except Exception as e:  # noqa: BLE001
                log.warning("Kâğıt %s adımı: %s: %s", ad, type(e).__name__, e)

    def takip(self) -> None:
        an = data._now_ms()
        if an // DK5 == self.takip_t:
            return
        with self.kilit:
            acik = list(self.st["acik"])
        with ThreadPoolExecutor(4) as h:
            list(h.map(self._takip_bir, acik))
        self.takip_t = an // DK5
        with self.kilit:
            self.st["gorulen"] = {k: t for k, t in self.st["gorulen"].items() if t > an - 2 * GUN}
        self.kaydet()

    def _takip_bir(self, p: dict) -> None:
        try:
            an, q = data._now_ms(), dict(p)
            try:
                m = [(c.time, c.open, c.high, c.low, c.close) for c in data.fetch_beri(p["sym"], "5m", max(p["son"] + 1, p["t0"]))]
            except requests.HTTPError as e:      # listeden kalkan coin: 400. Ağ kopukluğu buraya düşmez, işlem açık kalır
                if e.response is None or e.response.status_code != 400 or an - max(p["son"], p["t0"]) < KAYIP:
                    raise
                m = []
            s = ilerlet(q, m)
            if s is None and an - max(q["son"], q["t0"]) > KAYIP:
                s = "KALKTI", q["fiyat"], max(q["son"], q["t0"])
            if s is None:
                p.update(son=q["son"], fiyat=q["fiyat"])
                return
            sonuc, x, t = s
            fon = 0.0 if data.piyasa() != "futures" else sum(o for z, o in fonlama(p["sym"], p["t0"], t + DK5) if p["t0"] < z <= t)
            r = (p["y"] * (x / p["e"] - 1) - MASRAF - p["y"] * fon) / p["u"]
            self._yaz(p, sonuc, r, t + DK5)
            with self.kilit:
                self.st["acik"] = [a for a in self.st["acik"] if a["anahtar"] != p["anahtar"]]
        except Exception as e:  # noqa: BLE001  işlem açık kalır, sonraki 5 dakikada yeniden denenir
            log.debug("Kâğıt %s takip edilemedi: %s", p["sym"], e)

    def _yaz(self, p: dict, sonuc: str, r: float, t: int) -> None:
        with self.kilit:
            if any(x["anahtar"] == p["anahtar"] for x in self.islemler()):
                return
            yeni = not ISLEM.exists()
            with open(ISLEM, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if yeni:
                    w.writerow(ALANLAR)
                w.writerow([p["kol"], p["sym"], "UP" if p["y"] > 0 else "DOWN", p["t0"], p["e"], p["stop"], p["hedef"], sonuc, round(r, 4), t, p["anahtar"], p.get("formasyon", "")])

    def _tamamla(self, sym: str, T: int) -> bool:
        """S2-S3: coinin serisini T'de kapanan muma kadar getir."""
        m = self.mum.get(sym, [])
        if m and m[-1][0] >= T - SAAT:
            return True
        yeni = saatlik(sym, m[-1][0] + SAAT if m else T - SAATLIK * SAAT)
        self.mum[sym] = (m + yeni)[-SAATLIK - 24:]
        return bool(self.mum[sym]) and self.mum[sym][-1][0] >= T - SAAT

    def _topla(self, coinler: list, f) -> dict:
        def bir(s):
            try:
                return s, f(s)
            except data.HizSiniri:
                raise
            except Exception as e:  # noqa: BLE001
                log.debug("Kâğıt %s verisi yok: %s", s, e)
                return s, None
        with ThreadPoolExecutor(4) as h:
            return dict(h.map(bir, coinler))

    def sinyal(self) -> None:
        """S1-S5."""
        an = data._now_ms()
        T = an // DILIM * DILIM
        if not self.liste or an - self.liste_t > SAAT:
            self.liste, self.liste_t = liste(), an
            self.mum = {s: m for s, m in self.mum.items() if s in self.liste}
        bos = [s for s in sorted(self.liste, key=lambda s: s != "BTCUSDT") if s not in self.mum]
        if bos:                                                    # K13: ilk doldurma parça parça
            self._topla(bos[:PARCA], lambda s: self._tamamla(s, an // SAAT * SAAT))
        if self.puan[0] >= T or an < T + 15_000 or len(bos) > PARCA:
            return
        tam = [s for s, v in self._topla(list(self.liste), lambda s: self._tamamla(s, T)).items() if v]
        fon = {s: v for s, v in self._topla(tam, lambda s: fonlama(s, T - 14 * GUN, T - 1)).items() if v is not None}
        if "BTCUSDT" not in tam or len(fon) < max(COIN_AZ, TAM * len(self.liste)):
            log.warning("Kâğıt short: veri eksik (%d/%d coin), yeniden denenecek", len(fon), len(self.liste))
            return
        self.puan = T, self.sec(T, fon)
        log.info("Kâğıt short: %d coin puanlandı", len(self.puan[1]))

    def sec(self, T: int, fon: dict) -> dict:
        import numpy as np
        btc, ad, satir = np.log(izgara(self.mum["BTCUSDT"], T)[2]), [], []
        for s in sorted(fon):
            if s == "BTCUSDT":
                continue
            x = izgara(self.mum[s], T)
            if np.isnan(x[2, -1]):
                continue
            f = ozellikler(x, btc, [z for z, _ in fon[s]], [o for _, o in fon[s]], T, self.liste[s])
            ilk = np.flatnonzero(~np.isnan(x[2]))[0]
            if f["_q24"] >= HACIM_AZ and SAATLIK - 1 - ilk >= YAS_AZ and f["_sg"] > OYNAK_AZ:
                ad.append(s)
                satir.append(f)
        if len(ad) < COIN_AZ:
            log.warning("Kâğıt short: sıralanacak coin az (%d)", len(ad))
            return {}
        p = self.model.puanla(satir)
        return {s: (float(v), float(min(max(S_STOP * f["_s24"], .01), .45))) for s, f, v in zip(ad, satir, p)}

    # --- T4
    def ozet(self, kutu: list[dict]) -> str:
        """kutu: kutu_13'ün aynı dönemdeki kâğıt sonuçları."""
        rows, out = self.islemler(), []
        r = {k: [float(x["r"]) for x in rows if x["kol"] == k] for k in KOLLAR}
        with self.kilit:
            acik = {k: sum(p["kol"] == k for p in self.st["acik"]) for k in KOLLAR}
            gun = max((data._now_ms() - self.st["bas"]) / GUN, 0)
        yaz = lambda v: f"{len(v)} işlem, kârda %{100 * sum(x > 0 for x in v) / len(v):.0f}, {sum(v):+.1f}R" if v else "kapanan yok"      # noqa: E731
        for k, ad in KOLLAR.items():
            out.append(f"• {ad}: {yaz(r[k])}, {acik[k]} açık")
        hep = [float(x["r"]) for x in kutu] + r["short"] + r["genis"]
        out.append(f"• Şimdiki modelle birlikte: {yaz(hep)}" + (f" (ayda {sum(hep) / gun * 30.4:+.0f}R hızında)" if hep and gun >= 14 else ""))
        out.append(f"Karar için en az 3 ay ve 1000 kapanan işlem: {gun:.0f}. gün, {len(hep)} işlem")
        return "\n".join(out)

    def gunluk(self, bot) -> None:
        bugun = datetime.fromtimestamp(data._now_ms() / 1000, bot.a.tz).date().isoformat()
        with self.kilit:
            once, self.st["gun"] = self.st["gun"], bugun
        if once in (None, bugun):
            return
        import sade
        bas = datetime.fromtimestamp(self.st["bas"] / 1000, bot.a.tz).replace(tzinfo=None)

        def sonra(x):
            try:
                return datetime.strptime(x["giris_zamani"], "%d.%m.%Y %H:%M") >= bas.replace(second=0, microsecond=0)
            except ValueError:
                return False
        bot.tg.send_sahip("🧪 <b>Kâğıt deneme</b> (borsaya emir gitmez)\n" + self.ozet([x for x in sade.islemler() if x["kurgu"] == sade.KURGU and sonra(x)]))
        self.kaydet()
