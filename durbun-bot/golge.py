"""Trend filtreli eski modelin kâğıt karşılaştırması (FIB_YONTEMI.md T3-T4). Borsaya emir göndermez, cüzdanı tanımaz, hatası Karma'ya geçmez."""
from __future__ import annotations

import copy
import csv
import logging
import sys

import data

log = logging.getLogger("golge")
DK5, SAAT, GUN = 300_000, 3_600_000, 86_400_000
DOSYA = "canli_filtreli_islemler.csv"


class Golge:
    def __init__(self, bot):
        self.b, self.S = bot, sys.modules[type(bot).__module__]
        self.acik = bot.st.setdefault("golge", {})

    def _guvenli(self, is_, *a) -> None:
        try:
            is_(*a)
        except Exception:  # noqa: BLE001
            log.exception("Filtreli karşılaştırma hatası")

    def aday(self, key: str, sym: str, k: dict) -> None:
        if k.get("trend") == "uygun":
            self._guvenli(self._aday, key, sym, k)

    def _aday(self, key: str, sym: str, k: dict) -> None:
        k = dict(k)
        if key not in self.acik and not self.b._yer(sym, k, self.acik):
            self.acik[key] = copy.deepcopy(self.b._kayit(k, sym))

    def bak(self, sym: str, an: int) -> None:
        self._guvenli(self._bak, sym, an)

    def _bak(self, sym: str, an: int) -> None:
        for key, r in list(self.acik.items()):
            if r["symbol"] == sym:
                self._mumla(key, r, [x for x in self.S.temel_mumlar(sym, "5m", an) if x.time + DK5 <= an], DK5)

    def takip(self) -> None:
        self._guvenli(self._takip)

    def _takip(self) -> None:
        """Taramadan mumu gelmeyen (listeden çıkan, uzun kapanma) kayıtlar."""
        for key, r in list(self.acik.items()):
            s, simdi = r["setup"], self.S.now_ms()
            if s["stage"] == "bitti":
                self._yaz(key, r)
            elif simdi - s["son"] > SAAT + DK5 and simdi >= r.get("sonra", 0):
                r["sonra"] = simdi + SAAT
                tf = "5m" if simdi - s["son"] < 3 * GUN else "15m"
                adim = data.INTERVAL_MS[tf]
                try:
                    m = data.fetch_beri(r["symbol"], tf, s["son"] // adim * adim)
                except data.HizSiniri:
                    return
                except Exception as e:  # noqa: BLE001
                    log.debug("%s takip edilemedi: %s", r["symbol"], e)
                    continue
                s["son"] = s["son"] // adim * adim
                self._mumla(key, r, m, adim)

    def _mumla(self, key: str, r: dict, m: list, adim: int) -> None:
        if r["setup"]["stage"] == self.S.ACIK and ("bitti",) in self.S.ilerlet(r["setup"], m, adim):
            self._yaz(key, r)

    def islemler(self) -> list[dict]:
        try:
            with open(self.S.HERE / DOSYA, encoding="utf-8") as f:
                return [r for r in csv.DictReader(f) if r.get("kurgu") == self.S.KURGU]
        except OSError:
            return []

    def _yaz(self, key: str, r: dict) -> None:
        yol = self.S.HERE / DOSYA
        try:
            if r["kurgu"] == self.S.KURGU and not any(x["key"] == key for x in self.islemler()):
                self.S.sutun_ekle(yol, self.S.ALANLAR)
                yeni = not yol.exists()
                with open(yol, "a", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    if yeni:
                        w.writerow(self.S.ALANLAR)
                    w.writerow(self.b._satir(key, r))
        except OSError as e:      # Excel açık: sonraki tur
            log.warning("Filtreli sonuç yazılamadı (%s)", type(e).__name__)
            return
        del self.acik[key]

    def satir(self, rows: list[dict]) -> str:
        """T4: birim, kasanın risk yüzdesi."""
        def bir(v):
            return f"{len(v)} işlem, {sum(float(x['r']) * float(x['pay']) for x in v):+.2f}"
        eski = [x for x in rows if x["tip"] in self.S.ESKI_MODEL[1]]
        return (f"🔀 Eski model, trend filtresi kapalı (açılan): {bir(eski)} · bunun trende ters olanı: {bir([x for x in eski if x.get('trend') == 'ters'])}"
                f" · filtre açık olsaydı: {bir(self.islemler())} (kasanın %'si, risk %1 iken)")
