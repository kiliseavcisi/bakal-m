"""KutuBot penceresi: Telegram'a baglan (chat id otomatik), botu baslat/durdur."""
from __future__ import annotations
import threading, tkinter as tk
from tkinter import ttk
from config import Settings, ENV_PATH
from live import tgsetup
from live.scanner import Engine


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KutuBot – Telegram Sinyal Botu")
        self.geometry("560x430"); self.resizable(False, False)
        self.s = Settings(); self.engine = None; self.connected = False
        f = ttk.Frame(self, padding=14); f.pack(fill="both", expand=True)

        ttk.Label(f, text="1) Telegram bağlantısı", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="Bot token (@BotFather):").grid(row=1, column=0, sticky="w", pady=4)
        self.token = tk.StringVar(value=self.s.telegram_token)
        ttk.Entry(f, textvariable=self.token, show="•", width=42).grid(row=1, column=1, columnspan=2, sticky="we")
        ttk.Label(f, text="Chat id (otomatik bulunur):").grid(row=2, column=0, sticky="w", pady=4)
        self.chat = tk.StringVar(value=self.s.telegram_chat_id)
        ttk.Entry(f, textvariable=self.chat, width=28).grid(row=2, column=1, sticky="w")
        ttk.Button(f, text="Bağlan", command=self.connect).grid(row=2, column=2, sticky="e")
        self.conn_lbl = tk.Label(f, text="● Bağlantı kontrol edilmedi", fg="#888", anchor="w")
        self.conn_lbl.grid(row=3, column=0, columnspan=3, sticky="we")
        self.hint = ttk.Label(f, text="", wraplength=520, foreground="#555")
        self.hint.grid(row=4, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(f, text="2) Tarama", font=("Segoe UI", 11, "bold")).grid(
            row=5, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="Kutu zaman dilimleri:").grid(row=6, column=0, sticky="w", pady=4)
        self.tfs = tk.StringVar(value=self.s.box_tfs)
        ttk.Entry(f, textvariable=self.tfs, width=28).grid(row=6, column=1, sticky="w")
        ttk.Label(f, text="örn: 1h,4h,1d").grid(row=6, column=2, sticky="w")
        self.btn = ttk.Button(f, text="▶ Botu başlat", command=self.toggle)
        self.btn.grid(row=7, column=0, columnspan=3, sticky="we", pady=8)
        self.status = ttk.Label(f, text="Bot durdu.")
        self.status.grid(row=8, column=0, columnspan=3, sticky="w")
        self.log = tk.Text(f, height=9, width=70, state="disabled", bg="#f6f8fa")
        self.log.grid(row=9, column=0, columnspan=3, pady=(8, 0))
        f.columnconfigure(1, weight=1)
        self.after(2000, self.tick)
        if self.token.get():
            self.connect(auto=True)

    # ---- Telegram ----
    def _set_conn(self, ok, text, hint=""):
        self.connected = ok
        self.conn_lbl.config(text=("✓ " if ok else "✗ ") + text, fg="#1a7f37" if ok else "#cf222e")
        self.hint.config(text=hint)

    def connect(self, auto=False):
        tok = self.token.get().strip()
        if not tok:
            self._set_conn(False, "Bağlanmadı: token boş", "@BotFather'dan /newbot ile token alın."); return
        self.conn_lbl.config(text="… bağlanılıyor", fg="#888")
        threading.Thread(target=self._connect_worker, args=(tok, auto), daemon=True).start()

    def _connect_worker(self, tok, auto):
        try:
            me = tgsetup.get_me(tok)
        except Exception as e:
            self.after(0, self._set_conn, False, f"Bağlanmadı: {e}", "Token'ı kontrol edin; internet var mı?"); return
        name = "@" + (me.get("username") or "bot")
        chat = self.chat.get().strip()
        if not chat:
            try:
                found = tgsetup.find_chat_id(tok)
            except Exception as e:
                found = None
            if not found:
                self.after(0, self._set_conn, False, f"Bot bulundu ({name}) ama chat id yok",
                           f"Telegram'da {name} botuna girip Start'a basın (veya mesaj yazın), sonra tekrar Bağlan'a basın.")
                return
            chat = found[0]; self.after(0, self.chat.set, chat)
        try:
            if not auto:
                tgsetup.send_test(tok, chat)
        except Exception as e:
            self.after(0, self._set_conn, False, f"Bağlanmadı: mesaj gönderilemedi ({e})",
                       "Chat id yanlış olabilir ya da bota Start'a basmadınız."); return
        tgsetup.save_env(ENV_PATH, {"TELEGRAM_ENABLED": "true", "TELEGRAM_TOKEN": tok,
                                    "TELEGRAM_CHAT_ID": chat})
        self.after(0, self._set_conn, True, f"Bağlandı: {name} → chat {chat}",
                   "" if auto else "Test mesajı gönderildi, Telegram'ı kontrol edin.")

    # ---- bot ----
    def toggle(self):
        if self.engine and self.engine.running:
            self.engine.stop(); self.btn.config(text="▶ Botu başlat"); return
        if not self.connected:
            self.hint.config(text="Önce Telegram'a bağlanın (Bağlan düğmesi)."); return
        tgsetup.save_env(ENV_PATH, {"BOX_TFS": self.tfs.get().strip() or "1h,4h,1d",
                                    "SIGNAL_ONLY": "true"})
        self.s = Settings(); self.engine = Engine(self.s); self.engine.start()
        self.btn.config(text="■ Botu durdur")

    def tick(self):
        e = self.engine
        if e:
            self.status.config(text=f"Durum: {e.status} {e.progress}" + (f" | son hata: {e.last_error}" if e.last_error else ""))
            try:
                rows = e.store.q("SELECT ts,level,msg FROM logs ORDER BY ts DESC LIMIT 8")
                self.log.config(state="normal"); self.log.delete("1.0", "end")
                for r in rows:
                    self.log.insert("end", f"[{r['level']}] {r['msg']}\n")
                self.log.config(state="disabled")
            except Exception:
                pass
        self.after(2000, self.tick)


def main():
    App().mainloop()
