"""Botu anlık fiyatla, yalnız kâğıtta çalıştırır: cüzdan yok, emir yok, Telegram yok. python canli_izle.py <klasör> <dakika>
Fiyat: Binance'in herkese açık veri adresi (spot). Her girişte emir defterinden gerçek dolum fiyatı hesaplanır (defter.jsonl)."""
import json, logging, os, sys, time
from pathlib import Path
os.environ.update(BINANCE_PIYASA="spot", BINANCE_BASE="https://data-api.binance.vision", GRAFIK="0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import data, sade      # noqa: E402

RISK_USDT = 10.0


def dolum(defter, miktar):
    """defter [[fiyat, adet], ...] → miktar kadar piyasa emrinin ortalama fiyatı; yetmiyorsa None."""
    kalan, tutar = miktar, 0.0
    for f, a in defter:
        x = min(kalan, float(a)); tutar += x * float(f); kalan -= x
        if kalan <= 1e-12 * miktar:
            return tutar / miktar
    return None


class SessizTg:
    """Bütün mesajlar log dosyasına gider."""
    def __getattr__(self, ad):
        return lambda *a, **k: logging.info("MESAJ %s", str(a[0])[:400] if a else ad)


class Izleyici(sade.Bot):
    def _ac(self, key, sym, k):
        y, e, r = k["yon"], k["giris"], abs(k["giris"] - k["stop"])
        z = {"an": sade.now_ms(), "sinyal": k["t"], "coin": sym, "yon": y, "tf": k["tf"], "yer": k["kurgu"], "formasyon": k["ad"], "giris": e, "stop": k["stop"]}
        try:
            d = data._get(data._base() + "/api/v3/depth", {"symbol": sym, "limit": 100})
            al, sat = float(d["asks"][0][0]), float(d["bids"][0][0])
            f = dolum(d["asks" if y > 0 else "bids"], RISK_USDT / r)
            z |= {"makas_R": (al - sat) / r, "dolum": f, "kayma_R": None if f is None else y * (f - e) / r}
        except Exception as x:  # noqa: BLE001
            z["hata"] = repr(x)[:200]
        with open(sade.HERE / "defter.jsonl", "a", encoding="utf-8") as h:
            h.write(json.dumps(z) + "\n")
        super()._ac(key, sym, k)


if __name__ == "__main__":
    yer, dk = Path(sys.argv[1]), float(sys.argv[2]); yer.mkdir(parents=True, exist_ok=True)
    sade.HERE, sade.DURUM, sade.ISLEM = yer, yer / "canli_state_sade.json", yer / "canli_islemler_sade.csv"
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.FileHandler(yer / "log.txt", encoding="utf-8")])
    st, _ = sade.durum_oku(); b = Izleyici(sade.Ayar(), SessizTg(), st); assert b.cuzdan is None
    son = time.time() + dk * 60
    while time.time() < son:
        try:
            b.tur()
        except Exception:
            logging.exception("Tur hatası")
        time.sleep(max(1, 63 - time.time() % 60))
