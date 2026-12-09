"""Windows masaustu paneli (tkinter, exe'ye gomulur). Tamami Turkce."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from config import settings, ENV_PATH
from live.scanner import get_engine

REFRESH_MS = 5000


def _fmt(ts):
    return datetime.fromtimestamp(ts / 1000).strftime("%d.%m %H:%M") if ts else "-"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KutuBot v2 — Kural Tabanli Sinyal ve Kagit Islem Botu")
        self.geometry("1080x640")
        self.eng = get_engine(settings)
        self._build()
        self.after(500, self.refresh)

    def _build(self):
        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        self.lbl = ttk.Label(top, text="Durum: durdu", font=("Segoe UI", 11, "bold"))
        self.lbl.pack(side="left")
        ttk.Button(top, text="▶ Baslat", command=self.start).pack(side="right", padx=4)
        ttk.Button(top, text="■ Durdur", command=self.stop).pack(side="right", padx=4)

        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=6)
        self.t_open = self._tree(nb, "Acik Islemler",
                                 ["Coin", "Yon", "Kutu", "Giris", "Stop", "Miktar", "Acilis"])
        self.t_pend = self._tree(nb, "Bekleyen Emirler",
                                 ["Coin", "Yon", "Kutu", "Giris", "Stop", "Son Gecerlilik"])
        self.t_closed = self._tree(nb, "Kapali Islemler",
                                   ["Coin", "Yon", "Kutu", "Sonuc R", "Neden", "Kapanis"])

        f = ttk.Frame(nb); nb.add(f, text="Istatistik")
        self.stats = tk.Text(f, font=("Consolas", 10)); self.stats.pack(fill="both", expand=True)

        g = ttk.Frame(nb); nb.add(g, text="Ayarlar")
        bar = ttk.Frame(g); bar.pack(fill="x")
        ttk.Label(bar, text=f"Dosya: {ENV_PATH}").pack(side="left", padx=6)
        ttk.Button(bar, text="Kaydet", command=self.save_env).pack(side="right", padx=6)
        self.env = tk.Text(g, font=("Consolas", 10)); self.env.pack(fill="both", expand=True)
        try:
            self.env.insert("1.0", ENV_PATH.read_text(encoding="utf-8"))
        except Exception:
            self.env.insert("1.0", "# .env bulunamadi")

        l = ttk.Frame(nb); nb.add(l, text="Kayitlar")
        self.logs = tk.Text(l, font=("Consolas", 9)); self.logs.pack(fill="both", expand=True)

    def _tree(self, nb, title, cols):
        f = ttk.Frame(nb); nb.add(f, text=title)
        tv = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tv.heading(c, text=c); tv.column(c, width=120, anchor="center")
        tv.pack(fill="both", expand=True)
        return tv

    def start(self):
        self.eng.start(); messagebox.showinfo("KutuBot", "Bot baslatildi.")

    def stop(self):
        self.eng.stop(); messagebox.showinfo("KutuBot", "Bot durduruldu.")

    def save_env(self):
        ENV_PATH.write_text(self.env.get("1.0", "end"), encoding="utf-8")
        messagebox.showinfo("KutuBot", "Ayarlar kaydedildi. Degisiklik icin botu yeniden baslatin.")

    def refresh(self):
        e = self.eng
        self.lbl.config(text=f"Durum: {e.status} | Bakiye: {e.balance:,.0f} | "
                             f"Son tarama: {_fmt(e.last_scan)} | Veri: {e.api.mode}")
        for tv in (self.t_open, self.t_pend, self.t_closed):
            tv.delete(*tv.get_children())
        for t in e.store.open_trades():
            self.t_open.insert("", "end", values=(t["symbol"], t["direction"], t["box_tf"],
                                                  f"{t['entry']:.6g}", f"{t['stop']:.6g}",
                                                  f"{t['qty']:.4g}", _fmt(t["opened_at"])))
        for o in e.store.pending():
            self.t_pend.insert("", "end", values=(o["symbol"], o["direction"], o["box_tf"],
                                                  f"{o['entry']:.6g}", f"{o['stop']:.6g}",
                                                  _fmt(o["expires_at"])))
        for t in e.store.closed_trades(100):
            self.t_closed.insert("", "end", values=(t["symbol"], t["direction"], t["box_tf"],
                                                    f"{(t['r_result'] or 0):+.2f}",
                                                    t["exit_reason"], _fmt(t["closed_at"])))
        rep = e.stats_dict()
        self.stats.delete("1.0", "end")
        for sec, data in rep.items():
            self.stats.insert("end", f"=== {sec.upper()} ===\n")
            if "islem" in data:
                for k, v in data.items():
                    self.stats.insert("end", f"  {k}: {v}\n")
            else:
                for k, st in data.items():
                    self.stats.insert("end", f"  {k}: {st}\n")
            self.stats.insert("end", "\n")
        self.logs.delete("1.0", "end")
        for r in e.store.q("SELECT * FROM logs ORDER BY ts DESC LIMIT 200"):
            self.logs.insert("end", f"{_fmt(r['ts'])} [{r['level']}] {r['msg']}\n")
        self.after(REFRESH_MS, self.refresh)


def main():
    App().mainloop()
