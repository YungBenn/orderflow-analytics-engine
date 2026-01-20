from pathlib import Path

import yaml
from pydantic import BaseModel


class WebSocketConfig(BaseModel):
    trade_stream: str
    orderbook_stream: str


class ThresholdsConfig(BaseModel):
    delta_threshold: float
    range_threshold: float
    volume_spike_multiplier: float
    liquidity_change_threshold: float
    signal_cooldown_seconds: float = 15.0
    price_zone_percent: float = 0.001  # 0.1%


class LoggingConfig(BaseModel):
    level: str
    format: str


class TrackingConfig(BaseModel):
    """Configuration for signal outcome tracking."""

    enabled: bool = True
    output_dir: str = "data/signals"
    horizons: list[int] = [5, 15, 30, 60, 120]
    poisson_warmup_signals: int = 10
    poisson_ema_alpha: float = 0.1
    poisson_min_lambda: float = 0.001
    poisson_max_lambda: float = 0.5
    summary_interval_seconds: float = 300.0


class Config(BaseModel):
    exchange: str
    symbol: str
    websocket: WebSocketConfig
    orderbook_depth: int
    windows: list[int]
    thresholds: ThresholdsConfig
    logging: LoggingConfig
    tracking: TrackingConfig = TrackingConfig()


def load_config(path: str = "config.yaml") -> Config:
    """Load configuration from YAML file."""
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(config_path) as f:
        data = yaml.safe_load(f)

    return Config.model_validate(data)
