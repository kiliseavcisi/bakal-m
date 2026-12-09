"""Tek giris noktasi.
  KutuBot.exe              -> masaustu panel
  KutuBot.exe web          -> web panel
  KutuBot.exe bot          -> konsol botu
  KutuBot.exe backtest ... -> geri test (+ ML veri toplama)
  KutuBot.exe train        -> ML egitimi"""
from __future__ import annotations
import sys, argparse
from datetime import datetime, timezone
from config import settings
from core.candles import CONFIRM_TF


def cmd_backtest(a):
    from data.binance import BinanceData
    from backtest.engine import run_symbol
    from backtest.report import full_report, print_report
    to_ms = lambda d: int(datetime.strptime(d, "%Y-%m-%d")
                          .replace(tzinfo=timezone.utc).timestamp() * 1000)
    s = settings
    api = BinanceData(s.data_primary, s.data_fallback)
    start, end = to_ms(a.start), to_ms(a.end)
    syms = ([x.strip().upper() for x in a.symbols.split(",")] if a.symbols
            else api.top_usdt_perps(a.top))
    btc4h = api.klines_range("BTCUSDT", "4h", start - 250 * 4 * 3600_000, end)
    all_t, collect = [], []
    for tf in ([a.box_tf] if a.box_tf else s.tf_list):
        print(f"\n### Kutu {tf} / onay {CONFIRM_TF[tf]} ###")
        for sym in syms:
            try:
                box_c = api.klines_range(sym, tf, start, end)
                conf_c = api.klines_range(sym, CONFIRM_TF[tf], start, end)
                coin4h = api.klines_range(sym, "4h", start - 60 * 4 * 3600_000, end)
                t = run_symbol(sym, tf, box_c, conf_c, coin4h, btc4h, s, None, collect)
                print(f"  {sym}: {len(t)} islem")
                all_t.extend(t)
            except Exception as e:
                print(f"  {sym} atlandi: {e}")
    print_report(full_report(all_t))
    print(f"\nML veri seti: {s.ds_path}")


def cmd_train(a):
    from ml.train import main as train_main
    train_main(settings)


def cmd_bot(a):
    from live.scanner import get_engine
    e = get_engine(settings); e.start()
    print("Bot calisiyor. Durdurmak icin Ctrl+C.")
    try:
        while True:
            import time; time.sleep(5)
    except KeyboardInterrupt:
        e.stop(); print("Durduruldu.")


def main():
    argv = sys.argv[1:]
    if not argv:
        from ui.desktop import main as ui_main
        return ui_main()
    p = argparse.ArgumentParser(prog="KutuBot")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("panel"); sub.add_parser("bot"); sub.add_parser("train")
    w = sub.add_parser("web"); w.add_argument("--port", type=int, default=8777)
    b = sub.add_parser("backtest")
    b.add_argument("--symbols", default=""); b.add_argument("--top", type=int, default=30)
    b.add_argument("--box-tf", dest="box_tf", default="")
    b.add_argument("--start", default="2023-01-01")
    b.add_argument("--end", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    a = p.parse_args(argv)
    if a.cmd == "backtest":
        return cmd_backtest(a)
    if a.cmd == "train":
        return cmd_train(a)
    if a.cmd == "bot":
        return cmd_bot(a)
    if a.cmd == "web":
        from web.server import main as web_main
        return web_main(a.port)
    from ui.desktop import main as ui_main
    ui_main()


if __name__ == "__main__":
    main()
