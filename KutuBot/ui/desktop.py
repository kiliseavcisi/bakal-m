"""KutuBot penceresi: Telegram, islem modu (sinyal / sanal / gercek), ayarlar, durum."""
from __future__ import annotations
import threading, tkinter as tk
from tkinter import ttk, messagebox
from config import Settings, ENV_PATH
from live import tgsetup
from live.scanner import Engine
from live.trader import Futures


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KutuBot – Dürbün / At nalı Sinyal Botu")
        self.geometry("620x560"); self.resizable(False, False)
        self.s = Settings(); self.engine = None
        self.tg_ok = False; self.api_ok = False
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=8)
        self._tab_tg(nb); self._tab_trade(nb); self._tab_set(nb); self._tab_status(nb)
        self.after(2000, self.tick)
        if self.tok.get():
            self.tg_connect(auto=True)

    # ============ Telegram ============
    def _tab_tg(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="1) Telegram")
        ttk.Label(f, text="Bot token (@BotFather > /newbot):").grid(row=0, column=0, sticky="w")
        self.tok = tk.StringVar(value=self.s.telegram_token)
        ttk.Entry(f, textvariable=self.tok, show="•", width=50).grid(row=1, column=0, columnspan=2, sticky="we")
        ttk.Label(f, text="Alıcı chat id'leri (virgülle; siz + arkadaşınız):").grid(row=2, column=0, sticky="w", pady=(10, 0))
        self.chat = tk.StringVar(value=self.s.telegram_chat_id)
        ttk.Entry(f, textvariable=self.chat, width=50).grid(row=3, column=0, columnspan=2, sticky="we")
        ttk.Button(f, text="Bağlan / Alıcıları bul", command=self.tg_connect).grid(row=4, column=0, sticky="w", pady=8)
        self.tg_lbl = tk.Label(f, text="● Kontrol edilmedi", fg="#888", anchor="w")
        self.tg_lbl.grid(row=5, column=0, columnspan=2, sticky="we")
        self.tg_hint = ttk.Label(f, text="", wraplength=560, foreground="#555")
        self.tg_hint.grid(row=6, column=0, columnspan=2, sticky="w", pady=6)
        ttk.Label(f, wraplength=560, foreground="#555", text=(
            "Arkadaşınızın mesajları görmesi için: arkadaşınız botu Telegram'da açıp Start'a basar, "
            "sonra siz 'Bağlan / Alıcıları bul'a basın. Onun chat id'si listeye eklenir ve "
            "sinyal/işlem mesajları ikinize de gider. (Bir grup da kullanabilirsiniz: botu gruba ekleyin, "
            "grupta bir mesaj yazın, sonra Bağlan'a basın.)")).grid(row=7, column=0, columnspan=2, sticky="w")
        f.columnconfigure(0, weight=1)

    def _tg_set(self, ok, text, hint=""):
        self.tg_ok = ok
        self.tg_lbl.config(text=("✓ " if ok else "✗ ") + text, fg="#1a7f37" if ok else "#cf222e")
        self.tg_hint.config(text=hint)

    def tg_connect(self, auto=False):
        tok = self.tok.get().strip()
        if not tok:
            self._tg_set(False, "Bağlanmadı: token boş", "@BotFather'dan token alın."); return
        self.tg_lbl.config(text="… bağlanılıyor", fg="#888")
        threading.Thread(target=self._tg_worker, args=(tok, auto), daemon=True).start()

    def _tg_worker(self, tok, auto):
        try:
            me = tgsetup.get_me(tok)
        except Exception as e:
            self.after(0, self._tg_set, False, f"Bağlanmadı: {e}", "Token'ı ve internet bağlantısını kontrol edin."); return
        name = "@" + (me.get("username") or "bot")
        ids = [c.strip() for c in self.chat.get().replace(";", ",").split(",") if c.strip()]
        try:
            for cid, _ in tgsetup.find_chat_ids(tok):
                if cid not in ids:
                    ids.append(cid)
        except Exception:
            pass
        if not ids:
            self.after(0, self._tg_set, False, f"Bot bulundu ({name}), alıcı yok",
                       f"Telegram'da {name} botuna girip Start'a basın, sonra tekrar Bağlan'a basın."); return
        failed = []
        if not auto:
            for cid in ids:
                try:
                    tgsetup.send_test(tok, cid)
                except Exception as e:
                    failed.append(f"{cid} ({e})")
        good = [i for i in ids if not any(x.startswith(i) for x in failed)]
        if not good:
            self.after(0, self._tg_set, False, "Bağlanmadı: mesaj gönderilemedi",
                       "; ".join(failed) + " — bota Start'a basmayı unutmayın."); return
        self.after(0, self.chat.set, ",".join(good))
        tgsetup.save_env(ENV_PATH, {"TELEGRAM_ENABLED": "true", "TELEGRAM_TOKEN": tok,
                                    "TELEGRAM_CHAT_ID": ",".join(good)})
        self.after(0, self._tg_set, True, f"Bağlandı: {name} → {len(good)} alıcı ({','.join(good)})",
                   ("Test mesajı gönderildi. " if not auto else "") +
                   (f"Gönderilemeyen: {'; '.join(failed)}" if failed else ""))

    # ============ İşlem ============
    def _tab_trade(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="2) İşlem")
        ttk.Label(f, text="Çalışma modu", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        cur = "sinyal" if self.s.signal_only else ("gercek" if self.s.live_trading else "sanal")
        self.mode = tk.StringVar(value=cur)
        for i, (v, txt) in enumerate((("sinyal", "Sadece Telegram sinyali (işlem yok)"),
                                      ("sanal", "Sanal işlem (kâğıt üstünde, Telegram bildirimli)"),
                                      ("gercek", "GERÇEK işlem (Binance Futures)"))):
            ttk.Radiobutton(f, text=txt, value=v, variable=self.mode).grid(row=1 + i, column=0, sticky="w")
        ttk.Separator(f).grid(row=4, column=0, columnspan=2, sticky="we", pady=10)
        ttk.Label(f, text="Binance API (sadece 'Futures' izni; para çekme izni VERMEYİN)",
                  font=("Segoe UI", 10, "bold")).grid(row=5, column=0, columnspan=2, sticky="w")
        ttk.Label(f, text="API key:").grid(row=6, column=0, sticky="w")
        self.key = tk.StringVar(value=self.s.binance_api_key)
        ttk.Entry(f, textvariable=self.key, width=52, show="•").grid(row=7, column=0, columnspan=2, sticky="we")
        ttk.Label(f, text="API secret:").grid(row=8, column=0, sticky="w")
        self.sec = tk.StringVar(value=self.s.binance_api_secret)
        ttk.Entry(f, textvariable=self.sec, width=52, show="•").grid(row=9, column=0, columnspan=2, sticky="we")
        self.testnet = tk.BooleanVar(value=self.s.binance_testnet)
        ttk.Checkbutton(f, text="Testnet (deneme hesabı, sahte para) — önce bununla deneyin",
                        variable=self.testnet).grid(row=10, column=0, columnspan=2, sticky="w", pady=6)
        ttk.Button(f, text="API'yi test et", command=self.api_test).grid(row=11, column=0, sticky="w")
        self.api_lbl = tk.Label(f, text="● Kontrol edilmedi", fg="#888", anchor="w")
        self.api_lbl.grid(row=12, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Label(f, wraplength=560, foreground="#a15c00", text=(
            "Uyarı: Gerçek işlem para kaybettirebilir. Kod borsa üzerinde henüz canlı denenmedi; "
            "mutlaka Testnet'te günlerce izleyin. İşlem başına risk en fazla %2'ye sınırlıdır.")
                  ).grid(row=13, column=0, columnspan=2, sticky="w", pady=6)
        f.columnconfigure(0, weight=1)

    def api_test(self):
        key, sec, tn = self.key.get().strip(), self.sec.get().strip(), self.testnet.get()
        if not (key and sec):
            self.api_lbl.config(text="✗ API key/secret boş", fg="#cf222e"); return
        self.api_lbl.config(text="… test ediliyor", fg="#888")

        def work():
            try:
                bal = Futures(key, sec, tn).check()
                self.api_ok = True
                self.after(0, lambda: self.api_lbl.config(
                    text=f"✓ Bağlandı ({'TESTNET' if tn else 'CANLI'}) — kullanılabilir bakiye: {bal:.2f} USDT", fg="#1a7f37"))
            except Exception as e:
                self.api_ok = False
                self.after(0, lambda: self.api_lbl.config(text=f"✗ Bağlanmadı: {e}", fg="#cf222e"))
        threading.Thread(target=work, daemon=True).start()

    # ============ Ayarlar ============
    def _tab_set(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="3) Ayarlar")
        s = self.s
        rows = [("Kutu zaman dilimleri (15m,1h,4h,1d,1w)", "box_tfs", s.box_tfs, "BOX_TFS"),
                ("Taranacak coin sayısı", "universe", s.universe_size, "UNIVERSE_SIZE"),
                ("Tarama aralığı (dakika)", "interval", s.scan_interval_min, "SCAN_INTERVAL_MIN"),
                ("İşlem başı risk (0.01 = %1, en çok 0.02)", "risk", s.risk_pct_per_trade, "RISK_PCT_PER_TRADE"),
                ("Aynı anda en çok açık işlem", "maxopen", s.max_open_trades, "MAX_OPEN_TRADES"),
                ("Giriş Fib seviyesi", "fib", s.fib_entry, "FIB_ENTRY"),
                ("Hacim çarpanı (CHoCH hacmi ortalamanın kaç katı)", "vol", s.volume_mult, "VOLUME_MULT"),
                ("Test modu (middle = orta mum gövdesi, box = kutu)", "test", s.test_mode, "TEST_MODE"),
                ("Günlük zarar freni (R)", "dlr", s.daily_loss_stop_r, "DAILY_LOSS_STOP_R")]
        self.vars = {}
        for i, (lab, k, v, env) in enumerate(rows):
            ttk.Label(f, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            self.vars[k] = (tk.StringVar(value=str(v)), env)
            ttk.Entry(f, textvariable=self.vars[k][0], width=18).grid(row=i, column=1, sticky="e")
        ttk.Button(f, text="Ayarları kaydet", command=self.save_settings).grid(
            row=len(rows), column=0, sticky="w", pady=12)
        self.set_lbl = ttk.Label(f, text=""); self.set_lbl.grid(row=len(rows), column=1, sticky="w")
        f.columnconfigure(0, weight=1)

    def save_settings(self, quiet=False):
        upd = {env: var.get().strip() for var, env in self.vars.values()}
        try:
            if float(upd["RISK_PCT_PER_TRADE"]) > 0.02:
                upd["RISK_PCT_PER_TRADE"] = "0.02"; self.vars["risk"][0].set("0.02")
            float(upd["FIB_ENTRY"]); float(upd["VOLUME_MULT"]); int(upd["UNIVERSE_SIZE"])
            int(upd["SCAN_INTERVAL_MIN"]); int(upd["MAX_OPEN_TRADES"]); float(upd["DAILY_LOSS_STOP_R"])
        except ValueError:
            self.set_lbl.config(text="✗ Sayı alanlarında hata var", foreground="#cf222e"); return False
        m = self.mode.get()
        upd.update({"SIGNAL_ONLY": "true" if m == "sinyal" else "false",
                    "LIVE_TRADING": "true" if m == "gercek" else "false",
                    "BINANCE_API_KEY": self.key.get().strip(), "BINANCE_API_SECRET": self.sec.get().strip(),
                    "BINANCE_TESTNET": "true" if self.testnet.get() else "false"})
        tgsetup.save_env(ENV_PATH, upd)
        self.set_lbl.config(text="✓ Kaydedildi" if not quiet else "", foreground="#1a7f37")
        return True

    # ============ Durum ============
    def _tab_status(self, nb):
        f = ttk.Frame(nb, padding=14); nb.add(f, text="4) Çalıştır")
        self.btn = ttk.Button(f, text="▶ Botu başlat", command=self.toggle)
        self.btn.pack(fill="x", pady=6)
        self.status = ttk.Label(f, text="Bot durdu.", wraplength=560); self.status.pack(anchor="w")
        self.log = tk.Text(f, height=20, width=74, state="disabled", bg="#f6f8fa")
        self.log.pack(pady=8)

    def toggle(self):
        if self.engine and self.engine.running:
            self.engine.stop(); self.btn.config(text="▶ Botu başlat"); return
        if not self.tg_ok:
            messagebox.showwarning("KutuBot", "Önce 1) Telegram sekmesinde bağlanın."); return
        if not self.save_settings(quiet=True):
            messagebox.showwarning("KutuBot", "3) Ayarlar sekmesindeki hataları düzeltin."); return
        m = self.mode.get()
        if m == "gercek":
            if not self.api_ok:
                messagebox.showwarning("KutuBot", "Önce 2) İşlem sekmesinde 'API'yi test et' başarılı olmalı."); return
            where = "TESTNET (sahte para)" if self.testnet.get() else "CANLI HESAP (GERÇEK PARA)"
            if not messagebox.askyesno("Gerçek işlem", f"Bot {where} üzerinde emir verecek.\nDevam edilsin mi?"):
                return
        self.s = Settings(); self.engine = Engine(self.s); self.engine.start()
        self.btn.config(text="■ Botu durdur")

    def tick(self):
        e = self.engine
        if e:
            self.status.config(text=f"Durum: {e.status} {e.progress}" +
                               (f" | son hata: {e.last_error}" if e.last_error else ""))
            try:
                rows = e.store.q("SELECT ts,level,msg FROM logs ORDER BY ts DESC LIMIT 18")
                self.log.config(state="normal"); self.log.delete("1.0", "end")
                for r in rows:
                    self.log.insert("end", f"[{r['level']}] {r['msg']}\n")
                self.log.config(state="disabled")
            except Exception:
                pass
        self.after(2000, self.tick)


def main():
    App().mainloop()
