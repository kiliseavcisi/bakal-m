import os, pathlib
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import secrets_store

VERSION = "2.1.0"

APP_DIR = pathlib.Path(os.getenv("APPDATA", pathlib.Path.home())) / "KutuBot"
APP_DIR.mkdir(parents=True, exist_ok=True)
ENV_PATH = APP_DIR / ".env"
if not ENV_PATH.exists() and pathlib.Path(".env").exists():
    ENV_PATH.write_text(pathlib.Path(".env").read_text(encoding="utf-8"), encoding="utf-8")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ENV_PATH), extra="ignore")
    app_tz: str = "Europe/Istanbul"
    universe_size: int = 150
    box_tfs: str = "15m,1h,4h,1d,1w"
    scan_interval_min: int = 5
    data_primary: str = "https://fapi.binance.com"
    data_fallback: str = "https://data-api.binance.vision"
    allow_trades_on_fallback: bool = False
    live_trading: bool = False         # GERCEK emir (varsayilan kapali)
    binance_api_key: str = ""
    binance_api_secret: str = ""
    binance_testnet: bool = True       # once testnet
    signal_only: bool = True           # sadece Telegram sinyali, sanal islem yok
    telegram_enabled: bool = False
    telegram_token: str = ""
    telegram_chat_id: str = ""
    start_balance: float = 10000
    risk_pct_per_trade: float = 0.01
    max_open_trades: int = 5
    max_pending_orders: int = 10
    max_same_direction: int = 4
    daily_loss_stop_r: float = -3
    dd_throttle_r: float = -6
    dd_throttle_mult: float = 0.5
    kelly_cap: float = 0.5
    max_leverage: float = 10
    maint_margin_rate: float = 0.005
    liq_buffer_mult: float = 2.0
    min_body_ratio: float = 0.15
    allow_doji_in_pattern: bool = False
    durbun_body_mode: str = "directional"   # directional | both
    test_mode: str = "middle"             # middle | box
    durbun_body_tol: float = 0.0005
    durbun_thrust: float = 0.0
    horseshoe_engulf: bool = True      # 4. mum govdesi 3.yu yutar (kural)
    horseshoe_strict: bool = False     # 1,4 govdesi 2,3'ten buyuk (kalite, kural degil)
    horseshoe_4gt1: bool = False       # 4. mum 1.den buyuk (kalite, kural degil)
    box_use_wicks: bool = False
    box_min_height_pct: float = 0.003
    box_max_height_pct: float = 0.12
    swing_lookback: int = 2
    return_window_15m: int = 12
    return_window_1h: int = 48
    return_window_4h: int = 168
    return_window_1d: int = 504
    return_window_1w: int = 2160
    fib_entry: float = 0.618
    entry_order_ttl_hours: int = 6
    entry_ttl_scale: bool = True
    cancel_on_1r_away: bool = True
    min_stop_pct: float = 0.01
    max_stop_pct: float = 0.06
    stop_wick_buffer: float = 0.001
    atr_period: int = 14
    atr_stop_mult: float = 1.2
    trail_mode: str = "hybrid"
    trail_step_r: float = 1.0
    be_buffer_r: float = 0.05
    chandelier_mult: float = 3.0
    trail_trigger_mode: str = "close"
    partial_tp_enabled: bool = False
    tp1_r: float = 1.5
    tp1_frac: float = 0.4
    tp2_r: float = 3.0
    tp2_frac: float = 0.3
    max_hold_days: int = 10
    filter_btc_regime: bool = True
    filter_btc_crash: bool = True
    btc_crash_pct: float = 0.15
    filter_coin_ema50: bool = True
    ema_slope_bars: int = 5
    filter_volume: bool = True
    volume_mult: float = 1.5
    volume_lookback: int = 96
    filter_taker_balance: bool = True
    taker_missing_policy: str = "fail"
    filter_funding: bool = False
    funding_max_abs: float = 0.0015
    ml_mode: str = "collect"
    ml_threshold: float = 0.55
    coin_whitelist: str = ""             # bos = hepsi; doluysa sadece bunlar (BTC,ETH,...)
    coin_blacklist: str = "NVDAB,SOXLB,SPCXB,SNDKB,MSTRB,CRCLB,MUB,KORUB,ANTB,GOOGLB,USD1,RLUSD"
    tg_routes: str = ""                  # {"chat_id": ["sinyal","islem","hata","ozet"]} bos = hepsi
    durbun_body_ref: str = "max"         # max: dis mumlarin yuksek ucu, min: dusuk ucu
    bobin_enabled: bool = False          # test sonucuna gore acilir (docs: BOBIN_TEST.md)
    bobin_min: int = 5
    bobin_max: int = 10
    bobin_alt: float = 0.6               # komsu mum renk degisimi orani
    bobin_max_atr: float = 4.0           # kume govde yuksekligi <= x ATR
    bobin_thrust: float = 1.5            # cikis mumu govdesi >= x ortalama kume govdesi
    bobin_vol: float = 1.5               # cikis mumu hacmi >= x ortalama kume hacmi
    ml_min_train: int = 400
    ml_size_scaling: bool = False
    ml_max_size_mult: float = 1.5
    fee_bps: float = 5
    slippage_bps: float = 3
    funding_bps_per_8h: float = 1.0

    @field_validator("telegram_token", "binance_api_key", "binance_api_secret", mode="after")
    @classmethod
    def _dec(cls, v):
        return secrets_store.decrypt(v)

    @property
    def db_path(self): return str(APP_DIR / "kutubot.db")
    @property
    def ds_path(self): return str(APP_DIR / "ml_dataset.csv")
    @property
    def model_path(self): return str(APP_DIR / "model.pkl")
    @property
    def tf_list(self): return [x.strip() for x in self.box_tfs.split(",") if x.strip()]

    def return_window_hours(self, tf: str) -> int:
        return {"15m": self.return_window_15m, "1h": self.return_window_1h, "4h": self.return_window_4h,
                "1d": self.return_window_1d, "1w": self.return_window_1w}[tf]


settings = Settings()
