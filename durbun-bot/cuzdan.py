"""Cüzdan bağlantısı: Mehmet modelinin emirlerini Binance USDⓈ-M vadeli hesabında uygular.

Modlar (.env CUZDAN_MOD):
  kapali  : sadece kâğıt üstünde test (varsayılan)
  demo    : Binance Demo Trading (sahte para, demo-fapi.binance.com). Önce burada dene.
  gercek  : gerçek hesap. Panel, kâğıt test şartları sağlanmadan ya da açık onay olmadan açmaz (CUZDAN_ONAY=1).

İşleyiş (her kurulum için):
  📝 kâğıt botu limit emir verince  -> borsada aynı fiyata LIMIT emir (miktar: bakiye x CUZDAN_RISK % / stop mesafesi)
  emir dolunca                      -> STOP_MARKET (closePosition, algo emri) + TP1/TP2/TP3 reduceOnly LIMIT (1/3'er)
  TP1 dolunca (pozisyon küçülünce)  -> stop girişe taşınır
  MUSTAFA_CIKIS=kademe (varsayılan) -> stop + 1R ve 2R'de 1/3'er reduceOnly LIMIT; stopu kâğıt botun kayan stopu izler
                                       (1R'de giriş, her +1R'de 1R); TP konamazsa her turda tekrar (en çok 5)
  pozisyon kapanınca                -> o coindeki kalan emirler iptal
  kâğıt botu emri iptal ederse      -> dolmamış emir iptal edilir
Hata durumları: emir isteği zaman aşımına uğrarsa emir kimliğiyle borsaya sorulur (emir gittiyse takibe alınır,
çift emir verilmez); kaldıraç o coin için çok yüksekse düşürülür; istek sınırı aşılırsa (429/418) beklenir; stop
konurken zaman aşımı olursa borsadaki açık stop bulunup kullanılır; pozisyondaki stop 10 dakikada bir kontrol edilir
(elle silinmişse yeniden konur); açılışta botun bilmediği pozisyonlar sahibe bildirilir (dokunulmaz).
Acil durdurma: Telegram'da sahip /acil yazarsa botun açtığı tüm emir ve pozisyonlar kapatılır ve /devam yazılana
kadar yeni emir verilmez (cuzdan_acil.json dosyası; birden çok pencere açık olsa da çalışır).
BTC ters trenddeyse (4h EMA200) işlem riski CUZDAN_BTC_TERS_RISK ile çarpılır (varsayılan 0.5: yarım risk).
Güvenlik: tek yönlü pozisyon modu, izole marj, coin başına tek pozisyon, en fazla CUZDAN_MAX_POZ pozisyon,
günlük zarar sınırı (CUZDAN_GUNLUK_ZARAR % bakiye), gerçek modda çekim izni açık anahtar reddedilir.
API anahtarı bu bilgisayarda Windows DPAPI ile şifreli saklanır (cuzdan_anahtar.dat); hiçbir yere gönderilmez.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import date
from decimal import ROUND_DOWN, Decimal
from pathlib import Path
from urllib.parse import urlencode

import requests

log = logging.getLogger("cuzdan")
HERE = Path(os.getenv("DURBUN_DIR") or Path(__file__).parent)
ANAHTAR_DOSYA = HERE / "cuzdan_anahtar.dat"
ACIL_DOSYA = HERE / "cuzdan_acil.json"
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

    def imza(self, sorgu: str) -> str:
        return hmac.new(self.secret, sorgu.encode(), hashlib.sha256).hexdigest()

    def istek(self, metod: str, yol: str, imzali: bool = True, base: str | None = None, **p):
        p = {k: v for k, v in p.items() if v is not None}
        if time.time() < self.bekle:
            raise BorsaHata(-1003, f"istek sınırı: {int(self.bekle - time.time())} sn bekleniyor")
        ortak = _ip_kalan()  # veri istekleri aynı IP'den: veri tarafı hız sınırına takıldıysa cüzdan da bekler
        if ortak > 0:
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
        """USDT: toplam (walletBalance + açık kâr/zarar) ve kullanılabilir."""
        for yol in ("/fapi/v3/balance", "/fapi/v2/balance"):
            try:
                for b in self.istek("GET", yol):
                    if b["asset"] == "USDT":
                        return {"toplam": float(b["balance"]) + float(b.get("crossUnPnl", 0) or 0),
                                "kullanilabilir": float(b["availableBalance"])}
                return {"toplam": 0.0, "kullanilabilir": 0.0}
            except BorsaHata as e:
                if yol.endswith("v2/balance") or e.code not in (404, -5000, -1000):
                    raise
        return {"toplam": 0.0, "kullanilabilir": 0.0}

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

    def algo_hepsini_iptal(self, sym):
        self.istek("DELETE", "/fapi/v1/algoOpenOrders", symbol=sym)

    def hepsini_iptal(self, sym):
        for yol in ("/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"):
            try:
                self.istek("DELETE", yol, symbol=sym)
            except BorsaHata as e:
                log.debug("%s %s iptal: %s", sym, yol, e)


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
class Uygulayici:
    def __init__(self, tg, st: dict, borsa: Borsa | None = None):
        self.tg, self.st = tg, st
        self.mod = os.getenv("CUZDAN_MOD", "kapali").strip().lower()
        self.risk = float(os.getenv("CUZDAN_RISK", "0.5"))
        self.kaldirac = int(float(os.getenv("CUZDAN_KALDIRAC", "5")))
        self.gunluk_zarar = float(os.getenv("CUZDAN_GUNLUK_ZARAR", "3"))
        self.max_poz = int(float(os.getenv("CUZDAN_MAX_POZ", "5")))
        self.btc_ters_risk = float(os.getenv("CUZDAN_BTC_TERS_RISK", "0.5"))
        self.stop_kontrol_sn = 600
        # iz süren stop (MUSTAFA_CIKIS=iz): TP emri yok, kâğıt botun stop kaydırmasını borsadaki stop izler
        cik = os.getenv("MUSTAFA_CIKIS", "kademe").strip().lower()
        self.iz = cik in ("iz", "kademe")
        # kademe: iz süren stopa ek olarak 1R/2R'de 1/3'er kâr alma emri (kâğıt botun kar_r'si ile aynı)
        self.kar_r = tuple(float(x) for x in os.getenv("KAR_R", "1,2").split(",")) if cik == "kademe" else ()
        self.son_r = float(os.getenv("SON_R", "5")) if cik == "kademe" else 0.0   # genel hedef: kalanın tamamı
        self.kar_boy = tuple(float(x) for x in os.getenv("KAR_BOY", "1,2").split(",") if x.strip()) if cik == "kademe" else ()
        self.b = borsa
        self.hazir = False
        self.son_deneme = 0.0
        self.hata = ""
        self.k = st.setdefault("borsa", {})  # key -> kayıt
        if self.mod not in ("demo", "gercek"):
            self.mod = "kapali"
        if self.mod == "gercek" and os.getenv("CUZDAN_ONAY", "") != "1":
            self.hata = "gerçek mod onaylanmadı (paneldeki Cüzdan sekmesinden)"
            self.mod = "kapali"

    @property
    def acik(self) -> bool:
        return self.mod != "kapali"

    def durum(self) -> str:
        if not self.acik:
            return "💤 Cüzdan bağlantısı kapalı (sadece kâğıt test)" + (f" · {self.hata}" if self.hata else "")
        return (f"🔗 Cüzdan: <b>{MOD_AD[self.mod]}</b> · işlem başı risk %{self.risk:g} · {self.kaldirac}x izole · "
                f"en fazla {self.max_poz} pozisyon · günlük zarar sınırı %{self.gunluk_zarar:g}"
                + ("" if self.hazir else f" · ⚠️ bağlanamadı: {self.hata}" if self.hata else ""))

    def _sahip(self, metin: str) -> None:
        """Hesap bilgisi sadece botun sahibine gider (abonelere değil)."""
        f = getattr(self.tg, "send_sahip", None) or self.tg.send
        f(metin)

    def _hazirla(self) -> bool:
        if self.hazir:
            return True
        if not self.acik or time.time() - self.son_deneme < 600:
            return False
        self.son_deneme = time.time()
        try:
            if self.b is None:
                a = anahtar_oku(self.mod)
                if not a:
                    raise BorsaHata(0, "API anahtarı kayıtlı değil (panel > Cüzdan)")
                self.b = Borsa(self.mod, *a)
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
            self.hata = str(e)[:160]
            log.warning("Cüzdan bağlanamadı: %s", self.hata)
            self._sahip(f"⚠️ Cüzdan bağlanamadı: {self.hata} (10 dk sonra tekrar denenecek)")
            return False

    def _uzlastir(self) -> None:
        """Açılışta: borsada olup botun bilmediği pozisyonları sahibe bildir (elle açılmış olabilir; dokunulmaz)."""
        try:
            bilinen = {k["sym"] for k in self.k.values()}
            yabanci = [p["symbol"] for p in self.b.pozisyonlar() if p["symbol"] not in bilinen]
            if yabanci:
                self._sahip("ℹ️ Borsada botun açmadığı pozisyon var: " + ", ".join(sorted(set(yabanci))[:10])
                            + " (bot bunlara dokunmaz; aynı coinde yeni emir de vermez)")
            if self.k:
                self._sahip(f"🔁 Takipteki borsa kayıtları: {', '.join(k['sym'] for k in self.k.values())}")
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan uzlaştırma hatası: %s", e)

    # --- acil durdurma (Telegram /acil, /devam)
    @staticmethod
    def acil_durum() -> dict | None:
        try:
            return json.loads(ACIL_DOSYA.read_text())
        except (FileNotFoundError, ValueError):
            return None

    @staticmethod
    def acil_ayarla(acik: bool) -> None:
        if acik:
            ACIL_DOSYA.write_text(json.dumps({"t": int(time.time()), "yapildi": False}))
        else:
            ACIL_DOSYA.unlink(missing_ok=True)

    def _acil_kontrol(self) -> bool:
        """Acil durdurma istendiyse pozisyonları bir kez kapat; True = yeni emir verme."""
        a = self.acil_durum()
        if not a:
            return False
        if not a.get("yapildi") and self._hazirla():
            kapanan = self.hepsini_kapat()
            a["yapildi"] = not self.k
            ACIL_DOSYA.write_text(json.dumps(a))
            self._sahip("🛑 ACİL DURDURMA: " + (f"kapatılanlar: {', '.join(kapanan)}" if kapanan else "açık pozisyon/emir yoktu")
                        + (" · bazıları kapatılamadı, tekrar denenecek" if self.k else "")
                        + " · /devam yazılana kadar yeni emir verilmeyecek")
        return True

    def _gun_kontrol(self, bakiye: float) -> bool:
        """Günlük zarar sınırı aşıldıysa yeni emir verme."""
        bugun = date.today().isoformat()
        g = self.st.setdefault("borsa_gun", {})
        if g.get("gun") != bugun:
            g.clear()
            g.update(gun=bugun, bas=bakiye)
        if bakiye < g["bas"] * (1 - self.gunluk_zarar / 100):
            if not g.get("uyarildi"):
                g["uyarildi"] = True
                self._sahip(f"🛑 Günlük zarar sınırı (%{self.gunluk_zarar:g}) aşıldı: bugün yeni emir verilmeyecek. "
                            f"Gün başı {g['bas']:,.2f} → şimdi {bakiye:,.2f} USDT")
            return False
        return True

    # --- motorun çağırdıkları
    def emir_ver(self, key: str, rec: dict, s) -> None:
        if rec.get("tur") in ("rover", "draco"):   # sadece kâğıt kurgular (ALGORITMA.md katalog 70, 102)
            log.info("Cüzdan: %s %s kurulumu, borsaya emir verilmez", rec.get("symbol"), rec["tur"])
            return
        if self._acil_kontrol():
            log.info("Cüzdan: acil durdurma açık, %s emri verilmedi", rec.get("symbol"))
            return
        if not self._hazirla():
            return
        sym, up = rec["symbol"], s.direction == "UP"
        try:
            bi = self.b.bilgi(sym)
            if bi.get("durum") not in (None, "TRADING"):
                return
            if any(k["sym"] == sym for k in self.k.values()) or self.b.pozisyon(sym) != 0:
                log.info("Cüzdan: %s'de zaten pozisyon/emir var, atlandı", sym)
                return
            if len(self.k) >= self.max_poz:
                log.info("Cüzdan: en fazla %d pozisyon, %s atlandı", self.max_poz, sym)
                return
            bk = self.b.bakiye()
            if not self._gun_kontrol(bk["toplam"]):
                return
            giris, stop = float(s.H), float(s.stop)
            carpan = self.btc_ters_risk if rec.get("btc_ters") else 1.0
            risk_usdt = bk["toplam"] * self.risk * carpan / 100
            adet = risk_usdt / abs(giris - stop)
            marj_siniri = bk["kullanilabilir"] * 0.9 * self.kaldirac / giris  # marj yetmezse küçült
            adet = self.b.adet_yuvarla(sym, min(adet, marj_siniri))
            if adet < bi["min_adet"] or float(adet) * giris < bi["min_tutar"]:
                self._sahip(f"ℹ️ {sym}: bakiye bu stop mesafesi için çok küçük (en az {bi['min_tutar']:g} USDT emir), atlandı")
                return
            kald = self.kaldirac
            while True:
                try:
                    self.b.hazirla_sembol(sym, kald)
                    break
                except BorsaHata as e:
                    if e.code != -4028 or kald <= 1:  # -4028: bu coin için kaldıraç çok yüksek
                        raise
                    kald = max(1, kald // 2)
            if kald != self.kaldirac:   # düşük kaldıraçta marj yetmeyebilir: adedi yeniden sınırla
                adet = min(adet, self.b.adet_yuvarla(sym, bk["kullanilabilir"] * 0.9 * kald / giris))
                if adet < bi["min_adet"] or float(adet) * giris < bi["min_tutar"]:
                    self._sahip(f"ℹ️ {sym}: kaldıraç en fazla {kald}x, bakiye yetmedi, atlandı")
                    return
            cid = "mh" + hashlib.md5(key.encode()).hexdigest()[:20]
            try:
                r = self.b.limit(sym, "BUY" if up else "SELL", adet, self.b.fiyat_yuvarla(sym, giris), cid)
            except requests.RequestException as e:
                # zaman aşımı / bağlantı koptu: emir borsaya ulaşmış olabilir, kimliğiyle sor
                time.sleep(1)
                r = self.b.emir_cid(sym, cid)
                if not r:
                    raise BorsaHata(0, f"emir gönderilemedi ({type(e).__name__}), borsada da yok") from None
                log.warning("Cüzdan: %s emri zaman aşımına uğradı ama borsada var, takibe alındı", sym)
            tps = [float(x) for x in (s.extra or {}).get("tps", [])] or \
                  [giris + (1 if up else -1) * k * abs(giris - stop) for k in (1, 2, 3)]
            if self.kar_r:   # kâğıt botla aynı seviyeler: formasyon boyunun 1x/2x'i (boy yoksa 1R/2R)
                from strategy import Params, kar_seviyeleri
                pp = Params()
                pp.kar_r, pp.kar_boy = self.kar_r, self.kar_boy
                kr = kar_seviyeleri(s, pp, giris)
            else:
                kr = []
            self.k[key] = {"sym": sym, "up": up, "giris": giris, "stop": stop, "tps": tps, "adet": _yaz(adet), "kar_r": kr,
                           "oid": r["orderId"], "faz": "emir", "t": int(time.time()), "be": False,
                           "sabit": rec.get("tur") == "sade"}   # sade kurgu: TP1'de stop taşınmaz
            self._sahip(f"🏦 <b>{sym}</b> {'LONG' if up else 'SHORT'} limit emir borsada · {_yaz(adet)} adet @ "
                        f"{self.b.fiyat_yuvarla(sym, giris)} · risk ≈ {risk_usdt:,.2f} USDT ({MOD_AD[self.mod]})"
                        + (f" · BTC ters: risk ×{carpan:g}" if carpan != 1 else "")
                        + (f" · kaldıraç {kald}x" if kald != self.kaldirac else ""))
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan emir hatası %s: %s", sym, e)
            self._sahip(f"⚠️ {sym} borsa emri verilemedi: {str(e)[:160]}")

    def iptal(self, key: str) -> None:
        """Kâğıt bot emri sildi: dolmadıysa borsadaki emri de iptal et."""
        k = self.k.get(key)
        if not k or k["faz"] != "emir" or not self._hazirla():
            return
        try:
            self.b.iptal(k["sym"], k["oid"])
            q = self.b.emir(k["sym"], k["oid"])
            dolan = _ondalik(q.get("executedQty", "0"))
            if dolan > 0:  # kısmen dolmuş: dolan kadarla devam
                self._korumalar(key, k, dolan)
            else:
                del self.k[key]
                self._sahip(f"❎ {k['sym']} borsadaki limit emir iptal edildi (dolmadı)")
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan iptal hatası %s: %s", k["sym"], e)

    def sure_doldu(self, key: str) -> None:
        k = self.k.get(key)
        if not k:
            return
        k["kapat"] = "süre doldu"   # başarısız olursa tick her turda yeniden dener
        if self._hazirla():
            self._kapat(key, k, k["kapat"])

    def _kapat(self, key, k, neden) -> None:
        """Önce pozisyonu piyasadan kapat (reduceOnly), sonra kalan emirleri sil: kapatma başarısız olursa
        stop yerinde kalır, pozisyon korumasız kalmaz."""
        try:
            amt = self.b.pozisyon(k["sym"])
            if amt:
                self.b.piyasa_kapat(k["sym"], "SELL" if amt > 0 else "BUY", _ondalik(abs(amt)))
            self.b.hepsini_iptal(k["sym"])
            self._sahip(f"🏁 {k['sym']} borsadaki pozisyon kapatıldı ({neden})")
        except Exception as e:  # noqa: BLE001
            log.warning("Cüzdan kapatma hatası %s: %s", k["sym"], e)
            if not k.get("kapat_uyari"):
                k["kapat_uyari"] = True
                self._sahip(f"🚨 {k['sym']} pozisyon kapatılamadı ({neden}): {str(e)[:120]}. "
                            f"Stop yerinde; tekrar denenecek, borsadan kontrol et!")
            return
        self.k.pop(key, None)

    def _mevcut_stop(self, k: dict):
        """Borsada bu pozisyonu kapatan bekleyen stop varsa algoId'si (zaman aşımında konmuş olabilir)."""
        ters = "SELL" if k["up"] else "BUY"
        for o in self.b.acik_stoplar(k["sym"]) or []:
            if isinstance(o, dict) and o.get("side") == ters:
                return o.get("algoId") or True   # kimlik alanı yoksa: stop var ama kimliği bilinmiyor
        return None

    def _stop_sil(self, k: dict) -> None:
        if k.get("stop_id") == "bilinmiyor":   # kimliği bilinmeyen stop: coindeki tüm koşullu emirleri sil
            self.b.algo_hepsini_iptal(k["sym"])
        elif k.get("stop_id"):
            self.b.algo_iptal(k["stop_id"])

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
        log.error("Cüzdan stop hatası %s: %s", k["sym"], e)
        if not k.get("stop_uyari"):   # her turda tekrar denenir, uyarı bir kez
            k["stop_uyari"] = True
            self._sahip(f"🚨 {k['sym']} STOP KONULAMADI: {str(e)[:120]}. Pozisyon korumasız, her turda "
                        f"tekrar denenecek; borsadan kontrol et!")
        return False

    def _korumalar(self, key: str, k: dict, adet: Decimal) -> None:
        """Giriş doldu: stop + 3 TP."""
        sym, up = k["sym"], k["up"]
        ters = "SELL" if up else "BUY"
        k["adet"], k["faz"] = _yaz(adet), "pozisyon"
        if not k.get("stop_id"):   # kısmi dolumda konduysa closePosition stopu tüm pozisyonu zaten korur
            try:
                r = self.b.stop(sym, ters, self.b.fiyat_yuvarla(sym, k["stop"]),
                                "ms" + hashlib.md5(key.encode()).hexdigest()[:20])
                k["stop_id"] = r.get("algoId")
            except BorsaHata as e:
                if e.code == -2021:  # fiyat zaten stopun ötesinde
                    self._kapat(key, k, "fiyat girişte stopun ötesindeydi")
                    return
                self._stop_hata(k, e)   # sonraki turlarda tekrar denenir
            except requests.RequestException as e:   # zaman aşımı: konmuş olabilir, sonraki tur bakar/koyar
                try:
                    aid = self._mevcut_stop(k)
                except Exception:  # noqa: BLE001
                    aid = None
                if aid:
                    k["stop_id"] = aid if aid is not True else "bilinmiyor"
                else:
                    self._stop_hata(k, e)
        if self.iz:
            k["trail"] = -1.0
            ek = ""
            if self.kar_r:
                ek = self._kar_emirleri(key, k, adet)
            self._sahip(f"🎯 {sym} borsada emir doldu · {k['adet']} adet · stop {self.b.fiyat_yuvarla(sym, k['stop'])} · "
                        + (ek or "hedef yok, stop her +1R'de kaydırılacak"))
            return
        bi = self.b.bilgi(sym)
        uc = self.b.adet_yuvarla(sym, float(adet) / 3)
        parcalar = [uc, uc, adet - 2 * uc] if uc >= bi["min_adet"] and float(uc) * k["giris"] >= bi["min_tutar"] \
            else [adet]
        tps = k["tps"][:3] if len(parcalar) == 3 else [k["tps"][min(1, len(k["tps"]) - 1)]]
        k["tp1_adet"] = _yaz(parcalar[0]) if len(parcalar) == 3 else "0"
        for i, (q, tp) in enumerate(zip(parcalar, tps)):
            try:
                self.b.limit(sym, ters, q, self.b.fiyat_yuvarla(sym, tp), f"mt{i}" + hashlib.md5(key.encode()).hexdigest()[:18],
                             reduce=True)
            except Exception as e:  # noqa: BLE001
                log.warning("Cüzdan TP%d hatası %s: %s", i + 1, sym, e)
        self._sahip(f"🎯 {sym} borsada emir doldu · {k['adet']} adet · stop {self.b.fiyat_yuvarla(sym, k['stop'])} · "
                    f"TP {' / '.join(self.b.fiyat_yuvarla(sym, t) for t in tps)}")

    def _kar_emirleri(self, key: str, k: dict, adet: Decimal | None = None) -> str:
        """Kademeli kâr: kar_r seviyelerinde (1R, 2R) pozisyonun 1/(n+1)'i için reduceOnly LIMIT. Konamayanlar
        k["kar_bekleyen"]'de kalır, tick her turda tekrar dener (en çok 5). Adet bölünemeyecek kadar küçükse emir
        konmaz: pozisyonun tamamı kayan stopla yönetilir."""
        sym, up = k["sym"], k["up"]
        if adet is not None:
            bi = self.b.bilgi(sym)
            kr = k.get("kar_r") or list(self.kar_r)
            parca = self.b.adet_yuvarla(sym, float(adet) / (len(kr) + 1))
            if parca < bi["min_adet"] or float(parca) * k["giris"] < bi["min_tutar"]:
                k["kar_bekleyen"] = []
                return "adet 1/3'lere bölünemeyecek kadar küçük: TP emri yok, tamamı kayan stopla"
            k["kar_parca"] = _yaz(parca)
            ara = [i for i, r in enumerate(kr) if not (self.son_r and r >= self.son_r)]   # hedef ötesi konmaz
            k["kar_son"] = _yaz(adet - len(ara) * parca)   # genel hedefte kapanacak kalan (ötedeki parçalar dahil)
            k["kar_bekleyen"] = ara + ([len(kr)] if self.son_r else [])
            k["kar_deneme"] = 0
        risk = abs(k["giris"] - k["stop"])
        h = hashlib.md5(key.encode()).hexdigest()[:16]
        kalan = []
        kr = k.get("kar_r") or list(self.kar_r)
        seviyeler = list(kr) + ([self.son_r] if self.son_r else [])
        for i in k.get("kar_bekleyen", []):
            r = seviyeler[i]
            miktar = k["kar_parca"] if i < len(kr) else k.get("kar_son", k["kar_parca"])
            fiyat = k["giris"] + (1 if up else -1) * r * risk
            cid = f"mk{i}{k.get('kar_deneme', 0)}_{h}"
            try:
                self.b.limit(sym, "SELL" if up else "BUY", _ondalik(miktar), self.b.fiyat_yuvarla(sym, fiyat),
                             cid, reduce=True)
            except Exception as e:  # noqa: BLE001
                log.warning("Cüzdan kâr emri hatası %s %gR: %s", sym, r, e)
                try:   # zaman aşımı: emir borsaya ulaşmış olabilir, kimliğiyle sor (çift TP olmasın)
                    var = isinstance(e, requests.RequestException) and self.b.emir_cid(sym, cid)
                except Exception:  # noqa: BLE001
                    var = False
                if not var:
                    kalan.append(i)
        k["kar_bekleyen"] = kalan
        k["kar_deneme"] = k.get("kar_deneme", 0) + 1
        if kalan:
            self._sahip(f"⚠️ {sym} {', '.join(f'{seviyeler[i]:g}R' for i in kalan)} kâr alma emri konamadı, "
                        f"sonraki turda tekrar denenecek (pozisyon stopla korunuyor)")
        return (f"TP {' / '.join(self.b.fiyat_yuvarla(sym, k['giris'] + (1 if up else -1) * r * risk) for r in seviyeler)}"
                f" (1/3'er), stop her +1R'de kayar")

    def tick(self, setups: dict) -> None:
        if self.acil_durum():
            self._acil_kontrol()
            return
        if not self.k or not self._hazirla():
            return
        for key, k in list(self.k.items()):
            try:
                if k.get("kapat"):
                    self._kapat(key, k, k["kapat"])
                    continue
                if k["faz"] == "emir":
                    q = self.b.emir(k["sym"], k["oid"])
                    if q["status"] == "PARTIALLY_FILLED" and not k.get("stop_id"):
                        # emir kısmen doldu: kalanı beklerken dolan kısım stopsuz kalmasın
                        if self._stop_koy(k, k["stop"], "mp" + hashlib.md5(key.encode()).hexdigest()[:20]):
                            self._sahip(f"🛡️ {k['sym']} emir kısmen doldu ({q.get('executedQty')} adet), stop kondu")
                        continue
                    if q["status"] == "FILLED":
                        self._korumalar(key, k, _ondalik(q["executedQty"]))
                    elif q["status"] in ("CANCELED", "EXPIRED", "REJECTED"):
                        dolan = _ondalik(q.get("executedQty", "0"))
                        if dolan > 0:
                            self._korumalar(key, k, dolan)
                        else:
                            del self.k[key]
                    elif key not in setups or setups[key]["setup"].get("stage") not in ("geri_test_bekleniyor",
                                                                                      "pozisyonda"):
                        self.iptal(key)  # kâğıt kurulum bitti, borsa emri hâlâ bekliyor
                    continue
                amt = abs(self.b.pozisyon(k["sym"]))
                if amt == 0:
                    self.b.hepsini_iptal(k["sym"])
                    bk = self.b.bakiye()
                    self._sahip(f"✅ {k['sym']} borsadaki pozisyon kapandı · bakiye {bk['toplam']:,.2f} USDT")
                    del self.k[key]
                    continue
                if k.get("stop_id") and time.time() - k.get("stop_bakildi", 0) > self.stop_kontrol_sn:
                    # stop hâlâ borsada mı (elle silinmiş / borsa iptal etmiş olabilir)?
                    k["stop_bakildi"] = time.time()
                    try:
                        aid = self._mevcut_stop(k)
                    except Exception as e:  # noqa: BLE001  (sorgu olmadıysa hiçbir şey yapma)
                        log.debug("Cüzdan stop kontrolü yapılamadı %s: %s", k["sym"], e)
                        aid = True
                    if not aid:
                        k["stop_id"] = None
                        self._sahip(f"🚨 {k['sym']} borsadaki stop bulunamadı (silinmiş olabilir), yeniden konuyor")
                    elif aid is not True and aid != k["stop_id"]:
                        k["stop_id"] = aid
                if not k.get("stop_id"):
                    # stop konamamıştı: mevcut iz seviyesinde (yoksa ilk stopta) tekrar dene
                    tr = k.get("trail", -1.0) if self.iz else (0.0 if k.get("be") else -1.0)
                    sev = k["giris"] + (1 if k["up"] else -1) * tr * abs(k["giris"] - k["stop"])
                    self._stop_koy(k, sev, f"mt{int(time.time()) % 10**6}_" + hashlib.md5(key.encode()).hexdigest()[:12])
                elif self.iz:
                    if k.get("kar_bekleyen") and k.get("kar_deneme", 0) < 5:
                        self._kar_emirleri(key, k)
                    self._iz_takip(key, k, setups)
                elif not k.get("sabit") and not k["be"] and float(k.get("tp1_adet", 0)) > 0 and \
                        amt <= float(k["adet"]) - 0.5 * float(k["tp1_adet"]):
                    # TP1 doldu: stop girişe
                    if k.get("stop_id"):
                        self._stop_sil(k)
                    h_ = hashlib.md5(key.encode()).hexdigest()[:16]
                    if self._stop_koy(k, k["giris"], "mb" + h_):
                        k["be"] = True
                        self._sahip(f"🎉 {k['sym']} TP1 doldu, borsada stop girişe çekildi")
                    else:   # eski stopu geri koy
                        self._stop_koy(k, k["stop"], f"mr{int(time.time()) % 10**6}_{h_}")
            except Exception as e:  # noqa: BLE001
                log.warning("Cüzdan takip hatası %s: %s", k["sym"], e)

    def _iz_takip(self, key: str, k: dict, setups: dict) -> None:
        """Kâğıt botun iz süren stopu ilerlediyse borsadaki stopu da oraya taşı. Binance aynı yönde iki
        closePosition stopuna izin vermediği için eskisi silinir, yenisi konur; konamazsa eskisi geri konur."""
        if key not in setups:   # kâğıt işlem kapandı (iz stopu, süre) ama borsada pozisyon kaldı: kapat
            self._kapat(key, k, "kâğıt işlem kapandı")
            return
        trail = float(((setups.get(key) or {}).get("setup") or {}).get("extra", {}).get("trail", -1.0))
        if trail <= k.get("trail", -1.0):
            return
        risk = abs(k["giris"] - k["stop"])
        sev = lambda r_: k["giris"] + (1 if k["up"] else -1) * r_ * risk
        seviye = sev(trail)
        ters = "SELL" if k["up"] else "BUY"
        h = hashlib.md5(key.encode()).hexdigest()[:16]
        if k.get("stop_id"):
            self._stop_sil(k)
        try:
            r = self.b.stop(k["sym"], ters, self.b.fiyat_yuvarla(k["sym"], seviye), f"mz{int(round(trail * 10))}_{h}")
        except BorsaHata as e:
            if e.code == -2021:  # fiyat yeni stopun ötesine geçmiş: kapat
                self._kapat(key, k, f"iz süren stop {trail:+g}R seviyesi geçildi")
                return
            eski = sev(k.get("trail", -1.0))
            if self._stop_koy(k, eski, f"mr{int(time.time()) % 10**6}_{h}"):
                self._sahip(f"⚠️ {k['sym']} stop {trail:+g}R'ye taşınamadı ({str(e)[:80]}), eski stop geri kondu")
            return
        except Exception as e:  # noqa: BLE001  (ağ hatası vb.): eski stopu geri koy
            log.warning("Cüzdan iz stop hatası %s: %s", k["sym"], e)
            self._stop_koy(k, sev(k.get("trail", -1.0)), f"mr{int(time.time()) % 10**6}_{h}")
            return
        k["stop_id"], k["trail"], k["be"] = r.get("algoId"), trail, True
        self._sahip(f"📈 {k['sym']} borsadaki stop {'girişe' if trail == 0 else f'{trail:+g}R seviyesine'} taşındı "
                    f"({self.b.fiyat_yuvarla(k['sym'], seviye)})")

    def hepsini_kapat(self) -> list[str]:
        """Acil durdurma: bu botun açtığı tüm emir ve pozisyonları kapat."""
        out = []
        if not self._hazirla():
            return [f"bağlanamadı: {self.hata}"]
        for key, k in list(self.k.items()):
            self._kapat(key, k, "acil durdurma")
            out.append(k["sym"])
        return out
