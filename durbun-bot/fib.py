"""0,618 yöntemi (FIB_YONTEMI.md F1-F14): ChoCh/BoS sonrası bacağın 0,618'ine limit, stop dibin arkasında, kâr karşı kutuda.
Demo'da kendi yerleriyle emir açar, gerçek hesaba hiç göndermez; Karma'nın sayımına girmez. Ölçümdeki karşılığı arastirma/fib28.py, fib32.py."""
from __future__ import annotations

import csv
import logging
import sys
from datetime import datetime

import numpy as np

import data
import kume

log = logging.getLogger("fib")
DK5, DK15, SAAT, GUN = 300_000, 900_000, 3_600_000, 86_400_000
KURGU, AD, TIP = "fib_1", "0,618 yöntemi", "fib"
TF = (DK15, 2 * DK15, 3 * DK15, SAAT, 2 * SAAT)                       # F3
W, CHOCH_W, ORAN, PAY, BOY, OMUR = 3, 5, 0.618, 0.05, 0.015, 3 * GUN  # F2-F4
STOP_AZ, STOP_COK, HACIM, HACIM_SAAT = 0.005, 0.12, 2.5, 168          # F4, F6
YER, RISK_PAY, GUN_COK, YARIM, CIK = 10, 0.25, 30, 0.5, 0.5          # F7, F11, F15
KOY, BAYAT, BILDIRIM = 1.0, SAAT, 15                                  # F7, Z5, F12
DOSYA = "canli_fib_islemler.csv"
ALANLAR = ["sembol", "yon", "giris_zamani", "giris", "stop", "hedef", "risk_yuzde", "sonuc", "r", "cikis_zamani", "periyot", "hacim",
           "grup", "yer", "secim", "key", "kurgu", "r_yarim", "destek"]
SECIM = {"al": "Al", "gec": "Geç", "yok": "yanıtsız", "bildirilmedi": "bildirilmedi"}


# ---------------------------------------------------------------- saf kurallar (ağ yok)
def _uclar(h: np.ndarray, l: np.ndarray) -> tuple:
    """İki yanında W mum olan dipler ve tepeler."""
    n = len(h)
    if n <= 2 * W:
        return np.zeros(0, int), np.zeros(0, int)
    p = np.lib.stride_tricks.sliding_window_view
    return np.flatnonzero(l[W:n - W] <= p(l, 2 * W + 1).min(1)) + W, np.flatnonzero(h[W:n - W] >= p(h, 2 * W + 1).max(1)) + W


def bacaklar(m5: np.ndarray, y: int, an: int) -> list[dict]:
    """F3-F4: `an`da 0,618'i hâlâ değilmemiş, önceki tepeyi kırmış bacaklar. m5: kapanmış 5m mumlar (an, açılış, tepe, dip, kapanış)."""
    out, gor = [], set()
    if not len(m5):
        return out
    x = m5 if y > 0 else np.c_[m5[:, 0], -m5[:, 1], -m5[:, 3], -m5[:, 2], -m5[:, 4]]      # short: ayna
    t, h, l, c = x[:, 0], x[:, 2], x[:, 3], x[:, 4]
    son_dip = np.r_[np.minimum.accumulate(l[::-1])[::-1], np.inf]
    for ms in TF:
        a = kume.topla(x, ms, an)
        P, U = _uclar(a[:, 2], a[:, 3]) if len(a) else ((), ())
        for p in P:
            Z, dip = a[p + W, 0] + ms, a[p, 3]                       # dibin onaylandığı an
            i, q = int(np.searchsorted(t, Z)), int(np.searchsorted(U, p - W)) - 1
            if Z <= an - OMUR or q < 0 or i >= len(t) or son_dip[i] < dip or dip in gor:
                continue
            kir = np.logical_or.accumulate(c[i:] > a[U[q], 2])
            if not kir[-1]:
                continue
            tepe = np.maximum(np.maximum.accumulate(h[i:]), a[p:p + W + 1, 2].max())
            seviye = tepe - ORAN * (tepe - dip)
            if (kir[:-1] & (l[i + 1:] <= seviye[:-1])).any():        # değdi: bacak bitti
                continue
            hi, e = float(tepe[-1]), float(seviye[-1])
            s = dip - PAY * (hi - dip)
            if hi - dip < BOY * abs(e) or not STOP_AZ <= (e - s) / abs(e) <= STOP_COK or y * s <= 0:
                continue
            gor.add(dip)
            out.append({"y": y, "e": y * e, "stop": float(y * s), "u": float((e - s) / abs(e)), "dip": float(y * dip), "tepe": y * hi,
                        "td": int(a[p, 0]), "ms": ms, "kir": int(t[i + int(kir.argmax())]) + DK5})
    return out


def hacim_kati(saatlik: np.ndarray, td: int, an: int) -> float | None:
    """F6: dibin saati ile sonraki kapanmış saatin büyüğü / önceki 168 saatin ortalaması. saatlik: (an, hacim). Bilinmiyorsa None."""
    s = saatlik[saatlik[:, 0] + SAAT <= an]
    i = int(np.searchsorted(s[:, 0], td // SAAT * SAAT))
    if i >= len(s) or s[i, 0] != td // SAAT * SAAT or i < HACIM_SAAT or s[i, 0] - s[i - HACIM_SAAT, 0] != HACIM_SAAT * SAAT:
        return None
    once = s[i - HACIM_SAAT:i, 1].mean()
    return float(s[i:i + 2, 1].max() / once) if once > 0 and np.isfinite(once) else None


def karsi_kutular(k: np.ndarray, y: int, e: float, an: int, degdi: np.ndarray) -> list:
    """F5: girişe en yakın taze karşı kutular [alt, üst, dilim, ad], yakın olan önce."""
    if not len(k):
        return []
    uzak = k[:, 2] - e if y > 0 else e - k[:, 3]
    p = np.flatnonzero((k[:, 1] == -y) & (k[:, 0] <= an) & (an - k[:, 0] <= kume.OMUR) & ~degdi & (uzak >= kume.HEDEF_YAKIN * e))
    p = p[np.argsort(uzak[p], kind="stable")][:kume.EN_COK_KUTU]
    return [[float(k[i, 2]), float(k[i, 3]), int(k[i, 4]), kume.AD[int(k[i, 5])]] for i in p]


def kurulumlar(m5: np.ndarray, m15: np.ndarray, saatlik: np.ndarray, k: np.ndarray, an: int) -> list[dict]:
    """F2-F6: `an`da geçerli kurulumlar, hacmi büyük olan önce."""
    y = kume.choch(m15, CHOCH_W)[0]
    if not y or not len(m5):
        return []
    T = an // DK15 * DK15
    bu = m5[m5[:, 0] >= T]
    degdi = ((k[:, 1] > 0) & (bu[:, 3].min() <= k[:, 3])) | ((k[:, 1] < 0) & (bu[:, 2].max() >= k[:, 2])) if len(bu) and len(k) else np.zeros(len(k), bool)
    out = []
    for z in bacaklar(m5, y, an):
        hac, karsi = hacim_kati(saatlik, z["td"], an), karsi_kutular(k, y, z["e"], an, degdi)
        if hac is None or not karsi:
            continue
        yakin = karsi[0][0 if y > 0 else 1]
        icinde = sorted({(int(b[4]), kume.AD[int(b[5])]) for b in k[(k[:, 1] == y) & (k[:, 2] <= z["e"] * 1.001) & (k[:, 3] >= z["e"] * .999)]}, reverse=True)
        out.append({**z, "hacim": hac, "karsi": karsi, "hd": y * (yakin - z["e"]) / (z["u"] * z["e"]), "dayanak": [list(b) for b in icinde],
                    "uzak": y * (m5[-1, 4] - z["e"]) / (z["u"] * z["e"])})
    return sorted(out, key=lambda z: -z["hacim"])


def yarim_r(r: dict, m: list, adim: int, masraf: float, fonlama: float) -> None:
    """F15: aynı giriş ve stop, hepsi +0,5R'de çıksaydı. Sonucu r["r_yarim"]a yazar. Dolum mumunda ve aynı mumda önce stop sayılır."""
    s = r["setup"]
    y, e, risk = 1 if s["direction"] == "UP" else -1, s["H"], abs(s["H"] - s["stop"])
    for x in m:
        if r.get("r_yarim") is not None or x.time < r.setdefault("y_son", s["extra"]["dolum"] // adim * adim):
            continue
        r["y_son"], t = x.time + adim, x.time + adim
        kotu, iyi = (x.low, x.high) if y > 0 else (x.high, x.low)
        if y * (kotu - s["stop"]) <= 0:
            c = -1.0
        elif x.time > s["extra"]["dolum"] and y * (iyi - e) >= CIK * risk:
            c = CIK
        elif t >= s["entry_time"] + GUN_COK * GUN:
            c = y * (x.close - e) / risk
        else:
            continue
        r["r_yarim"] = round(c - (masraf + (fonlama * (t - s["entry_time"]) / GUN if y > 0 else 0.0)) * e / risk, 4)


def ozet(rows: list[dict]) -> str:
    """F14-F15: güçlü ve zayıf hacim, sonra seçimler, sonra 0,5R'de çıkış ayrı."""
    def bir(ad, v):
        r = [float(x["r"]) for x in v]
        return f"{ad}: {len(r)} işlem, kârda %{100 * sum(q > 0 for q in r) / len(r):.0f}, {sum(r):+.1f}R" if r else f"{ad}: kapanan yok"
    g = [x for x in rows if x["grup"] == "guclu"]
    d = [x for x in g if x["yer"] == "1" and x.get("r_yarim")]
    return (bir("Hacmi güçlü", g) + " · " + bir("hacmi zayıf", [x for x in rows if x["grup"] == "zayif"])
            + "\n" + " · ".join(bir(a, [x for x in g if x["secim"] == s]) for s, a in (("al", "Al dediklerin"), ("gec", "Geç dediklerin"), ("yok", "yanıtsız")))
            + ("\nEmir açılan aynı işlemler: " + bir("karşı kutuda çıkış", d) + " · " + bir("0,5R'de çıksaydı", [{"r": x["r_yarim"]} for x in d]) if d else ""))


# ---------------------------------------------------------------- yönetici
class Fib:
    """Bot'un yanında çalışır. Dışarıya hata vermez: Karma etkilenmez (Z22)."""

    def __init__(self, bot, yeni: bool = True):
        self.b, self.S, self.yeni = bot, sys.modules[type(bot).__module__], yeni
        self.st = bot.st.setdefault("fib", {})
        for a, v in (("acik", {}), ("biten", {}), ("no", 0), ("gun", ""), ("bildirim", 0)):
            self.st.setdefault(a, v)
        self.aday: list = []
        self.hata = 0
        self.hatali = False
        for key, rec in list(self.acik.items()):              # kural ya da model değişti: dolmamış emirler silinir
            if rec["setup"]["stage"] == self.S.EMIR and (not yeni or rec.get("kurgu") != KURGU):
                self._sil(key, "yöntem kapalı ya da kuralı değişti")

    @property
    def acik(self) -> dict:
        return self.st["acik"]

    def yerdekiler(self) -> dict:
        """Cüzdanın izleyeceği kayıtlar."""
        return {k: r for k, r in self.acik.items() if self._yerde(r)}

    @staticmethod
    def _yerde(r: dict) -> bool:
        """Bitmiş ama 0,5R karşılaştırması (F15) ya da dosyası bekleyen kayıt yer tutmaz, borsada izlenmez."""
        return r["yer"] and r["setup"]["stage"] != "bitti"

    def risk(self) -> float:
        return sum(r["pay"] for r in self.yerdekiler().values())

    def coinler(self) -> set:
        return {r["symbol"] for r in self.acik.values()}

    def _guvenli(self, is_, *a) -> None:
        try:
            is_(*a)
        except Exception:
            log.exception("0,618 hatası")
            self.hatali = True

    # --- tarama
    def bak(self, sym: str, an: int) -> None:
        self._guvenli(self._bak, sym, an)

    def _bak(self, sym: str, an: int) -> None:
        b, S = self.b, self.S
        ham = S.temel_mumlar(sym, "5m", an)
        for key, r in list(self.acik.items()):
            if r["symbol"] == sym and not self._yerde(r):
                self._mumla(key, r, [x for x in ham if x.time + DK5 <= an], DK5)
        if not self.yeni and not any(r["symbol"] == sym and r["setup"]["stage"] == S.EMIR for r in self.acik.values()):
            return
        kes = lambda m, ms: [x for x in m if x.time + ms <= an]      # noqa: E731  Z3
        m5, m15, m1h = kume.dizi(kes(ham, DK5)), kume.dizi(kes(S.temel_mumlar(sym, "15m", an), DK15)), kes(S.temel_mumlar(sym, "1h", an), SAAT)
        if len(m5) < 2 or (np.diff(m5[:, 0]) != DK5).any() or m5[-1, 0] + DK5 != an:
            log.debug("%s: 5m mumu bayat ya da boşluklu", sym)
            return
        zler = kurulumlar(m5, m15, np.array([(x.time, x.volume) for x in m1h], float).reshape(-1, 2), b.taze[sym][1], an)
        zler = [z for z in zler if f"{sym}|{z['y']}|{z['dip']:.10g}" not in self.st["biten"]]
        for key, r in list(self.acik.items()):
            if r["symbol"] == sym and r["setup"]["stage"] == S.EMIR and "sil" not in r["setup"]["extra"]:
                self._dogrula(key, r, zler, an)
        for grup, uygun in ((True, lambda z: z["hacim"] >= HACIM), (False, lambda z: z["hacim"] < HACIM)):
            if any(r["symbol"] == sym and r["guclu"] == grup and r["setup"]["stage"] != "bitti" for r in self.acik.values()) or not self.yeni:
                continue
            if z := next((z for z in zler if uygun(z) and 0 < z["uzak"] <= KOY), None):
                self.aday.append((sym, grup, z))

    def _dogrula(self, key: str, r: dict, zler: list, an: int) -> None:
        """F9."""
        s, ex = r["setup"], r["setup"]["extra"]
        r["bakis"] = an
        if ex.get("degdi"):
            return
        z = next((z for z in zler if f"{z['y']}|{z['dip']:.10g}" == r["bacak"]), None)
        if z and abs(z["e"] / s["H"] - 1) < 1e-9 and abs(z["stop"] / s["stop"] - 1) < 1e-9:
            if z["karsi"] != ex["karsi"]:
                self.b._hedef_yaz(ex, z)
                if self.b.cuzdan and r["yer"]:
                    self.b.cuzdan.hedef_guncelle(key, ex["tps"])
            return
        m = self.S.temel_mumlar(r["symbol"], "5m", an)
        y = 1 if s["direction"] == "UP" else -1
        if any(x.time + DK5 > ex["kondu"] and x.time + DK5 <= an and y * ((x.low if y > 0 else x.high) - s["H"]) <= 0 for x in m[-12:]):
            return                                            # değen emrin sonucuna takip karar verir (Y12 gibi)
        self._sil(key, "bacak uzadı, 0,618 değişti; fiyat dönünce yeni yerden konur" if z else "ChoCh döndü ya da bacak bozuldu")

    def yerles(self, an: int) -> None:
        self._guvenli(self._yerles, an)

    def _yerles(self, an: int) -> None:
        aday, self.aday = self.aday, []
        for key, r in list(self.yerdekiler().items()):        # Z5
            if r["setup"]["stage"] == self.S.EMIR and not r["setup"]["extra"].get("degdi") and an - r["bakis"] > BAYAT:
                self._sil(key, "bir saattir doğrulanamıyor")
        for sym, guclu, z in sorted(aday, key=lambda x: -x[2]["hacim"]):
            self._koy(sym, guclu, z, an)
        self.st["biten"] = {k: t for k, t in self.st["biten"].items() if an - t < OMUR + GUN}

    def _yer_var(self, sym: str) -> str:
        """F7: boşsa yer var, değilse neden yok."""
        b, dolu = self.b, self.yerdekiler()
        if any(r["symbol"] == sym for r in b.st["setups"].values()) or any(r["symbol"] == sym for r in dolu.values()):
            return "bu coinde açık işlem ya da emir var"
        if len(dolu) >= YER:
            return "yer yok"
        return "toplam risk sınırı dolu" if b._acik_risk() + self.risk() + RISK_PAY > b._risk_siniri() + 1e-9 else ""

    def _koy(self, sym: str, guclu: bool, z: dict, an: int) -> None:
        b, S, y, simdi = self.b, self.S, z["y"], self.S.now_ms()
        yer = guclu and not self._yer_var(sym)
        if yer and not y * (data.son_fiyat(sym) - z["e"]) > 0:       # piyasadan dolmasın
            return
        self.st["no"] += 1
        ex = {"gun": GUN_COK, "paylar": [YARIM, 1 - YARIM], "girise": True, "surer": True, "tp_n": 0, "iz_n": 0, "kondu": simdi, "borsa_fiyat": z["e"]}
        b._hedef_yaz(ex, z)
        son = -(-simdi // 60_000) * 60_000 if yer else an
        s = {"direction": "UP" if y > 0 else "DOWN", "stage": S.EMIR, "H": z["e"], "stop": z["stop"], "entry": z["e"], "entry_time": 0, "exit_time": 0,
             "r": 0.0, "son": son, "extra": ex}
        rec = {"symbol": sym, "htf": S.K_DILIM[z["ms"]], "kir": "15m", "formasyon": TIP, "tur": "sade", "kurgu": KURGU, "tip": TIP, "pay": RISK_PAY,
               "kutu": sorted((z["e"], z["dip"])), "form_t": z["td"], "bakis": an, "setup": s, "no": self.st["no"], "bacak": f"{y}|{z['dip']:.10g}",
               "hacim": round(z["hacim"], 2), "guclu": guclu, "yer": yer, "secim": None, "secim_t": 0, "bildirildi": False, "olcu": [
                   f"{S.dilim_ad(z['ms'])} bacak {b.f(sym, z['dip'])} → {b.f(sym, z['tepe'])}", f"önceki {'tepe' if y > 0 else 'dip'} {b.a.saat(z['kir'])} kırıldı",
                   "girişteki kutular: " + (" + ".join(f"{S.dilim_ad(ms)} {ad}" for ms, ad in z["dayanak"][:8]) or "yok")]}
        key = f"{sym}|{TIP}|{y}|{self.st['no']}|{simdi}"
        self.acik[key] = rec
        log.info("0,618 %s %s: hacim %.1f kat, %s", "EMİR" if yer else "kâğıt", key, z["hacim"], " · ".join(rec["olcu"]))
        c = b.cuzdan
        if yer and c:
            c.niyet(key, rec)
            b.kaydet()                                        # emir gitmeden önce diske (Z19)
            c.emir_ver(key, rec, S._S(s))
            if c.acik and c.mod == "demo" and key not in c.k and key not in c.belirsiz:
                self._kagida(rec)                             # borsa almadı: yalnız kâğıt, nedeni cüzdan yazdı
        rec["destek"] = b.destek(sym, y, z["e"] * .999, z["e"] * 1.001)      # D1
        if yer:
            self._bildir(rec)
        b.kaydet()

    # --- bildirim ve seçim
    def _bildir(self, rec: dict) -> None:
        """F12."""
        bugun = datetime.fromtimestamp(self.S.now_ms() / 1000, self.b.a.tz).date().isoformat()
        if self.st["gun"] != bugun:
            self.st["gun"], self.st["bildirim"] = bugun, 0
        if self.st["bildirim"] >= BILDIRIM:
            return
        self.st["bildirim"] += 1
        rec["bildirildi"] = True
        self._gonder(self.metin(rec), [[("✅ Al", f"fib:al:{rec['no']}"), ("⏭ Geç", f"fib:gec:{rec['no']}")]])

    def _gonder(self, yazi: str, dugme: list | None = None) -> None:
        f = getattr(self.b.tg, "send_dugmeli", None)
        f(yazi, dugme) if dugme and f else self.b.tg.send_sahip(yazi)

    def metin(self, rec: dict) -> str:
        s, sym, ex, b = rec["setup"], rec["symbol"], rec["setup"]["extra"], self.b
        y, f, u, k = 1 if s["direction"] == "UP" else -1, lambda x: b.f(sym, x), abs(s["H"] - s["stop"]) / s["H"], ex["karsi"][0]
        demo = b.cuzdan and b.cuzdan.acik and b.cuzdan.mod == "demo" and rec["yer"]
        return (f"📐 <b>{sym}</b> {'🟢 LONG' if y > 0 else '🔴 SHORT'} · {AD}\n"
                f"<b>Hacim normalin {rec['hacim']:.1f} katı</b> ({'dipte' if y > 0 else 'tepede'})\n"
                f"Giriş (limit, 0,618): <code>{f(s['H'])}</code>\n"
                f"Stop ({'dibin altı' if y > 0 else 'tepenin üstü'}): <code>{f(s['stop'])}</code> (%{100 * u:.1f})\n"
                f"Hedef: <code>{f(ex['tps'][0])}</code> ({ex['tps_r'][0]:.1f}R), {'satıcı' if y > 0 else 'alıcı'} kutusu {f(k[0])}-{f(k[1])} ({b._kutu_ad(k)}): yarısı kapanır, stop girişe gelir\n"
                f"<i>{' · '.join(rec['olcu'])}</i>{b.destek_satiri(rec)}\n"
                f"{'Emir Demo hesabında' if demo else 'Yalnız kâğıtta'}; düğme emri değiştirmez, yalnız seçimini kaydeder.")

    def secimler(self) -> None:
        self._guvenli(self._secimler)

    def _secimler(self) -> None:
        """F13: takipten sonra çağrılır ki değen fiyat görülmüş olsun."""
        sira = getattr(self.b.tg, "secimler", None)
        while sira:
            no, secim, t = sira.popleft()
            rec = next((r for r in self.acik.values() if r["no"] == no), None)
            if rec is None:
                self.b.tg.send_sahip("⏱ O kurulum bitmiş ya da emri silinmiş, seçimin sayılmadı.")
            elif rec["setup"]["stage"] != self.S.EMIR or rec["setup"]["extra"].get("degdi"):
                self.b.tg.send_sahip(f"⏱ {rec['symbol']}: fiyat girişe gelmişti, seçimin sayılmadı.")
            else:
                rec["secim"], rec["secim_t"] = secim, t
                self.b.tg.send_sahip(f"🗳 {rec['symbol']}: <b>{SECIM[secim]}</b> kaydedildi. Emir yine açık, seçimin ayrıca sayılacak.")

    # --- takip
    def takip(self) -> None:
        self._guvenli(self._takip)
        self.hata = self.hata + 1 if self.hatali else 0
        if self.hata == 3:
            self.b.tg.send_sahip(f"⚠️ {AD} 3 turdur hata veriyor, Karma çalışmaya devam ediyor. Panel > Kayıt'taki son satırları gönder.")
        self.hatali = False

    def _takip(self) -> None:
        S, c, simdi = self.S, self.b.cuzdan, self.S.now_ms()
        for key, r in list(self.acik.items()):
            s, ex = r["setup"], r["setup"]["extra"]
            if s["stage"] == "bitti" and r.get("r_yarim") is not None:
                self._yaz(key, r)
                continue
            yer, once = self._yerde(r), r["y_son"] if s["stage"] == "bitti" else s["son"]
            if s["stage"] == S.EMIR and c and c.k.get(key, {}).get("faz") == "pozisyon":      # borsa doldurdu
                ex.pop("sil", None)
                S.emir_doldu(s, s["son"])
                self._olay(key, r, ("doldu",))
            if s["stage"] == S.EMIR and ex.get("sil"):
                self._sil(key, ex["sil"])
                continue
            if simdi - once < (60_000 if yer else SAAT + DK5):      # kâğıttakini tarama ilerletir; bir saat gelmezse burada
                continue
            tf = "1m" if yer and simdi - once < 900 * 60_000 else "5m" if not yer and simdi - once < 3 * GUN else "15m"
            adim = data.INTERVAL_MS[tf]
            try:
                m = data.fetch_beri(r["symbol"], tf, once // adim * adim)
            except data.HizSiniri:
                return
            except Exception as e:  # noqa: BLE001  sonraki tur yeniden dener; borsadaki stop durur
                log.debug("%s takip edilemedi: %s", r["symbol"], e)
                m = []
            if s["stage"] != "bitti":
                s["son"] = once // adim * adim
            self._mumla(key, r, m, adim)
            if s["stage"] != "bitti":
                s["son"] = max(s["son"], once)
            ilerledi = (r.get("y_son", 0) if s["stage"] == "bitti" else s["son"]) > once
            r["verisiz"] = 0 if ilerledi else r.get("verisiz", 0) + 1
            if r["verisiz"] >= S.VERISIZ_TUR and key in self.acik:
                del self.acik[key]
                self.b._borsa_kapat(key, s)
                self.b.tg.send_sahip(f"⚠️ {r['symbol']}: 3 gündür veri gelmiyor, {AD} kaydı silindi (sayılmadı).")

    def _mumla(self, key: str, r: dict, m: list, adim: int) -> None:
        s, S = r["setup"], self.S
        olay = S.emir_ilerlet(s, m, adim) if s["stage"] == S.EMIR else []
        if s["stage"] == S.ACIK:
            olay += S.ilerlet(s, m, adim)
        if s["extra"].get("dolum"):
            yarim_r(r, m, adim, S.MASRAF, S.FONLAMA)
        for o in olay:
            self._olay(key, r, o)
        if s["stage"] == "bitti" and key in self.acik and r.get("r_yarim") is not None:
            self._yaz(key, r)

    def _olay(self, key: str, r: dict, o: tuple) -> None:
        s, ex, sym = r["setup"], r["setup"]["extra"], r["symbol"]
        bas, f = f"<b>{sym}</b> {'LONG' if s['direction'] == 'UP' else 'SHORT'} · {AD}", lambda x: self.b.f(sym, x)
        yaz = self.b.tg.send_sahip if r["bildirildi"] else lambda m: None
        if o[0] == "doldu":
            self._bitir_bacak(r)
            gec = r["secim"] and r["secim_t"] >= min(ex["dolum"], ex.get("degdi") or ex["dolum"])      # Z15
            if gec:
                r["secim"] = None
            yaz(f"🎯 {bas} · emir doldu, giriş <code>{f(s['H'])}</code>" + (" · seçimin fiyat değdikten sonra geldi, sayılmadı" if gec else f" · seçimin: {SECIM[r['secim'] or 'yok']}"))
        elif o[0] == "düştü":
            self._bitir_bacak(r)
            self._sil(key, o[1])
        elif o[0] == "tp":
            yaz(f"🎉 {bas} · karşı kutuya geldi ({ex['tps_r'][0]:.1f}R): yarısı kapandı, kalanın stopu girişte")
        elif o[0] == "kutu":
            yaz(f"🛡 {bas} · karşı kutu kırıldı, yeni stop <code>{f(ex['iz'])}</code>")
        elif o[0] == "bitti":
            if s["sonuc"] == "SÜRE" and r["yer"]:
                self.b._borsa_kapat(key, s)
            yaz(f"{'✅' if s['r'] > 0 else '❌'} {bas} · {s['sonuc']} · <b>{s['r']:+.2f}R</b>" + (f" · 0,5R'de çıksaydı {r['r_yarim']:+.2f}R" if r.get("r_yarim") is not None else ""))
            r.setdefault("y_son", ex["dolum"])

    def _bitir_bacak(self, r: dict) -> None:
        self.st["biten"][f"{r['symbol']}|{r['bacak']}"] = self.S.now_ms()

    @staticmethod
    def _kagida(r: dict) -> None:
        """Yalnız kâğıtta sürer; artık 5 dakikalık mumlarla ilerler, arada dakika atlanmaz."""
        r["yer"], r["setup"]["son"] = False, r["setup"]["son"] // DK5 * DK5

    def _sil(self, key: str, neden: str, kagitta: bool = False) -> bool:
        """F9, Z13: borsada kaydı duran emir silinmiş sayılmaz. kagitta: yalnız Demo'dan çekilir, kâğıtta sürer."""
        r, c = self.acik[key], self.b.cuzdan
        if c and r["yer"]:
            c.iptal(key, neden)
            if key in c.k or key in c.belirsiz:
                if not kagitta:
                    r["setup"]["extra"]["sil"] = neden
                return False
        if kagitta:
            self._kagida(r)
        else:
            del self.acik[key]
        log.info("0,618 emri silindi %s: %s", key, neden)
        if r["bildirildi"]:
            self.b.tg.send_sahip(f"🗑 <b>{r['symbol']}</b> {AD}: emir {'Demo hesabından çekildi, kâğıtta sürüyor' if kagitta else 'silindi'} ({neden})")
        return True

    def yol_ver(self, sym: str) -> None:
        """F7, Z12: Karma aynı coinde işlem açıyor."""
        self._guvenli(self._yol_ver, sym)

    def _yol_ver(self, sym: str) -> None:
        for key, r in self.yerdekiler().items():
            if r["symbol"] == sym and r["setup"]["stage"] == self.S.EMIR:
                self._sil(key, "Karma bu coinde işlem açıyor", kagitta=True)

    # --- F14
    @property
    def dosya(self):
        return self.S.HERE / DOSYA

    def islemler(self) -> list[dict]:
        try:
            with open(self.dosya, encoding="utf-8") as f:
                return [r for r in csv.DictReader(f) if r.get("kurgu") == KURGU]
        except OSError:
            return []

    def _yaz(self, key: str, r: dict) -> None:
        s, a = r["setup"], self.b.a
        secim = (r["secim"] or "yok") if r["bildirildi"] else "bildirilmedi"
        try:
            if r.get("kurgu") == KURGU and not any(x["key"] == key for x in self.islemler()):
                self.S.sutun_ekle(self.dosya, ALANLAR)
                yeni = not self.dosya.exists()
                with open(self.dosya, "a", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    if yeni:
                        w.writerow(ALANLAR)
                    w.writerow([r["symbol"], s["direction"], a.saat(s["entry_time"]), s["H"], s["stop"], s["extra"]["tps"][-1], round(100 * abs(s["H"] - s["stop"]) / s["H"], 2),
                                s["sonuc"], s["r"], a.saat(s["exit_time"]), r["htf"], r["hacim"], "guclu" if r["guclu"] else "zayif", int(r["yer"]), secim, key, KURGU, r["r_yarim"], r.get("destek", "")])
        except OSError as e:                                  # Z21: Excel açık; sonraki tur
            log.warning("0,618 sonucu yazılamadı (%s), yeniden denenecek", type(e).__name__)
            return
        del self.acik[key]

    def satir(self) -> str:
        """Günlük özetteki yer."""
        d, rows = self.yerdekiler().values(), self.islemler()
        n = sum(r["setup"]["stage"] == self.S.ACIK for r in d)
        return f"📐 <b>{AD}</b>: {n} açık, {len(d) - n} emir bekliyor (en çok {YER}), kâğıtta {len(self.acik) - len(d)} kayıt daha\n{ozet(rows)}" + "".join(
            f"\nDesteğe göre, hacmi {ad}: {o}" for g, ad in (("guclu", "güçlü"), ("zayif", "zayıf")) if (o := self.S.destek_ozet([x for x in rows if x["grup"] == g], False)))
