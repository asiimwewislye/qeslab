"""
QES Settings — Pydantic v2
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Paths
    DATA_RAW_PATH: str = "/root/qeslab/data/raw"
    DATA_RESAMPLED_PATH: str = "/root/qeslab/data/resampled"
    MEMORY_DB_PATH: str = "/root/qeslab/memory"

    # Backtesting
    BACKTEST_TRAIN_RATIO: float = 0.7
    BACKTEST_WALK_FORWARD_WINDOWS: int = 4
    BACKTEST_MONTE_CARLO_RUNS: int = 1000

    # Forex
    FOREX_MIN_WIN_RATE: float = 0.52
    FOREX_MIN_SHARPE: float = 1.2
    FOREX_MIN_PROFIT_FACTOR: float = 1.5
    FOREX_MAX_DD: float = 0.15
    FOREX_MIN_TRADES: int = 30
    FOREX_DAILY_LOSS_HALT: float = 0.05
    FOREX_WEEKLY_CIRCUIT_BREAKER: float = 0.10

    # Binary
    BINARY_PAYOUT: float = 0.89
    BINARY_MIN_EV: float = 0.08
    BINARY_MIN_TRADES: int = 50
    BINARY_MAX_CONSECUTIVE_LOSSES: int = 5
    BINARY_5M_MIN_WIN_RATE: float = 0.62
    BINARY_10M_MIN_WIN_RATE: float = 0.58
    BINARY_BREAKEVEN_WR: float = 0.529
    BINARY_DAILY_LOSS_HALT: float = 0.10

    # Risk
    KELLY_FRACTION: float = 0.25
    MAX_RISK_PER_TRADE: float = 0.02
    MAX_PORTFOLIO_HEAT_FOREX: float = 0.20
    MAX_PORTFOLIO_HEAT_BINARY: float = 0.30

    # Signals
    SIGNAL_EXPIRY_M15: int = 15
    SIGNAL_EXPIRY_H1: int = 60
    SIGNAL_EXPIRY_H4: int = 240
    SIGNAL_EXPIRY_D1: int = 1440

    # Sessions
    SESSION_LONDON_START: str = "07:00"
    SESSION_NY_START: str = "12:00"
    OVERLAP_LONDON_NY_START: str = "13:00"
    OVERLAP_LONDON_NY_END: str = "16:00"

    # Streams
    STREAM_FOREX_ENABLED: bool = True
    STREAM_BINARY_ENABLED: bool = True
    STREAM_DAY_ENABLED: bool = True
    STREAM_SWING_ENABLED: bool = True
    STREAM_BINARY_5M_ENABLED: bool = True
    STREAM_BINARY_10M_ENABLED: bool = True

    # Spreads
    SPREAD_EURUSD: float = 0.8
    SPREAD_GBPUSD: float = 1.0
    SPREAD_USDJPY: float = 0.9
    SPREAD_AUDUSD: float = 1.2
    SPREAD_USDCAD: float = 1.5
    SPREAD_USDCHF: float = 1.3
    SPREAD_NZDUSD: float = 1.4
    SPREAD_EURJPY: float = 1.1
    SPREAD_GBPJPY: float = 1.3
    SPREAD_AUDJPY: float = 1.4
    SPREAD_CADJPY: float = 1.5
    SPREAD_CHFJPY: float = 1.2
    SPREAD_NZDJPY: float = 1.6
    SPREAD_EURGBP: float = 1.0

    # Pocket Manager
    PM_POLL_INTERVAL: int = 60
    PM_DD_ALERT_THRESHOLD: float = 0.8
    PM_COOLDOWN_MINUTES: int = 30

    # Dashboard
    DASHBOARD_PORT: int = 8000
    WEBSOCKET_PORT: int = 8001

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALLOWED_USER_IDS: str = ""

    # Misc
    SEED: int = 42
    WALK_FORWARD_INCREMENT_MONTHS: int = 1

    # LLM keys (ignore extra)
    tokenmix_api_key: Optional[str] = None
    tokenmix_base_url: Optional[str] = None
    groq_api_key: Optional[str] = None
    groq_base_url: Optional[str] = None
    gemini_key_1: Optional[str] = None
    gemini_key_2: Optional[str] = None
    gemini_key_3: Optional[str] = None
    gemini_base_url: Optional[str] = None
    researcher_model: Optional[str] = None
    researcher_provider: Optional[str] = None
    researcher_thinking: Optional[str] = None
    researcher_max_tokens: Optional[str] = None
    auditor_model: Optional[str] = None
    auditor_provider: Optional[str] = None
    auditor_thinking: Optional[str] = None
    auditor_max_tokens: Optional[str] = None
    evolver_model: Optional[str] = None
    evolver_provider: Optional[str] = None
    evolver_thinking: Optional[str] = None
    evolver_max_tokens: Optional[str] = None

    class Config:
        env_file = "/root/qeslab/.env"
        env_file_encoding = "utf-8"
        extra = "allow"  # Allow extra keys from .env

settings = Settings()
