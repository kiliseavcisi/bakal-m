"""Dürbün + ChoCh + geri test stratejisinin geçmiş veride testi.

Kurallar (yükseliş; düşüş tam tersi):
  1) Üst TF'de (4h) dürbün: 🟥🟥🟩🟩, 2-3. mum gövdesi çizgiyi ihlal etmez.
  2) Dürbün tamamlandıktan sonra en fazla EXPIRE_BARS üst TF mumu içinde
     alt TF'de (15m) yukarı ChoCh (pivot 5/5, kapanış onayı).
     Bu sürede fiyat dürbün dibinin altında kapanırsa kurulum iptal.
  3) ChoCh seviyesi H, ChoCh hareketini başlatan dip L
     (kırılan pivot ile kırılım mumu arasındaki en düşük iğne).
     Stop = L'nin %STOP_BUFFER altı. Stop mesafesi > %MAX_RISK ise işlem yok.
  4) Geri test: ChoCh'tan sonra en fazla RETEST_BARS alt TF mumu içinde
     fiyat H'ye dokunur (%TOUCH_TOL tolerans) ve mum L'nin üstünde kapanır.
     - Dokunmadan fiyat 2R yukarı kaçarsa: kaçan fırsat.
     - Dokunan mum L'nin altında kapanırsa: geçersiz.
  5) Giriş:
     "kapanis" = geri test mumunun kapanışı (bildirim bu anda gelir; gerçekçi)
     "limit"   = H seviyesine önceden konmuş limit emir
  6) Hedef = giriş + TP_R × risk. Aynı mumda hem stop hem hedef varsa STOP sayılır.
     Komisyon+kayma: işlem başına toplam %FEE fiyat olarak düşülür.

Veri: {klasör}/15m/{COIN}.parquet ve {klasör}/4h/{COIN}.parquet
(sütunlar: date, open, high, low, close). Örnek kaynak:
huggingface.co/datasets/rogerdehe/klines-binance (futures/15m, futures/4h).

Kullanım:
    python backtest.py VERI_KLASORU [--entry kapanis|limit] [--last 100] [--csv sonuc.csv]
"""
from __future__ import annotations

import argparse
import bisect
import csv as csvmod
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from filters import cmf, key_levels, near_level, rsi, volume_ratio
from pattern import Candle, Signal, detect, detect_nal, is_star, nal_box
from strategy import (ACTIVE, POZISYONDA, SURE, Params, advance_test_entry, advance_to_entry, box_setup, close_trade,
                      market_entry,
                      manage_choch_exit, manage_hedefler, manage_kademeli, manage_position, manage_yarim, manage_trail, mfe_r, new_setup, risk_pct)
from structure import structure_events

H4 = 4 * 3600 * 1000  # formasyon zaman dilimi (--htf ile değişir; adı tarihsel)
HTF_AD = ["4h"]
M15 = 15 * 60 * 1000


@dataclass
class Trade:
    coin: str
    direction: str
    durbun_time: str
    entry_time: str
    entry: float
    stop: float
    target: float
    risk_pct: float
    result: str  # HEDEF / STOP / SURE
    r: float  # komisyon dahil R
    exit_time: str
    bars_held: int
    mfe_r: float = 0.0  # stop olana kadar lehte en uzak mesafe (R)
    stop_donus: int = 0  # stop olduktan sonraki 2 gün içinde fiyat girişten +1R'ye gitti mi


def load(path: Path) -> list[Candle]:
    import pandas as pd
    df = pd.read_parquet(path)
    if "volume" not in df:
        df["volume"] = 0.0
    ts = (df["date"].astype("int64") // 10**6).tolist()
    if ts and ts[0] < 10**11:  # saniye/mikrosaniye farklılıkları
        ts = (df["date"].astype("int64") // 10**3).tolist()
    return [Candle(t, o, h, l, c, v) for t, o, h, l, c, v in
            zip(ts, df["open"], df["high"], df["low"], df["close"], df["volume"])]


def fmt_t(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


_RNG = __import__("random").Random(7)
BREADTH: dict = {}
BTC_UP: dict = {}  # zaman -> BTC 4h kapanışı EMA200 üstünde mi  # zaman -> 100 coinin EMA altındaki oranı (genel piyasa düşüş genişliği)


def compute_breadth(root: Path, n: int) -> dict:
    """Her üst TF mumu için: coinlerin kaçta kaçı kapanışta EMA(n)'nin altında."""
    tot: dict = {}
    below: dict = {}
    for f in sorted((root / HTF_AD[0]).glob("*.parquet")):
        cs = load(f)
        if len(cs) <= n:
            continue
        a = 2 / (n + 1)
        e = cs[0].close
        for i, c in enumerate(cs):
            e = c.close if i == 0 else e + a * (c.close - e)
            if i < n:
                continue
            tot[c.time] = tot.get(c.time, 0) + 1
            below[c.time] = below.get(c.time, 0) + (c.close < e)
    return {t: below[t] / tot[t] for t in tot if tot[t] >= 10}


def compute_btc(root: Path) -> dict:
    cs = load(root / HTF_AD[0] / "BTC.parquet")
    out, e, a = {}, cs[0].close, 2 / 201
    for i, c in enumerate(cs):
        e = c.close if i == 0 else e + a * (c.close - e)
        if i >= 200:
            out[c.time] = c.close > e
    return out


def rejim_uygun(direction: str, t: int, esik: float) -> bool:
    """Formasyon yönü genel piyasa yönüyle aynı mı?"""
    b = BREADTH.get(t)
    if b is None:
        return False
    return b <= 1 - esik if direction == "UP" else b >= esik


def simulate(coin: str, h4: list[Candle], m15: list[Candle], p: Params, stats: dict) -> list[Trade]:
    events = structure_events(m15, p.lb, p.rb, "close")
    times = [c.time for c in m15]
    opp = {"UP": {e.time for e in events if e.direction == "DOWN"},
           "DOWN": {e.time for e in events if e.direction == "UP"}}
    used_events: set[int] = set()
    trades: list[Trade] = []
    levels = key_levels(h4) if p.seviye else None
    if p.kalite or p.model == "hemen":
        closes = [c.close for c in h4]
        e50, A4 = [], []
        al, prev = 2 / 51, None
        for k, c in enumerate(h4):
            e50.append(c.close if k == 0 else e50[-1] + al * (c.close - e50[-1]))
            pc = h4[k - 1].close if k else c.close
            tr = max(c.high - c.low, abs(c.high - pc), abs(c.low - pc))
            A4.append(tr if k == 0 else A4[-1] + (tr - A4[-1]) / 14)
    ema = None
    if p.trend:
        ema, a = [], 2 / (p.trend + 1)
        for c in h4:
            ema.append(c.close if not ema else ema[-1] + a * (c.close - ema[-1]))
    rsis = rsi(h4) if p.rsi else None
    cmfs = cmf(h4) if p.denge >= 0 else None

    for i in range(3, len(h4)):
        if p.formasyon == "rastgele":
            # karşılaştırma: renk/gövde şartı olmayan rastgele 4 mum, rastgele yön; çizgi dürbündeki gibi
            if _RNG.random() >= 0.05:
                continue
            w = h4[i - 3:i + 1]
            up = _RNG.random() < 0.5
            line = min(w[0].body_top, w[3].body_top) if up else max(w[0].body_bottom, w[3].body_bottom)
            sig = Signal("UP" if up else "DOWN", line, tuple(w))
        else:
            sig = detect_nal(h4[i - 3:i + 1]) if p.formasyon == "nal" else detect(h4[i - 3:i + 1])
        if not sig:
            continue
        if p.yildiz and not is_star(h4[max(0, i - 13):i + 1], sig):
            continue
        if ema and i >= p.trend and ((h4[i].close < ema[i]) if sig.direction == "UP" else (h4[i].close > ema[i])):
            continue
        if ema and i < p.trend:
            continue
        if p.rejim and not rejim_uygun(sig.direction, h4[i].time, p.rejim):
            continue  # formasyon genel piyasa yönünde değil
        if p.kalite:
            if i < 60:
                continue
            d = 1 if sig.direction == "UP" else -1
            a_ = A4[i]
            T = d * (closes[i] - e50[i]) > 0 and d * (e50[i] - e50[i - 10]) > 0      # coin trendi yönünde
            B = BTC_UP.get(h4[i].time) == (d > 0) if h4[i].time in BTC_UP else False  # BTC aynı yönde
            P = -1 <= d * (closes[i - 4] - closes[i - 24]) / a_ <= 2                  # ılımlı geri çekilme
            Hh = volume_ratio(h4, i) >= 1.0                                           # hacim ≥ ortalama
            if not (T and B and P and Hh):
                continue
        if cmfs and ((cmfs[i] <= p.denge) if sig.direction == "UP" else (cmfs[i] >= -p.denge)):
            continue  # alıcı/satıcı dengesi işlem yönünde değil
        if p.hacim and volume_ratio(h4, i) < p.hacim:
            continue
        if p.seviye and not near_level(sig, levels[i - 3], p.seviye_tol):
            continue  # seviyeler 1. mum anında bilinenler
        if p.rsi:
            r4 = rsis[i - 3:i + 1]
            if (min(r4) > p.rsi) if sig.direction == "UP" else (max(r4) < 100 - p.rsi):
                continue
        stats["durbun"] += 1
        if p.formasyon == "nal" and p.model == "hemen":
            s = market_entry(new_setup(sig, H4), m15, p, A4[i])
        elif p.formasyon == "nal" and p.nal_mod == "hemen":
            s = advance_to_entry(new_setup(sig, H4), m15, events, p, M15)
        elif p.formasyon == "nal":
            # kutuya ilk dönüşü bul, oradan itibaren ChoCh + geri test
            lo, hi = nal_box(sig)
            up = sig.direction == "UP"
            k = bisect.bisect_left(times, h4[i].time + H4)
            last = h4[i].time + H4 + p.nal_gun * 86_400_000
            touch = None
            while k < len(m15) and m15[k].time < last:
                if (m15[k].low <= hi) if up else (m15[k].high >= lo):
                    touch = m15[k].time
                    break
                k += 1
            if touch is None:
                stats["kutuya_donmedi"] = stats.get("kutuya_donmedi", 0) + 1
                continue
            s = advance_to_entry(box_setup(sig.direction, lo, hi, H4, touch), m15, events, p, M15)
        elif p.model == "hemen":
            s = market_entry(new_setup(sig, H4), m15, p, A4[i])
        elif p.model == "test":
            s = advance_test_entry(new_setup(sig, H4), m15, p, M15)
        else:
            s = advance_to_entry(new_setup(sig, H4), m15, events, p, M15)
        if s.choch is not None and s.stage != "iptal":
            if s.choch.index in used_events:
                stats["ayni_choch"] += 1
                continue
            used_events.add(s.choch.index)
            stats["choch"] += 1
        if s.stage in ACTIVE and s.stage != POZISYONDA:
            stats["acik"] += 1  # veri bitti
            continue
        if s.stage != POZISYONDA and s.stage not in ("HEDEF", "STOP"):
            stats[s.stage] = stats.get(s.stage, 0) + 1
            continue
        after = m15[s.entry_index + 1:s.entry_index + 1 + p.max_hold_bars]
        if s.stage == POZISYONDA:
            after = m15[s.entry_index + 1:s.entry_index + 1 + p.max_hold_bars]
            if p.exit == "choch":
                manage_choch_exit(s, after, opp[s.direction], p)
            elif p.exit == "kaydir":
                manage_trail(s, after, p)
            elif p.exit == "kademeli":
                manage_kademeli(s, after, p)
            elif p.exit == "mustafa":
                manage_hedefler(s, after, p)
            elif p.exit == "boyhedef":
                # 1× formasyon boyunda yarısı, 2× boyda kalanı (hedefler R'ye çevrilir); 1. hedefte stop girişe
                risk_ = abs(s.entry - s.stop)
                pp = Params(**{**p.__dict__})
                pp.hedefler = tuple(k * s.height / risk_ for k in (1.0, p.boy_kat))
                manage_hedefler(s, after, pp)
            elif p.exit == "mustafaboy":
                # Mustafa yönetimi + formasyon hedefi: ilk_tp R'de yarısı, stop girişe, kalanı
                # gövde çizgisi ± boy_kat × formasyon boyu hedefinde
                risk_ = abs(s.entry - s.stop)
                hedef = s.line + p.boy_kat * s.height if s.up else s.line - p.boy_kat * s.height
                pp = Params(**{**p.__dict__})
                pp.hedefler = (p.ilk_tp, max(abs(hedef - s.entry) / risk_, p.ilk_tp + 0.1))
                manage_hedefler(s, after, pp)
            elif p.exit == "yarim":
                manage_yarim(s, after, p)
            else:
                manage_position(s, after, p)
            if s.stage == POZISYONDA:
                if len(after) < p.max_hold_bars:
                    stats["acik"] += 1  # veri bitti, hâlâ açık: sayma
                    continue
                close_trade(s, SURE, after[-1].close, after[-1].time, p)
        stats["islem"] += 1
        exit_i = bisect.bisect_left(times, s.exit_time)
        donus = 0
        if s.stage == "STOP":
            risk_ = abs(s.entry - s.stop)
            hedef1 = s.entry + risk_ if s.up else s.entry - risk_
            donus = int(any((c.high >= hedef1) if s.up else (c.low <= hedef1) for c in m15[exit_i + 1:exit_i + 193]))
        trades.append(Trade(coin, s.direction, fmt_t(h4[i].time), fmt_t(s.entry_time),
                            s.entry, s.stop, s.target, round(risk_pct(s), 2), s.stage,
                            round(s.r, 3), fmt_t(s.exit_time), exit_i - s.entry_index,
                            round(mfe_r(s, after), 2), donus))
    return trades


def summarize(trades: list[Trade], title: str) -> None:
    n = len(trades)
    if not n:
        print(f"\n{title}: işlem yok")
        return
    wins = sum(t.r > 0 for t in trades)
    stops = sum(t.result == "STOP" for t in trades)
    other = n - sum(t.result == "HEDEF" for t in trades) - stops
    rs = [t.r for t in trades]
    eq = peak = dd = 0.0
    streak = max_streak = 0
    for t in trades:
        eq += t.r
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
        streak = streak + 1 if t.r < 0 else 0
        max_streak = max(max_streak, streak)
    gross_w = sum(r for r in rs if r > 0)
    gross_l = -sum(r for r in rs if r < 0)
    print(f"\n=== {title} ===")
    print(f"İşlem: {n} | Kazanan: {wins} | Stop: {stops} | Diğer çıkış: {other}")
    print(f"Başarı oranı: %{100 * wins / n:.1f}")
    tp_any = sum(t.result.startswith("TP") for t in trades)
    if tp_any:
        print(f"Grubun tanımıyla başarı (en az TP1): %{100 * tp_any / n:.1f}")
    print(f"Toplam: {sum(rs):+.1f}R | İşlem başı ortalama: {sum(rs) / n:+.3f}R")
    print(f"Profit factor: {gross_w / gross_l:.2f}" if gross_l else "Profit factor: ∞")
    print(f"En uzun stop serisi: {max_streak} | En büyük düşüş: {dd:.1f}R")
    print(f"Ortalama stop mesafesi: %{sum(t.risk_pct for t in trades) / n:.2f}")
    st_ = [t for t in trades if t.result == "STOP"]
    if st_:
        print(f"Stop sonrası dönüş (2 gün içinde +1R'ye gitti): {sum(t.stop_donus for t in st_)}/{len(st_)} "
              f"(%{100 * sum(t.stop_donus for t in st_) / len(st_):.0f})")
    win_r = [r for r in rs if r > 0]
    if win_r:
        print(f"Kazananların ortalaması: {sum(win_r) / len(win_r):+.2f}R | En büyük: {max(win_r):+.1f}R")
    m = [t.mfe_r for t in trades]
    print("Stop olmadan önce lehte en az ... gidenler: " + " · ".join(
        f"{k:g}R %{100 * sum(x >= k for x in m) / n:.0f}" for k in (0.5, 1, 2, 3, 5, 10)))
    for d in ("UP", "DOWN"):
        sub = [t for t in trades if t.direction == d]
        if sub:
            w = sum(t.r > 0 for t in sub)
            print(f"  {'Yükseliş' if d == 'UP' else 'Düşüş'}: {len(sub)} işlem, başarı %{100 * w / len(sub):.1f}, "
                  f"toplam {sum(t.r for t in sub):+.1f}R")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--entry", default="kapanis", choices=["kapanis", "limit"])
    ap.add_argument("--tp", type=float, default=2.0, help="hedef (R)")
    ap.add_argument("--exit", default="hedef", choices=["hedef", "choch", "boy", "kaydir", "kademeli", "mustafa", "yarim", "boyhedef", "mustafaboy"],
                    help="hedef = sabit R hedef, choch = hedef yok, ters ChoCh/BOS'ta çık, "
                         "boy = hedef dürbün boyunun --boy katı")
    ap.add_argument("--yildiz", action="store_true", help="Sabah/Akşam Yıldızı filtresi")
    ap.add_argument("--formasyon", default="durbun", choices=["durbun", "nal", "rastgele"],
                    help="durbun ya da nal (at nalı kutusuna dönüşte ChoCh + geri test)")
    ap.add_argument("--nal-mod", default="kutu", choices=["kutu", "hemen"],
                    help="kutu = kutuya dönüşte ChoCh, hemen = oluşur oluşmaz ChoCh (dürbün gibi)")
    ap.add_argument("--nal-gun", type=int, default=60, help="at nalı kutusu kaç gün geçerli")
    ap.add_argument("--fib", type=float, default=0.0, help=">0: Fibonacci geri çekilmesinden limit giriş (ör. 0.618)")
    ap.add_argument("--hedefler", default="1,2,3", help="exit=mustafa: hedefler (R), virgülle")
    ap.add_argument("--kosu", action="store_true", help="kademeli: son 1/4'ü kaydırmalı stopla taşı")
    ap.add_argument("--denge", type=float, default=-1.0, help=">=0: CMF alıcı/satıcı dengesi filtresi eşiği")
    ap.add_argument("--ilk-tp", type=float, default=0.5, help="exit=yarim: ilk kâr alma (R)")
    ap.add_argument("--ilk-oran", type=float, default=0.5, help="exit=yarim: ilk TP'de kapanan oran")
    ap.add_argument("--tp-adim", type=float, default=0.2, help="exit=kademeli: TP aralığı (R)")
    ap.add_argument("--stop-atr", type=float, default=1.5, help="model=hemen: stop = ATR × bu")
    ap.add_argument("--stop-yeri", default="atr", choices=["atr", "formasyon"],
                    help="model=hemen: atr ya da formasyon (dürbünün dibi/tepesi ± --stop-pay ATR)")
    ap.add_argument("--stop-pay", type=float, default=0.5)
    ap.add_argument("--stop-buffer", type=float, default=0.002, help="formasyon/dip stopuna eklenen pay (0.002 = %%0,2)")
    ap.add_argument("--stop-kapanis", type=int, default=0, help=">0: stop bu dakikalık mum kapanışıyla (15/60/240)")
    ap.add_argument("--acil-stop", type=float, default=2.0, help="kapanış stopunda iğneyle çalışan acil stop (R)")
    ap.add_argument("--max-risk", type=float, default=0.05, help="bundan uzak stoplu işlemler alınmaz (0.05 = %%5)")
    ap.add_argument("--kalite", action="store_true", help="T+B+P+H kalite filtresi (trend, BTC, geri çekilme, hacim)")
    ap.add_argument("--rejim", type=float, default=0.0, help=">0: genel piyasa yönü filtresi eşiği (ör. 0.6)")
    ap.add_argument("--rejim-ema", type=int, default=200, help="genişlik için EMA uzunluğu (4h mum)")
    ap.add_argument("--trend", type=int, default=0, help="üst TF EMA uzunluğu; sadece trend yönünde işlem")
    ap.add_argument("--fee", type=float, default=0.001, help="işlem başı komisyon+kayma (0.001 = %%0,1)")
    ap.add_argument("--stop", default="choch_mumu", choices=["choch_mumu", "dip"],
                    help="choch_mumu = ChoCh'u yapan mumun dibi/tepesi, dip = hareketi başlatan dip/tepe")
    ap.add_argument("--model", default="choch", choices=["choch", "test", "hemen"],
                    help="choch = alt TF ChoCh + geri test, test = dürbün gövde çizgisine test")
    ap.add_argument("--hacim", type=float, default=0.0, help="4. mum hacmi >= ortalamanın bu katı")
    ap.add_argument("--seviye", action="store_true", help="dürbün önemli seviyeye (PDL/PWL/WO...) değmeli")
    ap.add_argument("--rsi", type=float, default=0.0, help="yükselişte RSI <= bu, düşüşte >= 100-bu")
    ap.add_argument("--boy", type=float, default=2.0, help="exit=boy için dürbün boyu katı")
    ap.add_argument("--last", type=int, default=100, help="özet için son N işlem")
    ap.add_argument("--csv", help="tüm işlemleri CSV'ye yaz")
    ap.add_argument("--htf", default="4h", help="formasyon zaman dilimi; veri {klasör}/{htf}/COIN.parquet")
    ap.add_argument("--coins", help="virgülle; boşsa klasördeki hepsi")
    args = ap.parse_args()

    p = Params(entry=args.entry, tp_r=args.tp, exit=args.exit, boy_kat=args.boy, yildiz=args.yildiz,
               model=args.model, hacim=args.hacim, seviye=args.seviye, rsi=args.rsi,
               stop=args.stop, fee=args.fee, formasyon=args.formasyon, nal_gun=args.nal_gun,
               trend=args.trend, tp_adim=args.tp_adim, ilk_tp=args.ilk_tp, ilk_oran=args.ilk_oran,
               kosu=args.kosu, denge=args.denge, nal_mod=args.nal_mod, fib=args.fib,
               hedefler=tuple(float(x) for x in args.hedefler.split(",")),
               rejim=args.rejim, rejim_ema=args.rejim_ema, kalite=args.kalite,
               stop_atr=args.stop_atr, stop_yeri=args.stop_yeri, stop_pay=args.stop_pay,
               max_risk=args.max_risk, stop_kapanis=args.stop_kapanis, acil_stop=args.acil_stop,
               stop_buffer=args.stop_buffer)
    root = Path(args.data_dir)
    global H4
    HTF_AD[0] = args.htf
    H4 = {"1h": 1, "2h": 2, "4h": 4, "6h": 6, "8h": 8, "12h": 12, "1d": 24}[args.htf] * 3600 * 1000
    if p.rejim:
        BREADTH.update(compute_breadth(root, p.rejim_ema))
    if p.kalite:
        BTC_UP.update(compute_btc(root))
    coins = args.coins.split(",") if args.coins else sorted(f.stem for f in (root / "15m").glob("*.parquet"))
    stats = dict.fromkeys(["durbun", "choch_yok", "iptal", "ayni_choch", "choch", "risk_buyuk",
                           "geri_test_yok", "geri_test_bozuldu", "acik", "islem"], 0)
    trades: list[Trade] = []
    for coin in coins:
        h4, m15 = load(root / HTF_AD[0] / f"{coin}.parquet"), load(root / "15m" / f"{coin}.parquet")
        t = simulate(coin, h4, m15, p, stats)
        print(f"{coin}: {len(t)} işlem")
        trades += t
    trades.sort(key=lambda t: t.entry_time)

    print("\nHuni:", ", ".join(f"{k}={v}" for k, v in stats.items()))
    print(f"Giriş: {p.entry} | Hedef: {p.tp_r}R | Başabaş başarı oranı ≈ %{100 / (1 + p.tp_r):.1f} (komisyon hariç)")
    summarize(trades[-args.last:], f"SON {args.last} İŞLEM")
    summarize(trades, "TÜM İŞLEMLER")
    by_year: dict[str, list[Trade]] = {}
    for t in trades:
        by_year.setdefault(t.entry_time[:4], []).append(t)
    print("\nYıllara göre:")
    for y, ts in sorted(by_year.items()):
        w = sum(t.r > 0 for t in ts)
        print(f"  {y}: {len(ts):4d} işlem, başarı %{100 * w / len(ts):5.1f}, toplam {sum(t.r for t in ts):+7.1f}R")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csvmod.DictWriter(f, fieldnames=list(asdict(trades[0]).keys()))
            w.writeheader()
            w.writerows(asdict(t) for t in trades)
        print(f"\nCSV: {args.csv}")


if __name__ == "__main__":
    main()
