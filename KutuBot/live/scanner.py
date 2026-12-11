"""Evreni periyodik tarar; backtest ile AYNI core fonksiyonlarini cagirir.
Canli ile backtest arasinda kural farki yoktur."""
from __future__ import annotations
import threading, time, json
from datetime import datetime, timezone, timedelta
from core.candles import CONFIRM_TF, TF_MIN
from core.patterns import detect_pattern
from core.boxes import boxes_at, build_box, touches_box, test_hit, far_edge_broken
from core.confirmation import last_swing_before, is_choch
from core.entry_stop import fib_entry, compute_stop, leverage_and_liq
from core.exits import ExitManager
from core.indicators import atr_at
from core.risk import position_size, effective_risk_pct, can_open
from data.binance import BinanceData, RateLimited, SymbolUnavailable
from live.state import Store
from live import notifier as tg
from live.trader import Futures, TradeError
from backtest.engine import _filters as check_filters, _ttl_ms
from backtest.report import full_report
from ml import model as mlmodel, features as mlfeat, dataset as mlds


class _T:
    """Rapor fonksiyonlarina uyan hafif islem nesnesi (DB satirindan)."""
    def __init__(self, row):
        self.symbol = row["symbol"]; self.box_tf = row["box_tf"]
        self.confirm_tf = row["confirm_tf"]; self.direction = row["direction"]
        self.pattern = row["pattern"]; self.r_result = row["r_result"] or 0.0
        self.opened_at = row["opened_at"]; self.exit_reason = row["exit_reason"] or ""
        self.ml_p = row["ml_p"]


class Engine:
    def __init__(self, s):
        self.s = s
        self.store = Store(s.db_path)
        self.api = BinanceData(s.data_primary, s.data_fallback)
        self.running = False
        self.status = "durdu"
        self.last_scan = 0
        self.last_error = ""
        self.progress = ""
        self._tr = None
        self._acct = None
        self._seen_err = {}
        self._scan_started = 0
        self._last_eval = {}                         # (coin, kutuTF) -> son basarili degerlendirme zamani
        self._gap = s.scan_interval_min * 60
        self._thread = None
        self._universe = []
        self._universe_ts = 0
        self._btc4h = []
        self._btc_ts = 0
        self._last_daily = ""
        self.balance = s.start_balance

    # ---------- yardimcilar ----------
    def universe(self):
        if time.time() - self._universe_ts > 3600 or not self._universe:
            try:
                self._universe = self._filter_universe(self.api.top_usdt_perps(self.s.universe_size * 2))[:self.s.universe_size]
                self._universe_ts = time.time()
            except Exception as e:
                self._err(f"Evren alinamadi: {e}")
        return self._universe

    def _spot_blocked(self):
        """Spot yedek veriyle calisiliyorsa True (sinyal/islem uretilmez, evren yenilenir)."""
        if self.api.mode == "spot_fallback" and not self.s.allow_trades_on_fallback:
            self._universe_ts = 0                    # vadeli donunce evren listesi yeniden alinsin
            return True
        return False

    def _filter_universe(self, syms):
        wl = {x.strip().upper() for x in self.s.coin_whitelist.split(",") if x.strip()}
        bl = {x.strip().upper() for x in self.s.coin_blacklist.split(",") if x.strip()}
        out = []
        for sy in syms:
            base = sy[:-4] if sy.endswith("USDT") else sy
            if wl and base not in wl:
                continue
            if base in bl:
                continue
            out.append(sy)
        return out

    def btc4h(self):
        if time.time() - self._btc_ts > 900 or not self._btc4h:
            self._btc4h = self.api.klines_cached("BTCUSDT", "4h", limit=500)
            self._btc_ts = time.time()
        return self._btc4h

    def _err(self, msg):
        import logging; logging.getLogger("kutubot").error(msg)
        self.last_error = msg
        self.store.log("HATA", msg)
        if time.time() - self._seen_err.get(msg, 0) > 3600:           # ayni hata saatte bir kez Telegram'a
            self._seen_err[msg] = time.time(); tg.error(self.s, msg)

    def _day_start_ms(self):
        tr = datetime.now(timezone.utc) + timedelta(hours=3)          # Turkiye gunu (UTC+3)
        mid = tr.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=3)
        return int(mid.timestamp() * 1000)

    def stats_dict(self):
        rows = self.store.closed_trades(1000)
        rep = full_report([_T(r) for r in rows])
        return rep

    # ---------- GERCEK ISLEM (Binance Futures) ----------
    def _trader(self):
        if self._tr is None:
            s = self.s
            if not (s.binance_api_key and s.binance_api_secret):
                raise TradeError("Binance API anahtari girilmemis")
            self._tr = Futures(s.binance_api_key, s.binance_api_secret, s.binance_testnet)
        return self._tr

    def real_entry(self, o):
        s = self.s
        try:
            tr = self._trader(); bal = tr.balance()
            st = self.stats_dict().get("genel", {})
            risk = min(effective_risk_pct(s, st, self.store.day_r(self._day_start_ms()),
                                          o.get("ml_p")), 0.02)       # sert tavan %2
            qty = position_size(bal, risk, o["entry"], o["stop"])
            side = "BUY" if o["direction"] == "long" else "SELL"
            oid, qty = tr.place_entry(o["symbol"], side, qty, o["entry"], o["leverage"])
            self.store.real_add(o["setup_id"], o["symbol"], side, oid, qty)
            tg.order_placed(s, {**o, "pattern": o["pattern"] + (" [TESTNET]" if s.binance_testnet else " [GERCEK]")})
        except Exception as e:
            self.store.x("UPDATE orders SET status='hata' WHERE setup_id=?", (o["setup_id"],))
            if "vadeli islemde yok" in str(e):
                self.store.log("BILGI", f"{o['symbol']} bu hesapta/testnet'te yok, atlandi")
            else:
                self._err(f"{o['symbol']} gercek emir verilemedi: {e}")

    def _activate_real(self, r, o, st, qty):
        """Giris dolduktan sonra koruyucu stop koy ve islemi kaydet."""
        s = self.s; tr = self._trader(); sid, sym = r["setup_id"], r["symbol"]
        close_side = "SELL" if r["side"] == "BUY" else "BUY"
        try:
            stop_id = tr.place_stop(sym, close_side, o["stop"])
        except Exception as e:                                  # korumasiz pozisyon BIRAKMA
            tr.close_market(sym, close_side)
            self.store.real_set(sid, status="hata")
            self._err(f"{sym} stop konamadi, pozisyon kapatildi: {e}"); return
        self.store.real_set(sid, status="acik", stop_id=stop_id, qty=qty)
        self.store.x("UPDATE orders SET status='doldu' WHERE setup_id=?", (sid,))
        t = {"setup_id": sid, "symbol": sym, "box_tf": o["box_tf"],
             "confirm_tf": CONFIRM_TF[o["box_tf"]], "direction": o["direction"],
             "pattern": o.get("pattern") or "kutu", "entry": float(st.get("avgPrice") or o["entry"]),
             "stop": o["stop"], "qty": qty, "leverage": 0.0,
             "opened_at": int(st.get("updateTime", time.time() * 1000)), "meta": {"real": True}}
        self.store.fill_order(t); tg.order_filled(s, t)

    def real_poll(self):
        """Giris emirlerinin dolumunu borsadan kontrol et (kismi dolum dahil)."""
        for r in self.store.real_list("giris"):
            sid, sym = r["setup_id"], r["symbol"]
            try:
                tr = self._trader()
                o = self.store.q("SELECT * FROM orders WHERE setup_id=?", (sid,))[0]
                st = tr.order(sym, r["order_id"])
                expired = time.time() * 1000 > o["expires_at"]
                done = float(st.get("executedQty") or 0)
                if st["status"] == "FILLED":
                    self._activate_real(r, o, st, done or r["qty"])
                elif st["status"] == "PARTIALLY_FILLED" and expired:
                    tr.cancel(sym, r["order_id"]); self._activate_real(r, o, st, done)
                elif st["status"] in ("CANCELED", "EXPIRED", "REJECTED"):
                    if done > 0:
                        self._activate_real(r, o, st, done)
                    else:
                        self.store.real_set(sid, status="iptal")
                        self.store.x("UPDATE orders SET status='iptal' WHERE setup_id=?", (sid,))
                elif expired:
                    tr.cancel(sym, r["order_id"]); self.store.real_set(sid, status="iptal")
                    self.store.x("UPDATE orders SET status='suresi_doldu' WHERE setup_id=?", (sid,))
            except Exception as e:
                self._err(f"Gercek emir takibi hatasi ({sym}): {e}")

    def real_move_stop(self, t, new_stop):
        r = self.store.real_get(t["setup_id"])
        if not r or r["status"] != "acik":
            return
        tr = self._trader(); close_side = "SELL" if r["side"] == "BUY" else "BUY"
        new_id = tr.place_stop(t["symbol"], close_side, new_stop)     # once yenisi, sonra eskisi
        tr.cancel_stop(t["symbol"], r["stop_id"]); self.store.real_set(t["setup_id"], stop_id=new_id)

    def real_close(self, t):
        r = self.store.real_get(t["setup_id"])
        if not r or r["status"] != "acik":
            return
        tr = self._trader(); close_side = "SELL" if r["side"] == "BUY" else "BUY"
        tr.cancel_stop(t["symbol"], r["stop_id"]); tr.close_market(t["symbol"], close_side)
        self.store.real_set(t["setup_id"], status="kapali")

    def real_sync_closed(self, t):
        """Borsada pozisyon stop ile kapandiysa DB'yi ona esitle. True = kapandi."""
        r = self.store.real_get(t["setup_id"])
        if not r or r["status"] != "acik":
            return False
        tr = self._trader()
        if abs(tr.position_amt(t["symbol"])) > 0:
            return False
        tr.cancel_stop(t["symbol"], r["stop_id"]); self.store.real_set(t["setup_id"], status="kapali")
        risk = abs(t["entry"] - t["stop0"]) or 1e-12
        sign = 1 if t["direction"] == "long" else -1
        rr = round(sign * (t["stop"] - t["entry"]) / risk, 3)
        now_ms = int(time.time() * 1000)
        self.store.close_trade(t["setup_id"], t["stop"], "borsa_stop", rr, now_ms)
        self._record_real_net(t, now_ms)
        tg.closed(self.s, t["symbol"], "borsa_stop", rr)
        return True

    def _record_real_net(self, t, end_ms):
        """Borsa kayitlarindan GERCEK net sonucu (USDT) yaz: PnL - komisyon + funding."""
        try:
            net = self._trader().net_pnl(t["symbol"], t["opened_at"] - 60_000, end_ms + 60_000)
            self.store.set_net(t["setup_id"], net)
        except Exception as e:
            self.store.log("UYARI", f"{t['symbol']} gercek net sonuc alinamadi: {e}")

    # ---------- elle kontrol, acil durdurma, uzlastirma ----------
    def account_info(self):
        """Cuzdan ozeti (canli modda borsadan); arayuz 10 sn'de bir cagirir."""
        a = self._trader().account(); self._acct = a; return a

    def close_position(self, setup_id, reason="elle_kapat"):
        t = next((x for x in self.store.open_trades() if x["setup_id"] == setup_id), None)
        if not t:
            return False
        if self.s.live_trading:
            self.real_close(t)
        px = self.api.klines(t["symbol"], "5m", limit=2)[-1].c if not self.s.live_trading else None
        if px is None:
            try:
                px = self._trader().positions_price(t["symbol"])
            except Exception:
                px = t["entry"]
        risk = abs(t["entry"] - t["stop0"]) or 1e-12
        sign = 1 if t["direction"] == "long" else -1
        rr = round(sign * (px - t["entry"]) / risk, 3)
        now_ms = int(time.time() * 1000)
        self.store.close_trade(setup_id, px, reason, rr, now_ms)
        if self.s.live_trading:
            self._record_real_net(t, now_ms)
        else:
            self.store.set_net(setup_id, round(rr * self.s.risk_pct_per_trade * self.balance, 4))
        tg.closed(self.s, t["symbol"], reason, rr)
        return True

    def cancel_order(self, setup_id):
        r = self.store.real_get(setup_id)
        if r and r["status"] == "giris" and self.s.live_trading:
            self._trader().cancel(r["symbol"], r["order_id"]); self.store.real_set(setup_id, status="iptal")
        self.store.x("UPDATE orders SET status='iptal' WHERE setup_id=? AND status='bekliyor'", (setup_id,))

    def kill_switch(self, close_positions=True):
        """ACIL DURDUR: botu durdur, bekleyen emirleri iptal et, istenirse pozisyonlari kapat."""
        self.stop()
        n_orders = n_pos = 0
        for o in self.store.pending():
            self.cancel_order(o["setup_id"]); n_orders += 1
        for r in self.store.real_list("giris"):
            self.cancel_order(r["setup_id"]); n_orders += 1
        if close_positions:
            for t in self.store.open_trades():
                try:
                    self.close_position(t["setup_id"], "acil_durdur"); n_pos += 1
                except Exception as e:
                    self._err(f"{t['symbol']} acil kapatma hatasi: {e}")
        msg = f"ACIL DURDURMA: {n_orders} emir iptal, {n_pos} pozisyon kapatildi"
        self.store.log("UYARI", msg); tg.alert(self.s, msg)
        return msg

    def real_reconcile(self):
        """Acilista borsa ile veritabanini esitle (cokme/kapanma sonrasi)."""
        if not self.s.live_trading:
            return
        tr = self._trader()
        if tr.position_mode_dual():
            raise TradeError("Hesap HEDGE modunda. Binance'te 'One-way Mode'a gecin, sonra yeniden baslatin.")
        for t in self.store.open_trades():
            try:
                self.real_sync_closed(t)
            except Exception as e:
                self._err(f"Uzlastirma hatasi ({t['symbol']}): {e}")
        self.store.log("BILGI", "Borsa uzlastirmasi tamamlandi")

    def apply_settings(self, new_s):
        """Calisan bota yeni ayarlari uygula (yeniden baslatma gerekmez)."""
        old = self.s
        self.s = new_s
        if (old.binance_api_key, old.binance_api_secret, old.binance_testnet) != \
           (new_s.binance_api_key, new_s.binance_api_secret, new_s.binance_testnet):
            self._tr = None
        self._universe_ts = 0
        self.store.log("BILGI", "Ayarlar guncellendi")

    # ---------- 1) KUTU TARAMA ----------
    def _evaluate_box_now(self, box, conf_c, coin4h, funding, gap=None):
        """Kutuyu bugune kadar oynat; ChoCh SON KAPANMIS mumda olustuysa emir uret."""
        s = self.s
        win = s.return_window_hours(box.tf) * 3600_000
        start = next((i for i, m in enumerate(conf_c) if m.open_time > box.formed_at), None)
        if start is None:
            return None
        phase, extreme, seen, touches, bars_to_return = "await", None, [], 0, 0
        for i in range(start, len(conf_c)):
            m = conf_c[i]
            if phase == "await":
                bars_to_return += 1
                if m.open_time - box.formed_at > win or far_edge_broken(box, m.c):
                    return None
                if test_hit(box, m, s):
                    phase, seen = "in_box", [m]
                    extreme = (0, m.l if box.direction == "long" else m.h)
                    touches = 1
                continue
            seen.append(m); rel = len(seen) - 1
            if touches_box(box, m):
                touches += 1
            if far_edge_broken(box, m.c):
                return None
            if box.direction == "long" and m.l < extreme[1]:
                extreme = (rel, m.l)
            if box.direction == "short" and m.h > extreme[1]:
                extreme = (rel, m.h)
            swing = last_swing_before(seen, extreme[0], box.direction, s.swing_lookback)
            if swing is None or not is_choch(box.direction, m.c, swing):
                continue
            tfm = TF_MIN[CONFIRM_TF[box.tf]]
            g = min(gap if gap is not None else self._gap, 3600)    # en cok 1 saat geriye bak
            recent = int(-(-g // (tfm * 60))) + 1       # iki tarama arasi kacirilmasin
            if i < len(conf_c) - recent:
                return None                      # eski sinyal, tekrar acilmaz
            mlow, mhigh = (extreme[1], m.h) if box.direction == "long" else (m.l, extreme[1])
            entry = fib_entry(box.direction, mlow, mhigh, s.fib_entry)
            atr_v = atr_at(seen, m.close_time, s.atr_period)
            stop, why = compute_stop(box, entry, atr_v, s)
            if stop is None:
                return None
            lev, safe, ldesc = leverage_and_liq(entry, stop, self.balance,
                                                s.risk_pct_per_trade, s)
            if not safe:
                return None
            ok, fdet = check_filters(box.direction, m, seen, len(seen) - 1,
                                     self.btc4h(), coin4h, m.close_time, funding, s)
            if not ok:
                return None
            prior = [x.v for x in seen[max(0, len(seen) - 1 - s.volume_lookback):len(seen) - 1]]
            vratio = m.v / (sum(prior) / len(prior)) if prior and sum(prior) > 0 else 0
            nb = max(1, 1440 // max((seen[1].open_time - seen[0].open_time) // 60000, 1)) if len(seen) > 1 else 288
            tk = sum(x.taker_buy_v for x in seen[-nb:]) / max(sum(x.v for x in seen[-nb:]), 1e-9)
            feat = mlfeat.build(box, seen, coin4h, self.btc4h(), m.close_time, entry, stop,
                                vratio, tk, funding, bars_to_return, touches, s)
            passed, p, mdesc = mlmodel.gate(s, feat)
            fdet["ml"] = mdesc
            if not passed:
                return None
            return {"setup_id": f"{box.symbol}-{box.tf}-{m.open_time}", "symbol": box.symbol,
                    "direction": box.direction, "pattern": box.pattern, "box_tf": box.tf,
                    "confirm_tf": CONFIRM_TF[box.tf], "entry": entry, "stop": stop,
                    "leverage": lev, "ml_p": p, "filters": fdet, "features": feat,
                    "created_at": m.close_time,
                    "expires_at": m.close_time + _ttl_ms(CONFIRM_TF[box.tf], s)}
        return None

    def scan_once(self):
        s = self.s
        if time.time() < self.api.banned_until:
            self.status = "binance_engeli"
            self.last_error = f"Binance istek sinirina takildi, {int(self.api.banned_until - time.time())} sn bekleniyor"
            return
        self.status = "taraniyor"
        now = time.time()
        if self._scan_started:                      # iki tarama arasi gercek sure (tarama uzun surerse)
            self._gap = max(s.scan_interval_min * 60, now - self._scan_started)
        self._scan_started = now
        syms = self.universe()
        if self._spot_blocked():
            # Spot grafik vadeliden FARKLI (fiyat, hacim, mum yapisi): sinyal de islem de uretme.
            self._err("Vadeli (futures) verisi alinamiyor; spot yedek veriyle sinyal/islem URETILMIYOR. "
                      "fapi.binance.com baglantisini (VPN/engel) kontrol edin.")
            self.status = "yedek_veri"; return
        pending = {o["setup_id"] for o in self.store.pending()}
        open_syms = {t["symbol"] for t in self.store.open_trades()}
        for n, sym in enumerate(syms, 1):
            if not self.running:
                return
            self.progress = f"{n}/{len(syms)} {sym}"
            if sym in open_syms and not s.signal_only:
                continue                      # ayni coinde tek islem
            try:
                coin4h = None                       # gerektiginde cek (cogu coin icin hic gerekmez)
                funding = self.api.funding_rate(sym) if s.filter_funding else None
                for tf in s.tf_list:
                    box_c = self.api.klines_cached(sym, tf, limit=200)   # yeni mum kapanmadiysa istek YOK
                    if self._spot_blocked():                             # veri spot'a dustu: bu taramayi birak
                        self._err("Vadeli (futures) verisi alinamiyor; spot yedek veriyle sinyal/islem URETILMIYOR. "
                                  "fapi.binance.com baglantisini (VPN/engel) kontrol edin.")
                        self.status = "yedek_veri"; return
                    if len(box_c) < 10:
                        continue
                    win = s.return_window_hours(tf) * 3600_000
                    now = int(time.time() * 1000)
                    boxes = []
                    for i in range(3, len(box_c)):
                        for box in boxes_at(sym, tf, box_c, i, s):
                            if now - box.formed_at <= win:
                                boxes.append(box)
                    if not boxes:
                        self._last_eval[(sym, tf)] = time.time()
                        continue                    # aktif formasyon yok: onay verisi cekme
                    t_eval = time.time()            # veri cekilmeden ONCE: arada kapanan mum kacmasin
                    conf_c = self.api.klines_cached(sym, CONFIRM_TF[tf], limit=1000)
                    if len(conf_c) < 120:
                        continue
                    since = self._last_eval.get((sym, tf))
                    gap = (t_eval - since) if since else s.scan_interval_min * 60
                    if coin4h is None:
                        coin4h = self.api.klines_cached(sym, "4h", limit=300)
                    for box in boxes:
                        o = self._evaluate_box_now(box, conf_c, coin4h, funding, max(gap, s.scan_interval_min * 60))
                        if not o or o["setup_id"] in pending:
                            continue
                        if s.signal_only:
                            if self.store.has_order(o["setup_id"]):
                                continue
                            self.store.add_signal(o)
                            pending.add(o["setup_id"])
                            tg.signal(s, o)
                            self.store.log("SINYAL", f"{o['symbol']} {o['direction']} {o['box_tf']}→{o['confirm_tf']} giris {o['entry']:.6g}")
                            continue
                        ok, why = can_open(len(open_syms), len(pending), 0,
                                           self.store.day_r(self._day_start_ms()), s)
                        if not ok:
                            self.store.log("BILGI", f"{sym} atlandi: {why}"); continue
                        self.store.add_order(o)
                        pending.add(o["setup_id"])
                        if s.live_trading:
                            self.real_entry(o)
                        if s.ml_mode in ("collect", "gate"):
                            self.store.log("ML", json.dumps(
                                {"setup_id": o["setup_id"], **o["features"]}, ensure_ascii=False))
                        if not s.live_trading:
                            tg.order_placed(s, {**o, "box_tf": tf})
                    self._last_eval[(sym, tf)] = t_eval
                time.sleep(0.1)
            except SymbolUnavailable as e:
                k = ("yok", sym)
                if time.time() - self._seen_err.get(k, 0) > 3600:      # saatte bir kez, sadece kayit (Telegram YOK)
                    self._seen_err[k] = time.time(); self.store.log("BILGI", f"{sym} atlandi: {e}")
            except RateLimited as e:
                self.status = "binance_engeli"
                self._err(f"Binance istek sinirina takildi; {int(e.until - time.time())} sn sonra devam edilecek. "
                          f"Coin sayisini veya zaman dilimlerini azaltin.")
                return
            except Exception as e:
                self._err(f"{sym} taranamadi: {e}")
        self.last_scan = int(time.time() * 1000)
        self.progress = ""
        self.store.log("BILGI", f"Tarama bitti ({len(syms)} coin, veri: {self.api.mode})")
        self.status = "calisiyor"

    # ---------- 2) BEKLEYEN EMIRLER ----------
    def manage_pending(self):
        s = self.s
        for o in self.store.pending():
            try:
                ctf = CONFIRM_TF[o["box_tf"]]
                cs = self.api.klines(o["symbol"], ctf, limit=200)
                cs = [m for m in cs if m.open_time >= o["created_at"]]
                if not cs:
                    continue
                r = abs(o["entry"] - o["stop"]); long = o["direction"] == "long"
                filled = None
                for m in cs:
                    if m.open_time > o["expires_at"]:
                        self.store.x("UPDATE orders SET status='suresi_doldu' WHERE setup_id=?",
                                     (o["setup_id"],)); break
                    if s.cancel_on_1r_away and ((long and m.h >= o["entry"] + r) or
                                                ((not long) and m.l <= o["entry"] - r)):
                        self.store.x("UPDATE orders SET status='iptal_1r' WHERE setup_id=?",
                                     (o["setup_id"],)); break
                    if (long and m.l <= o["entry"]) or ((not long) and m.h >= o["entry"]):
                        filled = m; break
                if filled is None:
                    continue
                st = self.stats_dict().get("genel", {})
                risk = effective_risk_pct(s, st, self.store.day_r(self._day_start_ms()),
                                          o.get("ml_p"))
                qty = position_size(self.balance, risk, o["entry"], o["stop"])
                t = {"setup_id": o["setup_id"], "symbol": o["symbol"], "box_tf": o["box_tf"],
                     "confirm_tf": ctf, "direction": o["direction"], "pattern": "kutu",
                     "entry": o["entry"], "stop": o["stop"], "qty": qty,
                     "leverage": 0.0, "opened_at": filled.open_time,
                     "meta": {"risk_pct": risk}}
                self.store.fill_order(t)
                tg.order_filled(s, t)
            except Exception as e:
                self._err(f"Emir takibi hatasi ({o['symbol']}): {e}")

    # ---------- 3) ACIK ISLEMLER ----------
    def manage_open(self):
        s = self.s
        for t in self.store.open_trades():
            try:
                cs = self.api.klines(t["symbol"], t["confirm_tf"], limit=1000)
                cs = [m for m in cs if m.open_time >= t["opened_at"]]
                if not cs:
                    continue
                if s.live_trading and self.real_sync_closed(t):
                    continue
                em = ExitManager(t["direction"], t["entry"], t["stop0"], t["opened_at"], s)
                events = []
                for i, m in enumerate(cs):
                    ev = em.on_candle(m, atr_at(cs[max(0, i - 200):i + 1],
                                                m.close_time, s.atr_period))
                    events.extend(ev)
                    if em.st.closed:
                        break
                st = em.st
                if abs(st.stop - t["stop"]) > 1e-12 and not st.closed:
                    if s.live_trading:
                        self.real_move_stop(t, st.stop)
                    self.store.update_stop(t["setup_id"], st.stop)
                    note = next((e[1] for e in reversed(events) if e[0] == "stop_kaydi"), "trail")
                    tg.stop_moved(s, t["symbol"], st.stop, note)
                for e in events:
                    if e[0] in ("TP1", "TP2"):
                        tg.partial(s, t["symbol"], e[0], e[2], s.tp1_frac)
                if st.closed:
                    if s.live_trading:
                        self.real_close(t)
                    r = round(st.realized_r, 3)
                    self.store.close_trade(t["setup_id"], st.stop, st.exit_reason, r, st.closed_at)
                    rp = (t["meta"] and json.loads(t["meta"]).get("risk_pct", s.risk_pct_per_trade)
                          or s.risk_pct_per_trade)
                    if s.live_trading:
                        self._record_real_net(t, st.closed_at)
                    else:
                        self.store.set_net(t["setup_id"], round(r * rp * self.balance, 4))
                    self.balance *= (1 + r * rp)
                    self.store.x("INSERT INTO equity VALUES(?,?,?)",
                                 (st.closed_at, self.balance,
                                  self.store.day_r(self._day_start_ms())))
                    tg.closed(s, t["symbol"], st.exit_reason, r)
            except Exception as e:
                self._err(f"Islem takibi hatasi ({t['symbol']}): {e}")

    # ---------- 4) GUNLUK OZET ----------
    def maybe_daily(self):
        now = datetime.now(timezone.utc) + timedelta(hours=3)   # TR saati
        key = now.strftime("%Y-%m-%d")
        if now.hour == 21 and self._last_daily != key:
            self._last_daily = key
            since = self._day_start_ms()
            rows = [r for r in self.store.closed_trades(500) if (r["closed_at"] or 0) >= since]
            rep = full_report([_T(r) for r in rows])["genel"]
            if rep.get("islem", 0) == 0:
                rep = {"islem": 0, "toplam_R": 0, "kazanc_%": 0}
            tg.daily(self.s, rep, len(self.store.open_trades()), len(self.store.pending()))

    # ---------- dongu ----------
    def _loop(self):
        self.status = "calisiyor"
        try:
            self.real_reconcile()
        except Exception as e:
            self._err(f"Baslangic kontrolu basarisiz: {e}")
            self.running = False; self.status = "hata"; return
        last_wallet = 0
        while self.running:
            t0 = time.time()
            try:
                if not self.s.signal_only:
                    if self.s.live_trading:
                        self.real_poll()
                    else:
                        self.manage_pending()
                    self.manage_open()
                self.scan_once()
                self.maybe_daily()
                if self.s.live_trading and time.time() - last_wallet > 300:
                    a = self.account_info(); last_wallet = time.time()
                    self.store.wallet_add(a["wallet"], a["unrealized"], a["available"])
            except Exception as e:
                self._err(f"Dongu hatasi: {e}")
            wait = max(30, self.s.scan_interval_min * 60 - (time.time() - t0),
                       self.api.banned_until - time.time())
            for _ in range(int(wait)):
                if not self.running:
                    break
                time.sleep(1)
        self.status = "durdu"

    def start(self):
        if self.running:
            return False
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.store.log("BILGI", "Bot baslatildi")
        mode = ("SADECE SINYAL" if self.s.signal_only else
                ("GERCEK ISLEM" + (" (TESTNET)" if self.s.binance_testnet else " (CANLI HESAP)")
                 if self.s.live_trading else "SANAL ISLEM"))
        tg.started(self.s, mode)
        return True

    def stop(self):
        self.running = False
        self.store.log("BILGI", "Bot durduruldu")
        tg.stopped(self.s)
        return True


_engine = None


def get_engine(s):
    global _engine
    if _engine is None:
        _engine = Engine(s)
    return _engine
