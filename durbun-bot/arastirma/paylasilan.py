"""Paylaşılan işlemlerin kâğıt kaydı (KAGIT_KOLLAR.md). python paylasilan.py <klasör>. Emir göndermez."""
import json, os, sys, time, urllib.request
from pathlib import Path
DK = 60_000; MASRAF = 0.0015


def gecerli(z):
    y, e, s, h = z["yon"], z["giris"], z["stop"], z["hedef"]
    return y in (1, -1) and y * (e - s) > 0 and y * (h - e) > 0


def izle(z, M):
    """M: kapanmış 1 dk mumlar [(t, o, h, l, c)], sıralı. Durum sözlüğü."""
    if not gecerli(z):
        return {"durum": "geçersiz"}
    y, e, s, h = z["yon"], z["giris"], z["stop"], z["hedef"]; r = abs(e - s); m = MASRAF * e / r
    M = [x for x in M if x[0] >= z["an"]]; dol = None; iyi = kotu = 0.0; k = {"durum": "bekliyor"}
    if M and M[0][0] >= z["an"] + 2 * DK:
        return {"durum": "veri eksik"}
    for i, (t, o, hi, lo, c) in enumerate(M):
        if i and t - M[i - 1][0] != DK:
            return {**k, "uyari": "mum boşluğu", "son": M[i - 1][0]}
        kt, iy = (lo, hi) if y > 0 else (hi, lo); ilk = False
        if dol is None:
            if y * (kt - e) > 0:
                if y * (iy - h) >= 0:
                    return {"durum": "dolmadan kaçtı", "son": t}
                continue
            dol, ilk = t, True; k = {"durum": "açık", "dolum": t, "o_anki_fiyat": o if i == 0 and y * (o - e) < 0 else e}
        kotu = min(kotu, y * (kt - e) / r)
        if y * (kt - s) <= 0:
            return {**k, "durum": "stop", "bitis": t, "R": round(-1 - m, 3), "en_iyi_R": round(iyi, 2)}
        if not ilk:
            iyi = max(iyi, y * (iy - e) / r)
            if y * (iy - h) >= 0:
                return {**k, "durum": "hedef", "bitis": t, "R": round(y * (h - e) / r - m, 3), "en_kotu_R": round(kotu, 2)}
        k |= {"simdi_R": round(y * (c - e) / r, 2), "en_iyi_R": round(iyi, 2), "en_kotu_R": round(kotu, 2)}
    return {**k, "son": M[-1][0] if M else None, "fiyat": M[-1][4] if M else None}


def mumlar(coin, bas):
    """OKX vadeli kapanmış 1 dk mumlar, bas'tan bugüne."""
    out, son = {}, int(time.time() * 1000) + DK
    while True:
        u = f"https://www.okx.com/api/v5/market/history-candles?instId={coin}-USDT-SWAP&bar=1m&limit=100&after={son}"
        for d in range(5):
            try:
                a = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
                break
            except OSError:
                time.sleep(1 + 2 * d)
        else:
            raise SystemExit("fiyat gelmedi; eski kayıt duruyor")
        if a["code"] != "0" or not a["data"]:
            break
        out |= {int(x[0]): tuple(map(float, x[1:5])) for x in a["data"] if x[8] == "1"}; son = int(a["data"][-1][0]); time.sleep(.12)
        if son <= bas:
            break
    return [(t, *out[t]) for t in sorted(out)]


if __name__ == "__main__":
    yer = Path(sys.argv[1]); f = yer / "sonuc.json"; S = json.loads(f.read_text()) if f.exists() else {}
    for z in json.loads((yer / "islemler.json").read_text()):
        if S.get(z["id"], {}).get("durum") not in ("stop", "hedef", "dolmadan kaçtı"):
            S[z["id"]] = izle(z, mumlar(z["coin"], z["an"]) if gecerli(z) else [])
        print(z["id"], S[z["id"]])
    g = f.with_suffix(".tmp"); g.write_text(json.dumps(S, ensure_ascii=False, indent=1)); os.replace(g, f)
