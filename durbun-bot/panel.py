"""Dürbün Bot paneli: komut penceresi yerine pencereli program (DurbunBot.exe).

Çalıştırma:  python panel.py          (ya da PANEL.bat / DurbunBot.exe)
Exe yapma :  EXE_OLUSTUR.bat           (dist/DurbunBot.exe -> bu klasöre kopyalanır)

Bot motoru (sade.py) ayrı bir süreçte çalışır; panel sadece başlatır/durdurur ve dosyalardan
(canli_state_sade.json, canli_islemler_sade.csv, canli_log_sade.txt, aboneler.json) okuyup gösterir.
Panel kapansa bile kayıtlar dosyada kalır.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from guvenli_dosya import atomik_yaz

DONMUS = getattr(sys, "frozen", False)  # exe olarak mı çalışıyor
BASE = Path(sys.executable).parent if DONMUS else Path(__file__).parent
os.environ.setdefault("DURBUN_DIR", str(BASE))
HATA_DOSYASI = BASE / "motor_hata.txt"


# ---------------------------------------------------------------- motor (ayrı süreç)
def motor() -> None:
    """Exe/panel kendini '--motor' ile açınca botun kendisi çalışır (pencere yok)."""
    if sys.stdout is None:  # pencere yoksa yazdırılanlar boşa gitsin (kayıt dosyası yine yazılır)
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    import faulthandler
    global _cokme
    _cokme = open(BASE / "motor_cokme.txt", "w", encoding="utf-8")  # C seviyesinde çökme olursa iz buraya
    faulthandler.enable(_cokme)
    sys.argv = [sys.argv[0]]
    os.chdir(BASE)
    HATA_DOSYASI.unlink(missing_ok=True)
    try:
        import sade
        sade.main()
    except SystemExit as e:
        if e.code not in (None, 0):
            HATA_DOSYASI.write_text(str(e.code), encoding="utf-8")
        raise
    except BaseException:  # noqa: BLE001
        import traceback
        HATA_DOSYASI.write_text(traceback.format_exc(), encoding="utf-8")
        raise


# ---------------------------------------------------------------- dosya yardımcıları
def env_oku() -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for satir in (BASE / ".env").read_text(encoding="utf-8").splitlines():
            satir = satir.strip()
            if satir and not satir.startswith("#") and "=" in satir:
                k, v = satir.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return out


def env_yaz(degerler: dict[str, str]) -> None:
    """Sadece verilen anahtarları değiştirir; diğer satırlar ve açıklamalar korunur."""
    yol = BASE / ".env"
    if yol.exists():
        satirlar = yol.read_text(encoding="utf-8").splitlines()
    elif (BASE / ".env.example").exists():
        satirlar = (BASE / ".env.example").read_text(encoding="utf-8").splitlines()
    else:
        satirlar = []
    kalan = dict(degerler)
    for i, s in enumerate(satirlar):
        k = s.split("=", 1)[0].strip()
        if "=" in s and not s.lstrip().startswith("#") and k in kalan:
            satirlar[i] = f"{k}={kalan.pop(k)}"
    satirlar += [f"{k}={v}" for k, v in kalan.items()]
    atomik_yaz(yol, "\n".join(satirlar) + "\n")
    os.environ.update(degerler)


def json_oku(yol: Path, bos):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return bos


def islemler() -> list[dict]:
    try:
        with open(BASE / "canli_islemler_sade.csv", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (FileNotFoundError, OSError):
        return []


def grup(rows: list[dict], tip: str) -> tuple[int, int, float]:
    """(işlem sayısı, kârda kapanan, toplam R): kapanan işlemler."""
    r = [float(x.get("r") or 0) for x in rows if x.get("tip") == tip]
    return len(r), sum(v > 0 for v in r), sum(r)


def dolar(rows: list[dict], e: dict) -> tuple[float, float, float]:
    """(kâğıtta toplam USDT, kasa, risk %): yerlerin 1R'leri farklı, ortak toplam risk payıyla dolara çevrilir (katalog 92)."""
    def sayi(ad, vars_):
        try:
            return float((e.get(ad) or "").replace(",", ".")) or vars_
        except ValueError:
            return vars_
    kasa, risk = sayi("KASA", 1000.0), sayi("RISK_YUZDE", 1.0)
    return sum(float(x.get("r") or 0) * float(x.get("pay") or 0) for x in rows) * kasa * risk / 100, kasa, risk


def dolum_ozeti(rows: list[dict], dolum: list[dict], kural: str) -> str:
    """Borsadaki gerçek sonuç ile kâğıt yan yana, yer yer (katalog 73)."""
    kagit, out = {x.get("key"): x for x in rows}, []
    for tip, ad in GIRIS.items():
        es = [(float(d["borsa_r"]), float(kagit[d["key"]].get("r") or 0), float(d["giris_farki_r"])) for d in dolum
              if d.get("kurgu") == kural and d.get("tam") == "1" and kagit.get(d["key"], {}).get("tip") == tip]
        if es:
            n = len(es)
            b, k, g = (sum(x[i] for x in es) / n for i in range(3))
            out.append(f"Borsa ile kâğıt, {ad} ({n} işlem): borsada ortalama {b:+.2f}R, kâğıtta {k:+.2f}R. "
                       f"Giriş kâğıttan ortalama {abs(g):.2f}R {'kötü' if g > 0 else 'iyi'}.")
    return "\n".join(out) or "Borsa ile kâğıt karşılaştırması: daha kapanan işlem yok."


def gercek_sart(rows: list[dict]) -> list[tuple[str, bool]]:
    """Gerçek hesap şartları (katalog 46): beş yerin her birinde en az 50 kapanan işlem ve kazancın haftalara göre kümelenmiş
    alt sınırı (ortalama − 2 standart hata) sıfırın üstünde olmalı. Ölçü, risk payıyla çarpılmış R."""
    from collections import defaultdict
    r, hafta, adet = [], defaultdict(float), dict.fromkeys(GIRIS, 0)
    for x in rows:
        if x.get("tip") in GIRIS:
            try:
                h = datetime.strptime(x["giris_zamani"], "%d.%m.%Y %H:%M").isocalendar()[:2]
                r.append((h, float(x["r"]) * float(x["pay"])))
                adet[x["tip"]] += 1
            except (KeyError, TypeError, ValueError):
                continue
    n = len(r)
    ort = sum(v for _, v in r) / n if n else 0.0
    for h, v in r:
        hafta[h] += v - ort
    alt = ort - 2 * sum(v * v for v in hafta.values()) ** 0.5 / n if n and len(hafta) >= 8 else None
    yeter = all(v >= (ISLEM_AZ.get(k, 50) if len(adet) == 1 else 50) for k, v in adet.items())
    ad = "En az 250 kapanan işlem" if len(GIRIS) == 1 else f"{'Altı' if len(GIRIS) == 6 else 'Beş'} yerin her birinde en az 50 kapanan işlem"
    return [(f"{ad} (şu an {', '.join(f'{GIRIS[k]}: {v}' for k, v in adet.items())})", yeter),
            ("Kazanç şansla açıklanamasın: kötümser tahmin 0'ın üstünde (kasanın %1'ine göre işlem başı "
             + (f"ortalama {ort:+.2f}, kötümser {alt:+.2f})" if alt is not None else "henüz hesaplanamaz)"),
             yeter and alt is not None and alt > 0)]


def neden_yok(st: dict, coin: str) -> str:
    """Listede sonuç yokken gösterilecek dürüst cevap."""
    c, liste = coin.strip().upper(), st.get("coinler") or []
    if c and liste and not any(c in s for s in liste):
        return f"{c} taranan {len(liste)} coin arasında yok (vadeli hacim sıralamasına giremiyor)."
    if c and any(c in (r.get("symbol") or "") for r in (st.get("setups") or {}).values()):
        return "Elenen yok; bu coinde açık kayıt var (İşlemler sekmesi)."
    b = [x for x in bekleyenler(st) if c and c in x[0]]
    if b:
        return f"Bu coinde daha giriş oluşmadı: {b[0][2]} kutusu, {b[0][6]}."
    return "Son 7 günde bu coinde giriş (ChoCh, BoS) oluşmadı ya da bot o sırada kapalıydı."


ASAMA_AD = {"emir": "limit emri kondu, fiyat bekleniyor", "limit": "ChoCh oldu, fiyatın kutuya yaklaşması bekleniyor", "choch": "kutuya döndü, ChoCh bekleniyor", "geri": "ChoCh oldu, kutuya geri dönüş bekleniyor", "bos": "ChoCh oldu, BoS bekleniyor", "denge": "BoS oldu, alıcı-satıcı dengesi bekleniyor"}
ASAMA_SIRA = ("emir", "limit", "denge", "bos", "geri", "choch")


def bekleyenler(st: dict) -> list[tuple]:
    """"Bekleyen kutular" tablosu: girişe en yakın üstte, sonra hacmi büyük olan."""
    emir = [[r["symbol"], r["htf"], r["formasyon"], 1 if r["setup"]["direction"] == "UP" else -1, *r["kutu"], 0.0, "emir"]
            for r in (st.get("setups") or {}).values() if r.get("tip") == "kutu" and r["setup"]["stage"] == "geri_test_bekleniyor"]
    return [(x[0], "LONG" if x[3] > 0 else "SHORT", f"{x[1]} {FORMASYON.get(x[2], x[2])}", fiyat(x[4]), fiyat(x[5]),
             "" if x[7] == "emir" else f"{x[6]:.1f}R uzak" if x[7] == "limit" else f"{x[6]:.1f}x", ASAMA_AD.get(x[7], x[7]))
            for x in sorted(emir + (st.get("izlenen") or []), key=lambda x: (ASAMA_SIRA.index(x[7]) if x[7] in ASAMA_SIRA else 9, x[6] if x[7] == "limit" else -x[6]))]


def elenenler(st: dict, coin: str = "") -> list[tuple]:
    """"Neden almadık?" tablosu: en yeni üstte, coin adıyla süzülür."""
    c = coin.strip().upper()
    return [(e[1], "LONG" if e[4] > 0 else "SHORT", f"{e[2]} {FORMASYON.get(e[3], '')} ({KISA_AD.get(e[5], 'eski kural')})", e[6], zaman(e[0]))
            for e in reversed(st.get("elenen") or []) if c in e[1]]


def son_satirlar(yol: Path, n: int = 400) -> list[str]:
    try:
        with open(yol, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 120_000))
            return f.read().decode("utf-8", "replace").splitlines()[-n:]
    except (FileNotFoundError, OSError):
        return []


def durgun(yol: Path, basladi: float, simdi: float, sinir: float = 20 * 60) -> bool:
    """Katalog 133: bot çalışıyor görünüyor ama durum dosyasını uzun süredir yazmıyor (ilk açılışta geçmiş iner, o yüzden 20 dakika)."""
    try:
        son = yol.stat().st_mtime
    except OSError:
        son = 0.0
    return simdi - max(son, basladi) > sinir


def fiyat(x) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "-"
    return f"{v:.{max(2, 6 - len(str(int(abs(v)))))}f}" if v else "-"


def zaman(ms) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000).strftime("%d.%m %H:%M") if ms else "-"
    except (TypeError, ValueError, OSError):
        return "-"


FORMASYON = {"durbun": "dürbün", "nal": "at nalı", "engulf": "engulf", "doji+engulf": "doji+engulf", "doji": "doji"}
FORMASYON |= {f"{k} {f}": f"{a} {v}" for k, a in (("kirik", "kırılan"), ("geri", "geri dönüşlü")) for f, v in FORMASYON.items()}
GIRIS = {"ana": "8R", "genis": "Geniş stop", "kucuk": "Küçük kutu", "her": "Her coin", "kirik": "Kırılan kutu"}
KISA_AD = {"ana": "8R", "genis": "geniş stop", "kucuk": "küçük kutu", "her": "her coin", "kirik": "kırılan kutu", "kutu": "kutudan kutuya"}
ISLEM_AZ = {"kutu": 250}      # gerçek hesap şartı: tek yer, eski beş yerin toplamı kadar işlem ister


def model_kur() -> None:
    """KUTUDAN_KUTUYA.md M1: kartlar ve gerçek hesap şartı seçili modele göre."""
    import cuzdan
    kural = cuzdan.kural_sec(env_oku().get("MODEL"), env_oku().get("TREND_FILTRE"))
    if kural == cuzdan.KURALLAR["kutu_13"]:
        return
    if kural not in (cuzdan.KURALLAR["karma"], cuzdan.KARMA_FILTRELI):
        GIRIS.clear()
    GIRIS["kutu"] = "ETH kurgusu" if kural != cuzdan.KURALLAR["kutudan"] else "Kutudan kutuya"

ALANLAR = [   # (.env adı, görünen ad, tür, seçenekler {yazı: değer})
    ("TELEGRAM_BOT_TOKEN", "Telegram bot token", "gizli", None),
    ("TELEGRAM_CHAT_ID", "Senin chat ID'n (birden fazlaysa virgülle)", "", None),
    ("ABONE_SIFRE", "Abone şifresi (boşsa herkes /start ile katılır)", "", None),
    ("MODEL", "İşlem modeli", "", {"Karma: eski model + ETH kurgusu": "karma", "Yalnız ETH kurgusu": "eth", "Kutudan kutuya, bütün dilimler (zarar etti)": "kutudan", "Eski model (kutu_13)": "kutu_13"}),
    ("TREND_FILTRE", "Karma: coin trendi filtresi (4s EMA200)", "", {"Kapalı": "0", "Açık (geçmişte daha iyiydi)": "1"}),
    ("TOP_N", "Taranacak coin sayısı", "", None),
    ("KASA", "Kasa, USDT (risk hep bu sayıdan hesaplanır, cüzdan dahil)", "", None),
    ("RISK_YUZDE", "Kâğıtta risk (kasanın %'si; işleme göre 0,12-0,8'i)", "", None),
]
VARSAYILAN = {"MODEL": "karma", "TREND_FILTRE": "0", "TOP_N": "200", "KASA": "1000", "RISK_YUZDE": "1"}
SAYI = {"TOP_N": (50, 600), "KASA": (10, 1e9), "RISK_YUZDE": (0.01, 10)}


def ayar_kontrol(yeni: dict[str, str]):
    """(temizlenmiş değerler, None) ya da (None, (alan, mesaj)). Yanlış değer kaydedilmez."""
    yeni = dict(yeni)
    if ":" not in yeni.get("TELEGRAM_BOT_TOKEN", ""):
        return None, ("TELEGRAM_BOT_TOKEN", "Telegram bot token'ı eksik ya da hatalı. BotFather'dan alınan tam token'ı yapıştır.")
    for k, (a, b) in SAYI.items():
        if not yeni.get(k):
            continue
        yeni[k] = yeni[k].replace(",", ".")
        try:
            x = float(yeni[k])
        except ValueError:
            return None, (k, f"Bu alana sayı yaz (ör. {VARSAYILAN.get(k, a)}).")
        if not a <= x <= b:
            return None, (k, f"Değer {a:g} ile {b:g} arasında olmalı.")
    return yeni, None


# ---------------------------------------------------------------- arayüz
def arayuz() -> None:
    model_kur()
    import tkinter as tk
    from tkinter import messagebox, ttk

    R = {"bg": "#0f172a", "kart": "#1e293b", "yazi": "#e2e8f0", "soluk": "#94a3b8", "yesil": "#22c55e",
         "kirmizi": "#ef4444", "sari": "#eab308", "mavi": "#3b82f6", "cizgi": "#334155"}

    kok = tk.Tk()
    kok.title("Dürbün Bot")
    kok.geometry("1240x820")
    kok.minsize(860, 560)
    kok.configure(bg=R["bg"])
    try:
        if (BASE / "ikon.ico").exists():
            kok.iconbitmap(str(BASE / "ikon.ico"))
    except tk.TclError:
        pass

    st = ttk.Style(kok)
    st.theme_use("clam")
    st.configure(".", background=R["bg"], foreground=R["yazi"], fieldbackground=R["kart"], font=("Segoe UI", 10))
    st.configure("TFrame", background=R["bg"])
    st.configure("Kart.TFrame", background=R["kart"])
    st.configure("TLabel", background=R["bg"], foreground=R["yazi"])
    st.configure("Kart.TLabel", background=R["kart"], foreground=R["soluk"], font=("Segoe UI", 10))
    st.configure("Deger.TLabel", background=R["kart"], foreground=R["yazi"], font=("Segoe UI", 17, "bold"))
    st.configure("Baslik.TLabel", font=("Segoe UI", 16, "bold"))
    st.configure("Soluk.TLabel", foreground=R["soluk"])
    st.configure("TNotebook", background=R["bg"], borderwidth=0)
    st.configure("TNotebook.Tab", background=R["kart"], foreground=R["soluk"], padding=(20, 10),
                 bordercolor=R["bg"], lightcolor=R["kart"], focuscolor=R["mavi"])
    st.configure("TNotebook", tabmargins=(0, 0, 0, 0), bordercolor=R["bg"], lightcolor=R["bg"], darkcolor=R["bg"])
    st.configure("Bolum.TLabel", foreground=R["yazi"], font=("Segoe UI", 11, "bold"))
    st.map("TNotebook.Tab", background=[("selected", R["cizgi"]), ("active", R["cizgi"])],
           foreground=[("selected", R["yazi"])], expand=[("selected", (0, 0, 0, 0))],
           padding=[("selected", (20, 10))])
    st.configure("Treeview", background=R["kart"], fieldbackground=R["kart"], foreground=R["yazi"],
                 rowheight=34, borderwidth=0, bordercolor=R["kart"], lightcolor=R["kart"], darkcolor=R["kart"])
    st.configure("Treeview.Heading", background=R["kart"], foreground=R["soluk"], relief="flat", padding=(10, 10),
                 bordercolor=R["kart"], lightcolor=R["kart"], darkcolor=R["kart"], font=("Segoe UI", 9, "bold"))
    st.map("Treeview.Heading", background=[("active", R["cizgi"])])
    st.map("Treeview", background=[("selected", R["mavi"])])
    # klavyeyle gezinirken odak görünür olsun (Tab ile dolaşılan düğme/alanlar)
    st.configure("TButton", background=R["cizgi"], foreground=R["yazi"], borderwidth=0, padding=(12, 6),
                 focuscolor=R["mavi"], focusthickness=2)
    st.configure("TCheckbutton", focuscolor=R["mavi"])
    st.configure("Hata.TLabel", foreground=R["kirmizi"])
    st.map("TButton", background=[("active", R["mavi"]), ("disabled", R["kart"])],
           foreground=[("disabled", R["soluk"])])
    st.configure("Basla.TButton", background="#15803d")
    st.map("Basla.TButton", background=[("active", R["yesil"]), ("disabled", R["kart"])])
    st.configure("Dur.TButton", background="#b91c1c")
    st.map("Dur.TButton", background=[("active", R["kirmizi"]), ("disabled", R["kart"])])
    st.configure("TEntry", foreground=R["yazi"], insertcolor=R["yazi"])
    st.map("TEntry", bordercolor=[("focus", R["mavi"])], lightcolor=[("focus", R["mavi"])])
    st.configure("Hata.TEntry", foreground=R["yazi"], bordercolor=R["kirmizi"], lightcolor=R["kirmizi"])
    st.map("Hata.TEntry", bordercolor=[("focus", R["kirmizi"])], lightcolor=[("focus", R["kirmizi"])])
    st.configure("TCombobox", foreground=R["yazi"], arrowcolor=R["yazi"], background=R["cizgi"])
    st.map("TCombobox", fieldbackground=[("readonly", R["kart"]), ("disabled", R["bg"])],
           foreground=[("readonly", R["yazi"]), ("disabled", R["soluk"])],
           selectbackground=[("readonly", R["kart"])], selectforeground=[("readonly", R["yazi"])])
    kok.option_add("*TCombobox*Listbox.background", R["kart"])
    kok.option_add("*TCombobox*Listbox.foreground", R["yazi"])
    st.configure("Vertical.TScrollbar", background=R["cizgi"], troughcolor=R["kart"], arrowcolor=R["soluk"],
                 bordercolor=R["kart"], lightcolor=R["cizgi"], darkcolor=R["cizgi"], gripcount=0, arrowsize=12)
    st.map("Vertical.TScrollbar", background=[("active", R["soluk"])])
    st.configure("TCheckbutton", background=R["bg"], foreground=R["yazi"])

    durum = {"proc": None}

    # ---- üst bar
    ust = ttk.Frame(kok, padding=(28, 20, 28, 16))
    ust.pack(fill="x")
    ttk.Label(ust, text="🔭 Dürbün Bot", style="Baslik.TLabel").pack(side="left")
    isik = tk.Label(ust, text="●", fg=R["soluk"], bg=R["bg"], font=("Segoe UI", 16))
    isik.pack(side="left", padx=(16, 4))
    durum_yazi = ttk.Label(ust, text="Durdu", style="Soluk.TLabel")
    durum_yazi.pack(side="left")
    dur_btn = ttk.Button(ust, text="■ Durdur", style="Dur.TButton")
    dur_btn.pack(side="right")
    basla_btn = ttk.Button(ust, text="▶ Başlat", style="Basla.TButton")
    basla_btn.pack(side="right", padx=8)
    cuzdan_rozet = ttk.Label(ust, text="", style="Soluk.TLabel")
    cuzdan_rozet.pack(side="right", padx=12)

    # ---- özet kartları
    kartlar = ttk.Frame(kok, padding=(28, 0, 28, 20))
    kartlar.pack(fill="x")
    kart_deger = {}
    for i, (anahtar, ad) in enumerate((*GIRIS.items(), ("dolar", "Kâğıtta toplam"), ("acik", "Açık işlem"), ("bekleyen", "Girişe yaklaşan kutu"))):
        k = ttk.Frame(kartlar, style="Kart.TFrame", padding=(16, 10))
        ust_sira, n = i < len(GIRIS), len(GIRIS)                                         # üstte yerler, altta toplam, açık ve bekleyen
        j, en = (i, 3) if ust_sira else (i - n, n)
        k.grid(row=0 if ust_sira else 1, column=j * en, columnspan=en, sticky="nsew", padx=(0 if j == 0 else 14, 0), pady=(0 if ust_sira else 10, 0))
        ttk.Label(k, text=ad, style="Kart.TLabel").pack(anchor="w")
        lb = ttk.Label(k, text="-", style="Deger.TLabel")
        lb.pack(anchor="w", pady=(6, 0))
        kart_deger[anahtar] = lb
        kart_deger[anahtar + "_n"] = ttk.Label(k, text="", style="Kart.TLabel", wraplength=180 if ust_sira else 340, justify="left")
        kart_deger[anahtar + "_n"].pack(anchor="w")

    for i in range(3 * len(GIRIS)):
        kartlar.columnconfigure(i, weight=1, uniform="kart")

    alt = ttk.Label(kok, text="", style="Soluk.TLabel", padding=(28, 4, 28, 14))
    alt.pack(side="bottom", fill="x")
    defter = ttk.Notebook(kok)
    defter.pack(fill="both", expand=True, padx=28, pady=(0, 8))

    def tablo(ana, sutunlar, satir=10):
        cer = ttk.Frame(ana, style="Kart.TFrame", padding=(8, 4, 4, 8))
        tv = ttk.Treeview(cer, columns=[s[0] for s in sutunlar], show="headings", height=satir)
        for ad, gen in sutunlar:
            tv.heading(ad, text=ad.upper(), anchor="w")
            tv.column(ad, width=gen, anchor="w")
        kay = ttk.Scrollbar(cer, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=kay.set)
        tv.pack(side="left", fill="both", expand=True)
        kay.pack(side="right", fill="y")
        tv.tag_configure("kazanc", foreground=R["yesil"])
        tv.tag_configure("kayip", foreground=R["kirmizi"])
        tv.tag_configure("emir", foreground=R["sari"])
        tv.tag_configure("cift", background="#223049")   # zebra: satırı gözle takip etmek kolay
        return cer, tv

    # ---- sekme: işlemler
    s1 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s1, text="İşlemler")
    ttk.Label(s1, text="Açık işlemler  (neden alındığını görmek için çift tıkla)", style="Bolum.TLabel").pack(anchor="w")
    c1, acik_tv = tablo(s1, [("Coin", 130), ("Yön", 70), ("Giriş", 110), ("Stop", 110), ("Hedef", 110), ("Kutu", 200), ("Giriş zamanı", 120)], satir=4)
    c1.pack(fill="x", pady=(8, 14))
    def neden_goster(_):
        for i in acik_tv.selection():
            rec = (json_oku(BASE / "canli_state_sade.json", {}).get("setups") or {}).get(i) or {}
            messagebox.showinfo(rec.get("symbol", ""), "Elemeden geçerken ölçülenler (yüzdeler işlem yönünde):\n\n" + "\n".join(rec.get("olcu") or ["(eski kayıt, ölçü saklanmamış)"]))
    acik_tv.bind("<Double-1>", neden_goster)
    ttk.Label(s1, text="Kapanan işlemler (en yeni üstte)", style="Bolum.TLabel").pack(anchor="w")
    c2, kapali_tv = tablo(s1, [("Coin", 130), ("Yön", 70), ("Sonuç", 110), ("R", 70), ("Giriş", 100),
                               ("Stop", 100), ("Kutu", 210), ("Giriş zamanı", 130), ("Çıkış", 130)])
    c2.pack(fill="both", expand=True, pady=(10, 0))

    # ---- sekme: bekleyen kutular
    s7 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s7, text="Bekleyen kutular")
    ttk.Label(s7, text="Fiyatı kutuya dönmüş hacimli kutular. ChoCh, BoS ve alıcı-satıcı dengesi gelirse giriş adayı olur. Coin başına girişe en yakın 5 kutu, 5 dakikada bir yenilenir", style="Bolum.TLabel").pack(anchor="w")
    c7, bekleyen_tv = tablo(s7, [("Coin", 120), ("Yön", 70), ("Kutu", 210), ("Alt", 110), ("Üst", 110), ("Hacim", 80), ("Aşama", 260)], satir=13)
    c7.pack(fill="both", expand=True, pady=(10, 0))

    # ---- sekme: neden almadık
    s6 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s6, text="Neden almadık?")
    s6_ust = ttk.Frame(s6)
    s6_ust.pack(fill="x", pady=(0, 10))
    ttk.Label(s6_ust, text="Giriş oluşup elenen kutular (son 7 gün). Coin ara:", style="Bolum.TLabel").pack(side="left")
    elenen_ara = tk.StringVar()
    ttk.Entry(s6_ust, textvariable=elenen_ara, width=16).pack(side="left", padx=10)
    elenen_say = ttk.Label(s6_ust, text="", style="Soluk.TLabel")
    elenen_say.pack(side="left")
    c6, elenen_tv = tablo(s6, [("Coin", 130), ("Yön", 70), ("Kutu", 150), ("Neden", 440), ("Zaman", 100)])
    c6.pack(fill="both", expand=True)

    # ---- sekme: kayıt
    s2 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s2, text="Kayıt")
    kayit = tk.Text(s2, bg=R["kart"], fg=R["yazi"], insertbackground=R["yazi"], relief="flat", padx=18, pady=14, highlightthickness=0,
                    font=("Consolas", 10), wrap="none")
    kayit.tag_configure("WARNING", foreground=R["sari"])
    kayit.tag_configure("ERROR", foreground=R["kirmizi"])
    kayit.tag_configure("onemli", foreground=R["yesil"])
    ky = ttk.Scrollbar(s2, orient="vertical", command=kayit.yview)
    kayit.configure(yscrollcommand=ky.set)
    kayit.pack(side="left", fill="both", expand=True)
    ky.pack(side="right", fill="y")

    # ---- sekme: telegram
    s3 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s3, text="Telegram")
    tg_bilgi = tk.Text(s3, height=9, bg=R["kart"], fg=R["yazi"], relief="flat", padx=18, pady=14, spacing1=2, spacing3=4, highlightthickness=0, font=("Segoe UI", 10), wrap="word")
    tg_bilgi.pack(fill="x")
    tg_btn = ttk.Frame(s3)
    tg_btn.pack(fill="x", pady=16)
    c3, abone_tv = tablo(s3, [("Ad", 200), ("Chat ID", 160), ("Abone oldu", 140)])
    c3.pack(fill="both", expand=True)

    # ---- sekme: ayarlar
    s4_dis = ttk.Frame(defter)
    defter.add(s4_dis, text="Ayarlar")
    s4_tuval = tk.Canvas(s4_dis, bg=R["bg"], highlightthickness=0)
    s4_kay = ttk.Scrollbar(s4_dis, orient="vertical", command=s4_tuval.yview)
    s4 = ttk.Frame(s4_tuval, padding=(4, 20, 16, 16))
    s4_pen = s4_tuval.create_window((0, 0), window=s4, anchor="nw")
    s4.bind("<Configure>", lambda _e: s4_tuval.configure(scrollregion=s4_tuval.bbox("all")))
    s4_tuval.bind("<Configure>", lambda e: s4_tuval.itemconfigure(s4_pen, width=e.width))
    s4_tuval.configure(yscrollcommand=s4_kay.set)
    s4_tuval.pack(side="left", fill="both", expand=True)
    s4_kay.pack(side="right", fill="y")

    def _teker(e):
        if defter.select() == str(s4_dis):
            s4_tuval.yview_scroll(int(-e.delta / 120) if e.delta else (-1 if e.num == 4 else 1), "units")
    kok.bind_all("<MouseWheel>", _teker, add="+")
    kok.bind_all("<Button-4>", _teker, add="+")
    kok.bind_all("<Button-5>", _teker, add="+")
    girdiler: dict[str, tk.StringVar] = {}
    alan_w: dict[str, ttk.Widget] = {}
    alan_sira: dict[str, int] = {}
    for i, (k, ad, tur, secenek) in enumerate(ALANLAR):
        ttk.Label(s4, text=ad, wraplength=520, justify="left").grid(row=2 * i, column=0, sticky="w", pady=8, padx=(0, 24))
        v = tk.StringVar()
        girdiler[k] = v
        if secenek:
            w = ttk.Combobox(s4, textvariable=v, values=list(secenek), state="readonly", width=40)
        else:
            w = ttk.Entry(s4, textvariable=v, width=44, show="•" if tur == "gizli" else "")
        w.grid(row=2 * i, column=1, sticky="w", pady=8, ipady=3)
        alan_w[k] = w
        alan_sira[k] = 2 * i   # tek satırlar hata mesajı için boş kalır
    s4.columnconfigure(2, weight=1)
    ay_hata = ttk.Label(s4, text="", style="Hata.TLabel")
    ay_btn = ttk.Frame(s4)
    ay_btn.grid(row=2 * len(ALANLAR), column=0, columnspan=3, sticky="w", pady=(14, 0))
    ay_hata.grid(row=2 * len(ALANLAR) + 1, column=0, columnspan=3, sticky="w", pady=(8, 0))
    ttk.Label(s4, text="Kaydedince .env dosyası güncellenir. Botu durdurup yeniden başlatınca geçerli olur. "
                       "Kısayol: Ctrl+S kaydeder.",
              style="Soluk.TLabel").grid(row=2 * len(ALANLAR) + 2, column=0, columnspan=3, sticky="w", pady=(6, 0))

    SECENEK = {k: sec for k, _, _, sec in ALANLAR if sec}

    def ayarlari_yukle():
        e = env_oku()
        for k, v in girdiler.items():
            deger = e.get(k, VARSAYILAN.get(k, ""))
            sec = SECENEK.get(k)
            v.set(next((ad for ad, d in sec.items() if d == deger), next(iter(sec))) if sec else deger)

    def ayarlari_kaydet():
        yeni = {k: SECENEK[k][v.get()] if k in SECENEK else v.get().strip() for k, v in girdiler.items()}
        for w in alan_w.values():
            if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox):
                w.configure(style="TEntry")
        ay_hata.configure(text="")
        ay_hata.grid_configure(row=2 * len(ALANLAR) + 1, column=0, columnspan=3, pady=(8, 0))

        def hata(k, mesaj):   # hatayı alanın yanında göster, alana odaklan
            if isinstance(alan_w[k], ttk.Entry) and not isinstance(alan_w[k], ttk.Combobox):
                alan_w[k].configure(style="Hata.TEntry")
            ay_hata.configure(text="⚠ " + mesaj)
            ay_hata.grid_configure(row=alan_sira[k] + 1, column=1, columnspan=2, pady=(0, 6))   # alanın hemen altında
            alan_w[k].focus_set()
            s4_tuval.yview_moveto(max(0.0, alan_w[k].winfo_y() / max(1, s4.winfo_height()) - 0.1))
        yeni, sorun = ayar_kontrol(yeni)
        if sorun:
            hata(*sorun)
            return
        env_yaz(yeni)
        messagebox.showinfo("Ayarlar", "Kaydedildi. Çalışan botun ayarı alması için Durdur → Başlat yap."
                            if durum["proc"] else "Kaydedildi.")

    def chat_id_bul():
        tok = girdiler["TELEGRAM_BOT_TOKEN"].get().strip()
        if not tok:
            messagebox.showwarning("Chat ID", "Önce token'ı yaz.")
            return
        chat_btn.state(["disabled"])
        chat_btn.configure(text="Aranıyor…")

        def is_():   # ağ isteği pencereyi dondurmasın
            import requests
            try:
                res = requests.post(f"https://api.telegram.org/bot{tok}/getUpdates", timeout=20).json()
            except Exception as ex:  # noqa: BLE001
                res = {"ok": False, "description": f"bağlanılamadı ({type(ex).__name__}). İnternetini kontrol edip tekrar dene"}
            kok.after(0, lambda: chat_sonuc(res))
        threading.Thread(target=is_, daemon=True).start()

    def chat_sonuc(res):
        chat_btn.state(["!disabled"])
        chat_btn.configure(text="Chat ID'mi bul")
        if not res.get("ok"):
            messagebox.showerror("Chat ID", f"Telegram: {res.get('description')}\n(Bot çalışıyorsa önce durdur.)")
            return
        for u in reversed(res.get("result", [])):
            chat = (u.get("message") or {}).get("chat")
            if chat:
                girdiler["TELEGRAM_CHAT_ID"].set(str(chat["id"]))
                messagebox.showinfo("Chat ID", f"Bulundu: {chat['id']} ({chat.get('first_name', '')}). Kaydet'e bas.")
                return
        messagebox.showinfo("Chat ID", "Mesaj bulunamadı. Telegram'da botuna herhangi bir mesaj yaz, sonra tekrar dene.")

    ttk.Button(ay_btn, text="💾 Kaydet", command=ayarlari_kaydet).pack(side="left")
    chat_btn = ttk.Button(ay_btn, text="Chat ID'mi bul", command=chat_id_bul)
    chat_btn.pack(side="left", padx=8)

    def geri_al():
        if messagebox.askyesno("Ayarlar", "Kaydedilmemiş değişiklikler silinip kayıtlı ayarlara dönülsün mü?"):
            ayarlari_yukle()
            ay_hata.configure(text="")
    ttk.Button(ay_btn, text="Kaydedilmemişleri geri al", command=geri_al).pack(side="left")
    kok.bind_all("<Control-s>", lambda _e: ayarlari_kaydet() if defter.select() == str(s4_dis) else None)

    # ---- sekme: cüzdan
    s5 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s5, text="🏦 Cüzdan")
    sol = ttk.Frame(s5)
    sol.pack(side="left", fill="y", padx=(0, 28))
    sag = ttk.Frame(s5)
    sag.pack(side="left", fill="both", expand=True)

    cm = tk.StringVar(value=env_oku().get("CUZDAN_MOD", "kapali") or "kapali")
    ttk.Label(sol, text="Bağlantı modu", style="Baslik.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w")
    for deger, ad in (("kapali", "Kapalı – sadece kâğıt test"), ("demo", "Demo – Binance sahte para hesabı (önce bu)"),
                      ("gercek", "Gerçek hesap – gerçek para")):
        tk.Radiobutton(sol, text=ad, variable=cm, value=deger, bg=R["bg"], fg=R["yazi"], selectcolor=R["kart"],
                       activebackground=R["bg"], activeforeground=R["yazi"], anchor="w",
                       highlightbackground=R["bg"], highlightcolor=R["mavi"],
                       command=lambda: anahtar_goster()).pack(anchor="w", pady=1)

    ttk.Label(sol, text="API anahtarı (seçili mod için)", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
    kayitli = ttk.Label(sol, text="", style="Soluk.TLabel")
    kayitli.pack(anchor="w")
    api_key, api_sec = tk.StringVar(), tk.StringVar()
    ttk.Label(sol, text="API Key").pack(anchor="w")
    ttk.Entry(sol, textvariable=api_key, width=46).pack(anchor="w")
    ttk.Label(sol, text="Secret Key").pack(anchor="w", pady=(4, 0))
    ttk.Entry(sol, textvariable=api_sec, width=46, show="•").pack(anchor="w")
    ab = ttk.Frame(sol)
    ab.pack(anchor="w", pady=6)

    from cuzdan import YER, yer_oku
    ayar = {k: tk.StringVar(value=env_oku().get(k, v)) for k, v in (
        ("CUZDAN_RISK", "1"), ("CUZDAN_KALDIRAC", "5"), ("CUZDAN_TOPLAM", yer_oku(env_oku())), ("CUZDAN_GUNLUK_ZARAR", "5"))}
    ttk.Label(sol, text="Risk ayarları", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(6, 0))
    for k, ad in (("CUZDAN_RISK", "Risk (kasanın %'si)"), ("CUZDAN_KALDIRAC", "Kaldıraç (izole)"),
                  ("CUZDAN_TOPLAM", "En fazla emir + pozisyon"), ("CUZDAN_GUNLUK_ZARAR", "Günlük zarar sınırı (kasanın %'si)")):
        f = ttk.Frame(sol)
        f.pack(anchor="w", fill="x", pady=1)
        ttk.Label(f, text=ad, width=34).pack(side="left")
        ttk.Entry(f, textvariable=ayar[k], width=8).pack(side="left")
    alt_btn = ttk.Frame(sol)
    alt_btn.pack(anchor="w", pady=(8, 0))
    uygula_btn = ttk.Button(alt_btn, text="💾 Kaydet ve uygula", style="Basla.TButton")
    uygula_btn.pack(side="left")
    acil_btn = ttk.Button(alt_btn, text="🛑 Acil kapat", style="Dur.TButton")
    acil_btn.pack(side="left", padx=8)

    cz = tk.Text(sag, bg=R["kart"], fg=R["yazi"], relief="flat", padx=18, pady=14, spacing1=2, spacing3=4, highlightthickness=0, font=("Segoe UI", 10), wrap="word")
    cz.pack(fill="both", expand=True)
    for ad, renk in (("b", None), ("ok", R["yesil"]), ("yok", R["kirmizi"]), ("uyar", R["sari"])):
        cz.tag_configure(ad, foreground=renk or R["yazi"], font=("Segoe UI", 11, "bold") if ad == "b" else None)
    cz_durum = {"test": []}

    def cuzdan_yaz(rows):
        import cuzdan as C
        cz.configure(state="normal")
        cz.delete("1.0", "end")
        cz.insert("end", "Nasıl çalışır\n", "b")
        cz.insert("end", "Bot işlem açtığında aynı işlem Binance vadeli hesabında da açılır: fiyatın biraz ötesine yazılan emir hemen dolar, "
                         "15 dakikada dolmazsa silinir. Stop emirle birlikte konur (bot kapansa da borsada durur; borsa kabul etmezse emir "
                         "de geri çekilir). Emir dolunca hedefler konur: dörtte biri 1R'de (TP1), kalanı son hedefte; TP1 gelince kalanın stopu girişe çekilir (geniş stopta tek hedef). Bunun için bot açık olmalı. Bot işlemi "
                         "kapatırsa borsadaki pozisyon da kapanır. Hesap mesajları sadece sana gider.\n\n"
                         "Risk, Ayarlar'daki kasadan hesaplanır ve kazançla büyümez (hesapta daha az para varsa o sayılır). Kasa 1000 USDT ve risk %1 "
                         "iken stop olan işlem yaklaşık şu kadar kaybettirir: geniş stopta 8 USDT; öteki yerlerde güçlü işlem 3,6 ya da 7,3, zayıf işlem 1,2 ya da 2,4 USDT. Açık işlemlerin toplam riski kasanın %10'unu geçmez. "
                         "Önerilen risk %1 (gerçek hesapta en çok %0,5), günlük zarar sınırı %5. Sınıra açık işlemlerin zararı da girer; aşılınca o gün "
                         "yeni işlem açılmaz, açık işlemler sürer. Hesap küçükse bazı işlemler Binance'in en küçük emrinin altında kalır ve gönderilmez: "
                         "risk %0,5 iken 1000 USDT hesapta yaklaşık yüzde 5'i, 100 USDT hesapta yüzde 80'i.\n\n")
        if cz_durum["test"]:
            cz.insert("end", "Bağlantı testi\n", "b")
            for x in cz_durum["test"]:
                cz.insert("end", x + "\n", "ok" if x.startswith("✅") else "yok" if x.startswith("❌") else "uyar")
            cz.insert("end", "\n")
        cz.insert("end", "Gerçek hesap için şartlar\n", "b")
        for ad, tamam in gercek_sart(rows):
            cz.insert("end", ("✅ " if tamam else "⬜ ") + ad + "\n", "ok" if tamam else "yok")
        cz.insert("end", dolum_ozeti(rows, C.dolumlar(), C.KURAL) + "\n")
        cz.insert("end", "Geçmişte günde ortalama 5-6 işlem çıktı; ilk şart 12-15 hafta sürer. İkinci şartın tutması daha uzun sürebilir. Plan: şartlar erken tutsa da 12 ay Demo, bu sürede ayar değişmez.\n"
                         "Geçmiş sonuçlar Binance spot mumlarıyla ölçüldü, bot vadeli mumlarla çalışır; ikisi birkaç işlemde ayrışır.\n\n", "uyar")
        cz.insert("end", "Demo anahtarı nasıl alınır\n", "b")
        cz.insert("end", "binance.com → Vadeli → Demo Trading'e geç → profil → API Management → Create API. "
                         "Gerçek hesapta: API oluştururken SADECE 'Enable Futures' işaretle, 'Enable Withdrawals' "
                         "KAPALI kalsın, 'Restrict access to trusted IPs' ile kendi IP'ni yaz. Hesap 'tek yönlü "
                         "(One-way)' pozisyon modunda olmalı.\n\n")
        cz.insert("end", "Güvenlik\n", "b")
        cz.insert("end", "• Anahtar bu bilgisayarda Windows şifrelemesiyle (DPAPI) saklanır; GitHub'a, Telegram'a, "
                         "kimseye gönderilmez.\n• Çekim izni açık anahtar gerçek modda reddedilir.\n"
                         "• İzole marj, coin başına tek pozisyon, günlük zarar sınırı. Yazdığın kaldıraç, tasfiye stoptan önce "
                         "gelmesin diye gerekirse düşürülür.\n"
                         "• Bot yalnız kendi açtığı pozisyonlara dokunur. Botun işlemi olan coinde elle işlem açma: Binance ikisini "
                         "tek pozisyonda birleştirir, bot kapatırken seninkini de kapatır.\n")
        cz.configure(state="disabled")

    def anahtar_goster():
        import cuzdan as C
        m = cm.get()
        api_key.set("")
        api_sec.set("")
        if m == "kapali":
            kayitli.configure(text="(kapalı modda anahtar gerekmez)")
        else:
            mk = C.anahtar_maske(m)
            kayitli.configure(text=f"Kayıtlı anahtar: {mk}" if mk else "Kayıtlı anahtar yok")

    def anahtar_kaydet():
        import cuzdan as C
        m = cm.get()
        if m == "kapali":
            return
        if len(api_key.get().strip()) < 20 or len(api_sec.get().strip()) < 20:
            messagebox.showwarning("Cüzdan", "API Key ve Secret Key'i tam yapıştır.")
            return
        C.anahtar_kaydet(m, api_key.get(), api_sec.get())
        anahtar_goster()
        baglanti_test()

    def anahtar_sil():
        import cuzdan as C
        if cm.get() != "kapali" and messagebox.askyesno("Cüzdan", "Bu modun kayıtlı anahtarı silinsin mi?"):
            C.anahtar_sil(cm.get())
            anahtar_goster()

    def baglanti_test():
        import cuzdan as C
        m = cm.get()
        a = C.anahtar_oku(m) if m != "kapali" else None
        if not a:
            messagebox.showinfo("Cüzdan", "Önce bu mod için API anahtarını kaydet.")
            return
        cz_durum["test"] = ["Test ediliyor…"]
        cuzdan_yaz(islemler())

        def is_():
            try:
                out = C.baglanti_testi(m, *a)
            except Exception as ex:  # noqa: BLE001
                out = [f"❌ Bağlanılamadı: {ex}"]

            def yaz():
                cz_durum["test"] = out
                cuzdan_yaz(islemler())
            kok.after(0, yaz)
        threading.Thread(target=is_, daemon=True).start()

    def uygula():
        import cuzdan as C
        m = cm.get()
        try:
            r_ = float(ayar["CUZDAN_RISK"].get())
            kal = int(float(ayar["CUZDAN_KALDIRAC"].get()))
            int(float(ayar["CUZDAN_TOPLAM"].get()))
            float(ayar["CUZDAN_GUNLUK_ZARAR"].get())
        except ValueError:
            messagebox.showwarning("Cüzdan", "Risk ayarlarında sayı olmayan bir değer var.")
            return
        if h := C.risk_hatasi(m, r_, kal):
            messagebox.showwarning("Cüzdan", h)
            return
        if m != "kapali" and not C.anahtar_oku(m):
            messagebox.showwarning("Cüzdan", "Bu mod için API anahtarı kayıtlı değil.")
            return
        eski = C.kayit_modu(json_oku(BASE / "canli_state_sade.json", {}))
        if m != "kapali" and eski not in (None, m):
            messagebox.showwarning("Cüzdan", f"{C.MOD_AD[eski]} hesabında botun açık işlemi var. Hesap değişmeden önce o işlem bitmeli: "
                                             "bekle ya da 'Acil kapat' ile kapat.")
            return
        onay = "0"
        if m == "gercek":
            if not all(t for _, t in gercek_sart(islemler())):
                messagebox.showwarning("Gerçek hesap", "Şartlar daha sağlanmadı (sağdaki listede). Şimdilik Demo ile devam et.")
                return
            if not messagebox.askyesno("Gerçek hesap", "Gerçek parayla işlem açılsın mı?"):
                return
            onay = C.KURAL
        env_yaz({"CUZDAN_MOD": m, "CUZDAN_ONAY": onay, **{k: v.get().strip() for k, v in ayar.items()}})
        messagebox.showinfo("Cüzdan", "Kaydedildi." + (" Botu Durdur → Başlat yapınca geçerli olur."
                                                       if durum["proc"] and durum["proc"].poll() is None else ""))

    def acil():
        import cuzdan as C
        m = C.kayit_modu(json_oku(BASE / "canli_state_sade.json", {})) or env_oku().get("CUZDAN_MOD", "kapali")
        a = C.anahtar_oku(m) if m in ("demo", "gercek") else None
        if not a:
            messagebox.showinfo("Acil", "Cüzdan bağlı değil.")
            return
        if not messagebox.askyesno("Acil", "Bot durdurulacak ve botun borsada açtığı TÜM emir ve pozisyonlar "
                                           "piyasa fiyatından kapatılacak. Emin misin?"):
            return
        durdur(sor=False)
        # eski sürümün dosyası da: ondan kalan borsa kayıtları varsa birlikte kapanır
        yollar = [BASE / "canli_state_sade.json", BASE / "canli_state_mustafa.json"]
        durumlar = [(y, json_oku(y, {})) for y in yollar]
        acil_btn.state(["disabled"])
        acil_btn.configure(text="Kapatılıyor…")

        def is_():   # borsa istekleri pencereyi dondurmasın
            kapanan, kalan = [], []
            try:
                for y, d in durumlar:
                    if d.get("borsa") or d.get("borsa_belirsiz"):
                        k1, k2, _ = C.acil_kapat(C.Borsa(m, *a), d)
                        kapanan += k1
                        kalan += [k2] if k2 else []
                        atomik_yaz(y, json.dumps(d, ensure_ascii=False))
                disi = sorted({x["symbol"] for x in C.Borsa(m, *a).pozisyonlar()} - set(kalan))      # katalog 129
                ek = f"\n\nBorsada botun kaydında olmayan açık pozisyon: {', '.join(disi)}. Bot bunlara dokunmadı, Binance'ten kontrol et." if disi else ""
                bitti = (messagebox.showerror, f"KAPATILAMAYAN: {', '.join(kalan)}. Stopları yerinde. Binance'ten elle kapat ya da "
                                               f"yeniden dene!\nKapatılanlar: {', '.join(kapanan) or 'yok'}{ek}") if kalan else \
                        (messagebox.showinfo, "Kapatıldı: " + (", ".join(kapanan) or "botun açık pozisyonu yoktu") + ek)
            except Exception as ex:  # noqa: BLE001
                bitti = (messagebox.showerror, f"Hata: {ex}\nKapatılanlar: {', '.join(kapanan) or 'yok'}. "
                                                "Binance'te açık pozisyon ve emirleri elle kontrol et!")

            def yaz():
                acil_btn.state(["!disabled"])
                acil_btn.configure(text="🛑 Acil kapat")
                bitti[0]("Acil", bitti[1])
            kok.after(0, yaz)
        threading.Thread(target=is_, daemon=True).start()

    ttk.Button(ab, text="Anahtarı kaydet", command=anahtar_kaydet).pack(side="left")
    ttk.Button(ab, text="Bağlantıyı test et", command=baglanti_test).pack(side="left", padx=6)
    ttk.Button(ab, text="Sil", command=anahtar_sil).pack(side="left")
    uygula_btn.configure(command=uygula)
    acil_btn.configure(command=acil)
    anahtar_goster()

    # ---- motor kontrolü
    def disarida_calisiyor() -> bool:
        """Panel dışında (BASLAT.bat) çalışan bot var mı: durum dosyası her dakika yazılır."""
        try:
            return time.time() - (BASE / "canli_state_sade.json").stat().st_mtime < 150
        except OSError:
            return False

    def baslat():
        if durum["proc"] and durum["proc"].poll() is None:
            return
        e = env_oku()
        if not e.get("TELEGRAM_BOT_TOKEN") or not e.get("TELEGRAM_CHAT_ID"):
            messagebox.showwarning("Başlat", "Önce Ayarlar sekmesinden Telegram token ve chat ID'yi kaydet.")
            defter.select(s4_dis)
            return
        komut = [sys.executable, "--motor"] if DONMUS else [sys.executable, str(BASE / "panel.py"), "--motor"]
        bayrak = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ortam = dict(os.environ, PYTHONIOENCODING="utf-8", DURBUN_DIR=str(BASE))
        durum["proc"] = subprocess.Popen(komut, cwd=BASE, env=ortam, creationflags=bayrak,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        durum["calisan"] = True
        durum["basladi"] = time.time()
        yenile()

    def borsa_uyari() -> str:
        """Bot kapanırken borsada bir şey varsa söyle (katalog 33)."""
        st = json_oku(BASE / "canli_state_sade.json", {})
        s = sorted({k.get("sym", "?") for d in ("borsa", "borsa_belirsiz") for k in (st.get(d) or {}).values()})
        return f"\n\n⚠️ Borsada emir/pozisyon var: {', '.join(s)}. Stopları borsada durur; TP, süre takibi ve iptal bot " \
               "yeniden açılınca sürer. Uzun süre kapatacaksan önce Cüzdan → Acil kapat." if s else ""

    def durdur(sor=True):
        p = durum["proc"]
        if not p or p.poll() is not None:
            return
        if sor and not messagebox.askyesno("Durdur", "Bot durdurulsun mu? (açık kâğıt işlemler kayıtlı kalır, "
                                                     "yeniden başlatınca devam eder)" + borsa_uyari()):
            return
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        yenile()

    basla_btn.configure(command=baslat)
    dur_btn.configure(command=lambda: durdur(True))


    # ---- telegram sekmesi işlemleri
    def tg_kontrol():
        tg_bilgi.configure(state="normal")
        tg_bilgi.delete("1.0", "end")
        tg_bilgi.insert("end", "Kontrol ediliyor…")

        def is_():
            try:
                os.environ.update({k: v for k, v in env_oku().items() if k.startswith(("TELEGRAM", "ABONE"))})
                import telegram_kontrol
                satir = telegram_kontrol.rapor()
                satir = [s for s in satir if not s.startswith(("\nAboneler", "  - "))]
            except Exception as ex:  # noqa: BLE001
                satir = [f"❌ Telegram'a bağlanılamadı ({type(ex).__name__}). İnternetini kontrol et."]

            def yaz():
                tg_bilgi.delete("1.0", "end")
                tg_bilgi.insert("end", "\n".join(satir))
            kok.after(0, yaz)
        threading.Thread(target=is_, daemon=True).start()

    def abone_cikar():
        import bot
        sec = {abone_tv.item(i, "values")[1] for i in abone_tv.selection()}
        if not sec or not messagebox.askyesno("Abone", f"{len(sec)} abone çıkarılsın mı? Mesaj almayı bırakırlar."):
            return
        bot._abone_kaydet([a for a in bot.aboneler() if str(a["id"]) not in sec])
        yenile()

    def deneme_mesaji():
        import requests
        e = env_oku()
        deneme_btn.state(["disabled"])
        kok.after(4000, lambda: deneme_btn.state(["!disabled"]))

        def is_():
            try:
                hedef = [x.strip() for x in e.get("TELEGRAM_CHAT_ID", "").split(",") if x.strip()]
                for cid in hedef:
                    requests.post(f"https://api.telegram.org/bot{e.get('TELEGRAM_BOT_TOKEN', '')}/sendMessage",
                                  json={"chat_id": cid, "text": "✅ Panelden deneme mesajı"}, timeout=15)
                kok.after(0, lambda: messagebox.showinfo("Telegram", f"{len(hedef)} sohbete gönderildi."))
            except Exception as ex:  # noqa: BLE001
                kok.after(0, lambda m=type(ex).__name__: messagebox.showerror("Telegram", f"Gönderilemedi ({m}). İnternetini kontrol et."))
        threading.Thread(target=is_, daemon=True).start()

    ttk.Button(tg_btn, text="🔄 Kontrol et", command=tg_kontrol).pack(side="left")
    deneme_btn = ttk.Button(tg_btn, text="✉ Bana deneme mesajı", command=deneme_mesaji)
    deneme_btn.pack(side="left", padx=8)
    ttk.Button(tg_btn, text="Seçili aboneyi çıkar", command=abone_cikar).pack(side="left")

    # ---- yenileme (her 3 sn)
    son_kayit = {"imza": None}

    def yenile():
        p = durum["proc"]
        calisiyor = bool(p and p.poll() is None)
        disarida = not calisiyor and not p and disarida_calisiyor()
        if p and p.poll() is not None and durum.get("calisan") and not durum.get("bildirildi"):
            durum["bildirildi"] = True
            hata = HATA_DOSYASI.read_text(encoding="utf-8")[-1500:] if HATA_DOSYASI.exists() else ""
            cok = BASE / "motor_cokme.txt"
            if not hata and cok.exists() and cok.stat().st_size:
                hata = cok.read_text(encoding="utf-8", errors="replace")[-1500:]
            if hata:
                messagebox.showerror("Bot durdu", hata)
        if p and p.poll() is None:
            durum["bildirildi"] = False
        if calisiyor:
            dk = int((time.time() - durum.get("basladi", time.time())) // 60)
            takildi = durgun(BASE / "canli_state_sade.json", durum.get("basladi", time.time()), time.time())
            isik.configure(fg=R["sari" if takildi else "yesil"])
            durum_yazi.configure(text="Açık ama 20 dakikadır kayıt yazmıyor: Durdur → Başlat yap" if takildi
                                 else f"Çalışıyor · {dk // 60} sa {dk % 60} dk")
        elif disarida:
            isik.configure(fg=R["sari"])
            durum_yazi.configure(text="Başka pencerede (.bat) çalışıyor")
        else:
            isik.configure(fg=R["kirmizi"] if p else R["soluk"])
            durum_yazi.configure(text="Durdu")
        herhangi = bool(p and p.poll() is None)
        basla_btn.state(["disabled"] if herhangi else ["!disabled"])
        dur_btn.state(["!disabled"] if herhangi else ["disabled"])
        e_ = env_oku()
        cm = e_.get("CUZDAN_MOD", "kapali")
        cuzdan_rozet.configure(text={"demo": "🔗 Cüzdan: DEMO", "gercek": "🔴 Cüzdan: GERÇEK HESAP"}.get(cm, "💤 Cüzdan kapalı"),
                               foreground={"demo": R["sari"], "gercek": R["kirmizi"]}.get(cm, R["soluk"]))

        # özet + kapanan işlemler
        rows = islemler()
        for tip in GIRIS:
            n, kar, top = grup(rows, tip)
            renk = R["yesil"] if top > 0 else R["kirmizi"] if top < 0 else R["yazi"]
            kart_deger[tip].configure(text=f"{top:+.2f}R" if n else "-", foreground=renk)
            kart_deger[tip + "_n"].configure(text=f"{n} kapanan · %{100 * kar / n:.0f} kârda" if n else "henüz kapanan yok")
        top, kasa, risk = dolar(rows, e_)
        kart_deger["dolar"].configure(text=f"{top:+,.2f} USDT" if rows else "-", foreground=R["yesil"] if top > 0 else R["kirmizi"] if top < 0 else R["yazi"])
        kart_deger["dolar_n"].configure(text=f"kasa {kasa:g}, risk %{risk:g}")
        if son_kayit["imza"] != len(rows):
            son_kayit["imza"] = len(rows)
            kapali_tv.delete(*kapali_tv.get_children())
            for j, r in enumerate(rows[-300:][::-1]):
                rr = float(r.get("r") or 0)
                kapali_tv.insert("", "end", tags=("kazanc" if rr > 0 else "kayip" if rr < 0 else "",
                                                  "cift" if j % 2 else ""), values=(
                    r.get("sembol"), "LONG" if r.get("yon") == "UP" else "SHORT",
                    r.get("sonuc"), f"{rr:+.2f}", fiyat(r.get("giris")), fiyat(r.get("stop")),
                    f"{r.get('periyot')} {FORMASYON.get(r.get('formasyon'), '')} ({KISA_AD.get(r.get('tip'), '')})", r.get("giris_zamani"), r.get("cikis_zamani")))
            cuzdan_yaz(rows)

        # açık / bekleyen
        stt = json_oku(BASE / "canli_state_sade.json", {})
        satirlar = []
        for key, rec in (stt.get("setups") or {}).items():
            s = rec.get("setup") or {}
            if s.get("stage") != "pozisyonda":
                continue
            satirlar.append((-(s.get("entry_time") or 0), (
                rec.get("symbol"), "LONG" if s.get("direction") == "UP" else "SHORT", fiyat(s.get("H")), fiyat((s.get("extra") or {}).get("iz") or s.get("stop")),
                fiyat(((s.get("extra") or {}).get("tps") or [0])[-1]),
                f"{rec.get('htf')} {FORMASYON.get(rec.get('formasyon'), '')} ({KISA_AD.get(rec.get('tip'), 'eski kural')})",
                zaman(s.get("entry_time"))), key))
        secili = acik_tv.selection()
        acik_tv.delete(*acik_tv.get_children())
        for j, (_, v, key) in enumerate(sorted(satirlar, key=lambda x: x[0])):
            acik_tv.insert("", "end", iid=key, values=v, tags=("cift" if j % 2 else "",))
        acik_tv.selection_set([k for k in secili if acik_tv.exists(k)])
        eski = sum(v[5].endswith("(eski kural)") for _, v, _ in satirlar)                # önceki kuraldan kalan yer tutmaz
        acik = {ad: sum(v[5].endswith(f"({ad})") for _, v, _ in satirlar) for ad in KISA_AD.values()}
        kart_deger["acik"].configure(text=f"{sum(acik.values())} / {YER}" + (f"  +{eski} eski" if eski else ""))
        kart_deger["acik_n"].configure(text=" · ".join(f"{ad}: {n}" for ad, n in acik.items()))
        bekleyen = bekleyenler(stt)
        kart_deger["bekleyen"].configure(text=str(len(bekleyen)))
        if son_kayit.get("bekleyen") != bekleyen:
            son_kayit["bekleyen"] = bekleyen
            bekleyen_tv.delete(*bekleyen_tv.get_children())
            for j, v in enumerate(bekleyen):
                bekleyen_tv.insert("", "end", values=v, tags=("cift" if j % 2 else "",))

        # neden almadık
        sebep = elenenler(stt, elenen_ara.get())
        if son_kayit.get("elenen") != (len(sebep), sebep[:1], elenen_ara.get()):
            son_kayit["elenen"] = (len(sebep), sebep[:1], elenen_ara.get())
            elenen_tv.delete(*elenen_tv.get_children())
            for j, v in enumerate(sebep[:500]):
                elenen_tv.insert("", "end", values=v, tags=("cift" if j % 2 else "",))
            elenen_say.configure(text=(f"{len(sebep)} kutu" + (", son 500'ü gösteriliyor (coin yaz)" if len(sebep) > 500 else "")) if sebep
                                 else neden_yok(stt, elenen_ara.get()))

        # kayıt
        satir = son_satirlar(BASE / "canli_log_sade.txt")
        alt_kayit = kayit.yview()[1] > 0.98
        imza2 = (len(satir), satir[-1] if satir else "")
        if son_kayit.get("log") != imza2:
            son_kayit["log"] = imza2
            kayit.configure(state="normal")
            kayit.delete("1.0", "end")
            for x in satir:
                etiket = ("ERROR" if " ERROR " in x else "WARNING" if " WARNING " in x else
                          "onemli" if any(t in x for t in ("GİRİŞ", "TP", "STOP", "HEDEF")) else "")
                kayit.insert("end", x + "\n", etiket)
            kayit.configure(state="disabled")
            if alt_kayit:
                kayit.see("end")

        # aboneler
        import bot
        mevcut = [abone_tv.item(i, "values")[1] for i in abone_tv.get_children()]
        liste = bot.aboneler()
        if mevcut != [str(a["id"]) for a in liste]:
            abone_tv.delete(*abone_tv.get_children())
            for a in liste:
                abone_tv.insert("", "end", values=(a.get("ad") or "?", str(a["id"]), zaman(a.get("t", 0) * 1000)))

        try:
            guncel = datetime.fromtimestamp((BASE / "canli_state_sade.json").stat().st_mtime).strftime("%H:%M:%S")
        except OSError:
            guncel = "-"
        alt.configure(text=f"Son güncelleme: {guncel}   ·   kâğıt üstünde test, yatırım tavsiyesi değildir   ·   klasör: {BASE}")

    def dongu():
        try:
            yenile()
        except Exception as ex:  # noqa: BLE001
            alt.configure(text=f"Yenileme hatası: {ex}")
        kok.after(3000, dongu)

    def kapat():
        if durum["proc"] and durum["proc"].poll() is None:
            if not messagebox.askyesno("Çıkış", "Bot çalışıyor. Program kapanınca bot da durur, yeni kurulum yakalanmaz.\nKapatılsın mı?" + borsa_uyari()):
                return
            durdur(sor=False)
        kok.destroy()

    kok.protocol("WM_DELETE_WINDOW", kapat)
    ayarlari_yukle()
    if not (BASE / ".env").exists():
        defter.select(s4_dis)
        kok.after(500, lambda: messagebox.showinfo(
            "Hoş geldin", "İlk kurulum: Telegram bot token'ını yaz, botuna Telegram'da bir mesaj at, "
                          "'Chat ID'mi bul' ve 'Kaydet'e bas. Sonra ▶ Başlat."))
    else:
        tg_kontrol()
    dongu()
    if "--otomatik" in sys.argv:
        kok.after(1000, baslat)
    kok.mainloop()


def main() -> None:
    if "--motor" in sys.argv:
        motor()
        return
    sys.path.insert(0, str(BASE))
    arayuz()


if __name__ == "__main__":
    main()
