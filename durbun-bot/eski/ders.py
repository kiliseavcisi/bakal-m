"""Stop olan işlemden ders çıkarma: stoptan sonraki mumlara bakıp giriş/stop/çıkış ne olmalıydı söyler.

Sadece stop olan işlemlere bakar; kazanan işlemleri görmediği için "stop şu kadar geniş olsun" kararı tek başına
bundan verilmemeli (geniş stop kazananların R'sini de küçültür). Öneriler geri testle doğrulanmalı.
"""
from __future__ import annotations

KATEGORI = {
    "yari_yol": "fiyat önce lehe gitti (≥0.5R) sonra döndü: 0.5R'de stopu girişe çekmek/kısmi kâr kurtarırdı",
    "dar_stop": "yön doğruydu, stop dar kaldı",
    "erken_giris": "yön doğruydu ama giriş erkendi: fiyat stopun çok ötesine gidip sonra döndü",
    "yanlis_yon": "yön yanlıştı: fiyat hedefe hiç gitmedi",
}


def analiz(mumlar, up: bool, giris: float, stop: float, giris_t: int, cikis_t: int, hedefler=(1.0, 2.0, 3.0),
           genis_sinir: float = 2.0) -> dict | None:
    """mumlar: giriş anından sonrası (Candle: time, high, low, close). Dönen sözlük R cinsinden:
    mfe_once: stoptan önce lehe en fazla gidiş; gerekli[T]: T hedefine ulaşmadan önceki en kötü ters gidiş
    (o hedef için gereken stop, R); sonra_max: girişe göre pencere içindeki en iyi lehe gidiş; ideal_giris:
    TP1'den önceki en uç ters fiyat."""
    risk = abs(giris - stop)
    if risk <= 0:
        return None
    ms = [c for c in mumlar if c.time >= giris_t]
    if not ms:
        return None
    lehe = (lambda c: (c.high - giris) / risk) if up else (lambda c: (giris - c.low) / risk)
    ters = (lambda c: (giris - c.low) / risk) if up else (lambda c: (c.high - giris) / risk)
    mfe_once = max([lehe(c) for c in ms if c.time < cikis_t] or [0.0])
    gerekli, mae, uc = {}, 0.0, giris
    uc_tp1 = None
    for c in ms:
        # aynı mumda hem ters hem lehe: kötümser, önce ters gidiş sayılır
        mae = max(mae, ters(c))
        uc = min(uc, c.low) if up else max(uc, c.high)
        for t in hedefler:
            if t not in gerekli and lehe(c) >= t:
                gerekli[t] = round(mae, 2)
                if uc_tp1 is None:
                    uc_tp1 = uc
    sonra_max = max(lehe(c) for c in ms)
    tp1 = hedefler[0]
    if mfe_once >= 0.5:
        kat = "yari_yol"
    elif tp1 in gerekli and gerekli[tp1] <= genis_sinir:
        kat = "dar_stop"
    elif tp1 in gerekli:
        kat = "erken_giris"
    else:
        kat = "yanlis_yon"
    return {"kat": kat, "mfe_once": round(mfe_once, 2), "gerekli": gerekli, "sonra_max": round(sonra_max, 2),
            "ideal_giris": uc_tp1, "risk": risk}


def ders_mesaji(sembol: str, up: bool, a: dict, fmt=lambda x: f"{x:g}", btc_ters: bool = False,
                saat: int = 24) -> str:
    yon = "LONG" if up else "SHORT"
    g = a["gerekli"]
    sat = [f"📚 <b>Ders — {sembol} {yon} stop oldu</b> ({saat} saat sonrasına bakıldı)",
           f"Sonuç: {KATEGORI[a['kat']]}"]
    sat.append(f"• Stoptan önce lehe en fazla: {a['mfe_once']:+.2f}R")
    if g:
        hs = ", ".join(f"TP{i} ({t:g}R) için stop {g[t]:.2f}R" for i, t in enumerate(sorted(g), 1) if t in g)
        sat.append(f"• Hedeflere ulaştı: {hs} gerekirdi")
    else:
        sat.append(f"• Hedeflere ulaşmadı (girişe göre en iyi {a['sonra_max']:+.2f}R)")
    if a["kat"] in ("dar_stop", "erken_giris") and a.get("ideal_giris") is not None:
        sat.append(f"• Giriş {fmt(a['ideal_giris'])} civarında olsaydı (TP1'den önceki en uç {'dip' if up else 'tepe'}) "
                   f"stop yemeden giderdi")
    if a["kat"] == "yanlis_yon":
        sat.append("• Çıkış: stop doğruydu, daha genişi zararı büyütürdü")
    if btc_ters:
        sat.append(f"• Bu işlem BTC'nin ters trendindeydi ({'düşüş' if up else 'yükseliş'})")
    return "\n".join(sat)


def ozet(ist: dict) -> str:
    """Biriken istatistikten kısa öneri satırları (günlük özette)."""
    n = sum(ist.get("kat", {}).values())
    if not n:
        return ""
    k = ist["kat"]
    parca = ", ".join(f"{ad} {k.get(ad, 0)}" for ad in ("yari_yol", "dar_stop", "erken_giris", "yanlis_yon"))
    sat = [f"📚 Stop dersleri ({n} stop): {parca}"]
    g1 = ist.get("gerekli1", [])
    if g1:
        for m in (1.5, 2.0):
            sat.append(f"  stop {m:g}R olsaydı {sum(1 for x in g1 if x <= m)}/{n} stop TP1'e ulaşırdı")
    if k.get("yanlis_yon", 0) > n / 2:
        sat.append("  ➜ stopların çoğu yön hatası: stop genişletmek değil giriş filtresi (trend/hacim) önemli")
    elif k.get("dar_stop", 0) + k.get("erken_giris", 0) > n / 2:
        sat.append("  ➜ stopların çoğunda yön doğru: stop yeri/giriş seviyesi gözden geçirilmeli (geri testle)")
    if k.get("yari_yol", 0) > n / 3:
        sat.append("  ➜ çok işlem lehe gidip dönüyor: 0.5R'de stopu girişe çekmek denenebilir")
    bt = ist.get("btc", {})
    for ad, et in (("ters", "BTC ters trendde"), ("ayni", "BTC aynı yönde")):
        if bt.get(ad, [0])[0]:
            sat.append(f"  {et}: {bt[ad][0]} işlem, toplam {bt[ad][1]:+.1f}R")
    sat.append("  (sadece stoplara bakar; değişiklik kararı geri testle verilmeli)")
    return "\n".join(sat)
