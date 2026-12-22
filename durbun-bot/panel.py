"""Dürbün Bot paneli: komut penceresi yerine pencereli program (DurbunBot.exe).

Çalıştırma:  python panel.py          (ya da PANEL.bat / DurbunBot.exe)
Exe yapma :  EXE_OLUSTUR.bat           (dist/DurbunBot.exe -> bu klasöre kopyalanır)

Bot motoru (canli_test.py) ayrı bir süreçte çalışır; panel sadece başlatır/durdurur ve dosyalardan
(canli_state_*.json, canli_islemler_*.csv, canli_log_*.txt, aboneler.json) okuyup gösterir.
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
MODELLER = {"mustafa": "Mehmet modeli"}  # iç ad "mustafa" (dosya adları korunur), görünen ad Mehmet
HATA_DOSYASI = BASE / "motor_hata.txt"


# ---------------------------------------------------------------- motor (ayrı süreç)
def motor(model: str) -> None:
    """Exe/panel kendini '--motor MODEL' ile açınca botun kendisi çalışır (pencere yok)."""
    if sys.stdout is None:  # pencere yoksa yazdırılanlar boşa gitsin (kayıt dosyası yine yazılır)
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    import faulthandler
    global _cokme
    _cokme = open(BASE / "motor_cokme.txt", "w", encoding="utf-8")  # C seviyesinde çökme olursa iz buraya
    faulthandler.enable(_cokme)
    os.environ["MODEL"] = model
    sys.argv = [sys.argv[0]]
    os.chdir(BASE)
    HATA_DOSYASI.unlink(missing_ok=True)
    try:
        import canli_test
        canli_test.main()
    except SystemExit as e:
        if e.code not in (None, 0):
            HATA_DOSYASI.write_text(str(e.code), encoding="utf-8")
        raise
    except BaseException:  # noqa: BLE001
        import traceback
        HATA_DOSYASI.write_text(traceback.format_exc(), encoding="utf-8")
        raise


# ---------------------------------------------------------------- dosya yardımcıları
def ek(model: str) -> str:
    return f"_{model}" if model in ("kutu", "mtf", "mustafa") else ""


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


def islemler(model: str, tur: str = "islemler") -> list[dict]:
    """tur="draco": Draco modunun ayrı kâğıt kaydı (ana istatistiğe ve cüzdan şartına girmez)."""
    try:
        with open(BASE / f"canli_{tur}{ek(model)}.csv", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (FileNotFoundError, OSError):
        return []


def son_satirlar(yol: Path, n: int = 400) -> list[str]:
    try:
        with open(yol, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 120_000))
            return f.read().decode("utf-8", "replace").splitlines()[-n:]
    except (FileNotFoundError, OSError):
        return []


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


ASAMA = {"kutu_bekleniyor": "bölgeye dönüş bekleniyor", "choch_bekleniyor": "kırılım bekleniyor",
         "geri_test_bekleniyor": "📝 limit emir", "pozisyonda": "🎯 pozisyonda"}


# ---------------------------------------------------------------- arayüz
def arayuz() -> None:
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

    durum = {"proc": None, "model": "mustafa"}

    # ---- üst bar
    ust = ttk.Frame(kok, padding=(28, 20, 28, 16))
    ust.pack(fill="x")
    ttk.Label(ust, text="🔭 Dürbün Bot · Mehmet modeli", style="Baslik.TLabel").pack(side="left")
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
    for i, (anahtar, ad) in enumerate((("toplam", "Toplam R"), ("islem", "Kapanan işlem"), ("kar", "Kârda kapanan"),
                                       ("ort", "İşlem başı"), ("acik", "Açık pozisyon"), ("emir", "Bekleyen emir"))):
        k = ttk.Frame(kartlar, style="Kart.TFrame", padding=(20, 16))
        k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 14, 0))
        kartlar.columnconfigure(i, weight=1)
        ttk.Label(k, text=ad, style="Kart.TLabel").pack(anchor="w")
        lb = ttk.Label(k, text="-", style="Deger.TLabel")
        lb.pack(anchor="w", pady=(6, 0))
        kart_deger[anahtar] = lb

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
    ttk.Label(s1, text="Açık pozisyonlar ve bekleyen limit emirler", style="Bolum.TLabel").pack(anchor="w")
    c1, acik_tv = tablo(s1, [("Coin", 110), ("Yön", 60), ("Durum", 170), ("Giriş", 90), ("Stop", 90),
                             ("Kurulum", 110), ("ML", 50), ("Zaman", 100)], satir=4)
    c1.pack(fill="x", pady=(10, 24))
    ttk.Label(s1, text="Kapanan işlemler (en yeni üstte)", style="Bolum.TLabel").pack(anchor="w")
    c2, kapali_tv = tablo(s1, [("Coin", 110), ("Yön", 60), ("Sonuç", 120), ("R", 60), ("Giriş", 90),
                               ("Stop", 90), ("Kurulum", 110), ("Giriş zamanı", 100), ("Çıkış", 100)])
    c2.pack(fill="both", expand=True, pady=(10, 0))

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
    # 20+ ayar küçük pencereye sığmıyordu: kaydırılabilir alan (fare tekerleği de çalışır)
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
    ALANLAR = [
        ("TELEGRAM_BOT_TOKEN", "Telegram bot token", "gizli", None),
        ("TELEGRAM_CHAT_ID", "Senin chat ID'n (virgülle birden fazla)", "", None),
        ("ABONE_SIFRE", "Abone şifresi (boş = herkes /start ile katılır)", "", None),
        ("TOP_N", "Taranacak coin sayısı (hacme göre)", "", None),
        ("MUSTAFA_YON", "Yön (Mustafa)", "", ["ikisi", "short", "long"]),
        ("MUSTAFA_HACIM", "Hacim şartı (kırılım mumu / ortalama, 0 = kapalı)", "", None),
        ("MUSTAFA_GIRIS", "Giriş (ic = ChoCh kutunun içinde / ic2 = kutuya iten swing kırılımı, kutu dışı da olur / kenar / aralik)", "", ["ic", "ic2", "kenar", "aralik"]),
        ("MUSTAFA_KIRILIM", "Kutunun içindeki kırılım: ikisi (ChoCh ya da BOS, varsayılan) / choch / bos", "", ["ikisi", "choch", "bos"]),
        ("GRAFIK", "Kurulum grafiği: her emirde ve kapanışta formasyon, kırılım, giriş, stop izi resmi", "", ["1", "0"]),
        ("MUSTAFA_DONUS_DOJI", "Kutudan dönüş mumu doji: isaret (mesajda yazar, varsayılan) / sart (değilse emir yok) / 0 (bakılmaz)", "", ["isaret", "sart", "0"]),
        ("MUSTAFA_KUTU_HACIM", "Kutu hacmi şartı (formasyonun 4 mumu / önceki 20 mum ortalaması, 0 = kapalı)", "", None),
        ("MUSTAFA_TREND", "Trend şartı: serbest (sadece coin trendi, BTC ters ise uyarı) / ikisi (BTC+coin) / coin (BTC tersse güçlü denge şart) / 0 (yok)", "", ["serbest", "ikisi", "coin", "0"]),
        ("MUSTAFA_CIKIS", "Çıkış: kademe (1x ve 2x formasyon boyu ve 5R hedefte 1/3 kâr al, arada kayan stop) / iz (sadece kayan stop) / mustafa (TP 1/2/3R)", "", ["kademe", "iz", "mustafa"]),
        ("MUSTAFA_FIB", "Fibonacci girişi: kırılımdan sonra limit onay hareketinin bu geri çekilmesinde (0.5 / 0.618 / 0 = kırılan seviye); seviye kutunun içinde olmalı", "", ["0.5", "0.618", "0"]),
        ("MUSTAFA_BIAS", "Bias (yol): yapi15 = 15m piyasa yapısı, son kırılım yönü (Mustafa'nın yönü) / bosyapi = günlük boşaltılmış bölge, yoksa 4h yapı / bos = sadece boşaltılmış bölge / yapi = 4h yapı / ema = eski 4h EMA50", "", ["yapi15", "bosyapi", "bos", "yapi", "ema"]),
        ("MUSTAFA_DRACO", "Draco modu (az stop, yüksek isabet; SADECE kâğıt, borsaya emir gitmez): güçlü trendde kutu içi kırılım, fiyat kaçmışsa ya da piyasa ısınmışsa alınmaz, stop en az %12, hedef 0.25R, en fazla 25 açık işlem, coin ve yön başına 2, long-short farkı en fazla 7: 0 = kapalı (varsayılan; 200 coin 2020-2026 testte isabet %86, stop %12, işlem başı +0.08R; canlıda henüz doğrulanmadı) / 1 = açık", "", ["1", "0"]),
        ("MUSTAFA_ROVER", "Rover girişi (piyasa genişliği rejimi + 30m-4h kutu içinde 15m momentum, stop 6 ATR, 0.5/1/1.5/2R çeyrek, stop girişe çekilmez; SADECE kâğıt, borsaya emir gitmez): 0 = kapalı (varsayılan; 100 coin 2020-2026 testte −0.024R, rastgeleden kötü) / 1 = açık", "", ["1", "0"]),
        ("MUSTAFA_GUCLU", "Güçlü 4h mumu girişi (gövde 2x, hacim 3x, 20 mum kırılımı; coin + BTC 4h trendi aynı yönde; mumun ortasına limit, stop mumun ucu): 0 = kapalı (varsayılan; 200 coin 2020-2026 geri testte −0.02R, sadece 2026 artı) / 1 = açık", "", ["1", "0"]),
        ("MUSTAFA_SUPURME", "Likidite süpürme girişi (15m/1h eşit dip-tepe süpürülüp geri alınınca seviyeye limit, stop süpürme ucunun ötesi): 0 = kapalı (geri test -0.25R, 3768 sinyal) / 1 = açık", "", ["0", "1"]),
        ("MUSTAFA_NAL_SEVIYE", "At nalı seviyesi (renkleri değişen 4 mumun üst üste binen gövdeleri): isaret = mesajda göster / sart = yoksa emir verme / 0 = kapalı", "", ["isaret", "sart", "0"]),
        ("MUSTAFA_UC_HACIM", "Uç mum hacmi: bölgedeki tepe/dip mumunun hacmi / son 20 mum ortalaması en az (0 = kapalı)", "", ["0", "1.0", "1.2"]),
        ("MUSTAFA_ESIT", "Likidite: bölgede en az kaç taze eşit tepe/dip (0 = kapalı)", "", ["2", "1", "3", "0"]),
        ("MUSTAFA_DOJI_ZORUNLU", "Bölgede şart olan doji zaman dilimi (boş = şart yok)", "", ["5m", "15m", ""]),
        ("MUSTAFA_DOJI", "Taze doji şartı: bölgede test edilmemiş doji kutusu olmalı (0.1 = gövde menzilin %10'u / 0 = kapalı)", "", ["0.1", "0.05", "0.2", "0"]),
        ("NAL_TANIM", "At nalı tanımı: kb (KutuBot, 4. mum 3.'yü yutar) / tv (eski TradingView tanımı)", "", ["kb", "tv"]),
        ("MUSTAFA_FORMASYON", "Kutu türleri: dürbün, at nalı, doji (varsayılan hepsi)", "", ["durbun,nal,doji", "durbun,nal", "durbun,doji", "durbun", "nal", "doji"]),
        ("MUSTAFA_TETIK_SAAT", "Bölgeye dokunduktan sonra kırılım için en fazla bekleme (saat)", "", ["96", "48", "24"]),
        ("MUSTAFA_DENGE", "Alıcı/satıcı dengesi (24 saat) işlem yönünde bundan büyük olmalı (0) / kapali", "", ["0", "0.02", "kapali"]),
        ("MUSTAFA_MIN_RISK", "En küçük stop mesafesi (0.02 = %2)", "", None),
        ("MUSTAFA_STOP_GENISLET", "Dar stop en küçük mesafeye genişletilsin (1) / kurulum atlansın (0)", "", ["1", "0"]),
        ("DERS", "Stop olan işlemden 24 saat sonra ders mesajı (1 açık / 0 kapalı)", "", ["1", "0"]),
        ("HISSE_HARIC", "Hisse token'ları taranmasın (1) / taransın (0)", "", ["1", "0"]),
        ("MUSTAFA_ML", "Makine öğrenmesi filtresi (1 açık / 0 kapalı)", "", ["1", "0"]),
        ("KASA", "Kasa (USDT, pozisyon büyüklüğü için; boş olabilir)", "", None),
        ("RISK_YUZDE", "İşlem başı risk (kasanın %'si)", "", None),
        ("WEB_URL", "Web sayfası adresi (Netlify, ör. https://xxx.netlify.app)", "", None),
        ("WEB_ANAHTAR", "Web bot anahtarı (Netlify'daki BOT_ANAHTAR)", "gizli", None),
    ]
    VARSAYILAN = {"TOP_N": "200", "MUSTAFA_YON": "ikisi", "MUSTAFA_HACIM": "1.5", "MUSTAFA_ML": "1", "MUSTAFA_GIRIS": "ic", "MUSTAFA_FIB": "0.5", "MUSTAFA_TETIK_SAAT": "96", "NAL_TANIM": "kb", "MUSTAFA_FORMASYON": "durbun,nal,doji", "MUSTAFA_DOJI": "0.1", "MUSTAFA_ESIT": "2", "MUSTAFA_UC_HACIM": "0", "MUSTAFA_DOJI_ZORUNLU": "5m", "MUSTAFA_NAL_SEVIYE": "isaret", "MUSTAFA_KUTU_HACIM": "1.5", "MUSTAFA_KIRILIM": "ikisi", "MUSTAFA_DONUS_DOJI": "isaret", "GRAFIK": "1", "MUSTAFA_TREND": "serbest", "MUSTAFA_BIAS": "yapi15", "MUSTAFA_SUPURME": "0", "MUSTAFA_GUCLU": "0", "MUSTAFA_ROVER": "0", "MUSTAFA_DRACO": "0", "MUSTAFA_DENGE": "0", "MUSTAFA_CIKIS": "kademe", "MUSTAFA_MIN_RISK": "0.02", "MUSTAFA_STOP_GENISLET": "1", "HISSE_HARIC": "1", "DERS": "1", "RISK_YUZDE": "1"}
    girdiler: dict[str, tk.StringVar] = {}
    alan_w: dict[str, ttk.Widget] = {}
    alan_sira: dict[str, int] = {}
    # sayı olması gereken alanlar: (en küçük, en büyük); yanlış değer botu başlatmaz
    SAYI = {"TOP_N": (10, 600), "MUSTAFA_HACIM": (0, 10), "MUSTAFA_KUTU_HACIM": (0, 20), "MUSTAFA_MIN_RISK": (0, 0.05), "KASA": (0, 1e9),
            "RISK_YUZDE": (0.01, 10)}
    for i, (k, ad, tur, secenek) in enumerate(ALANLAR):
        ttk.Label(s4, text=ad, wraplength=520, justify="left").grid(row=2 * i, column=0, sticky="w", pady=8, padx=(0, 24))
        v = tk.StringVar()
        girdiler[k] = v
        if secenek:
            w = ttk.Combobox(s4, textvariable=v, values=secenek, state="readonly", width=40)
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

    def ayarlari_yukle():
        e = env_oku()
        for k, v in girdiler.items():
            v.set(e.get(k, VARSAYILAN.get(k, "")))

    def ayarlari_kaydet():
        yeni = {k: v.get().strip() for k, v in girdiler.items()}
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
        if not yeni["TELEGRAM_BOT_TOKEN"] or ":" not in yeni["TELEGRAM_BOT_TOKEN"]:
            hata("TELEGRAM_BOT_TOKEN", "Telegram bot token'ı eksik ya da hatalı. BotFather'dan alınan tam token'ı yapıştır.")
            return
        for k, (a, b) in SAYI.items():
            if not yeni.get(k):
                continue
            try:
                x = float(yeni[k].replace(",", "."))
            except ValueError:
                hata(k, f"Bu alana sayı yaz (ör. {VARSAYILAN.get(k, a)}).")
                return
            if not a <= x <= b:
                hata(k, f"Değer {a:g} ile {b:g} arasında olmalı.")
                return
            yeni[k] = yeni[k].replace(",", ".")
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
                res = {"ok": False, "description": f"bağlanılamadı ({ex}). İnternetini kontrol edip tekrar dene"}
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

    # ---- sekme: makine öğrenmesi
    s6 = ttk.Frame(defter, padding=(4, 20, 4, 4))
    defter.add(s6, text="🤖 Makine Öğrenmesi")
    ml_txt = tk.Text(s6, bg=R["kart"], fg=R["yazi"], relief="flat", padx=18, pady=14, spacing1=2, spacing3=4, highlightthickness=0, font=("Segoe UI", 10), wrap="word", height=22)
    ml_txt.pack(fill="both", expand=True)
    for ad, renk in (("b", None), ("ok", R["yesil"]), ("yok", R["kirmizi"]), ("uyar", R["sari"])):
        ml_txt.tag_configure(ad, foreground=renk or R["yazi"], font=("Segoe UI", 11, "bold") if ad == "b" else None)
    ml_btn = ttk.Frame(s6)
    ml_btn.pack(fill="x", pady=(8, 0))
    ml_guncelle_btn = ttk.Button(ml_btn, text="🔁 Canlı sonuçlarla modeli güncelle")
    ml_guncelle_btn.pack(side="left")
    ttk.Label(ml_btn, text="  Yeni model eskisinden kötüyse kaydedilmez. Bot yeniden başlayınca kullanılır.",
              style="Soluk.TLabel").pack(side="left")

    def ort(xs):
        return sum(xs) / len(xs) if xs else 0.0

    def ml_yaz(rows):
        import mustafa_ml as M
        golge = []
        try:
            with open(BASE / "canli_golge_mustafa.csv", encoding="utf-8") as f:
                golge = list(csv.DictReader(f))
        except (FileNotFoundError, OSError):
            pass
        ml_txt.configure(state="normal")
        ml_txt.delete("1.0", "end")
        ml_txt.insert("end", "Makine öğrenmesi filtresi\n", "b")
        e_ = env_oku()
        acik = e_.get("MUSTAFA_ML", "1") != "0" and (e_.get("MUSTAFA_GIRIS", "ic") not in ("kenar", "ic", "ic2")
                                                      or e_.get("MUSTAFA_ML_KENAR", "0") == "1")
        try:
            import lightgbm  # noqa: F401
            lgb_ok = True
        except Exception:  # noqa: BLE001
            lgb_ok = False
        meta = json_oku(M.META, {})
        ml_txt.insert("end", ("✅ Açık" if acik else
                              "⬜ Kapalı: model eski giriş tipiyle eğitildi, şimdiki girişte (ic2/kenar) kullanılmıyor"
                              if e_.get("MUSTAFA_ML", "1") != "0" else "⬜ Kapalı (Ayarlar > Makine öğrenmesi)") + "\n",
                      "ok" if acik else "uyar")
        ml_txt.insert("end", ("✅ LightGBM kurulu" if lgb_ok else "❌ LightGBM kurulu değil") + "\n", "ok" if lgb_ok else "yok")
        if meta:
            ml_txt.insert("end", f"Model {meta.get('n', 0):,} geçmiş kurulumla eğitildi · sadece en iyi "
                                 f"%{int(100 * meta.get('ust_oran', 0.3))} alınır (tahmini R ≥ {meta.get('esik', 0):.3f})\n")
            cg = meta.get("canli_guncelleme")
            if cg:
                ml_txt.insert("end", f"Son canlı güncelleme: {cg['n']} kurulum, sınamada eski {cg['r_eski']:+.3f}R → "
                                     f"yeni {cg['r_yeni']:+.3f}R\n")
        else:
            ml_txt.insert("end", "❌ Model dosyası bulunamadı (mustafa_ml_model.txt / mustafa_ml_meta.json)\n", "yok")
        ml_txt.insert("end", "\nCanlıda ML işe yarıyor mu?\n", "b")
        ra = [float(r.get("r") or 0) for r in rows]
        rg = [float(r.get("r") or 0) for r in golge]
        ml_txt.insert("end", f"ML'nin aldığı işlemler: {len(ra)} · ortalama {ort(ra):+.2f}R\n")
        ml_txt.insert("end", f"ML'nin elediği (gölge, mesaj/emir yok, sadece izlendi): {len(rg)} · ortalama {ort(rg):+.2f}R\n")
        if len(ra) >= 30 and len(rg) >= 30:
            iyi = ort(ra) > ort(rg)
            ml_txt.insert("end", ("✅ ML iyi ayırıyor: aldıkları elediklerinden daha iyi\n" if iyi else
                                  "⚠️ ML şu an iyi ayırmıyor: elediği kurulumlar daha iyi gitmiş\n"), "ok" if iyi else "uyar")
        else:
            ml_txt.insert("end", "Karar için iki grupta da en az 30 kapanan kurulum gerekiyor.\n", "uyar")
        kova = {}
        for r in rows:
            try:
                k = min(9, int(float(r.get("ml"))) // 10)
            except (TypeError, ValueError):
                continue
            kova.setdefault(k, []).append(float(r.get("r") or 0))
        if kova:
            ml_txt.insert("end", "\nML puanına göre sonuç (puan: 100 = en iyi)\n", "b")
            for k in sorted(kova, reverse=True):
                ml_txt.insert("end", f"  puan {10 * k:>3}-{10 * k + 9:<3}  {len(kova[k]):4d} işlem  ort {ort(kova[k]):+.2f}R\n")
        n_veri = len(M.canli_veri())
        ml_txt.insert("end", "\nÖğrenme (canlı sonuçlarla güncelleme)\n", "b")
        ml_txt.insert("end", f"Biriken kapanan kurulum: {n_veri}/{M.CANLI_MIN}"
                             + (" → güncellenebilir\n" if n_veri >= M.CANLI_MIN else " (biriktikçe açılır)\n"),
                      "ok" if n_veri >= M.CANLI_MIN else "")
        ml_txt.configure(state="disabled")
        ml_guncelle_btn.state(["!disabled"] if n_veri >= M.CANLI_MIN else ["disabled"])

    def ml_guncelle():
        if not messagebox.askyesno("ML", "Model canlı sonuçlarla güncellensin mi? (1-2 dakika sürebilir)"):
            return
        ml_guncelle_btn.state(["disabled"])

        def is_():
            try:
                import mustafa_ml as M
                sonuc = M.canli_guncelle()
            except Exception as ex:  # noqa: BLE001
                sonuc = f"Güncellenemedi: {ex}"
            kok.after(0, lambda: messagebox.showinfo("ML güncelleme", sonuc))
        threading.Thread(target=is_, daemon=True).start()

    ml_guncelle_btn.configure(command=ml_guncelle)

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

    ayar = {k: tk.StringVar(value=env_oku().get(k, v)) for k, v in (
        ("CUZDAN_RISK", "0.5"), ("CUZDAN_KALDIRAC", "5"), ("CUZDAN_MAX_POZ", "5"), ("CUZDAN_GUNLUK_ZARAR", "3"),
        ("CUZDAN_BTC_TERS_RISK", "0.5"))}
    ttk.Label(sol, text="Risk ayarları", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(6, 0))
    for k, ad in (("CUZDAN_RISK", "İşlem başı risk (% bakiye)"), ("CUZDAN_KALDIRAC", "Kaldıraç (izole)"),
                  ("CUZDAN_MAX_POZ", "En fazla açık pozisyon"), ("CUZDAN_GUNLUK_ZARAR", "Günlük zarar sınırı (%)"),
                  ("CUZDAN_BTC_TERS_RISK", "BTC ters trenddeyken risk çarpanı")):
        f = ttk.Frame(sol)
        f.pack(anchor="w", fill="x", pady=1)
        ttk.Label(f, text=ad, width=28).pack(side="left")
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

    def kosullar(rows):
        n = len(rows)
        o = sum(float(r.get("r") or 0) for r in rows) / n if n else 0.0
        return [(f"En az 100 kapanan kâğıt işlem (şu an {n})", n >= 100),
                (f"İşlem başı ortalama en az +0.10R (şu an {o:+.2f}R)", n >= 100 and o >= 0.10)]

    def cuzdan_yaz(rows):
        cz.configure(state="normal")
        cz.delete("1.0", "end")
        cz.insert("end", "Nasıl çalışır\n", "b")
        cik = env_oku().get("MUSTAFA_CIKIS", "kademe").strip().lower()
        iz = cik == "iz"
        cz.insert("end", "Bot 📝 limit emir verdiğinde aynı emir Binance vadeli hesabına da gönderilir. Emir dolunca "
                         + ("stop + formasyon boyunun 1 ve 2 katında ve genel hedef 5R'de 1/3'er kâr alma (TP) emri "
                            "konur; stop 1R'de -0.5R, 2R'de +0.5R... kaydırılır; bot borsadaki stopu da taşır. " if cik == "kademe" else
                            "sadece stop konur (hedef yok): fiyat 1R gidince stop girişe, sonra her +1R'de stop 1R "
                            "kaydırılır; bot borsadaki stopu da taşır. " if iz else
                            "stop ve TP1/TP2/TP3 (1/3'er) konur, TP1 dolunca stop girişe çekilir. ")
                         + "Bot emri silerse borsadaki emir de silinir. Hesap mesajları sadece sana gider, abonelere "
                           "gitmez.\n\n")
        if cz_durum["test"]:
            cz.insert("end", "Bağlantı testi\n", "b")
            for x in cz_durum["test"]:
                cz.insert("end", x + "\n", "ok" if x.startswith("✅") else "yok" if x.startswith("❌") else "uyar")
            cz.insert("end", "\n")
        cz.insert("end", "Gerçek hesap için şartlar\n", "b")
        for ad, tamam in kosullar(rows):
            cz.insert("end", ("✅ " if tamam else "⬜ ") + ad + "\n", "ok" if tamam else "yok")
        cz.insert("end", "Şartlar sağlanmadan gerçek mod sadece yazılı onayla açılır.\n\n", "uyar")
        cz.insert("end", "Demo anahtarı nasıl alınır\n", "b")
        cz.insert("end", "binance.com → Vadeli → Demo Trading'e geç → profil → API Management → Create API. "
                         "Gerçek hesapta: API oluştururken SADECE 'Enable Futures' işaretle, 'Enable Withdrawals' "
                         "KAPALI kalsın, 'Restrict access to trusted IPs' ile kendi IP'ni yaz. Hesap 'tek yönlü "
                         "(One-way)' pozisyon modunda olmalı.\n\n")
        cz.insert("end", "Güvenlik\n", "b")
        cz.insert("end", "• Anahtar bu bilgisayarda Windows şifrelemesiyle (DPAPI) saklanır; GitHub'a, Telegram'a, "
                         "kimseye gönderilmez.\n• Çekim izni açık anahtar gerçek modda reddedilir.\n"
                         "• İzole marj, coin başına tek pozisyon, günlük zarar sınırı.\n"
                         "• Bot sadece kendi açtığı pozisyonlara dokunur.\n")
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
        cuzdan_yaz(islemler("mustafa"))

        def is_():
            try:
                out = C.baglanti_testi(m, *a)
            except Exception as ex:  # noqa: BLE001
                out = [f"❌ Bağlanılamadı: {ex}"]

            def yaz():
                cz_durum["test"] = out
                cuzdan_yaz(islemler("mustafa"))
            kok.after(0, yaz)
        threading.Thread(target=is_, daemon=True).start()

    def uygula():
        import cuzdan as C
        from tkinter import simpledialog
        m = cm.get()
        try:
            r_ = float(ayar["CUZDAN_RISK"].get())
            kal = int(float(ayar["CUZDAN_KALDIRAC"].get()))
            int(float(ayar["CUZDAN_MAX_POZ"].get()))
            float(ayar["CUZDAN_GUNLUK_ZARAR"].get())
        except ValueError:
            messagebox.showwarning("Cüzdan", "Risk ayarlarında sayı olmayan bir değer var.")
            return
        if not 0 < r_ <= 3 or not 1 <= kal <= 20:
            messagebox.showwarning("Cüzdan", "Risk %0.01–3, kaldıraç 1–20 arasında olmalı.")
            return
        if m != "kapali" and not C.anahtar_oku(m):
            messagebox.showwarning("Cüzdan", "Bu mod için API anahtarı kayıtlı değil.")
            return
        onay = "0"
        if m == "gercek":
            if not all(t for _, t in kosullar(islemler("mustafa"))):
                cevap = simpledialog.askstring(
                    "Gerçek hesap", "Kâğıt test şartları henüz sağlanmadı; bot kâr ettiğini kanıtlamadı.\n"
                                    "Gerçek parayla yine de açmak için aynen yaz:  RİSKİ KABUL EDİYORUM", parent=kok)
                if (cevap or "").strip().upper() not in ("RİSKİ KABUL EDİYORUM", "RISKI KABUL EDIYORUM"):
                    messagebox.showinfo("Gerçek hesap", "Açılmadı.")
                    return
            elif not messagebox.askyesno("Gerçek hesap", "Gerçek parayla işlem açılsın mı?"):
                return
            onay = "1"
        env_yaz({"CUZDAN_MOD": m, "CUZDAN_ONAY": onay, **{k: v.get().strip() for k, v in ayar.items()}})
        messagebox.showinfo("Cüzdan", "Kaydedildi." + (" Botu Durdur → Başlat yapınca geçerli olur."
                                                       if durum["proc"] and durum["proc"].poll() is None else ""))

    def acil():
        import cuzdan as C
        m = env_oku().get("CUZDAN_MOD", "kapali")
        a = C.anahtar_oku(m) if m in ("demo", "gercek") else None
        if not a:
            messagebox.showinfo("Acil", "Cüzdan bağlı değil.")
            return
        if not messagebox.askyesno("Acil", "Bot durdurulacak ve botun borsada açtığı TÜM emir ve pozisyonlar "
                                           "piyasa fiyatından kapatılacak. Emin misin?"):
            return
        durdur(sor=False)
        yol = BASE / "canli_state_mustafa.json"
        stt = json_oku(yol, {})
        semboller = sorted({k["sym"] for k in (stt.get("borsa") or {}).values()})
        acil_btn.state(["disabled"])
        acil_btn.configure(text="Kapatılıyor…")

        def is_():   # borsa istekleri pencereyi dondurmasın
            b = C.Borsa(m, *a)
            sonuc = []
            try:
                b.saat_esitle()
                for sym in semboller:
                    b.hepsini_iptal(sym)
                    amt = b.pozisyon(sym)
                    if amt:
                        b.piyasa_kapat(sym, "SELL" if amt > 0 else "BUY", C._ondalik(abs(amt)))
                    sonuc.append(sym)
                stt["borsa"] = {}
                yol.write_text(json.dumps(stt), encoding="utf-8")
                bitti = (messagebox.showinfo, "Kapatıldı: " + (", ".join(sonuc) or "botun açık pozisyonu yoktu"))
            except Exception as ex:  # noqa: BLE001
                bitti = (messagebox.showerror, f"Hata: {ex}\nKapatılanlar: {', '.join(sonuc) or 'yok'}. "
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
    def secili_model() -> str:
        return "mustafa"

    def disarida_calisiyor(model: str) -> bool:
        """.bat penceresinde çalışan bot var mı (kayıt dosyası son 2 dakikada yazıldı mı)."""
        try:
            return time.time() - (BASE / f"canli_log{ek(model)}.txt").stat().st_mtime < 120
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
        model = secili_model()
        if disarida_calisiyor(model) and not messagebox.askyesno(
                "Başlat", "Bu model başka bir pencerede (BASLAT_*.bat) çalışıyor gibi görünüyor.\n"
                          "İkisi aynı anda çalışırsa kayıtlar karışır. Önce o pencereyi kapat.\n\nYine de başlatılsın mı?"):
            return
        komut = [sys.executable, "--motor", model] if DONMUS else [sys.executable, str(BASE / "panel.py"), "--motor", model]
        bayrak = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ortam = dict(os.environ, MODEL=model, PYTHONIOENCODING="utf-8", DURBUN_DIR=str(BASE))
        durum["proc"] = subprocess.Popen(komut, cwd=BASE, env=ortam, creationflags=bayrak,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        durum["model"] = durum["calisan"] = model
        durum["basladi"] = time.time()
        env_yaz({"MODEL": model}) if env_oku().get("MODEL") != model else None
        yenile()

    def durdur(sor=True):
        p = durum["proc"]
        if not p or p.poll() is not None:
            return
        if sor and not messagebox.askyesno("Durdur", "Bot durdurulsun mu? (açık kâğıt işlemler kayıtlı kalır, "
                                                     "yeniden başlatınca devam eder)"):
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
                satir = [f"❌ Kontrol yapılamadı: {ex}"]

            def yaz():
                tg_bilgi.delete("1.0", "end")
                tg_bilgi.insert("end", "\n".join(satir).replace("BASLAT_MUSTAFA.bat açık mı?", "Bot çalışıyor mu?"))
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
                kok.after(0, lambda m=str(ex): messagebox.showerror("Telegram", m))
        threading.Thread(target=is_, daemon=True).start()

    ttk.Button(tg_btn, text="🔄 Kontrol et", command=tg_kontrol).pack(side="left")
    deneme_btn = ttk.Button(tg_btn, text="✉ Bana deneme mesajı", command=deneme_mesaji)
    deneme_btn.pack(side="left", padx=8)
    ttk.Button(tg_btn, text="Seçili aboneyi çıkar", command=abone_cikar).pack(side="left")

    # ---- yenileme (her 3 sn)
    son_kayit = {"imza": None}

    def yenile():
        model = durum["model"]
        p = durum["proc"]
        calisiyor = bool(p and p.poll() is None and durum.get("calisan") == model)
        disarida = not calisiyor and disarida_calisiyor(model)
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
            isik.configure(fg=R["yesil"])
            dk = int((time.time() - durum.get("basladi", time.time())) // 60)
            durum_yazi.configure(text=f"Çalışıyor · {MODELLER[model]} · {dk // 60} sa {dk % 60} dk")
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
        rows = islemler(model)
        n = len(rows)
        tot = sum(float(r.get("r") or 0) for r in rows)
        kar = sum(float(r.get("r") or 0) > 0 for r in rows)
        kart_deger["toplam"].configure(text=f"{tot:+.2f}R" if n else "-",
                                       foreground=R["yesil"] if tot > 0 else R["kirmizi"] if tot < 0 else R["yazi"])
        kart_deger["islem"].configure(text=str(n))
        kart_deger["kar"].configure(text=f"%{100 * kar / n:.0f}" if n else "-")
        kart_deger["ort"].configure(text=f"{tot / n:+.2f}R" if n else "-",
                                    foreground=R["yesil"] if n and tot > 0 else R["kirmizi"] if n and tot < 0 else R["yazi"])
        draco = islemler(model, "draco")
        imza = (model, n, len(draco))
        if son_kayit["imza"] != imza:
            son_kayit["imza"] = imza
            kapali_tv.delete(*kapali_tv.get_children())
            for j, r in enumerate(rows[-300:][::-1] + draco[-300:][::-1]):
                rr = float(r.get("r") or 0)
                kapali_tv.insert("", "end", tags=("kazanc" if rr > 0 else "kayip" if rr < 0 else "",
                                                  "cift" if j % 2 else ""), values=(
                    r.get("sembol"), "LONG" if r.get("yon") == "UP" else "SHORT", r.get("sonuc"), f"{rr:+.2f}",
                    fiyat(r.get("giris")), fiyat(r.get("stop")), ("Draco " if r.get("formasyon") == "draco" else "") + (r.get("periyot") or r.get("kurulum") or ""),
                    r.get("giris_zamani"), r.get("cikis_zamani")))
            cuzdan_yaz(rows)
            ml_yaz(rows)

        # açık / bekleyen
        stt = json_oku(BASE / f"canli_state{ek(model)}.json", {})
        acik = emir = 0
        satirlar = []
        for rec in (stt.get("setups") or {}).values():
            s = rec.get("setup") or {}
            asama = s.get("stage")
            if asama == "pozisyonda":
                acik += 1
            elif asama == "geri_test_bekleniyor":
                emir += 1
            else:
                continue
            ex = s.get("extra") or {}
            ek_d = ""
            if asama == "pozisyonda" and isinstance(ex.get("trail"), (int, float)) and ex["trail"] >= 0:
                ek_d = " · stop girişte" if ex["trail"] == 0 else f" · +{ex['trail']:g}R kilitli"
            elif asama == "geri_test_bekleniyor" and ex.get("fib"):
                ek_d = f" · fib {ex['fib']:g}"
            satirlar.append((0 if asama == "pozisyonda" else 1, (
                rec.get("symbol"), "LONG" if s.get("direction") == "UP" else "SHORT", ASAMA.get(asama, asama) + ek_d,
                fiyat(s.get("entry") or s.get("H")), fiyat(s.get("stop")), ("Draco " if rec.get("tur") == "draco" else "") + (rec.get("tfler") or rec.get("htf") or ""),
                f"{rec['ml']:.2f}" if isinstance(rec.get("ml"), (int, float)) else "",
                zaman(s.get("entry_time") or (s.get("extra") or {}).get("tetik")))))
        acik_tv.delete(*acik_tv.get_children())
        for j, (sira, v) in enumerate(sorted(satirlar, key=lambda x: x[0])):
            acik_tv.insert("", "end", values=v, tags=("" if sira == 0 else "emir", "cift" if j % 2 else ""))
        kart_deger["acik"].configure(text=str(acik))
        kart_deger["emir"].configure(text=str(emir))

        # kayıt
        satir = son_satirlar(BASE / f"canli_log{ek(model)}.txt")
        alt_kayit = kayit.yview()[1] > 0.98
        imza2 = (len(satir), satir[-1] if satir else "")
        if son_kayit.get("log") != imza2:
            son_kayit["log"] = imza2
            kayit.configure(state="normal")
            kayit.delete("1.0", "end")
            for x in satir:
                etiket = ("ERROR" if " ERROR " in x else "WARNING" if " WARNING " in x else
                          "onemli" if any(t in x for t in ("EMİR", "TP", "STOP", "MUSTAFA", "doldu")) else "")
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
            guncel = datetime.fromtimestamp((BASE / f"canli_state{ek(model)}.json").stat().st_mtime).strftime("%H:%M:%S")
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
            if not messagebox.askyesno("Çıkış", "Bot çalışıyor. Program kapanınca bot da durur.\nKapatılsın mı?"):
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
        i = sys.argv.index("--motor")
        motor(sys.argv[i + 1] if i + 1 < len(sys.argv) else "mustafa")
        return
    sys.path.insert(0, str(BASE))
    arayuz()


if __name__ == "__main__":
    main()
