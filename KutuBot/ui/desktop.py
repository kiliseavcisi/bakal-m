"""KutuBot penceresi (koyu tema, 8 sekme): Panel, Cüzdan, Sinyaller, İşlemler, Raporlar,
Ayarlar, Telegram, Kayıtlar. Ayarlar çalışan bota anında uygulanır."""
from __future__ import annotations
import threading, time, json, csv, tkinter as tk
from datetime import datetime, timezone, timedelta
from tkinter import ttk, messagebox, filedialog
from config import Settings, ENV_PATH, VERSION, APP_DIR
from live import tgsetup, stats
from live.state import Store
from live.scanner import Engine
from live.trader import Futures
from live.tgbot import Commands
import logsetup

BG, PANEL, FG, MUTED = "#0d1117", "#161b22", "#e6edf3", "#8b949e"
GREEN, RED, AMBER, BLUE = "#3fb950", "#f85149", "#d29922", "#58a6ff"
TR = timedelta(hours=3)

# (grup, ENV, etiket, tür, seçenekler/açıklama)
SETTINGS = [
    ("Tarama", "BOX_TFS", "Kutu zaman dilimleri", "str", "15m,1h,4h,1d,1w"),
    ("Tarama", "UNIVERSE_SIZE", "Taranacak coin sayısı", "int", ""),
    ("Tarama", "SCAN_INTERVAL_MIN", "Tarama aralığı (dk)", "int", ""),
    ("Tarama", "COIN_WHITELIST", "Sadece bu coinler (boş=hepsi)", "str", "BTC,ETH,..."),
    ("Tarama", "COIN_BLACKLIST", "Hariç tutulan coinler", "str", ""),
    ("Formasyon", "DURBUN_BODY_MODE", "Dürbün gövde kuralı", "choice", ["directional", "both"]),
    ("Formasyon", "DURBUN_BODY_REF", "Kırmızı çizgi referansı", "choice", ["max", "min"]),
    ("Formasyon", "BOBIN_ENABLED", "Bobin (küme) formasyonu — DENEYSEL", "bool", ""),
    ("Formasyon", "BOBIN_MIN", "Bobin en az mum", "int", ""),
    ("Formasyon", "BOBIN_MAX", "Bobin en çok mum", "int", ""),
    ("Formasyon", "BOBIN_VOL", "Bobin çıkış hacmi (x ortalama)", "float", ""),
    ("Formasyon", "ALLOW_DOJI_IN_PATTERN", "Doji mumlara izin ver", "bool", ""),
    ("Formasyon", "HORSESHOE_ENGULF", "At nalı: 4. mum 3.yü yutsun", "bool", ""),
    ("Formasyon", "HORSESHOE_STRICT", "At nalı: 1,4 > 2,3 (kalite)", "bool", ""),
    ("Formasyon", "HORSESHOE_4GT1", "At nalı: 4. mum > 1. (kalite)", "bool", ""),
    ("Kutu / Giriş", "TEST_MODE", "Test modu", "choice", ["middle", "box"]),
    ("Kutu / Giriş", "FIB_ENTRY", "Giriş Fib seviyesi", "float", ""),
    ("Kutu / Giriş", "ENTRY_ORDER_TTL_HOURS", "Emir ömrü (saat)", "int", ""),
    ("Kutu / Giriş", "SWING_LOOKBACK", "CHoCH swing penceresi", "int", ""),
    ("Filtreler", "FILTER_VOLUME", "Hacim filtresi", "bool", ""),
    ("Filtreler", "VOLUME_MULT", "Hacim çarpanı", "float", ""),
    ("Filtreler", "FILTER_TAKER_BALANCE", "Taker dengesi filtresi", "bool", ""),
    ("Filtreler", "FILTER_BTC_REGIME", "BTC rejim filtresi", "bool", ""),
    ("Filtreler", "FILTER_BTC_CRASH", "BTC çöküş filtresi", "bool", ""),
    ("Filtreler", "FILTER_COIN_EMA50", "Coin EMA50 filtresi", "bool", ""),
    ("Filtreler", "FILTER_FUNDING", "Funding filtresi", "bool", ""),
    ("Risk", "RISK_PCT_PER_TRADE", "İşlem başı risk (en çok 0.02)", "float", ""),
    ("Risk", "MAX_OPEN_TRADES", "Aynı anda açık işlem", "int", ""),
    ("Risk", "MAX_LEVERAGE", "En çok kaldıraç", "float", ""),
    ("Risk", "DAILY_LOSS_STOP_R", "Günlük zarar freni (R)", "float", ""),
    ("Risk", "MIN_STOP_PCT", "En az stop %", "float", ""),
    ("Risk", "MAX_STOP_PCT", "En çok stop %", "float", ""),
    ("Risk", "ATR_STOP_MULT", "ATR stop çarpanı", "float", ""),
    ("Çıkış", "TRAIL_MODE", "Takip modu", "str", "hybrid"),
    ("Çıkış", "TRAIL_STEP_R", "Takip adımı (R)", "float", ""),
    ("Çıkış", "CHANDELIER_MULT", "Chandelier ATR çarpanı", "float", ""),
    ("Çıkış", "PARTIAL_TP_ENABLED", "Kısmi kâr al", "bool", ""),
    ("Çıkış", "TP1_R", "TP1 (R)", "float", ""),
    ("Çıkış", "TP1_FRAC", "TP1 oranı", "float", ""),
    ("Çıkış", "MAX_HOLD_DAYS", "En çok tutma (gün)", "int", ""),
]
CONVERT = {"int": int, "float": float, "str": str}


class Table(ttk.Frame):
    def __init__(self, master, cols, widths=None, height=10):
        super().__init__(master)
        self.tv = ttk.Treeview(self, columns=cols, show="headings", height=height)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        for i, c in enumerate(cols):
            self.tv.heading(c, text=c)
            self.tv.column(c, width=(widths[i] if widths else 90), anchor="center")
        self.tv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tv.tag_configure("pos", foreground=GREEN); self.tv.tag_configure("neg", foreground=RED)

    def fill(self, rows, tagcol=None):
        self.tv.delete(*self.tv.get_children())
        for r in rows:
            tag = ()
            if tagcol is not None:
                try:
                    v = float(str(r[tagcol]).replace("+", "").replace(" R", ""))
                    tag = ("pos",) if v > 0 else ("neg",) if v < 0 else ()
                except ValueError:
                    pass
            self.tv.insert("", "end", values=r, tags=tag)

    def selected(self):
        s = self.tv.selection()
        return self.tv.item(s[0])["values"] if s else None


def fmt_t(ms):
    if not ms:
        return "-"
    return (datetime.fromtimestamp(ms / 1000, timezone.utc) + TR).strftime("%d.%m %H:%M")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        logsetup.setup()
        self.title(f"KutuBot {VERSION} – Dürbün / At nalı"); self.geometry("1100x720"); self.minsize(900, 600)
        self.report_callback_exception = self._on_exc
        self.s = Settings(); self.engine = None
        self.store = Store(self.s.db_path)
        self.tg_ok = False; self.api_ok = False; self.last_sig = None
        self.cmds = Commands(lambda: self.engine, lambda: self.s,
                             lambda: self.after(0, self.start_bot), lambda: self.after(0, self.stop_bot))
        self._theme()
        self._statusbar()
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=6, pady=(6, 0)); self.nb = nb
        for fn in (self.t_panel, self.t_wallet, self.t_signals, self.t_trades, self.t_reports,
                   self.t_settings, self.t_tg, self.t_logs):
            fn(nb)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(1500, self.tick)
        if self.tok.get():
            self.tg_connect(auto=True)
        self.refresh_all()

    # ---------- genel ----------
    def _on_exc(self, et, ev, tb):
        logsetup.logging.getLogger("kutubot").error("UI hatasi", exc_info=(et, ev, tb))
        key = (et, str(ev))
        if getattr(self, "_last_exc", None) == key and time.time() - getattr(self, "_last_exc_t", 0) < 300:
            return                                            # ayni hata 5 dk icinde tekrar sorulmasin
        self._last_exc, self._last_exc_t = key, time.time()
        messagebox.showerror("KutuBot", f"Beklenmeyen hata: {ev}\nAyrıntı: {logsetup.LOG_PATH}")

    def _theme(self):
        st = ttk.Style(self); st.theme_use("clam")
        self.configure(bg=BG)
        st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor="#30363d")
        st.configure("TFrame", background=BG); st.configure("TLabel", background=BG, foreground=FG)
        st.configure("TNotebook", background=BG); st.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(12, 6))
        st.map("TNotebook.Tab", background=[("selected", "#21262d")], foreground=[("selected", FG)])
        st.configure("TButton", background="#21262d", foreground=FG, padding=6)
        st.map("TButton", background=[("active", "#30363d")])
        st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=24, borderwidth=0)
        st.configure("Treeview.Heading", background="#21262d", foreground=FG)
        st.map("Treeview", background=[("selected", "#1f6feb")])
        st.configure("TCheckbutton", background=BG, foreground=FG); st.configure("TRadiobutton", background=BG, foreground=FG)
        st.configure("TLabelframe", background=BG, foreground=FG); st.configure("TLabelframe.Label", background=BG, foreground=BLUE)
        st.configure("Big.TLabel", font=("Segoe UI", 18, "bold"), background=PANEL)
        st.configure("Card.TFrame", background=PANEL)
        st.configure("CardT.TLabel", background=PANEL, foreground=MUTED)

    def _statusbar(self):
        b = tk.Frame(self, bg=PANEL); b.pack(side="bottom", fill="x")
        self.lb_tg = tk.Label(b, text="● Telegram: -", bg=PANEL, fg=MUTED); self.lb_tg.pack(side="left", padx=8)
        self.lb_api = tk.Label(b, text="● Binance: -", bg=PANEL, fg=MUTED); self.lb_api.pack(side="left", padx=8)
        self.lb_data = tk.Label(b, text="● Veri: -", bg=PANEL, fg=MUTED); self.lb_data.pack(side="left", padx=8)
        self.lb_scan = tk.Label(b, text="", bg=PANEL, fg=MUTED); self.lb_scan.pack(side="right", padx=8)

    def _badge(self, lbl, ok, text):
        lbl.config(text=f"● {text}", fg=GREEN if ok else (RED if ok is False else MUTED))

    def card(self, parent, title, col):
        f = ttk.Frame(parent, style="Card.TFrame", padding=10); f.grid(row=0, column=col, padx=5, pady=5, sticky="nsew")
        parent.columnconfigure(col, weight=1)
        ttk.Label(f, text=title, style="CardT.TLabel").pack(anchor="w")
        v = ttk.Label(f, text="-", style="Big.TLabel"); v.pack(anchor="w"); return v

    # ---------- PANEL ----------
    def t_panel(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Panel")
        top = ttk.Frame(f); top.pack(fill="x")
        self.c_net = self.card(top, "Toplam Net (USDT)", 0); self.c_r = self.card(top, "Toplam R", 1)
        self.c_wr = self.card(top, "Kazanç %", 2); self.c_dd = self.card(top, "Maks. düşüş (R)", 3)
        self.c_bal = self.card(top, "Bakiye (USDT)", 4)
        ctl = ttk.Frame(f); ctl.pack(fill="x", pady=6)
        self.btn = ttk.Button(ctl, text="▶ Botu başlat", command=self.toggle); self.btn.pack(side="left")
        ttk.Button(ctl, text="ACİL DURDUR", command=self.kill).pack(side="left", padx=8)
        self.st_lbl = ttk.Label(ctl, text="Bot durdu."); self.st_lbl.pack(side="left", padx=10)
        self.mode = tk.StringVar(value="sinyal" if self.s.signal_only else ("gercek" if self.s.live_trading else "sanal"))
        for v, t in (("sinyal", "Sadece sinyal"), ("sanal", "Sanal işlem"), ("gercek", "GERÇEK işlem")):
            ttk.Radiobutton(ctl, text=t, value=v, variable=self.mode).pack(side="right", padx=4)
        self.chart = tk.Canvas(f, bg=PANEL, highlightthickness=0, height=300)
        self.chart.pack(fill="both", expand=True, pady=4)
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        self.chart_unit = tk.StringVar(value="R")
        r = ttk.Frame(f); r.pack(fill="x")
        ttk.Label(r, text="Eğri:").pack(side="left")
        for u in ("R", "USDT"):
            ttk.Radiobutton(r, text=u, value=u, variable=self.chart_unit, command=self.draw_chart).pack(side="left")
        ttk.Label(r, text="(grafik kapanan işlemlerin birikimli sonucudur)", foreground=MUTED).pack(side="left", padx=10)

    def draw_chart(self, series=None):
        c = self.chart; c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        sm = getattr(self, "_sum", None)
        pts = (sm["egri_R"] if self.chart_unit.get() == "R" else sm["egri_usdt"]) if sm else []
        if len(pts) < 2:
            c.create_text(w // 2, h // 2, text="Henüz grafik için yeterli kapanmış işlem yok", fill=MUTED); return
        ys = [0.0] + [p[1] for p in pts]; lo, hi = min(ys), max(ys)
        if hi == lo:
            hi = lo + 1
        px, py = 50, 20
        X = lambda i: px + (w - px - 15) * i / (len(ys) - 1)
        Y = lambda v: h - py - (h - 2 * py) * (v - lo) / (hi - lo)
        c.create_line(px, Y(0), w - 10, Y(0), fill="#30363d", dash=(3, 3))
        for k in range(5):
            v = lo + (hi - lo) * k / 4
            c.create_text(px - 5, Y(v), text=f"{v:.1f}", fill=MUTED, anchor="e", font=("Segoe UI", 8))
        coords = [(X(i), Y(v)) for i, v in enumerate(ys)]
        c.create_line(*[z for p in coords for z in p], fill=GREEN if ys[-1] >= 0 else RED, width=2)

    # ---------- CÜZDAN ----------
    def t_wallet(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Cüzdan")
        g = ttk.LabelFrame(f, text="Binance Futures API (sadece Futures izni; para çekme izni VERMEYİN)", padding=8); g.pack(fill="x")
        self.key = tk.StringVar(value=self.s.binance_api_key); self.sec = tk.StringVar(value=self.s.binance_api_secret)
        self.testnet = tk.BooleanVar(value=self.s.binance_testnet)
        ttk.Label(g, text="API key").grid(row=0, column=0, sticky="w")
        self.e_key = ttk.Entry(g, textvariable=self.key, show="•", width=60); self.e_key.grid(row=0, column=1, sticky="we")
        ttk.Label(g, text="API secret").grid(row=1, column=0, sticky="w")
        self.e_sec = ttk.Entry(g, textvariable=self.sec, show="•", width=60); self.e_sec.grid(row=1, column=1, sticky="we")
        self.show = tk.BooleanVar(value=False)
        ttk.Checkbutton(g, text="Göster", variable=self.show, command=lambda: [e.config(show="" if self.show.get() else "•") for e in (self.e_key, self.e_sec, self.e_tok)]).grid(row=0, column=2, padx=6)
        ttk.Checkbutton(g, text="Testnet (sahte para) — önce bununla deneyin", variable=self.testnet).grid(row=2, column=1, sticky="w")
        ttk.Button(g, text="Kaydet ve test et", command=self.api_test).grid(row=3, column=0, pady=4, sticky="w")
        self.api_lbl = ttk.Label(g, text="Kontrol edilmedi"); self.api_lbl.grid(row=3, column=1, sticky="w")
        g.columnconfigure(1, weight=1)
        top = ttk.Frame(f); top.pack(fill="x", pady=6)
        self.w_eq = self.card(top, "Toplam bakiye", 0); self.w_un = self.card(top, "Gerçekleşmemiş K/Z", 1)
        self.w_mg = self.card(top, "Kullanılan marjin", 2); self.w_av = self.card(top, "Kullanılabilir", 3)
        ttk.Label(f, text="Açık pozisyonlar (borsa)").pack(anchor="w")
        self.tb_pos = Table(f, ("Coin", "Miktar", "Giriş", "Mark", "K/Z", "Kaldıraç", "Likidasyon"), height=5); self.tb_pos.pack(fill="x")
        ttk.Label(f, text="Açık emirler (borsa)").pack(anchor="w", pady=(6, 0))
        self.tb_ord = Table(f, ("Coin", "Tür", "Yön", "Fiyat", "Stop fiyatı", "Miktar"), height=4); self.tb_ord.pack(fill="x")
        bt = ttk.Frame(f); bt.pack(fill="x", pady=6)
        ttk.Button(bt, text="Yenile", command=self.wallet_refresh).pack(side="left")
        ttk.Button(bt, text="Seçili işlemi kapat", command=self.close_selected).pack(side="left", padx=6)

    def _fut(self):
        return Futures(self.key.get().strip(), self.sec.get().strip(), self.testnet.get())

    def api_test(self):
        if not (self.key.get().strip() and self.sec.get().strip()):
            self.api_lbl.config(text="✗ API key/secret boş"); return
        tgsetup.save_env(ENV_PATH, {"BINANCE_API_KEY": self.key.get().strip(), "BINANCE_API_SECRET": self.sec.get().strip(),
                                    "BINANCE_TESTNET": "true" if self.testnet.get() else "false"})
        self.api_lbl.config(text="… test ediliyor")

        def work():
            try:
                tr = self._fut(); bal = tr.check()
                hedge = tr.position_mode_dual()
                ok = not hedge
                msg = (f"✓ Bağlandı ({'TESTNET' if self.testnet.get() else 'CANLI'}) — kullanılabilir {bal:.2f} USDT" if ok else
                       "✗ Hesap HEDGE modunda: Binance'te One-way Mode'a geçin")
                self.api_ok = ok
            except Exception as e:
                ok, msg = False, f"✗ Bağlanmadı: {e}"; self.api_ok = False
            self.after(0, lambda: (self.api_lbl.config(text=msg), self._badge(self.lb_api, ok, "Binance: bağlı" if ok else "Binance: yok"),
                                   self.wallet_refresh() if ok else None))
        threading.Thread(target=work, daemon=True).start()

    def wallet_refresh(self):
        if not self.api_ok:
            return

        def work():
            try:
                tr = self._fut(); a = tr.account(); ps = tr.positions(); os_ = tr.open_orders()
            except Exception as e:
                self.after(0, lambda: self.api_lbl.config(text=f"✗ {e}")); return
            self.after(0, lambda: self._wallet_fill(a, ps, os_))
        threading.Thread(target=work, daemon=True).start()

    def _wallet_fill(self, a, ps, os_):
        self.w_eq.config(text=f"{a['margin_balance']:.2f}"); self.w_un.config(text=f"{a['unrealized']:+.2f}", foreground=GREEN if a["unrealized"] >= 0 else RED)
        self.w_mg.config(text=f"{a['used_margin']:.2f}"); self.w_av.config(text=f"{a['available']:.2f}")
        self.tb_pos.fill([(p["symbol"], p["amt"], p["entry"], p["mark"], f"{p['pnl']:+.2f}", p["lev"], p["liq"]) for p in ps], 4)
        self.tb_ord.fill([(o["symbol"], o["type"], o["side"], o.get("price"), o.get("stopPrice"), o.get("origQty")) for o in os_])

    def close_selected(self):
        sel = self.tb_trades_open.selected() if hasattr(self, "tb_trades_open") else None
        if not sel or not self.engine:
            messagebox.showinfo("KutuBot", "İşlemler sekmesinde açık bir işlem seçin (bot çalışıyor olmalı)."); return
        if messagebox.askyesno("Kapat", f"{sel[1]} pozisyonu piyasa fiyatından kapatılsın mı?"):
            threading.Thread(target=lambda: self.engine.close_position(sel[0]), daemon=True).start()

    # ---------- SİNYALLER / İŞLEMLER ----------
    def t_signals(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Sinyaller")
        self.tb_sig = Table(f, ("Zaman", "Coin", "Yön", "Kutu TF", "Formasyon", "Giriş", "Stop", "Durum"), (110, 100, 70, 70, 110, 100, 100, 90), 20)
        self.tb_sig.pack(fill="both", expand=True)

    def t_trades(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="İşlemler")
        ttk.Label(f, text="Açık işlemler").pack(anchor="w")
        self.tb_trades_open = Table(f, ("ID", "Coin", "Yön", "TF", "Giriş", "Stop", "Açılış"), (160, 100, 70, 60, 100, 100, 110), 5)
        self.tb_trades_open.pack(fill="x")
        r = ttk.Frame(f); r.pack(fill="x", pady=4)
        ttk.Label(r, text="Kapanan işlemler").pack(side="left")
        ttk.Button(r, text="CSV'ye aktar", command=lambda: self.export_csv()).pack(side="right")
        self.tb_closed = Table(f, ("Coin", "Yön", "TF", "Formasyon", "Giriş", "Çıkış", "Sebep", "R", "Net USDT", "Kapanış"),
                               (90, 60, 50, 100, 90, 90, 110, 70, 90, 110), 12)
        self.tb_closed.pack(fill="both", expand=True)

    def export_csv(self):
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="kutubot_islemler.csv")
        if p:
            open(p, "w", encoding="utf-8-sig", newline="").write(stats.to_csv(self.store.all_trades()))
            messagebox.showinfo("KutuBot", f"Kaydedildi: {p}")

    # ---------- RAPORLAR ----------
    def t_reports(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Raporlar")
        r = ttk.Frame(f); r.pack(fill="x")
        self.period = tk.StringVar(value="tumu")
        for v, t in (("bugun", "Bugün"), ("7g", "7 gün"), ("30g", "30 gün"), ("tumu", "Tümü")):
            ttk.Radiobutton(r, text=t, value=v, variable=self.period, command=self.refresh_reports).pack(side="left", padx=4)
        ttk.Button(r, text="Geri test…", command=self.backtest_dialog).pack(side="right")
        self.rep_sum = ttk.Label(f, text="", justify="left"); self.rep_sum.pack(anchor="w", pady=6)
        g = ttk.Frame(f); g.pack(fill="both", expand=True)
        self.rep_tabs = {}
        for i, (k, t) in enumerate((("symbol", "Coin"), ("box_tf", "Kutu TF"), ("pattern", "Formasyon"), ("direction", "Yön"))):
            fr = ttk.Frame(g); fr.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            ttk.Label(fr, text=f"{t} kırılımı").pack(anchor="w")
            tb = Table(fr, (t, "İşlem", "Kazanç %", "R", "USDT"), (110, 60, 70, 70, 80), 6); tb.pack(fill="both", expand=True)
            self.rep_tabs[k] = tb
            g.columnconfigure(i % 2, weight=1); g.rowconfigure(i // 2, weight=1)
        ttk.Label(f, text="Günlük sonuçlar").pack(anchor="w")
        self.tb_days = Table(f, ("Gün", "İşlem", "R", "USDT"), (120, 70, 80, 90), 5); self.tb_days.pack(fill="x")

    def refresh_reports(self):
        rows = stats.filter_period(self.store.all_trades(), self.period.get())
        sm = stats.summary(rows)
        self.rep_sum.config(text=(f"İşlem {sm['islem']} | Kazanç %{sm['kazanc_%']} | Toplam {sm['toplam_R']:+.2f}R | Net {sm['net_usdt']:+.2f} USDT | "
                                  f"Profit factor {sm['profit_factor']} | Maks. düşüş {sm['max_dd_R']}R | En uzun kayıp serisi {sm['en_uzun_kayip']} | "
                                  f"Ort. süre {sm['ort_sure_saat']} saat"))
        for k, tb in self.rep_tabs.items():
            tb.fill([(b["anahtar"], b["islem"], b["kazanc_%"], f"{b['toplam_R']:+.2f}", f"{b['net_usdt']:+.2f}") for b in stats.breakdown(rows, k)], 3)
        self.tb_days.fill([(d, n, f"{r:+.2f}", f"{u:+.2f}") for d, n, r, u in reversed(stats.by_period(rows, "gun"))], 2)

    def backtest_dialog(self):
        d = tk.Toplevel(self); d.title("Geri test (spot verisiyle, uzun sürebilir)"); d.configure(bg=BG); d.geometry("620x460")
        e = {}
        for i, (k, v) in enumerate((("Coinler", "BTCUSDT,ETHUSDT,SOLUSDT"), ("Kutu TF", "1d"), ("Başlangıç", "2024-01-01"))):
            ttk.Label(d, text=k).grid(row=i, column=0, padx=6, pady=3, sticky="w")
            e[k] = tk.StringVar(value=v); ttk.Entry(d, textvariable=e[k], width=40).grid(row=i, column=1, sticky="w")
        out = tk.Text(d, bg=PANEL, fg=FG, height=18); out.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        d.rowconfigure(4, weight=1); d.columnconfigure(1, weight=1)

        def say(t):
            self.after(0, lambda: (out.insert("end", t + "\n"), out.see("end")))

        def run():
            from data.binance import BinanceData
            from backtest.engine import run_symbol
            from backtest.report import full_report
            from core.candles import CONFIRM_TF
            try:
                s = Settings(); api = BinanceData(s.data_primary, s.data_fallback)
                tf = e["Kutu TF"].get().strip(); st = int(datetime.strptime(e["Başlangıç"].get(), "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
                en = int(time.time() * 1000)
                btc = api.klines_range("BTCUSDT", "4h", st - 250 * 4 * 3600_000, en); allt = []
                for sym in [x.strip().upper() for x in e["Coinler"].get().split(",") if x.strip()]:
                    try:
                        t = run_symbol(sym, tf, api.klines_range(sym, tf, st, en), api.klines_range(sym, CONFIRM_TF[tf], st, en),
                                       api.klines_range(sym, "4h", st - 60 * 4 * 3600_000, en), btc, s, None, [])
                        say(f"{sym}: {len(t)} işlem"); allt.extend(t)
                    except Exception as ex:
                        say(f"{sym} atlandı: {ex}")
                g = full_report(allt)["genel"]
                say("\nGENEL: " + json.dumps(g, ensure_ascii=False, default=str))
                say("(Geçmiş sonuç geleceği garanti etmez; küçük örneklem yanıltıcıdır.)")
            except Exception as ex:
                say(f"Hata: {ex}")
        ttk.Button(d, text="Çalıştır", command=lambda: threading.Thread(target=run, daemon=True).start()).grid(row=3, column=0, padx=6, pady=4, sticky="w")

    # ---------- AYARLAR ----------
    def t_settings(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Ayarlar")
        cv = tk.Canvas(f, bg=BG, highlightthickness=0); sb = ttk.Scrollbar(f, orient="vertical", command=cv.yview)
        inner = ttk.Frame(cv); inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=inner, anchor="nw"); cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.vars = {}; groups = {}
        for grp, env, lab, typ, ex in SETTINGS:
            if grp not in groups:
                groups[grp] = ttk.LabelFrame(inner, text=grp, padding=8); groups[grp].pack(fill="x", padx=6, pady=4); groups[grp]._r = 0
            g = groups[grp]; r = g._r; g._r += 1
            ttk.Label(g, text=lab, width=38).grid(row=r, column=0, sticky="w")
            cur = getattr(self.s, env.lower())
            if typ == "bool":
                v = tk.BooleanVar(value=bool(cur)); ttk.Checkbutton(g, variable=v).grid(row=r, column=1, sticky="w")
            elif typ == "choice":
                v = tk.StringVar(value=str(cur)); ttk.Combobox(g, textvariable=v, values=ex, state="readonly", width=18).grid(row=r, column=1, sticky="w")
            else:
                v = tk.StringVar(value=str(cur)); ttk.Entry(g, textvariable=v, width=40 if env.startswith("COIN") or env == "BOX_TFS" else 14).grid(row=r, column=1, sticky="w")
            self.vars[env] = (v, typ)
        b = ttk.Frame(inner); b.pack(fill="x", pady=8, padx=6)
        ttk.Button(b, text="Kaydet ve uygula", command=self.save_settings).pack(side="left")
        self.set_lbl = ttk.Label(b, text=""); self.set_lbl.pack(side="left", padx=10)

    def save_settings(self, quiet=False):
        upd = {}
        try:
            for env, (v, typ) in self.vars.items():
                if typ == "bool":
                    upd[env] = "true" if v.get() else "false"
                else:
                    x = v.get().strip()
                    if typ in CONVERT and typ != "str":
                        CONVERT[typ](x)
                    upd[env] = x
            if float(upd["RISK_PCT_PER_TRADE"]) > 0.02:
                upd["RISK_PCT_PER_TRADE"] = "0.02"; self.vars["RISK_PCT_PER_TRADE"][0].set("0.02")
        except ValueError:
            self.set_lbl.config(text="✗ Sayı alanlarında hata var", foreground=RED); return False
        m = self.mode.get()
        upd.update({"SIGNAL_ONLY": "true" if m == "sinyal" else "false", "LIVE_TRADING": "true" if m == "gercek" else "false",
                    "BINANCE_API_KEY": self.key.get().strip(), "BINANCE_API_SECRET": self.sec.get().strip(),
                    "BINANCE_TESTNET": "true" if self.testnet.get() else "false",
                    "TELEGRAM_TOKEN": self.tok.get().strip(), "TELEGRAM_CHAT_ID": self.chat.get().strip(),
                    "TG_ROUTES": self.routes_json()})
        tgsetup.save_env(ENV_PATH, upd)
        self.s = Settings()
        if self.engine and self.engine.running:
            self.engine.apply_settings(self.s)
        self.set_lbl.config(text="" if quiet else "✓ Kaydedildi ve uygulandı", foreground=GREEN)
        return True

    # ---------- TELEGRAM ----------
    def t_tg(self, nb):
        f = ttk.Frame(nb, padding=12); nb.add(f, text="Telegram")
        ttk.Label(f, text="Bot token (@BotFather > /newbot):").grid(row=0, column=0, sticky="w")
        self.tok = tk.StringVar(value=self.s.telegram_token)
        self.e_tok = ttk.Entry(f, textvariable=self.tok, show="•", width=60); self.e_tok.grid(row=1, column=0, sticky="we")
        ttk.Label(f, text="Alıcı chat id'leri (virgülle; siz + arkadaşınız):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.chat = tk.StringVar(value=self.s.telegram_chat_id); ttk.Entry(f, textvariable=self.chat, width=60).grid(row=3, column=0, sticky="we")
        ttk.Button(f, text="Bağlan / Alıcıları bul", command=self.tg_connect).grid(row=4, column=0, sticky="w", pady=6)
        self.tg_lbl = ttk.Label(f, text="Kontrol edilmedi"); self.tg_lbl.grid(row=5, column=0, sticky="w")
        self.tg_hint = ttk.Label(f, text="", wraplength=700, foreground=MUTED); self.tg_hint.grid(row=6, column=0, sticky="w")
        g = ttk.LabelFrame(f, text="Alıcı başına mesaj türleri (işaretli olanlar gider)", padding=8); g.grid(row=7, column=0, sticky="we", pady=8)
        self.route_box = g; self.route_vars = {}
        try:
            self._routes0 = json.loads(self.s.tg_routes) if self.s.tg_routes else {}
        except Exception:
            self._routes0 = {}
        ttk.Button(f, text="Test mesajı gönder", command=self.tg_test).grid(row=8, column=0, sticky="w")
        ttk.Label(f, wraplength=700, foreground=MUTED, text=(
            "Arkadaşınız botu açıp Start'a basar, sonra 'Bağlan / Alıcıları bul'a basın. Bot çalışırken Telegram'dan "
            "/durum /pozisyonlar /rapor /dur /baslat /yardim komutları (sadece alıcı listesindekiler) kullanılabilir.")).grid(row=9, column=0, sticky="w", pady=8)
        f.columnconfigure(0, weight=1)
        self._draw_routes()

    KINDS = (("sinyal", "Sinyal"), ("islem", "İşlem"), ("hata", "Hata"), ("ozet", "Özet"), ("sistem", "Sistem"))

    def _draw_routes(self):
        for w in self.route_box.winfo_children():
            w.destroy()
        ids = [c.strip() for c in self.chat.get().split(",") if c.strip()]
        for i, cid in enumerate(ids):
            ttk.Label(self.route_box, text=cid, width=16).grid(row=i, column=0)
            allowed = self._routes0.get(cid) or self.route_vars_get(cid)
            for j, (k, t) in enumerate(self.KINDS):
                v = self.route_vars.setdefault((cid, k), tk.BooleanVar())
                v.set(k in allowed if allowed else True)
                ttk.Checkbutton(self.route_box, text=t, variable=v).grid(row=i, column=j + 1)

    def route_vars_get(self, cid):
        return [k for (c, k), v in self.route_vars.items() if c == cid and v.get()]

    def routes_json(self):
        out = {}
        ids = {c for c, _ in self.route_vars}
        for cid in ids:
            sel = [k for k, _ in self.KINDS if self.route_vars[(cid, k)].get()]
            if len(sel) != len(self.KINDS):
                out[cid] = sel
        return json.dumps(out) if out else ""

    def tg_connect(self, auto=False):
        tok = self.tok.get().strip()
        if not tok:
            self.tg_lbl.config(text="✗ Token boş"); self._badge(self.lb_tg, False, "Telegram: yok"); return
        self.tg_lbl.config(text="… bağlanılıyor")
        threading.Thread(target=self._tg_worker, args=(tok, auto), daemon=True).start()

    def _tg_worker(self, tok, auto):
        try:
            me = tgsetup.get_me(tok)
        except Exception as e:
            self.after(0, self._tg_set, False, f"Bağlanmadı: {e}", "Token'ı ve interneti kontrol edin."); return
        name = "@" + (me.get("username") or "bot")
        ids = [c.strip() for c in self.chat.get().replace(";", ",").split(",") if c.strip()]
        names = {}
        try:
            for cid, nm in tgsetup.find_chat_ids(tok):
                names[cid] = nm
                if cid not in ids:
                    ids.append(cid)
        except Exception:
            pass
        if not ids:
            self.after(0, self._tg_set, False, f"Bot bulundu ({name}), alıcı yok", f"{name} botuna girip Start'a basın, tekrar Bağlan'a basın."); return
        failed = []
        if not auto:
            for cid in ids:
                try:
                    tgsetup.send_test(tok, cid)
                except Exception as e:
                    failed.append(f"{cid} ({e})")
        good = [i for i in ids if not any(x.startswith(i) for x in failed)]
        if not good:
            self.after(0, self._tg_set, False, "Mesaj gönderilemedi", "; ".join(failed)); return
        tgsetup.save_env(ENV_PATH, {"TELEGRAM_ENABLED": "true", "TELEGRAM_TOKEN": tok, "TELEGRAM_CHAT_ID": ",".join(good)})
        label = ", ".join(f"{c}{(' ('+names[c]+')') if names.get(c) else ''}" for c in good)
        self.after(0, lambda: (self.chat.set(",".join(good)), self._draw_routes(), self.set_s()))
        self.after(0, self._tg_set, True, f"Bağlandı: {name} → {label}", (f"Gönderilemeyen: {'; '.join(failed)}" if failed else ""))

    def set_s(self):
        self.s = Settings()
        self.cmds.start()

    def _tg_set(self, ok, text, hint=""):
        self.tg_ok = ok
        self.tg_lbl.config(text=("✓ " if ok else "✗ ") + text, foreground=GREEN if ok else RED); self.tg_hint.config(text=hint)
        self._badge(self.lb_tg, ok, "Telegram: bağlı" if ok else "Telegram: yok")

    def tg_test(self):
        from live import notifier
        self.save_settings(quiet=True)
        notifier._send(self.s, "✅ KutuBot test mesajı", "sistem")

    # ---------- KAYITLAR ----------
    def t_logs(self, nb):
        f = ttk.Frame(nb, padding=8); nb.add(f, text="Kayıtlar")
        r = ttk.Frame(f); r.pack(fill="x")
        self.lvl = tk.StringVar(value="hepsi"); ttk.Combobox(r, textvariable=self.lvl, values=["hepsi", "BILGI", "UYARI", "HATA"], state="readonly", width=8).pack(side="left")
        self.q = tk.StringVar(); ttk.Entry(r, textvariable=self.q, width=24).pack(side="left", padx=6)
        ttk.Label(r, text=f"Dosya: {logsetup.LOG_PATH}", foreground=MUTED).pack(side="right")
        self.log = tk.Text(f, bg=PANEL, fg=FG, state="disabled"); self.log.pack(fill="both", expand=True, pady=6)
        for t, c in (("HATA", RED), ("UYARI", AMBER), ("BILGI", MUTED)):
            self.log.tag_configure(t, foreground=c)

    # ---------- bot kontrolü ----------
    def toggle(self):
        if self.engine and self.engine.running:
            self.stop_bot()
        else:
            self.start_bot()

    def start_bot(self):
        if self.engine and self.engine.running:
            return
        if not self.tg_ok:
            messagebox.showwarning("KutuBot", "Önce Telegram sekmesinde bağlanın."); return
        if not self.save_settings(quiet=True):
            messagebox.showwarning("KutuBot", "Ayarlar sekmesindeki hataları düzeltin."); return
        if self.mode.get() == "gercek":
            if not self.api_ok:
                messagebox.showwarning("KutuBot", "Önce Cüzdan sekmesinde API testi başarılı olmalı."); return
            where = "TESTNET (sahte para)" if self.testnet.get() else "CANLI HESAP (GERÇEK PARA)"
            if not messagebox.askyesno("Gerçek işlem", f"Bot {where} üzerinde emir verecek.\nDevam edilsin mi?"):
                return
        self.engine = Engine(self.s); self.engine.start(); self.btn.config(text="■ Botu durdur")

    def stop_bot(self):
        if self.engine:
            self.engine.stop()
        self.btn.config(text="▶ Botu başlat")

    def kill(self):
        if not self.engine:
            messagebox.showinfo("KutuBot", "Bot çalışmıyor."); return
        if messagebox.askyesno("ACİL DURDUR", "Bot durdurulacak, bekleyen emirler iptal edilecek ve açık pozisyonlar KAPATILACAK. Emin misiniz?"):
            threading.Thread(target=lambda: self.after(0, lambda: messagebox.showinfo("KutuBot", self.engine.kill_switch(True))), daemon=True).start()
            self.btn.config(text="▶ Botu başlat")

    def _close(self):
        if self.engine and self.engine.running and not messagebox.askyesno("KutuBot", "Bot çalışıyor. Kapatılsın mı?"):
            return
        self.cmds.stop()
        if self.engine:
            self.engine.stop()
        self.destroy()

    # ---------- yenileme ----------
    def refresh_all(self):
        rows = self.store.all_trades()
        sm = self._sum = stats.summary(rows)
        self.c_net.config(text=f"{sm['net_usdt']:+.2f}", foreground=GREEN if sm["net_usdt"] >= 0 else RED)
        self.c_r.config(text=f"{sm['toplam_R']:+.2f}", foreground=GREEN if sm["toplam_R"] >= 0 else RED)
        self.c_wr.config(text=f"%{sm['kazanc_%']} ({sm['islem']})"); self.c_dd.config(text=f"{sm['max_dd_R']}")
        self.c_bal.config(text=f"{self.s.start_balance + sm['net_usdt']:.0f}" if not self.s.live_trading else "borsa")
        self.draw_chart()
        self.tb_trades_open.fill([(t["setup_id"], t["symbol"], t["direction"], t["box_tf"], t["entry"], t["stop"], fmt_t(t["opened_at"])) for t in self.store.open_trades()])
        self.tb_closed.fill([(t["symbol"], t["direction"], t["box_tf"], t["pattern"], t["entry"], t["exit_price"], t["exit_reason"],
                              f"{t['r_result']:+.2f}" if t["r_result"] is not None else "-",
                              f"{t['net_usdt']:+.2f}" if t.get("net_usdt") is not None else "-", fmt_t(t["closed_at"]))
                             for t in rows if t["status"] == "kapali"][:300], 7)
        sg = self.store.signals(300)
        self.tb_sig.fill([(fmt_t(o["created_at"]), o["symbol"], o["direction"], o["box_tf"], o.get("pattern") or "-", o["entry"], o["stop"], o["status"]) for o in sg])
        if sg and self.last_sig is not None and sg[0]["setup_id"] != self.last_sig:
            self.bell()
        self.last_sig = sg[0]["setup_id"] if sg else ""
        self.refresh_reports()

    def refresh_logs(self):
        lv, q = self.lvl.get(), self.q.get().lower()
        try:
            rows = self.store.q("SELECT ts,level,msg FROM logs ORDER BY ts DESC LIMIT 300")
        except Exception:
            return
        self.log.config(state="normal"); self.log.delete("1.0", "end")
        for r in rows:
            if (lv == "hepsi" or r["level"] == lv) and q in r["msg"].lower():
                self.log.insert("end", f"{fmt_t(r['ts'])} [{r['level']}] {r['msg']}\n", r["level"])
        self.log.config(state="disabled")

    def tick(self):
        try:
            e = self.engine
            if e:
                self.st_lbl.config(text=f"Durum: {e.status} {e.progress}" + (f" | son hata: {e.last_error}" if e.last_error else ""))
                self._badge(self.lb_data, not e.last_error, "Veri: " + ("hata" if e.last_error else "ok"))
                if e.last_scan:                               # last_scan milisaniye
                    ls = e.last_scan / 1000
                    nxt = ls + self.s.scan_interval_min * 60
                    self.lb_scan.config(text=f"Son tarama {datetime.fromtimestamp(ls).strftime('%H:%M:%S')} | sonraki {datetime.fromtimestamp(nxt).strftime('%H:%M:%S')}")
            self.refresh_all(); self.refresh_logs()
            if self.api_ok and int(time.time()) % 10 < 2:
                self.wallet_refresh()
        except Exception as ex:
            logsetup.logging.getLogger("kutubot").error(f"tick: {ex}")
        finally:
            self.after(3000, self.tick)                       # hata olsa da dongu SURSUN


def main():
    App().mainloop()
