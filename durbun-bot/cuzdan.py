"""Cüzdan bağlantısı: botun emirlerini Binance USDⓈ-M vadeli hesabında uygular (SADE_ALGORITMA.md B1-B8).

Modlar (.env CUZDAN_MOD): kapali (varsayılan, sadece kâğıt) | demo (Binance Demo Trading, sahte para) | gercek
(panel, kâğıt sonuç şartları sağlanmadan açmaz; onay kuralın adıdır: CUZDAN_ONAY=kutu_13, kural değişince geçersiz olur).

İşleyiş:
  bot işlem açınca         -> hemen dolacak LIMIT (fiyatın biraz ötesi) + STOP_MARKET (closePosition); 15 dk'da dolmazsa silinir
                              miktar: KASA x CUZDAN_RISK % x işlemin risk payı / stop mesafesi (KASA sabittir)
  emir dolunca             -> hedeflere reduceOnly LIMIT: dörtte biri TP1, kalanı son hedef (geniş stopta tamamı tek hedef)
  TP1 gelince              -> kalanın stopu giriş fiyatına çekilir (B6b)
  pozisyon kapanınca       -> o coindeki kalan emirler iptal
  bot kaydı kapatınca      -> dolmamış emir iptal, açık kalan pozisyon piyasadan kapatılır
  kapandıktan 1 dk sonra   -> borsadaki gerçek alış satışlar okunur, canli_dolum_sade.csv'ye yazılır (B9)
Hata durumları: emir yanıtı gelmezse kimliğiyle borsaya sorulur (varsa takibe alınır, çift emir verilmez); bot emirle
kayıt arasında kapanırsa açılışta aynı kimlikle bulunur; kaldıraç yüksekse düşürülür; istek sınırında (429/418)
beklenir; konamayan stop ve TP her turda yeniden denenir; stop 10 dakikada bir kontrol edilir.
Acil durdurma: Telegram'da sahip /acil yazarsa botun açtığı her şey kapanır, /devam yazılana kadar yeni emir yok.
Güvenlik: tek yönlü mod, izole marj, coin başına tek pozisyon, en fazla CUZDAN_TOPLAM emir + pozisyon, günlük zarar
sınırı (kasanın CUZDAN_GUNLUK_ZARAR %'i, açık zarar dahil), gerçek hesapta risk en çok %0,5, gerçek modda çekim izni açık anahtar reddedilir.
API anahtarı bu bilgisayarda Windows DPAPI ile şifreli saklanır (cuzdan_anahtar.dat); hiçbir yere gönderilmez.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import json
import logging
import os
import re
import time
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal
from pathlib import Path
from urllib.parse import urlencode

import requests

from guvenli_dosya import atomik_yaz

log = logging.getLogger("cuzdan")
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
ANAHTAR_DOSYA = HERE / "cuzdan_anahtar.dat"
ACIL_DOSYA = HERE / "cuzdan_acil.json"
DOLUM_DOSYA = HERE / "canli_dolum_sade.csv"
URL = {"demo": "https://demo-fapi.binance.com", "gercek": "https://fapi.binance.com"}
MOD_AD = {"kapali": "kapalı", "demo": "DEMO (sahte para)", "gercek": "GERÇEK HESAP"}


# ---------------------------------------------------------------- anahtar saklama
def _dpapi(veri: bytes, sifrele: bool) -> bytes:
    """Windows'ta anahtarı kullanıcı hesabına bağlı şifreler (başka bilgisayarda/kullanıcıda açılmaz)."""
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    tampon = ctypes.create_string_buffer(veri, len(veri))
    giris, cikis = BLOB(len(veri), tampon), BLOB()
    crypt = ctypes.windll.crypt32
    f = crypt.CryptProtectData if sifrele else crypt.CryptUnprotectData
    if not f(ctypes.byref(giris), None, None, None, None, 0, ctypes.byref(cikis)):
        raise OSError("Anahtar şifrelenemedi/çözülemedi (DPAPI)")
    try:
        return ctypes.string_at(cikis.pbData, cikis.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(cikis.pbData)


def _kapat(b: bytes) -> tuple[str, str]:
    if os.name == "nt":
        return "dpapi", base64.b64encode(_dpapi(b, True)).decode()
    return "yok", base64.b64encode(b).decode()  # Windows dışı (test/sunucu): dosya izni 600


def _ac(koruma: str, s: str) -> bytes:
    b = base64.b64decode(s)
    return _dpapi(b, False) if koruma == "dpapi" else b


def _dosya() -> dict:
    try:
        return json.loads(ANAHTAR_DOSYA.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def anahtar_kaydet(mod: str, key: str, secret: str) -> None:
    d = _dosya()
    koruma, veri = _kapat(json.dumps({"key": key.strip(), "secret": secret.strip()}).encode())
    d[mod] = {"koruma": koruma, "veri": veri, "t": int(time.time())}
    ANAHTAR_DOSYA.write_text(json.dumps(d), encoding="utf-8")
    try:
        os.chmod(ANAHTAR_DOSYA, 0o600)
    except OSError:
        pass


def anahtar_oku(mod: str) -> tuple[str, str] | None:
    e = _dosya().get(mod)
    if not e:
        return None
    try:
        j = json.loads(_ac(e["koruma"], e["veri"]))
        return j["key"], j["secret"]
    except Exception as ex:  # noqa: BLE001
        log.warning("Cüzdan anahtarı okunamadı (%s): %s", mod, ex)
        return None


def anahtar_sil(mod: str) -> None:
    d = _dosya()
    d.pop(mod, None)
    ANAHTAR_DOSYA.write_text(json.dumps(d), encoding="utf-8")


def anahtar_maske(mod: str) -> str:
    a = anahtar_oku(mod)
    return f"{a[0][:4]}…{a[0][-4:]}" if a else ""


# ---------------------------------------------------------------- Binance vadeli REST
def _simdi_ms() -> int:
    """Binance saati (kayıtlardaki süreler bununla yazılır, katalog 63)."""
    import data
    return data._now_ms()


def _ip_kalan() -> float:
    try:
        import data
        return data.yasak_kalan()
    except Exception:  # noqa: BLE001
        return 0.0


def _ip_bekle(sn: float, neden: str) -> None:
    try:
        import data
        data.ip_bekle(sn, neden, yasak=True)
    except Exception:  # noqa: BLE001
        pass


class BorsaHata(Exception):
    def __init__(self, code, msg):
        super().__init__(f"{code}: {msg}")
        self.code, self.msg = code, msg


def _ondalik(x) -> Decimal:
    return Decimal(str(x))


def _yaz(d: Decimal) -> str:
    s = format(d.normalize(), "f")
    return s


class Borsa:
    def __init__(self, mod: str, key: str, secret: str, oturum=None):
        self.mod, self.key, self.secret = mod, key, secret.encode()
        self.base = os.getenv("CUZDAN_DEMO_URL", URL["demo"]) if mod == "demo" else URL["gercek"]
        self.http = oturum or requests.Session()
        self.fark = 0  # sunucu saati - yerel saat (ms)
        self._bilgi: dict = {}
        self.bekle = 0.0  # istek sınırı aşıldı: bu zamana kadar istek gönderme
        self.koruma = False  # True: stop/kapatma istekleri, veri tarafının beklemesini dinlemez (katalog 36)

    def imza(self, sorgu: str) -> str:
        return hmac.new(self.secret, sorgu.encode(), hashlib.sha256).hexdigest()

    def istek(self, metod: str, yol: str, imzali: bool = True, base: str | None = None, **p):
        p = {k: v for k, v in p.items() if v is not None}
        if time.time() < self.bekle:
            raise BorsaHata(-1003, f"istek sınırı: {int(self.bekle - time.time())} sn bekleniyor")
        ortak = _ip_kalan()  # veri istekleri aynı IP'den: veri tarafı hız sınırına takıldıysa cüzdan da bekler
        if ortak > 0 and not self.koruma:
            raise BorsaHata(-1003, f"istek sınırı (veri): {int(ortak)} sn bekleniyor")
        for deneme in range(2):
            q = dict(p)
            if imzali:
                q["timestamp"] = int(time.time() * 1000) + self.fark
                q["recvWindow"] = 5000
            sorgu = urlencode(q)
            if imzali:
                sorgu += "&signature=" + self.imza(sorgu)
            r = self.http.request(metod, f"{base or self.base}{yol}?{sorgu}",
                                  headers={"X-MBX-APIKEY": self.key}, timeout=15)
            if r.status_code in (418, 429):  # istek sınırı / geçici IP yasağı: bekle
                try:
                    sn = float(r.headers.get("Retry-After") or 0)
                except ValueError:
                    sn = 0
                self.bekle = time.time() + (sn or (300 if r.status_code == 418 else 60))
                _ip_bekle(self.bekle - time.time(), f"cüzdan HTTP {r.status_code}")  # veri istekleri de dursun
                raise BorsaHata(-1003, f"istek sınırı aşıldı (HTTP {r.status_code}), bekleniyor")
            try:
                j = r.json()
            except ValueError:
                raise BorsaHata(r.status_code, r.text[:200]) from None
            if isinstance(j, dict) and isinstance(j.get("code"), int) and j["code"] < 0:
                if j["code"] == -1021 and deneme == 0:  # saat farkı
                    self.saat_esitle()
                    continue
                raise BorsaHata(j["code"], j.get("msg", ""))
            if r.status_code >= 400:
                raise BorsaHata(r.status_code, str(j)[:200])
            return j
        raise BorsaHata(-1021, "saat eşitlenemedi")

    def saat_esitle(self) -> None:
        t = self.istek("GET", "/fapi/v1/time", imzali=False)["serverTime"]
        self.fark = int(t - time.time() * 1000)

    # --- bilgiler
    def bilgi(self, sym: str) -> dict:
        if not self._bilgi:
            for s in self.istek("GET", "/fapi/v1/exchangeInfo", imzali=False)["symbols"]:
                f = {x["filterType"]: x for x in s["filters"]}
                self._bilgi[s["symbol"]] = {
                    "tick": _ondalik(f["PRICE_FILTER"]["tickSize"]),
                    "step": _ondalik(f["LOT_SIZE"]["stepSize"]),
                    "min_adet": _ondalik(f["LOT_SIZE"]["minQty"]),
                    "min_tutar": float((f.get("MIN_NOTIONAL") or {}).get("notional", 5)),
                    "durum": s.get("status")}
        if sym not in self._bilgi:
            raise BorsaHata(-1121, f"{sym} vadelide yok")
        return self._bilgi[sym]

    def fiyat_yuvarla(self, sym: str, x: float) -> str:
        t = self.bilgi(sym)["tick"]
        return _yaz((_ondalik(x) / t).quantize(Decimal(1), rounding="ROUND_HALF_UP") * t)

    def adet_yuvarla(self, sym: str, x: float) -> Decimal:
        st = self.bilgi(sym)["step"]
        return (_ondalik(x) / st).quantize(Decimal(1), rounding=ROUND_DOWN) * st

    def bakiye(self) -> dict:
        """USDT: cuzdan (kapanan işlemlerle), toplam (açık kâr/zarar dahil) ve kullanılabilir. Açık kâr/zarar okunamazsa
        "acik" None olur (katalog 72). crossUnPnl izole pozisyonları saymaz, bu yüzden pozisyonlardan toplanır (katalog 71)."""
        for yol in ("/fapi/v3/balance", "/fapi/v2/balance"):
            try:
                for b in self.istek("GET", yol):
                    if b["asset"] == "USDT":
                        c, acik = float(b["balance"]), self.acik_kar()
                        return {"cuzdan": c, "acik": acik, "toplam": c + (acik or 0.0), "kullanilabilir": float(b["availableBalance"])}
                return {"toplam": 0.0, "kullanilabilir": 0.0}
            except BorsaHata as e:
                if yol.endswith("v2/balance") or e.code not in (404, -5000, -1000):
                    raise
        return {"toplam": 0.0, "kullanilabilir": 0.0}

    def acik_kar(self) -> float | None:
        """USDT pozisyonlarının açık kâr/zararı; okunamazsa None."""
        try:
            return sum(float(x["unRealizedProfit"] if "unRealizedProfit" in x else x["unrealizedProfit"])
                       for x in self.pozisyonlar() if x["symbol"].endswith("USDT"))
        except (requests.RequestException, BorsaHata, KeyError, TypeError, ValueError) as e:
            log.warning("Cüzdan: açık kâr/zarar okunamadı: %s", e)
            return None

    def alis_satis(self, sym: str, bas: int, son: int) -> list[dict]:
        """Bu coinde iki an arasındaki gerçekleşen işlemler. Borsa en çok 7 günlük verir (katalog 76)."""
        out, hafta = {}, 7 * 86_400_000 - 1
        while bas <= son:
            for x in self.istek("GET", "/fapi/v1/userTrades", symbol=sym, startTime=bas, endTime=min(son, bas + hafta), limit=1000):
                out[x["id"]] = x
            bas += hafta + 1
        return sorted(out.values(), key=lambda x: (x["time"], x["id"]))

    def fonlama(self, sym: str, bas: int, son: int) -> float:
        """İki an arasında ödenen (−) / alınan (+) fonlama, USDT."""
        return sum(float(x["income"]) for x in self.istek("GET", "/fapi/v1/income", symbol=sym, incomeType="FUNDING_FEE",
                                                          startTime=bas, endTime=son, limit=1000))

    def pozisyonlar(self, sym: str | None = None) -> list[dict]:
        for yol in ("/fapi/v3/positionRisk", "/fapi/v2/positionRisk"):
            try:
                return [x for x in self.istek("GET", yol, symbol=sym) if float(x["positionAmt"]) != 0]
            except BorsaHata as e:
                if yol.endswith("v2/positionRisk") or e.code not in (404, -5000, -1000):
                    raise
        return []

    def pozisyon(self, sym: str) -> float:
        return sum(float(x["positionAmt"]) for x in self.pozisyonlar(sym))

    def cift_yon(self) -> bool:
        return bool(self.istek("GET", "/fapi/v1/positionSide/dual").get("dualSidePosition"))

    def izinler(self) -> dict:
        """Sadece gerçek hesap: anahtarın izinleri (çekim izni açık mı?)."""
        return self.istek("GET", "/sapi/v1/account/apiRestrictions", base="https://api.binance.com")

    def hazirla_sembol(self, sym: str, kaldirac: int) -> None:
        try:
            self.istek("POST", "/fapi/v1/marginType", symbol=sym, marginType="ISOLATED")
        except BorsaHata as e:
            if e.code != -4046:  # zaten izole
                raise
        self.istek("POST", "/fapi/v1/leverage", symbol=sym, leverage=kaldirac)

    # --- emirler
    def limit(self, sym, side, adet, fiyat, cid, reduce=False):
        return self.istek("POST", "/fapi/v1/order", symbol=sym, side=side, type="LIMIT", timeInForce="GTC",
                          quantity=_yaz(adet), price=fiyat, newClientOrderId=cid,
                          reduceOnly="true" if reduce else None)

    def piyasa_kapat(self, sym, side, adet):
        return self.istek("POST", "/fapi/v1/order", symbol=sym, side=side, type="MARKET",
                          quantity=_yaz(adet), reduceOnly="true")

    def stop(self, sym, side, tetik, cid):
        """Pozisyonun tamamını kapatan stop (Aralık 2025'ten beri koşullu emirler algo servisinden)."""
        return self.istek("POST", "/fapi/v1/algoOrder", algoType="CONDITIONAL", symbol=sym, side=side,
                          type="STOP_MARKET", triggerPrice=tetik, closePosition="true", workingType="MARK_PRICE",
                          clientAlgoId=cid)

    def emir(self, sym, oid):
        return self.istek("GET", "/fapi/v1/order", symbol=sym, orderId=oid)

    def emir_cid(self, sym, cid):
        """Emir kimliğiyle sorgu (zaman aşımında emir gitti mi?). Yoksa None."""
        try:
            return self.istek("GET", "/fapi/v1/order", symbol=sym, origClientOrderId=cid)
        except BorsaHata as e:
            if e.code in (-2013, -2011):  # emir yok
                return None
            raise

    def acik_stoplar(self, sym):
        """Bu coinde borsada bekleyen koşullu (algo) emirler."""
        r = self.istek("GET", "/fapi/v1/openAlgoOrders", symbol=sym)
        return r.get("orders", r) if isinstance(r, dict) else r

    def acik_emirler(self, sym: str | None = None):
        """Hesaptaki ya da bir coindeki bütün bekleyen limit emirler."""
        return self.istek("GET", "/fapi/v1/openOrders", symbol=sym)

    def iptal(self, sym, oid):
        try:
            return self.istek("DELETE", "/fapi/v1/order", symbol=sym, orderId=oid)
        except BorsaHata as e:
            if e.code != -2011:  # zaten yok
                raise

    def algo_iptal(self, algo_id):
        try:
            return self.istek("DELETE", "/fapi/v1/algoOrder", algoId=algo_id)
        except BorsaHata as e:
            if e.code not in (-2011, -2013):
                raise

    def hepsini_iptal(self, sym):
        """Bu coinde botun kendi emirleri (kimliği mh, ms, mt, mg, mk ile başlar). Kullanıcının emrine dokunulmaz (katalog 128).
        Kimliği okunamayan stop botun sayılır: pozisyonsuz kalan stop sonra açılan işlemi kapatırdı."""
        for o in self.acik_emirler(sym) or []:
            if str(o.get("clientOrderId", "")).startswith(("mh", "mt")):
                self.iptal(sym, o["orderId"])
        for a in self.acik_stoplar(sym) or []:
            if str(a.get("clientAlgoId") or "ms").startswith(("ms", "mt", "mg", "mk")) and _tam_stop(a):
                self.algo_iptal(a["algoId"])


def _tam_stop(o: dict) -> bool:
    """Pozisyonun tamamını kapatan stop mu? Kâr-al emri stop sayılmaz (katalog 128)."""
    return (o.get("orderType") or o.get("type") or "STOP_MARKET") == "STOP_MARKET" and str(o.get("closePosition", True)).lower() == "true"


def baglanti_testi(mod: str, key: str, secret: str) -> list[str]:
    """Panelin 'Bağlantıyı test et' düğmesi: bakiye, pozisyon modu, izinler."""
    b = Borsa(mod, key, secret)
    out = []
    b.saat_esitle()
    bk = b.bakiye()
    out.append(f"✅ Bağlandı ({MOD_AD[mod]}): bakiye {bk['toplam']:,.2f} USDT, kullanılabilir {bk['kullanilabilir']:,.2f}")
    out.append("❌ Hesap 'çift yönlü (hedge)' pozisyon modunda. Binance vadeli ayarlarından 'Tek yönlü'ye geç."
               if b.cift_yon() else "✅ Pozisyon modu: tek yönlü")
    poz = b.pozisyonlar()
    out.append(f"ℹ️ Açık pozisyon: {len(poz)}" + (" (" + ", ".join(p['symbol'] for p in poz[:8]) + ")" if poz else ""))
    if mod == "gercek":
        iz = b.izinler()
        out.append("❌ ÇEKİM İZNİ AÇIK! Bu anahtarı kullanma; Binance'te çekim iznini kapat." if iz.get("enableWithdrawals")
                   else "✅ Çekim izni kapalı")
        out.append("✅ Vadeli işlem izni açık" if iz.get("enableFutures") else "❌ Vadeli işlem izni kapalı")
        out.append("✅ IP kısıtlı" if iz.get("ipRestrict") else "⚠️ IP kısıtı yok (önerilir: sadece kendi IP'n)")
    return out


# ---------------------------------------------------------------- uygulayıcı (canlı motor çağırır)
BILINMEZ = (-1000, -1001, -1006, -1007)      # Binance: "istek ulaştı, sonucu belli değil" (katalog 34)
KURALLAR = {"karma": "karma_2", "eth": "kutudan_3", "kutudan": "kutudan_2", "kutu_13": "kutu_13"}      # KUTUDAN_KUTUYA.md M1: .env MODEL → kural adı
KARMA_FILTRELI = "karma_1"      # FIB_YONTEMI.md T1: karma, TREND_FILTRE=1
FIB, FIB_YER = "|fib|", 10      # FIB_YONTEMI.md F7: 0,618 emirlerinin anahtarı ve kendi yeri; yalnız Demo
KURAL = "kutu_13"     # sade.KURGU ile aynı, kural_sec yazar; gerçek hesap onayı bu ada verilir (katalog 19)
YER = "30"            # sade.YER toplamı: 10 + 5 + 5 + 5 + 5; karmada 10 yer de kutudan kutuya (kural_sec yazar)


RISK_COK = {"demo": 3.0, "gercek": 0.5}      # işlem başı en çok risk, % (katalog 70)
RISK_ONERI = 1.0
TOPLAM_RISK = 10.0     # B2b: açık ve bekleyen işlemlerin riski birlikte kasanın en çok %10'u


def risk_hatasi(mod: str, risk: float, kaldirac: int) -> str:
    """Panel: kabul edilmeyecek risk ayarının açıklaması, sorun yoksa boş."""
    cok = RISK_COK.get(mod, 3.0)
    if not 0 < risk <= cok:
        return f"İşlem başı risk 0'dan büyük, en çok %{cok:g} olmalı ({MOD_AD.get(mod, mod)})."
    return "" if 1 <= kaldirac <= 20 else "Kaldıraç 1-20 arasında olmalı."


DOLUM_ALAN = ["sembol", "yon", "hesap", "kapanis", "kagit_giris", "borsa_giris", "giris_farki_r", "borsa_cikis", "adet", "fonlama",
              "net_usdt", "borsa_r", "tam", "key", "kurgu"]


def dolum_hesapla(k: dict, islem: list[dict], fonlama: float) -> dict:
    """B9: gerçekleşen alış satışlardan giriş/çıkış fiyatı ve net R. Girişten sonra adet kadarı çıkış sayılır, fazlası
    (sonradan elle açılan işlem) sayılmaz. R'nin paydası kâğıttaki stop mesafesidir: iki sonuç karşılaştırılabilsin."""
    y, adet, yan = (1 if k["up"] else -1), float(k["adet"]), "BUY" if k["up"] else "SELL"
    top = {True: [0.0, 0.0], False: [0.0, 0.0]}      # giriş / çıkış: adet, tutar
    masraf = 0.0
    for x in islem:
        t, q = top[x["side"] == yan], float(x["qty"])
        q = min(q, adet - t[0])
        if q <= 1e-12:
            continue
        t[0] += q
        t[1] += q * float(x["price"])
        oran = q / float(x["qty"])
        # komisyon BNB ile ödendiyse tutarın %0,05'i sayılır (normal piyasa komisyonu)
        masraf += float(x["commission"]) * oran if x.get("commissionAsset") == "USDT" else q * float(x["price"]) * 0.0005
    (gq, gt), (cq, ct) = top[True], top[False]
    tam = gq >= adet * 0.999 and cq >= adet * 0.999
    risk = abs(k["giris"] - k["stop"])
    g, c = gt / gq if gq else None, ct / cq if cq else None
    net = y * (ct - gt) - masraf + fonlama if tam else None
    return {"tam": tam, "borsa_giris": g, "borsa_cikis": c, "net_usdt": net,
            "giris_farki_r": y * (g - k["giris"]) / risk if g and risk else None,
            "borsa_r": net / (adet * risk) if tam and risk else None}


def kasa_oku() -> float:
    """B3: riskin hesaplandığı sabit kasa (panel > Ayarlar). Boş ya da geçersizse 1000 USDT."""
    try:
        x = float(os.getenv("KASA", "").strip().replace(",", ".") or 1000)
    except ValueError:
        return 1000.0
    return x if 10 <= x <= 1e9 else 1000.0


def _ayar(ad: str, vars_: float) -> float:
    """Katalog 136: elle yazılmış ayar. Virgül kabul edilir, okunamayan değer yerine varsayılan kullanılır."""
    try:
        x = float(os.getenv(ad, "").strip().replace(",", ".") or vars_)
        if 0 <= x < 1e9:
            return x
    except ValueError:
        pass
    log.warning("Ayar okunamadı: %s, %g kullanılıyor", ad, vars_)
    return vars_


def guvenli_kaldirac(istenen: int, stop_oran: float) -> int:
    """B3: izole marjda tasfiye ≈ 1/kaldıraç − bakım payı. Stop, tasfiyeden %20 + 2 puan önce kalsın."""
    return max(1, min(istenen, int(1 / (1.2 * stop_oran + 0.02))))


def _oz(key: str, n: int = 20) -> str:
    """Kurulumun borsa emir kimliğinde kullanılan özeti: aynı kurulum her zaman aynı kimlik."""
    return hashlib.md5(key.encode()).hexdigest()[:n]


def kayit_modu(st: dict) -> str | None:
    """Borsada açık kalan kayıtların hesabı (demo / gercek); kayıt yoksa ya da yazmıyorsa None."""
    m = {k.get("mod") for ad in ("borsa", "borsa_belirsiz") for k in (st.get(ad) or {}).values()} - {None}
    return "gercek" if "gercek" in m else m.pop() if m else None


def dolumlar() -> list[dict]:
    try:
        with open(DOLUM_DOSYA, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def trend_acik(deger: str | None) -> bool:
    """T1: boş ya da tanınmayan değer kapalı sayılır."""
    d = (deger or "0").strip()
    if d not in ("0", "1"):
        log.warning("TREND_FILTRE ayarı tanınmadı (%s), kapalı sayılıyor", d[:20])
    return d == "1"


def kural_sec(model: str | None, trend: str | None = None) -> str:
    global KURAL, YER
    m = (model or "karma").strip().lower()
    if m not in KURALLAR:
        log.warning("MODEL ayarı tanınmadı (%s), karma kullanılıyor", m[:20])
    KURAL = KURALLAR.get(m, KURALLAR["karma"])
    YER = "40" if KURAL == KURALLAR["karma"] else "30"
    if KURAL == KURALLAR["karma"] and trend_acik(trend):
        KURAL = KARMA_FILTRELI
    return KURAL


def _kapanis(ex: dict | None) -> dict:
    """A9b: işlemin kendi kapanış kuralı (paylar, TP1'den sonra stop girişe). Önceki kuralın kaydında yoktur (katalog 167)."""
    return {a: ex[a] for a in ("paylar", "girise", "surer") if a in (ex or {})}


def yer_oku(env) -> str:
    """Katalog 87: en fazla emir + pozisyon. Önceki sürümlerin varsayılanı (25, 15, 10) sayılmaz, kullanıcının kendi yazdığı sınır geçerli kalır."""
    for ad, vars_ in (("CUZDAN_TOPLAM", ""), ("CUZDAN_ACIK", "25"), ("CUZDAN_YER", "15"), ("CUZDAN_EN_COK", "10")):
        if x := (env.get(ad) or "").strip():
            return YER if x == vars_ else x
    return YER


class Uygulayici:
    yok_sn = 45        # "pozisyon yok" yanıtı bu kadar sonra ikinci kez doğrulanır (katalog 125)

    def __init__(self, tg, st: dict, borsa: Borsa | None = None):
        self.tg, self.st = tg, st
        self.mod = os.getenv("CUZDAN_MOD", "kapali").strip().lower()
        self.risk = _ayar("CUZDAN_RISK", 1)
        self.kaldirac = max(1, int(_ayar("CUZDAN_KALDIRAC", 5)))
        self.gunluk_zarar = _ayar("CUZDAN_GUNLUK_ZARAR", 5)
        self.risk = min(self.risk, RISK_COK.get(self.mod, self.risk))      # katalog 70
        try:
            self.max_poz = int(float(yer_oku(os.environ).replace(",", ".")))
        except ValueError:
            self.max_poz = int(YER)
        self.kasa = kasa_oku()
        self.stop_kontrol_sn = 600
        self.b = borsa
        self.hazir = False
        self.sahipsiz_t = 0.0   # son sahipsiz emir kontrolü
        self.onden = ""         # stopu emirden önce gönderilen son işlem (katalog 127)
        self.son_deneme = 0.0
        self.hata = ""
        self.k = st.setdefault("borsa", {})  # key -> kayıt
        self.belirsiz = st.setdefault("borsa_belirsiz", {})   # key -> gönderilmek üzere / sonucu bilinmeyen emir (B1)
        for k in self.k.values():
            k.pop("stop_bakildi", None)         # katalog 165: açılıştan sonraki ilk turda her stop borsadan sorulur
        if self.mod not in ("demo", "gercek"):
            self.mod = "kapali"
        onay = os.getenv("CUZDAN_ONAY", "")
        self.yeni_emir = self.mod != "gercek" or onay == KURAL
        self.neden = "onay önceki kurala ait"
        self.eski_hesap = False
        if self.mod != "kapali":
            for k in [*self.k.values(), *self.belirsiz.values()]:
                k.setdefault("mod", self.mod)
        m = kayit_modu(st)
        if self.mod != "kapali" and m and m != self.mod:      # katalog 65: hesap değişti, eski hesapta işlem açık
            self.mod, self.yeni_emir, self.eski_hesap = m, False, True
            self.neden = f"{MOD_AD[m]} hesabında açık işlem var"
        elif self.mod == "gercek" and not self.yeni_emir:
            self.hata = "gerçek hesap onayı bu kural için verilmemiş, yeni emir gönderilmez"
            if not (onay and (self.k or self.belirsiz)):      # eski onayla açılmış işlem kaldıysa yalnız onlar izlenir
                self.mod = "kapali"

    @property
    def acik(self) -> bool:
        return self.mod != "kapali"

    def durum(self) -> str:
        if not self.acik:
            return "💤 Cüzdan bağlantısı kapalı (sadece kâğıt test)" + (f" · {self.hata}" if self.hata else "")
        return (f"🔗 Cüzdan: <b>{MOD_AD[self.mod]}</b> · kasa {self.kasa:g} USDT, risk %{self.risk:g} (işleme göre bunun 0,12-0,8'i), toplam en çok %{TOPLAM_RISK:g}"
                + (f" (⚠️ önerilen %{RISK_ONERI:g}, panel > Cüzdan)" if self.risk > RISK_ONERI else "") + f" · {self.kaldirac}x izole · "
                f"en fazla {self.max_poz} pozisyon · günlük zarar sınırı %{self.gunluk_zarar:g}"
                + ("" if self.yeni_emir else f" · ⚠️ {self.neden}: yalnız açık kalan işlemler izlenir, yeni emir gönderilmez")
                + ("" if self.hazir or not self.yeni_emir else f" · ⚠️ bağlanamadı: {self.hata}" if self.hata else ""))

    def _sahip(self, metin: str) -> None:
        """Hesap bilgisi sadece botun sahibine gider (abonelere değil)."""
        f = getattr(self.tg, "send_sahip", None) or self.tg.send
        f(metin)

    def _hazirla(self, acele: bool = False) -> bool:
        if self.hazir:
            return True
        if not self.acik or time.time() - self.son_deneme < (30 if self.k or self.belirsiz else 600):   # katalog 37
            return False
        acele = acele or bool(self.acil_durum()) or any(not k.get("stop_id") or k.get("kapat") for k in self.k.values())
        if _ip_kalan() > 0 and not acele:      # Binance bekletiyor, korunacak bir şey yok: sessizce bekle
            return False
        self.son_deneme = time.time()
        try:
            if self.b is None:
                a = anahtar_oku(self.mod)
                if not a:
                    raise BorsaHata(0, "API anahtarı kayıtlı değil (panel > Cüzdan)")
                self.b = Borsa(self.mod, *a)
            self.b.koruma = acele                # katalog 36
            self.b.saat_esitle()
            if self.b.cift_yon():
                raise BorsaHata(0, "hesap çift yönlü (hedge) modda; tek yönlü moda geç")
            if self.mod == "gercek" and self.b.izinler().get("enableWithdrawals"):
                raise BorsaHata(0, "anahtarda ÇEKİM izni açık, güvenlik için kullanılmıyor")
            bk = self.b.bakiye()
            self.hazir, self.hata = True, ""
            self._sahip(f"🔗 Cüzdan bağlandı · {MOD_AD[self.mod]} · bakiye {bk['toplam']:,.2f} USDT")
            self._uzlastir()
            return True
        except Exception as e:  # noqa: BLE001
            once, self.hata = self.hata, str(e)[:160]
            log.warning("Cüzdan bağlanamadı: %s", self.hata)
            if re.sub(r"\d+", "", self.hata) != re.sub(r"\d+", "", once):      # yalnız kalan süre değiştiyse aynı hata
                self._sahip(f"⚠️ Cüzdan bağlanamadı: {self.hata} (yeniden denenecek)")
            return False
        finally:
            if self.b is not None:
                self.b.koruma = False

    def _uzlastir(self) -> None:
        """Açılışta: borsada olup botun bilmediği pozisyonları sahibe bildir (elle açılmış olabilir; dokunulmaz)."""
        try:
            yabanci = self._yabanci()
            if yabanci:
                self._sahip(f"ℹ️ Borsada botun kaydında olmayan pozisyon var: {yabanci} (bot bunlara dokunmaz; aynı coinde yeni emir de vermez)")
            if self.k:
                self._sahip(f"🔁 Takipteki borsa kayıtları: {', '.join(k['sym'] for k in self.k.values())}")
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan uzlaştırma hatası: %s", e)

    def _yabanci(self) -> str:
        bilinen = {k["sym"] for k in self.k.values()}
        return ", ".join(sorted({p["symbol"] for p in self.b.pozisyonlar()} - bilinen)[:10])

    def niyet(self, key: str, rec: dict) -> None:
        """B1: emir gitmeden önce yazılır; motor bunu diske kaydettikten sonra emir_ver çağırır."""
        if self.acik and self.yeni_emir and not (FIB in key and self.mod != "demo"):
            s = rec["setup"]
            self.belirsiz[key] = {"sym": rec["symbol"], "up": s["direction"] == "UP", "giris": s["H"], "stop": s["stop"],
                                  "tps": s["extra"]["tps"], **_kapanis(s["extra"]), "t": int(time.time()), "mod": self.mod}

    def _sahipsiz(self) -> None:
        """Katalog 30, 34: sonucu bilinmeyen emirleri kimliğiyle sor; 10 dakikada bir botun kaydında olmayan giriş
        emirlerini sil (dolarsa stopsuz kalırdı)."""
        for key, x in list(self.belirsiz.items()):
            q = None if key in self.k else self.b.emir_cid(x["sym"], "mh" + _oz(key))
            if q and (q.get("status") in ("NEW", "PARTIALLY_FILLED", "FILLED") or float(q.get("executedQty") or 0) > 0):
                self._kayit(key, x["sym"], x["up"], x["giris"], x["stop"], x["tps"], q.get("origQty") or q.get("adet"), q["orderId"], _kapanis(x))
                self.k[key]["t_ms"] = int(q.get("time") or min(self.k[key]["t_ms"], x["t"] * 1000 or self.k[key]["t_ms"]))
                self._sahip(f"🔁 {x['sym']}: sonucu belli olmayan emir borsada bulundu, takibe alındı")
            elif not q and key not in self.k and time.time() - x["t"] < 30:
                continue                     # emir hâlâ yolda olabilir (borsa 5 sn'den eski isteği almaz)
            elif key not in self.k:
                self._on_stop_sil(x["sym"], key)      # katalog 127: emirden önce konan stop
                self._sahip(f"ℹ️ {x['sym']}: emir borsaya ulaşmamış ya da dolmadan silinmiş, borsada işlem açılmadı")      # katalog 135
            self.belirsiz.pop(key, None)
        if time.time() - self.sahipsiz_t < 600:
            return
        bilinen = {k["oid"] for k in self.k.values()}
        yolda = {"mh" + _oz(key) for key in self.belirsiz}
        for o in self.b.acik_emirler() or []:
            cid = str(o.get("clientOrderId", ""))
            if cid.startswith("mh") and o["orderId"] not in bilinen and cid not in yolda:
                self.b.iptal(o["symbol"], o["orderId"])
                for a in self.b.acik_stoplar(o["symbol"]) or []:       # onunla birlikte konan stop
                    if str(a.get("clientAlgoId", "")).startswith("ms"):
                        self.b.algo_iptal(a["algoId"])
                self._sahip(f"🧹 {o['symbol']}: botun kaydında olmayan eski bir giriş emri borsadan silindi")
        self.sahipsiz_t = time.time()

    def _kayit(self, key: str, sym: str, up: bool, giris: float, stop: float, tps: list, adet, oid, kapanis: dict | None = None) -> None:
        self.k[key] = {"sym": sym, "up": up, "giris": giris, "stop": stop, "tps": tps, "adet": str(adet), "oid": oid,
                       "faz": "emir", "t": int(time.time()), "t_ms": _simdi_ms(), "mod": self.mod, **(kapanis or {})}

    # --- acil durdurma (Telegram /acil, /devam)
    @staticmethod
    def acil_durum() -> dict | None:
        """Katalog 130: dosya varsa acil durdurma açıktır; içi bozuksa kapatma yeniden denenir."""
        try:
            a = json.loads(ACIL_DOSYA.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except ValueError:
            a = None
        except OSError:          # bir an kilitli: bu tur yeni emir yok, kapatma da yok
            return {"yapildi": True}
        return a if isinstance(a, dict) else {"yapildi": False}

    @staticmethod
    def acil_ayarla(acik: bool) -> None:
        if acik:
            atomik_yaz(ACIL_DOSYA, json.dumps({"t": int(time.time()), "yapildi": False}))
        else:
            ACIL_DOSYA.unlink(missing_ok=True)

    def _acil_kontrol(self) -> bool:
        """Acil durdurma istendiyse pozisyonları bir kez kapat; True = yeni emir verme."""
        a = self.acil_durum()
        if not a:
            return False
        if not a.get("yapildi") and self._hazirla():
            kapanan = self.hepsini_kapat()
            a["yapildi"] = not self.k and not self.belirsiz
            try:
                if ACIL_DOSYA.exists():      # kapatma sürerken /devam yazıldıysa yeniden açılmasın
                    atomik_yaz(ACIL_DOSYA, json.dumps(a))
            except OSError as e:
                log.warning("Acil durdurma dosyası yazılamadı, sonraki tur yeniden: %s", e)
            try:
                yabanci = self._yabanci()
            except Exception as e:  # noqa: BLE001
                log.warning("Cüzdan: borsadaki pozisyonlar okunamadı: %s", e)
                yabanci = "okunamadı"
            self._sahip("🛑 ACİL DURDURMA: " + (f"kapatılanlar: {', '.join(kapanan)}" if kapanan else "açık pozisyon/emir yoktu")
                        + (f" · 🚨 KAPATILAMAYAN: {self.kalanlar()}, her dakika yeniden denenecek" if self.k or self.belirsiz else "")
                        + (f" · ⚠️ borsada botun kaydında olmayan açık pozisyon: {yabanci}. Bot bunu kapatmadı, Binance'ten kontrol et" if yabanci else "")
                        + " · /devam yazılana kadar yeni emir verilmeyecek")
        return True

    def _gun_basi(self, bakiye: float | None = None) -> dict:
        """Gün başı bakiyesi; günün ilk turunda alınır (katalog 43)."""
        bugun = date.today().isoformat()
        g = self.st.setdefault("borsa_gun", {})
        if g.get("gun") != bugun:
            if bakiye is None:
                bk = self.b.bakiye()
                if bk.get("acik", 0.0) is None:
                    raise BorsaHata(0, "açık kâr/zarar okunamadı")      # sonraki tur yeniden denenir
                bakiye = bk["toplam"]
            bas = bakiye
            g.clear()
            g.update(gun=bugun, bas=bas)
        return g

    def _gun_kontrol(self, bakiye: float) -> bool:
        """Günlük zarar sınırı aşıldıysa yeni emir verme."""
        g = self._gun_basi(bakiye)
        if bakiye < g["bas"] - min(self.kasa, g["bas"]) * self.gunluk_zarar / 100:      # katalog 94
            if not g.get("uyarildi"):
                g["uyarildi"] = True
                self._sahip(f"🛑 Günlük zarar sınırı (%{self.gunluk_zarar:g}) aşıldı: bugün yeni emir verilmeyecek. "
                            f"Gün başı {g['bas']:,.2f} → şimdi {bakiye:,.2f} USDT (açık işlemler dahil)")
            return False
        return True

    # --- motorun çağırdıkları
    def emir_ver(self, key: str, rec: dict, s) -> None:
        """B2-B5. Emrin gidip gitmediği bilinmiyorsa "belirsiz" kaydı durur, tick sonucu öğrenir."""
        if self._emir_ver(key, rec, s) != "belirsiz":
            self.belirsiz.pop(key, None)

    def _gitmedi(self, sym: str, neden: str) -> None:
        """Katalog 134: mesajı gelen ama borsaya gitmeyen işlem, nedeniyle söylenir."""
        log.info("Cüzdan: %s gönderilmedi: %s", sym, neden)
        if self.acik:
            self._sahip(f"ℹ️ {sym} borsaya gönderilmedi: {neden}")

    def _once_stop(self, key: str, sym: str, up: bool, stop: float):
        """B4, katalog 127: stop emirden önce. Döner: stop kimliği; None: borsa pozisyonsuz stop almadı ya da yanıt
        gelmedi (B5'te emirden sonra konur). Hata: emir gönderilmemeli."""
        self.onden = key
        for son in (False, True):
            try:
                return self.b.stop(sym, "SELL" if up else "BUY", self.b.fiyat_yuvarla(sym, stop),
                                   "ms" + _oz(key, 14) + f"{int(time.time()) % 10**6}").get("algoId")
            except requests.RequestException as e:
                log.warning("Cüzdan: %s stopuna yanıt gelmedi (%s), emirden sonra bakılacak", sym, type(e).__name__)
                return None
            except BorsaHata as e:
                if e.code == -2021:
                    raise BorsaHata(e.code, "fiyat stopun ötesine geçmiş") from None
                if e.code != -4130:
                    log.info("Cüzdan: %s stopu emirden önce kabul edilmedi (%s), emirden sonra konacak", sym, e)
                    return None
                for a in self.b.acik_stoplar(sym) or []:      # -4130: bu yönde pozisyonu kapatan bir stop zaten var
                    kim = str(a.get("clientAlgoId", ""))
                    if kim.startswith("ms" + _oz(key, 14)):
                        return a["algoId"]                    # bu işlemin stopu
                    if kim.startswith(("ms", "mg", "mk")):
                        self.b.algo_iptal(a["algoId"])        # botun eski işleminden kalmış
                if son:
                    raise BorsaHata(e.code, "bu coinde senin koyduğun bir stop var") from None

    def _on_stop_sil(self, sym: str, key: str) -> None:
        """Emri gitmeyen işlemin önden konan stopu: kalsaydı sonra açılan pozisyonu kapatırdı."""
        for a in self.b.acik_stoplar(sym) or []:
            if str(a.get("clientAlgoId", "")).startswith("ms" + _oz(key, 14)):
                self.b.algo_iptal(a["algoId"])

    def _stop_geri(self, key: str, sym: str) -> bool:
        """Emir gitmedi: önden konan stop silinir. False: silinemedi, kayıt dursun, _sahipsiz sonra siler."""
        if self.onden != key:
            return True
        try:
            self._on_stop_sil(sym, key)
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan: %s önden konan stop silinemedi: %s", sym, e)
            return False

    def _emir_ver(self, key: str, rec: dict, s):
        sym, up = rec["symbol"], s.direction == "UP"
        if FIB in key and self.mod != "demo":      # Z1: 0,618 yöntemi gerçek hesaba hiçbir ayarla gitmez
            log.info("Cüzdan: %s 0,618 emri yalnız Demo'da gönderilir", sym)
            return
        if not self.yeni_emir:
            self._gitmedi(sym, self.neden)
            return
        if self._acil_kontrol():
            self._gitmedi(sym, "acil durdurma açık (/devam yaz)")
            return
        if not self._hazirla():
            self._gitmedi(sym, f"borsa bağlantısı yok ({self.hata or 'Binance bekletiyor'})")
            return
        try:
            bi = self.b.bilgi(sym)
            if bi.get("durum") not in (None, "TRADING"):
                self._gitmedi(sym, "coin borsada işleme kapalı")
                return
            dolu = {**self.belirsiz, **self.k}
            dolu.pop(key, None)
            if any(k["sym"] == sym for k in dolu.values()) or self.b.pozisyon(sym) != 0:
                self._gitmedi(sym, "bu coinde zaten pozisyon ya da emir var")
                return
            if any(not str(o.get("clientOrderId", "")).startswith(("mh", "mt")) for o in self.b.acik_emirler(sym) or []):
                self._gitmedi(sym, "bu coinde senin bekleyen emrin var")      # dolarsa botun pozisyonuyla birleşirdi (katalog 128)
                return
            en_cok = FIB_YER if FIB in key else self.max_poz      # Z9: iki sayaç ayrı
            if sum((FIB in q) == (FIB in key) for q in dolu) >= en_cok:
                self._sahip(f"ℹ️ {sym} borsaya gönderilmedi: zaten {en_cok} emir/pozisyon var (panel > Cüzdan)")
                return
            bk = self.b.bakiye()
            if bk.get("acik", 0.0) is None:
                self._sahip(f"⚠️ {sym} borsaya gönderilmedi: açık işlemlerin zararı okunamadı, günlük sınır hesaplanamıyor")
                return
            if not self._gun_kontrol(bk["toplam"]):
                return
            giris, stop = float(s.H), float(s.stop)
            fiyat = self.b.fiyat_yuvarla(sym, float((s.extra or {}).get("borsa_fiyat") or giris))      # B4
            kasa = min(self.kasa, bk.get("cuzdan", bk["toplam"]))
            risk_usdt = kasa * self.risk / 100 * min(1.0, float(rec.get("pay") or 0.25))      # katalog 86, 138
            acik = sum(float(k["adet"]) * abs(k["giris"] - k["stop"]) if k.get("adet") else kasa * self.risk / 100 for k in dolu.values())      # B2b, katalog 147
            if acik + risk_usdt > kasa * TOPLAM_RISK / 100 * (1 + 1e-9):
                self._gitmedi(sym, f"toplam risk sınırı dolu (açık işlemlerde {acik:,.0f} USDT, en çok kasanın %{TOPLAM_RISK:g}'u)")
                return
            adet = risk_usdt / abs(giris - stop)
            kald = guvenli_kaldirac(self.kaldirac, abs(giris - stop) / giris)
            marj_siniri = bk["kullanilabilir"] * 0.9 * kald / giris  # marj yetmezse küçült
            adet = self.b.adet_yuvarla(sym, min(adet, marj_siniri))
            if adet < bi["min_adet"] or float(adet) * giris < bi["min_tutar"]:
                self._sahip(f"ℹ️ {sym}: bakiye bu stop mesafesi için çok küçük (en az {bi['min_tutar']:g} USDT emir), atlandı")
                return
            ilk = kald
            while True:
                try:
                    self.b.hazirla_sembol(sym, kald)
                    break
                except BorsaHata as e:
                    if e.code != -4028 or kald <= 1:  # -4028: bu coin için kaldıraç çok yüksek
                        raise
                    kald = max(1, kald // 2)
            if kald != ilk:   # düşük kaldıraçta marj yetmeyebilir: adedi yeniden sınırla
                adet = min(adet, self.b.adet_yuvarla(sym, bk["kullanilabilir"] * 0.9 * kald / giris))
                if adet < bi["min_adet"] or float(adet) * giris < bi["min_tutar"]:
                    self._sahip(f"ℹ️ {sym}: kaldıraç en fazla {kald}x, bakiye yetmedi, atlandı")
                    return
            cid = "mh" + _oz(key)
            tps = [float(x) for x in (s.extra or {}).get("tps", [])] or \
                  [giris + (1 if up else -1) * k * abs(giris - stop) for k in (1, 2, 3)]
            on = self._once_stop(key, sym, up, stop)
            try:
                r = self.b.limit(sym, "BUY" if up else "SELL", adet, fiyat, cid)
            except (requests.RequestException, BorsaHata) as e:
                # yanıt gelmedi ya da "bu kimlik kullanılmış": emir borsada olabilir, kimliğiyle sor
                time.sleep(1)
                try:
                    r = self.b.emir_cid(sym, cid)
                    bilinmiyor = not r and (isinstance(e, requests.RequestException) or e.code in BILINMEZ or e.code >= 500)
                except Exception:  # noqa: BLE001
                    r, bilinmiyor = None, True
                if bilinmiyor:
                    self.belirsiz.setdefault(key, {"sym": sym, "up": up, "giris": giris, "stop": stop, "t": 0,
                                                   "tps": tps, **_kapanis(s.extra), "mod": self.mod})["t"] = int(time.time())
                    self._sahip(f"⚠️ {sym}: borsadan yanıt gelmedi, emrin gidip gitmediği belli değil. Her dakika sorulacak.")
                    return "belirsiz"
                if not r or r.get("status") not in ("NEW", "PARTIALLY_FILLED", "FILLED"):
                    raise e
                log.warning("Cüzdan: %s emri borsada bulundu, takibe alındı", sym)
            self._kayit(key, sym, up, giris, stop, tps, _yaz(adet), r["orderId"], _kapanis(s.extra))
            self.k[key]["stop_id"] = on
            if not self._stop_sart(key, self.k[key]):
                return
            self._sahip(f"🏦 <b>{sym}</b> {'LONG' if up else 'SHORT'} emri borsada · {_yaz(adet)} adet, en çok "
                        f"{fiyat} fiyattan · risk ≈ {float(adet) * abs(giris - stop):,.2f} USDT ({MOD_AD[self.mod]}) · stop {self.b.fiyat_yuvarla(sym, stop)} de borsada"
                        + (f" · kaldıraç {kald}x" if kald != self.kaldirac else ""))
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan emir hatası %s: %s", sym, e)
            self._sahip(f"⚠️ {sym} borsa emri verilemedi: {str(e)[:160]}")
            if key not in self.k and not self._stop_geri(key, sym):
                self.belirsiz.setdefault(key, {"sym": sym, "up": up, "giris": float(s.H), "stop": float(s.stop), "t": 0,
                                               "tps": [], "mod": self.mod})
                return "belirsiz"

    def iptal(self, key: str, neden: str = "dolmadı") -> None:
        """Kâğıt bot emri sildi: dolmadıysa borsadaki emri (ve önden konan stopu) da iptal et."""
        k = self.k.get(key)
        if not k or k["faz"] != "emir" or not self._hazirla():
            return
        try:
            self.b.iptal(k["sym"], k["oid"])
            self._emir_bitti(key, k, self.b.emir(k["sym"], k["oid"]), neden)
        except Exception as e:  # noqa: BLE001  kayıt durur, tick yeniden dener
            log.warning("Cüzdan iptal hatası %s: %s", k["sym"], e)

    def hedef_guncelle(self, key: str, tps: list) -> None:
        """M7: emir beklerken hedef kutusu değişti; hedef emri zaten dolumda konur."""
        if (k := self.k.get(key)) and k["faz"] == "emir":
            k["tps"] = list(tps)

    def _emir_bitti(self, key: str, k: dict, q: dict, neden: str) -> None:
        """Giriş emri artık beklemiyor: dolan kısım varsa onunla devam, yoksa önden konan stop da silinir."""
        if q["status"] in ("NEW", "PARTIALLY_FILLED"):
            raise BorsaHata(0, "giriş emri iptal edilemedi")
        dolan = _ondalik(q.get("executedQty") or "0")
        if dolan > 0:
            self._korumalar(key, k, dolan)
            return
        if k.get("stop_id"):          # pozisyonsuz kalan stop, sonra elle açılan pozisyonu kapatırdı
            self.b.hepsini_iptal(k["sym"]) if k["stop_id"] == "bilinmiyor" else self.b.algo_iptal(k["stop_id"])
        del self.k[key]
        self._sahip(f"❎ {k['sym']} borsadaki giriş emri silindi ({neden})")

    def sure_doldu(self, key: str) -> None:
        k = self.k.get(key)
        if not k:
            return
        k["kapat"] = "süre doldu"   # başarısız olursa tick her turda yeniden dener
        if self._hazirla():
            self._kapat(key, k, k["kapat"])

    def _kapat(self, key, k, neden) -> None:
        """B8: önce giriş emri iptal edilir (kapatma sırasında dolmasın), sonra pozisyon, en son stop/TP'ler.
        Hesapta bir şey kaldıkça kayıt silinmez, tick her turda yeniden dener."""
        sym, vardi, self.b.koruma = k["sym"], False, True
        k["kapat"] = neden
        try:
            if k["faz"] == "emir":
                self.b.iptal(sym, k["oid"])
                q = self._emir_sor(k)
                if q and q["status"] in ("NEW", "PARTIALLY_FILLED"):
                    raise BorsaHata(0, "giriş emri iptal edilemedi")
                if q and float(q.get("executedQty") or 0) > 0:
                    k["adet"], k["faz"] = str(q["executedQty"]), "pozisyon"
            amt = self._poz(k)
            if not amt:                  # katalog 125
                time.sleep(1)
                amt = self._poz(k)
            if amt:
                vardi = True
                self.b.piyasa_kapat(sym, "SELL" if amt > 0 else "BUY", _ondalik(abs(amt)))
                if self._poz(k):
                    time.sleep(1)
                    if self._poz(k):
                        raise BorsaHata(0, "pozisyon hâlâ açık görünüyor")
            self.b.hepsini_iptal(sym)
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan kapatma hatası %s: %s", sym, e)
            if not k.get("kapat_uyari"):
                k["kapat_uyari"] = True
                self._sahip(f"🚨 {sym} borsada kapatılamadı ({neden}): {str(e)[:120]}. "
                            f"{'Stop yerinde; her' if k.get('stop_id') else 'Her'} dakika yeniden denenecek, borsadan kontrol et!")
            return
        finally:
            self.b.koruma = False
        self.k.pop(key, None)
        if vardi or k["faz"] != "emir":
            self._dolum_sirala(key, k)
        self._sahip(f"🏁 {sym} borsadaki {'pozisyon kapatıldı' if vardi else 'emir silindi, açık pozisyon yok'} ({neden})")

    # --- B9: gerçek dolumlar
    def _dolum_sirala(self, key: str, k: dict) -> None:
        self.st.setdefault("borsa_dolum", []).append(
            {**{a: k.get(a) for a in ("sym", "up", "giris", "stop", "adet", "mod")}, "key": key, "t0": k.get("t_ms") or k["t"] * 1000,
             "t1": _simdi_ms(), "deneme": 0, "sonraki": _simdi_ms() + 60_000})

    def _dolumlar(self) -> None:
        """Kapanan pozisyonların gerçek alış satışlarını oku ve yaz; eksikse artan aralıkla yeniden dene (katalog 73-76)."""
        for d in list(self.st.get("borsa_dolum") or []):
            simdi = _simdi_ms()
            if simdi < d["sonraki"]:
                continue
            d["deneme"] += 1
            d["sonraki"] = simdi + 60_000 * min(60, 2 ** d["deneme"])
            son_sans = simdi - d["t1"] > 86_400_000
            try:
                islem = self.b.alis_satis(d["sym"], d["t0"] - 5000, d["t1"])
                h = dolum_hesapla(d, islem, 0.0)
                fon = self.b.fonlama(d["sym"], d["t0"], d["t1"]) if h["tam"] else 0.0
                h = dolum_hesapla(d, islem, fon)
            except (requests.RequestException, BorsaHata, KeyError, TypeError, ValueError) as e:
                log.warning("Cüzdan %s dolumu okunamadı: %s", d["sym"], e)
                if not son_sans:
                    continue
                h, fon = dolum_hesapla(d, [], 0.0), 0.0
            if not h["tam"] and not son_sans:
                continue
            if self._dolum_yaz(d, h, fon):
                self.st["borsa_dolum"].remove(d)

    def _dolum_yaz(self, d: dict, h: dict, fon: float) -> bool:
        yaz = lambda x, n: "" if x is None else round(x, n)      # noqa: E731
        satir = [d["sym"], "UP" if d["up"] else "DOWN", d["mod"], datetime.fromtimestamp(d["t1"] / 1000).strftime("%d.%m.%Y %H:%M"),
                 d["giris"], yaz(h["borsa_giris"], 10), yaz(h["giris_farki_r"], 4), yaz(h["borsa_cikis"], 10), d["adet"], round(fon, 4),
                 yaz(h["net_usdt"], 4), yaz(h["borsa_r"], 4), int(h["tam"]), d["key"], "fib_1" if FIB in d["key"] else KURAL]
        try:
            if any(x.get("key") == d["key"] for x in dolumlar()):      # katalog 75
                return True
            yeni = not DOLUM_DOSYA.exists()
            with open(DOLUM_DOSYA, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if yeni:
                    w.writerow(DOLUM_ALAN)
                w.writerow(satir)
        except OSError as e:      # Excel açık tutuyor olabilir: sonraki denemede
            log.warning("Dolum dosyası yazılamadı: %s", e)
            return False
        if h["tam"]:
            self._sahip(f"🧾 {d['sym']} borsa sonucu: <b>{h['borsa_r']:+.2f}R</b> ({h['net_usdt']:+,.2f} USDT, masraf ve fonlama dahil) · "
                        f"giriş {h['borsa_giris']:g} (kâğıttan {abs(h['giris_farki_r']):.2f}R {'kötü' if h['giris_farki_r'] > 0 else 'iyi'})")
        else:
            self._sahip(f"⚠️ {d['sym']}: borsadaki gerçek dolum 24 saatte alınamadı, kayda eksik yazıldı")
        return True

    def _emir_sor(self, k: dict) -> dict | None:
        """Giriş emrinin durumu; borsa "böyle emir yok" diyorsa None (katalog 42)."""
        try:
            return self.b.emir(k["sym"], k["oid"])
        except BorsaHata as e:
            if e.code != -2013:
                raise
            return None

    def _mevcut_stop(self, k: dict):
        """Borsada bu pozisyonu kapatan bekleyen stop varsa algoId'si (zaman aşımında konmuş olabilir)."""
        ters = "SELL" if k["up"] else "BUY"
        for o in self.b.acik_stoplar(k["sym"]) or []:
            if isinstance(o, dict) and o.get("side") == ters and _tam_stop(o):
                return o.get("algoId") or True   # kimlik alanı yoksa: stop var ama kimliği bilinmiyor
        return None

    def _stop_koy(self, k: dict, seviye: float, cid: str) -> bool:
        """closePosition stopu koy; olmazsa sahibe acil uyarı. Başarılıysa True."""
        try:
            r = self.b.stop(k["sym"], "SELL" if k["up"] else "BUY", self.b.fiyat_yuvarla(k["sym"], seviye), cid)
            k["stop_id"] = r.get("algoId")
            if k.pop("stop_uyari", None):
                self._sahip(f"✅ {k['sym']} stop yeniden kondu")
            return True
        except (requests.RequestException, BorsaHata) as e:
            # zaman aşımı ya da "bu yönde zaten closePosition stopu var" (-4130): borsadakini kullan
            if isinstance(e, BorsaHata) and e.code != -4130:
                return self._stop_hata(k, e)
            try:
                aid = self._mevcut_stop(k)
            except Exception:  # noqa: BLE001
                aid = None
            if aid:
                k["stop_id"] = aid if aid is not True else "bilinmiyor"
                k.pop("stop_uyari", None)
                return True
            return self._stop_hata(k, e)
        except Exception as e:  # noqa: BLE001
            return self._stop_hata(k, e)

    def _stop_hata(self, k: dict, e) -> bool:
        k["stop_id"] = None
        k["stop_kod"] = getattr(e, "code", 0)
        log.error("Cüzdan stop hatası %s: %s", k["sym"], e)
        if k["faz"] == "emir":          # emir geri çekilecek (B5), mesajı _stop_sart yazar
            k["stop_neden"] = str(e)[:120]
            return False
        if not k.get("stop_uyari"):   # her turda tekrar denenir, uyarı bir kez
            k["stop_uyari"] = True
            self._sahip(f"🚨 {k['sym']} STOP KONULAMADI: {str(e)[:120]}. Pozisyon korumasız, her turda "
                        f"tekrar denenecek; borsadan kontrol et!")
        return False

    def _stop_sart(self, key: str, k: dict) -> bool:
        """B5: giriş emri beklerken stop borsada olmalı; konamıyorsa emir geri çekilir (dolan kısım kapatılır)."""
        if k.get("stop_id") or self._stop_koy(k, k["stop"], "ms" + _oz(key, 14) + f"{int(time.time()) % 10**6}"):
            return True
        self._kapat(key, k, f"stop konamadı: {k.pop('stop_neden', '?')}")
        return False

    def _korumalar(self, key: str, k: dict, adet: Decimal) -> None:
        """B6. Giriş doldu: stop yoksa konur, TP'ler hazırlanır."""
        sym = k["sym"]
        k["adet"], k["faz"] = _yaz(adet), "pozisyon"
        if not k.get("stop_id") and not self._stop_koy(k, k["stop"], "ms" + _oz(key)) and k.get("stop_kod") == -2021:
            self._kapat(key, k, "fiyat girişte stopun ötesindeydi")      # -2021: stop hemen tetiklenirdi
            return
        self._sahip(f"🎯 {sym} borsada emir doldu · {k['adet']} adet · stop {k['stop']:g}")
        self._tp_koy(key, k)

    def _tp_bol(self, k: dict) -> list:
        """Tek hedef: hepsi oraya. TP1'li işlemde kayıttaki paylar; parça çok küçükse tamamı son hedefe (katalog 166). Önceki kuraldan kalan üç hedefli işlem 3'e bölünür; parça çok küçükse tek TP."""
        if k.get("surer"):          # M10: yarısı karşı kutuda; bölünemezse tamamı orada
            yari = self.b.adet_yuvarla(k["sym"], float(k["adet"]) * k["paylar"][0])
            bi, olur = self.b.bilgi(k["sym"]), _ondalik(k["adet"]) - yari
            return [[0, _yaz(yari) if all(q >= bi["min_adet"] and float(q) * min(k["giris"], k["tps"][0]) >= bi["min_tutar"] for q in (yari, olur)) else k["adet"], k["tps"][0]]]
        if len(k["tps"]) == 1:
            return [[0, k["adet"], k["tps"][0]]]
        bi, adet = self.b.bilgi(k["sym"]), _ondalik(k["adet"])
        if k.get("paylar"):
            ilk = self.b.adet_yuvarla(k["sym"], float(adet) * k["paylar"][0])
            if all(q >= bi["min_adet"] and float(q) * min(k["giris"], k["tps"][0]) >= bi["min_tutar"] for q in (ilk, adet - ilk)):
                return [[0, _yaz(ilk), k["tps"][0]], [1, _yaz(adet - ilk), k["tps"][-1]]]
            return [[1, _yaz(adet), k["tps"][-1]]]
        uc = self.b.adet_yuvarla(k["sym"], float(adet) / 3)
        if uc >= bi["min_adet"] and float(uc) * k["giris"] >= bi["min_tutar"]:
            return [[i, _yaz(q), tp] for i, (q, tp) in enumerate(zip([uc, uc, adet - 2 * uc], k["tps"][:3]))]
        return [[0, _yaz(adet), k["tps"][min(1, len(k["tps"]) - 1)]]]

    def _tp_koy(self, key: str, k: dict) -> None:
        """Bekleyen TP emirlerini koyar; konamayan listede kalır, tick her turda yeniden dener (katalog 31)."""
        kalan = []
        if "tp_bekleyen" not in k:
            k["tp_bekleyen"] = self._tp_bol(k)      # coin bilgisi alınamazsa hata çıkar, sonraki tur yeniden denenir
        for i, q, tp in k["tp_bekleyen"]:
            if tp <= 0:          # katalog 140: short hedefi sıfırın altına düşerse hedef emri yoktur, stop ya da süre kapatır
                continue
            cid = f"mt{i}" + _oz(key, 18)
            try:
                self.b.limit(k["sym"], "SELL" if k["up"] else "BUY", _ondalik(q), self.b.fiyat_yuvarla(k["sym"], tp), cid, reduce=True)
            except Exception as e:  # noqa: BLE001
                try:                                       # yanıt gelmemiş olabilir: çift TP olmasın
                    var = self.b.emir_cid(k["sym"], cid)
                except Exception:  # noqa: BLE001
                    var = None
                if not var or var.get("status") not in ("NEW", "PARTIALLY_FILLED", "FILLED"):
                    log.warning("Cüzdan TP%d hatası %s: %s", i + 1, k["sym"], e)
                    kalan.append([i, q, tp])
        k["tp_bekleyen"] = kalan
        if kalan and not k.get("tp_uyari"):
            k["tp_uyari"] = True
            self._sahip(f"⚠️ {k['sym']}: {len(kalan)} TP emri konamadı, her turda yeniden denenecek (stop yerinde)")
        elif not kalan and k.pop("tp_uyari", None):
            self._sahip(f"✅ {k['sym']} TP emirleri kondu")

    def _poz(self, k: dict) -> float:
        """Kayıttaki yöndeki pozisyon. Ters yöndeki pozisyon botun değildir (elle açılmış): 0 sayılır (katalog 128)."""
        amt = self.b.pozisyon(k["sym"])
        return amt if amt and (amt > 0) == k["up"] else 0.0

    def _yok(self, k: dict) -> bool:
        """Katalog 125: "pozisyon yok" yanıtı geldi. İlkinde beklenir, yok_sn sonra bir daha gelirse kapanmıştır."""
        simdi = time.time()
        return simdi - k.setdefault("yok", simdi) >= self.yok_sn

    def tick(self, setups: dict, tarama: bool = False) -> None:
        """Her turda. tarama=True: tarama sürerken yalnız emri bekleyen ya da stopu olmayan kayda bakılır (katalog 139)."""
        if self.acil_durum():
            self._acil_kontrol()
            if self.hazir:
                self._dolumlar()
            return
        if not self._hazirla():
            return
        for ad, is_ in (("gün başı bakiyesi", self._gun_basi), ("sahipsiz emir", self._sahipsiz)):
            try:
                is_()
            except Exception as e:  # noqa: BLE001  sonraki tur yeniden dener
                log.warning("Cüzdan %s kontrolü yapılamadı: %s", ad, e)
        for key, k in list(self.k.items()):
            if tarama and k["faz"] != "emir" and k.get("stop_id") and not k.get("kapat") and not self._tasinacak(k, setups.get(key)):
                continue
            self.b.koruma = not k.get("stop_id")     # stopsuz kayıtta beklenmez (katalog 36)
            try:
                if k.get("kapat"):
                    self._kapat(key, k, k["kapat"])
                elif k["faz"] == "emir":
                    self._tick_emir(key, k, setups.get(key))
                else:
                    self._tick_pozisyon(key, k, setups)
            except Exception as e:  # noqa: BLE001
                log.warning("Cüzdan takip hatası %s: %s", k["sym"], e)
            finally:
                self.b.koruma = False
        try:
            self._dolumlar()
        except Exception as e:  # noqa: BLE001  işlemleri etkilemesin
            log.warning("Cüzdan dolum kaydı hatası: %s", e)
        if self.eski_hesap and not self.k and not self.belirsiz:
            self.eski_hesap = False
            self._sahip(f"ℹ️ {MOD_AD[self.mod]} hesabındaki işlemler bitti. Seçtiğin hesaba geçmek için botu Durdur → Başlat yap.")

    def _tick_emir(self, key: str, k: dict, rec: dict | None) -> None:
        q = self._emir_sor(k)
        if q is None:
            if time.time() - k["t"] < 60:       # yeni verilen emir sorguda geç görünebilir
                return
            amt = self._poz(k)
            if amt:
                self._korumalar(key, k, _ondalik(abs(amt)))
            elif self._yok(k):
                self._emir_bitti(key, k, {"status": "CANCELED"}, "borsa böyle bir emir olmadığını söyledi")
            return
        if q["status"] == "FILLED":
            if k.get("stop_id") and not self._poz(k):
                k["adet"], k["faz"] = str(q["executedQty"]), "pozisyon"    # bot kapalıyken dolup kapanmış; sonraki tur bitirir
                return
            self._korumalar(key, k, _ondalik(q["executedQty"]))
            return
        if q["status"] not in ("NEW", "PARTIALLY_FILLED"):
            self._emir_bitti(key, k, q, "borsa iptal etti")
            return
        self._stop_kontrol(k)
        if not self._stop_sart(key, k):
            return
        s = (rec or {}).get("setup") or {}
        ex = s.get("extra") or {}
        if s.get("stage") not in ("geri_test_bekleniyor", "pozisyonda"):
            self.iptal(key, "kâğıttaki işlem bitti")
        elif ex.get("tp_n") or _simdi_ms() >= ex.get("biter", float("inf")):
            self.iptal(key, "15 dakikada dolmadı")     # B7

    def _tasinacak(self, k: dict, rec: dict | None, amt: float | None = None) -> bool:
        """B6b: TP1'i kâğıt gördü ya da borsadaki pozisyon küçüldü (TP1 doldu), stop henüz girişte değil."""
        if not k.get("girise") or k["faz"] != "pozisyon":
            return False
        ex = ((rec or {}).get("setup") or {}).get("extra") or {}
        if ex.get("iz") and ex.get("iz_n", 0) > k.get("iz_n", 0):      # M11: karşı kutu kırıldı
            return True
        if k.get("stop_giriste") or k.get("iz"):
            return False
        return bool(ex.get("tp_n")) or amt is not None and abs(amt) < float(k["adet"]) * 0.999

    def _stop_yeri(self, key: str, k: dict) -> tuple:
        """Pozisyonun şu anki stopu: (seviye, emir adının başı)."""
        if k.get("iz"):
            return k["iz"], f"mk{k['iz_n']}_"
        return (k["giris"], "mg") if k.get("stop_giriste") else (k["stop"], "ms")

    def _stop_tasi(self, key: str, k: dict, rec: dict | None = None) -> None:
        """B6b: botun eski stopunu sil, giriş fiyatına yenisini koy (borsa aynı yönde ikinci tam stopu kabul etmez).
        Olmazsa eski seviye hemen geri konur; "stop_giriste" yazılmadığı için sonraki tur yeniden denenir."""
        sym, self.b.koruma = k["sym"], True
        try:
            ters = "SELL" if k["up"] else "BUY"
            stoplar = [a for a in self.b.acik_stoplar(sym) or [] if a.get("side") == ters and _tam_stop(a)]
            if any(not str(a.get("clientAlgoId") or "ms").startswith(("ms", "mt", "mg", "mk")) for a in stoplar):      # katalog 169
                if not k.get("tasi_uyari"):
                    k["tasi_uyari"] = True
                    self._sahip(f"⚠️ {sym}: bu coinde senin koyduğun stop var, bot stopu girişe çekmedi")
                return
            ex = ((rec or {}).get("setup") or {}).get("extra") or {}
            kutu, once = bool(ex.get("iz") and ex.get("iz_n", 0) > k.get("iz_n", 0)), self._stop_yeri(key, k)
            yeni = {"iz": ex["iz"], "iz_n": ex["iz_n"]} if kutu else {"stop_giriste": True}
            hedef, bas = self._stop_yeri(key, {**k, **yeni})
            var = next((a for a in stoplar if str(a.get("clientAlgoId", "")).startswith(bas)), None)
            if var:                                    # önceki denemede konmuş, kayda yazılamamış (katalog 165)
                k.update(yeni, stop_id=var["algoId"])
                return
            for a in stoplar:
                self.b.algo_iptal(a["algoId"])         # silinemezse hata çıkar, eski stop yerinde kalır
            k["stop_id"] = None
            if self._stop_koy(k, hedef, bas + _oz(key, 14) + f"{int(time.time()) % 10**6}"):
                k.update(yeni)
                k.pop("tasi_uyari", None)
                self._sahip(f"🛡 {sym} borsada stop kırılan kutunun arkasına çekildi ({self.b.fiyat_yuvarla(sym, hedef)})" if kutu else
                            f"🛡 {sym} borsada TP1 görüldü, kalanın stopu girişe çekildi ({self.b.fiyat_yuvarla(sym, k['giris'])})")
            elif k.get("stop_kod") == -2021:           # fiyat girişin ötesine dönmüş: kural burada kapatır (katalog 164)
                self._kapat(key, k, "fiyat kırılan kutuya geri döndü" if kutu else "TP1'den sonra fiyat girişe döndü")
            else:                                      # katalog 163
                self._stop_koy(k, once[0], once[1] + _oz(key, 14) + f"{int(time.time()) % 10**6}")
        finally:
            self.b.koruma = False

    def _tick_pozisyon(self, key: str, k: dict, setups: dict) -> None:
        amt = self._poz(k)
        if not amt:
            if not self._yok(k):
                return
            self.b.hepsini_iptal(k["sym"])
            del self.k[key]
            self._dolum_sirala(key, k)
            bk = self.b.bakiye()
            self._sahip(f"✅ {k['sym']} borsadaki pozisyon kapandı · bakiye {bk['toplam']:,.2f} USDT")
            return
        k.pop("yok", None)
        if key not in setups:     # bot işlemi kapattı ama borsada pozisyon kaldı: kâğıtla aynı anda kapansın
            self._kapat(key, k, "botun işlemi kapandı")
            return
        self._stop_kontrol(k)
        if not k.get("stop_id"):
            yer, bas = self._stop_yeri(key, k)
            tasindi = bas != "ms"
            if not self._stop_koy(k, yer, (bas if tasindi else "mt") + f"{int(time.time()) % 10**6}_" + _oz(key, 12)) \
                    and tasindi and k.get("stop_kod") == -2021:
                self._kapat(key, k, "fiyat taşınan stopun ötesine döndü" if k.get("iz") else "TP1'den sonra fiyat girişe döndü")
                return
        if self._tasinacak(k, setups[key], amt):
            self._stop_tasi(key, k, setups[key])
            if key not in self.k:
                return
        if "tp_bekleyen" not in k or k["tp_bekleyen"]:
            self._tp_koy(key, k)

    def _stop_kontrol(self, k: dict) -> None:
        """Stop hâlâ borsada mı (elle silinmiş / borsa iptal etmiş olabilir)? 10 dakikada bir."""
        if not k.get("stop_id") or time.time() - k.get("stop_bakildi", 0) <= self.stop_kontrol_sn:
            return
        k["stop_bakildi"] = time.time()
        try:
            aid = self._mevcut_stop(k)
        except Exception as e:  # noqa: BLE001  (sorgu olmadıysa hiçbir şey yapma)
            log.debug("Cüzdan stop kontrolü yapılamadı %s: %s", k["sym"], e)
            return
        if not aid:
            k["stop_id"] = None
            self._sahip(f"🚨 {k['sym']} borsadaki stop bulunamadı (silinmiş olabilir), yeniden konuyor")
        elif aid is not True:
            k["stop_id"] = aid

    def kalanlar(self) -> str:
        return ", ".join(sorted({k["sym"] for k in {**self.belirsiz, **self.k}.values()}))

    def hepsini_kapat(self) -> list[str]:
        """Acil durdurma: bu botun açtığı tüm emir ve pozisyonları kapat. Döner: gerçekten kapananlar."""
        if not self._hazirla(True):
            return []
        self.sahipsiz_t = 0.0
        self.b.koruma = True
        try:
            self._sahipsiz()
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan sahipsiz emir kontrolü yapılamadı: %s", e)
        finally:
            self.b.koruma = False
        out = []
        for key, k in list(self.k.items()):
            self._kapat(key, k, "acil durdurma")
            if key not in self.k:
                out.append(k["sym"])
        return out


class _Defter:
    """Mesajları toplar (panelin acil düğmesi)."""
    def __init__(self) -> None:
        self.m: list[str] = []

    def send(self, t: str) -> None:
        self.m.append(t)


def acil_kapat(borsa: Borsa, st: dict) -> tuple[list[str], str, list[str]]:
    """Panelin "Acil kapat" düğmesi: motorla aynı kod. Döner: (kapananlar, kapanamayanlar, mesajlar); st güncellenir."""
    d = _Defter()
    u = Uygulayici(d, st, borsa=borsa)
    u.mod = borsa.mod
    kapanan = u.hepsini_kapat()
    if not u.hazir:
        raise BorsaHata(0, f"bağlanamadı: {u.hata}")
    return kapanan, u.kalanlar(), d.m
