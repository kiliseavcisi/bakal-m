"""Evreni periyodik tarar; backtest ile AYNI core fonksiyonlarini cagirir.
Canli ile backtest arasinda kural farki yoktur."""
from __future__ import annotations
import threading, time, json
from datetime import datetime, timezone, timedelta
from core.candles import CONFIRM_TF, TF_MIN
from core.patterns import detect_pattern
from core.boxes import build_box, touches_box, test_hit, far_edge_broken
from core.confirmation import last_swing_before, is_choch
from core.entry_stop import fib_entry, compute_stop, leverage_and_liq
from core.exits import ExitManager
from core.indicators import atr_at
from core.risk import position_size, effective_risk_pct, can_open
from data.binance import BinanceData
from live.state import Store
from live import notifier as tg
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
                self._universe = self.api.top_usdt_perps(self.s.universe_size)
                self._universe_ts = time.time()
            except Exception as e:
                self._err(f"Evren alinamadi: {e}")
        return self._universe

    def btc4h(self):
        if time.time() - self._btc_ts > 900 or not self._btc4h:
            self._btc4h = self.api.klines("BTCUSDT", "4h", limit=500)
            self._btc_ts = time.time()
        return self._btc4h

    def _err(self, msg):
        self.last_error = msg
        self.store.log("HATA", msg)
        tg.error(self.s, msg)

    def _day_start_ms(self):
        now = datetime.now(timezone.utc)
        return int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)

    def stats_dict(self):
        rows = self.store.closed_trades(1000)
        rep = full_report([_T(r) for r in rows])
        return rep

    # ---------- 1) KUTU TARAMA ----------
    def _evaluate_box_now(self, box, conf_c, coin4h, funding):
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
            recent = -(-s.scan_interval_min // tfm) + 1       # iki tarama arasi kacirilmasin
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
        self.status = "taraniyor"
        syms = self.universe()
        if self.api.mode == "spot_fallback" and not s.allow_trades_on_fallback and not s.signal_only:
            self._err("Futures verisi alinamiyor, yedek (spot) moddayiz. Yeni islem acilmiyor.")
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
                coin4h = self.api.klines(sym, "4h", limit=300)
                funding = self.api.funding_rate(sym) if s.filter_funding else None
                for tf in s.tf_list:
                    box_c = self.api.klines(sym, tf, limit=200)
                    conf_c = self.api.klines(sym, CONFIRM_TF[tf], limit=1000)
                    if len(box_c) < 10 or len(conf_c) < 120:
                        continue
                    win = s.return_window_hours(tf) * 3600_000
                    now = conf_c[-1].close_time
                    for i in range(3, len(box_c)):
                        w = box_c[i - 3:i + 1]
                        res = detect_pattern(w, s)
                        if not res:
                            continue
                        direction, pattern = res
                        box = build_box(sym, tf, direction, pattern, w, s)
                        if box is None or now - box.formed_at > win:
                            continue
                        o = self._evaluate_box_now(box, conf_c, coin4h, funding)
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
                        if s.ml_mode in ("collect", "gate"):
                            self.store.log("ML", json.dumps(
                                {"setup_id": o["setup_id"], **o["features"]}, ensure_ascii=False))
                        tg.order_placed(s, {**o, "box_tf": tf})
                time.sleep(0.1)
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
                    self.store.update_stop(t["setup_id"], st.stop)
                    note = next((e[1] for e in reversed(events) if e[0] == "stop_kaydi"), "trail")
                    tg.stop_moved(s, t["symbol"], st.stop, note)
                for e in events:
                    if e[0] in ("TP1", "TP2"):
                        tg.partial(s, t["symbol"], e[0], e[2], s.tp1_frac)
                if st.closed:
                    r = round(st.realized_r, 3)
                    self.store.close_trade(t["setup_id"], st.stop, st.exit_reason, r, st.closed_at)
                    self.balance *= (1 + r * (t["meta"] and json.loads(t["meta"]).get(
                        "risk_pct", s.risk_pct_per_trade) or s.risk_pct_per_trade))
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
        while self.running:
            t0 = time.time()
            try:
                if not self.s.signal_only:
                    self.manage_open()
                    self.manage_pending()
                self.scan_once()
                self.maybe_daily()
            except Exception as e:
                self._err(f"Dongu hatasi: {e}")
            wait = max(30, self.s.scan_interval_min * 60 - (time.time() - t0))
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
        return True

    def stop(self):
        self.running = False
        self.store.log("BILGI", "Bot durduruldu")
        return True


_engine = None


def get_engine(s):
    global _engine
    if _engine is None:
        _engine = Engine(s)
    return _engine
