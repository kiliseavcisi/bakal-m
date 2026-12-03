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

DONMUS = getattr(sys, "frozen", False)  # exe olarak mı çalışıyor
BASE = Path(sys.executable).parent if DONMUS else Path(__file__).parent
os.environ.setdefault("DURBUN_DIR", str(BASE))
MODELLER = {"mustafa": "Mustafa (çakışma + kırılım)", "kalite": "Kalite", "kutu": "Kutu", "mtf": "MTF"}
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
    tmp = yol.with_suffix(".tmp")
    tmp.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    os.replace(tmp, yol)
    os.environ.update(degerler)


def json_oku(yol: Path, bos):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return bos


def islemler(model: str) -> list[dict]:
    try:
        with open(BASE / f"canli_islemler{ek(model)}.csv", encoding="utf-8") as f:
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
    kok.geometry("1100x700")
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
    st.configure("Kart.TLabel", background=R["kart"], foreground=R["soluk"], font=("Segoe UI", 9))
    st.configure("Deger.TLabel", background=R["kart"], foreground=R["yazi"], font=("Segoe UI", 17, "bold"))
    st.configure("Baslik.TLabel", font=("Segoe UI", 16, "bold"))
    st.configure("Soluk.TLabel", foreground=R["soluk"])
    st.configure("TNotebook", background=R["bg"], borderwidth=0)
    st.configure("TNotebook.Tab", background=R["kart"], foreground=R["soluk"], padding=(14, 6))
    st.map("TNotebook.Tab", background=[("selected", R["cizgi"])], foreground=[("selected", R["yazi"])])
    st.configure("Treeview", background=R["kart"], fieldbackground=R["kart"], foreground=R["yazi"],
                 rowheight=24, borderwidth=0)
    st.configure("Treeview.Heading", background=R["cizgi"], foreground=R["yazi"], relief="flat")
    st.map("Treeview", background=[("selected", R["mavi"])])
    st.configure("TButton", background=R["cizgi"], foreground=R["yazi"], borderwidth=0, padding=(12, 6))
    st.map("TButton", background=[("active", R["mavi"]), ("disabled", R["kart"])],
           foreground=[("disabled", R["soluk"])])
    st.configure("Basla.TButton", background="#15803d")
    st.map("Basla.TButton", background=[("active", R["yesil"]), ("disabled", R["kart"])])
    st.configure("Dur.TButton", background="#b91c1c")
    st.map("Dur.TButton", background=[("active", R["kirmizi"]), ("disabled", R["kart"])])
    st.configure("TEntry", foreground=R["yazi"], insertcolor=R["yazi"])
    st.configure("TCombobox", foreground=R["yazi"], arrowcolor=R["yazi"], background=R["cizgi"])
    st.map("TCombobox", fieldbackground=[("readonly", R["kart"]), ("disabled", R["bg"])],
           foreground=[("readonly", R["yazi"]), ("disabled", R["soluk"])],
           selectbackground=[("readonly", R["kart"])], selectforeground=[("readonly", R["yazi"])])
    kok.option_add("*TCombobox*Listbox.background", R["kart"])
    kok.option_add("*TCombobox*Listbox.foreground", R["yazi"])
    st.configure("Vertical.TScrollbar", background=R["cizgi"], troughcolor=R["kart"], arrowcolor=R["soluk"],
                 bordercolor=R["kart"])
    st.configure("TCheckbutton", background=R["bg"], foreground=R["yazi"])

    durum = {"proc": None, "model": env_oku().get("MODEL", "mustafa") or "mustafa"}
    if durum["model"] not in MODELLER:
        durum["model"] = "mustafa"

    # ---- üst bar
    ust = ttk.Frame(kok, padding=(16, 12))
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
    model_sec = ttk.Combobox(ust, values=list(MODELLER.values()), state="readonly", width=26)
    model_sec.set(MODELLER[durum["model"]])
    model_sec.pack(side="right", padx=8)
    ttk.Label(ust, text="Model:", style="Soluk.TLabel").pack(side="right")

    # ---- özet kartları
    kartlar = ttk.Frame(kok, padding=(16, 0, 16, 8))
    kartlar.pack(fill="x")
    kart_deger = {}
    for i, (anahtar, ad) in enumerate((("toplam", "Toplam R"), ("islem", "Kapanan işlem"), ("kar", "Kârda kapanan"),
                                       ("tp1", "TP1 gören"), ("acik", "Açık pozisyon"), ("emir", "Bekleyen emir"))):
        k = ttk.Frame(kartlar, style="Kart.TFrame", padding=(14, 8))
        k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
        kartlar.columnconfigure(i, weight=1)
        ttk.Label(k, text=ad, style="Kart.TLabel").pack(anchor="w")
        lb = ttk.Label(k, text="-", style="Deger.TLabel")
        lb.pack(anchor="w")
        kart_deger[anahtar] = lb

    alt = ttk.Label(kok, text="", style="Soluk.TLabel", padding=(16, 0, 16, 8))
    alt.pack(side="bottom", fill="x")
    defter = ttk.Notebook(kok)
    defter.pack(fill="both", expand=True, padx=16, pady=(0, 6))

    def tablo(ana, sutunlar):
        cer = ttk.Frame(ana)
        tv = ttk.Treeview(cer, columns=[s[0] for s in sutunlar], show="headings")
        for ad, gen in sutunlar:
            tv.heading(ad, text=ad)
            tv.column(ad, width=gen, anchor="w")
        kay = ttk.Scrollbar(cer, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=kay.set)
        tv.pack(side="left", fill="both", expand=True)
        kay.pack(side="right", fill="y")
        tv.tag_configure("kazanc", foreground=R["yesil"])
        tv.tag_configure("kayip", foreground=R["kirmizi"])
        tv.tag_configure("emir", foreground=R["sari"])
        return cer, tv

    # ---- sekme: işlemler
    s1 = ttk.Frame(defter, padding=8)
    defter.add(s1, text="İşlemler")
    ttk.Label(s1, text="Açık pozisyonlar ve bekleyen limit emirler", style="Soluk.TLabel").pack(anchor="w")
    c1, acik_tv = tablo(s1, [("Coin", 110), ("Yön", 60), ("Durum", 170), ("Giriş", 90), ("Stop", 90),
                             ("Kurulum", 110), ("ML", 50), ("Zaman", 100)])
    c1.pack(fill="both", expand=True, pady=(4, 10))
    ttk.Label(s1, text="Kapanan işlemler (en yeni üstte)", style="Soluk.TLabel").pack(anchor="w")
    c2, kapali_tv = tablo(s1, [("Coin", 110), ("Yön", 60), ("Sonuç", 120), ("R", 60), ("Giriş", 90),
                               ("Stop", 90), ("Kurulum", 110), ("Giriş zamanı", 100), ("Çıkış", 100)])
    c2.pack(fill="both", expand=True, pady=(4, 0))

    # ---- sekme: kayıt
    s2 = ttk.Frame(defter, padding=8)
    defter.add(s2, text="Kayıt")
    kayit = tk.Text(s2, bg=R["kart"], fg=R["yazi"], insertbackground=R["yazi"], relief="flat",
                    font=("Consolas", 9), wrap="none")
    kayit.tag_configure("WARNING", foreground=R["sari"])
    kayit.tag_configure("ERROR", foreground=R["kirmizi"])
    kayit.tag_configure("onemli", foreground=R["yesil"])
    ky = ttk.Scrollbar(s2, orient="vertical", command=kayit.yview)
    kayit.configure(yscrollcommand=ky.set)
    kayit.pack(side="left", fill="both", expand=True)
    ky.pack(side="right", fill="y")

    # ---- sekme: telegram
    s3 = ttk.Frame(defter, padding=8)
    defter.add(s3, text="Telegram")
    tg_bilgi = tk.Text(s3, height=9, bg=R["kart"], fg=R["yazi"], relief="flat", font=("Segoe UI", 10), wrap="word")
    tg_bilgi.pack(fill="x")
    tg_btn = ttk.Frame(s3)
    tg_btn.pack(fill="x", pady=8)
    c3, abone_tv = tablo(s3, [("Ad", 200), ("Chat ID", 160), ("Abone oldu", 140)])
    c3.pack(fill="both", expand=True)

    # ---- sekme: ayarlar
    s4 = ttk.Frame(defter, padding=12)
    defter.add(s4, text="Ayarlar")
    ALANLAR = [
        ("TELEGRAM_BOT_TOKEN", "Telegram bot token", "gizli", None),
        ("TELEGRAM_CHAT_ID", "Senin chat ID'n (virgülle birden fazla)", "", None),
        ("ABONE_SIFRE", "Abone şifresi (boş = herkes /start ile katılır)", "", None),
        ("TOP_N", "Taranacak coin sayısı (hacme göre)", "", None),
        ("MUSTAFA_YON", "Yön (Mustafa)", "", ["ikisi", "short", "long"]),
        ("MUSTAFA_HACIM", "Hacim şartı (kırılım mumu / ortalama, 0 = kapalı)", "", None),
        ("MUSTAFA_ML", "Makine öğrenmesi filtresi (1 açık / 0 kapalı)", "", ["1", "0"]),
        ("KASA", "Kasa (USDT, pozisyon büyüklüğü için; boş olabilir)", "", None),
        ("RISK_YUZDE", "İşlem başı risk (kasanın %'si)", "", None),
    ]
    VARSAYILAN = {"TOP_N": "200", "MUSTAFA_YON": "ikisi", "MUSTAFA_HACIM": "1.5", "MUSTAFA_ML": "1", "RISK_YUZDE": "1"}
    girdiler: dict[str, tk.StringVar] = {}
    for i, (k, ad, tur, secenek) in enumerate(ALANLAR):
        ttk.Label(s4, text=ad).grid(row=i, column=0, sticky="w", pady=5, padx=(0, 12))
        v = tk.StringVar()
        girdiler[k] = v
        if secenek:
            w = ttk.Combobox(s4, textvariable=v, values=secenek, state="readonly", width=40)
        else:
            w = ttk.Entry(s4, textvariable=v, width=44, show="•" if tur == "gizli" else "")
        w.grid(row=i, column=1, sticky="w", pady=5)
    s4.columnconfigure(2, weight=1)
    ay_btn = ttk.Frame(s4)
    ay_btn.grid(row=len(ALANLAR), column=0, columnspan=3, sticky="w", pady=(14, 0))
    ttk.Label(s4, text="Kaydedince .env dosyası güncellenir. Botu durdurup yeniden başlatınca geçerli olur.",
              style="Soluk.TLabel").grid(row=len(ALANLAR) + 1, column=0, columnspan=3, sticky="w", pady=(10, 0))

    def ayarlari_yukle():
        e = env_oku()
        for k, v in girdiler.items():
            v.set(e.get(k, VARSAYILAN.get(k, "")))

    def ayarlari_kaydet():
        yeni = {k: v.get().strip() for k, v in girdiler.items()}
        if not yeni["TELEGRAM_BOT_TOKEN"] or ":" not in yeni["TELEGRAM_BOT_TOKEN"]:
            messagebox.showwarning("Ayarlar", "Telegram bot token'ı eksik ya da hatalı (BotFather'dan alınır).")
            return
        env_yaz(yeni)
        messagebox.showinfo("Ayarlar", "Kaydedildi. Çalışan botun ayarı alması için Durdur → Başlat yap."
                            if durum["proc"] else "Kaydedildi.")

    def chat_id_bul():
        import requests
        tok = girdiler["TELEGRAM_BOT_TOKEN"].get().strip()
        if not tok:
            messagebox.showwarning("Chat ID", "Önce token'ı yaz.")
            return
        try:
            res = requests.post(f"https://api.telegram.org/bot{tok}/getUpdates", timeout=20).json()
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("Chat ID", f"Telegram'a bağlanılamadı: {ex}")
            return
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
    ttk.Button(ay_btn, text="Chat ID'mi bul", command=chat_id_bul).pack(side="left", padx=8)
    ttk.Button(ay_btn, text="Geri al", command=ayarlari_yukle).pack(side="left")

    # ---- sekme: cüzdan (kilitli)
    s5 = ttk.Frame(defter, padding=16)
    defter.add(s5, text="🔒 Cüzdan")
    cuzdan = tk.Text(s5, bg=R["kart"], fg=R["yazi"], relief="flat", font=("Segoe UI", 10), wrap="word")
    cuzdan.pack(fill="both", expand=True)
    cuzdan.tag_configure("b", font=("Segoe UI", 11, "bold"))
    cuzdan.tag_configure("ok", foreground=R["yesil"])
    cuzdan.tag_configure("yok", foreground=R["kirmizi"])

    def cuzdan_yaz(rows):
        n = len(rows)
        ort = sum(float(r["r"]) for r in rows) / n if n else 0.0
        kosullar = [(f"En az 100 kapanan kâğıt işlem (şu an {n})", n >= 100),
                    (f"İşlem başı ortalama en az +0.10R (şu an {ort:+.2f}R)", n >= 100 and ort >= 0.10),
                    ("Önce Binance testnet'te (sahte parayla) 2 hafta sorunsuz çalışma", False)]
        cuzdan.configure(state="normal")
        cuzdan.delete("1.0", "end")
        cuzdan.insert("end", "Binance hesabına bağlanma (gerçek emir) şimdilik kilitli\n\n", "b")
        cuzdan.insert("end", "Bot şu an sadece kâğıt üstünde test yapıyor. Gerçek parayla işlem, test sonuçları "
                             "kârlı olduğu kanıtlanınca açılacak. Koşullar:\n\n")
        for ad, tamam in kosullar:
            cuzdan.insert("end", ("✅ " if tamam else "⬜ ") + ad + "\n", "ok" if tamam else "yok")
        cuzdan.insert("end", "\nAçıldığında güvenlik kuralları:\n", "b")
        cuzdan.insert("end", "• API anahtarında sadece 'Vadeli işlem' izni; ÇEKİM (withdraw) izni KAPALI\n"
                             "• Anahtar IP kısıtlı (sadece senin bilgisayarın / sunucun)\n"
                             "• Anahtar yalnız bu bilgisayarda, şifreli dosyada durur; Telegram'a ve GitHub'a asla gitmez\n"
                             "• Günlük zarar sınırı ve işlem başı en fazla %0.5–1 risk\n"
                             "• İstediğin an tek tıkla tüm emirleri iptal / bot durdur\n")
        cuzdan.configure(state="disabled")

    # ---- motor kontrolü
    def secili_model() -> str:
        ad = model_sec.get()
        return next((k for k, v in MODELLER.items() if v == ad), "mustafa")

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
            defter.select(s4)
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

    def model_degisti(_=None):
        durum["model"] = secili_model()
        yenile()

    model_sec.bind("<<ComboboxSelected>>", model_degisti)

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
    ttk.Button(tg_btn, text="✉ Bana deneme mesajı", command=deneme_mesaji).pack(side="left", padx=8)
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
        model_sec.configure(state="disabled" if herhangi else "readonly")

        # özet + kapanan işlemler
        rows = islemler(model)
        n = len(rows)
        tot = sum(float(r.get("r") or 0) for r in rows)
        kar = sum(float(r.get("r") or 0) > 0 for r in rows)
        tp1 = sum((r.get("sonuc") or "").startswith(("TP", "HEDEF")) or float(r.get("r") or 0) > 0 for r in rows)
        kart_deger["toplam"].configure(text=f"{tot:+.2f}R" if n else "-",
                                       foreground=R["yesil"] if tot > 0 else R["kirmizi"] if tot < 0 else R["yazi"])
        kart_deger["islem"].configure(text=str(n))
        kart_deger["kar"].configure(text=f"%{100 * kar / n:.0f}" if n else "-")
        kart_deger["tp1"].configure(text=f"%{100 * tp1 / n:.0f}" if n else "-")
        imza = (model, n)
        if son_kayit["imza"] != imza:
            son_kayit["imza"] = imza
            kapali_tv.delete(*kapali_tv.get_children())
            for r in reversed(rows[-300:]):
                rr = float(r.get("r") or 0)
                kapali_tv.insert("", "end", tags=("kazanc" if rr > 0 else "kayip" if rr < 0 else "",), values=(
                    r.get("sembol"), "LONG" if r.get("yon") == "UP" else "SHORT", r.get("sonuc"), f"{rr:+.2f}",
                    fiyat(r.get("giris")), fiyat(r.get("stop")), r.get("periyot") or r.get("kurulum") or "",
                    r.get("giris_zamani"), r.get("cikis_zamani")))
            cuzdan_yaz(rows)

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
            satirlar.append((0 if asama == "pozisyonda" else 1, (
                rec.get("symbol"), "LONG" if s.get("direction") == "UP" else "SHORT", ASAMA.get(asama, asama),
                fiyat(s.get("entry") or s.get("H")), fiyat(s.get("stop")), rec.get("tfler") or rec.get("htf") or "",
                f"{rec['ml']:.2f}" if isinstance(rec.get("ml"), (int, float)) else "",
                zaman(s.get("entry_time") or (s.get("extra") or {}).get("tetik")))))
        acik_tv.delete(*acik_tv.get_children())
        for sira, v in sorted(satirlar, key=lambda x: x[0]):
            acik_tv.insert("", "end", values=v, tags=("" if sira == 0 else "emir",))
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
        alt.configure(text=f"Klasör: {BASE}   ·   son güncelleme: {guncel}   ·   kâğıt üstünde test, yatırım tavsiyesi değildir")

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
        defter.select(s4)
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
