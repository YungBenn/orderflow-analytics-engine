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


class LoggingConfig(BaseModel):
    level: str
    format: str


class Config(BaseModel):
    exchange: str
    symbol: str
    websocket: WebSocketConfig
    orderbook_depth: int
    windows: list[int]
    thresholds: ThresholdsConfig
    logging: LoggingConfig


def load_config(path: str = "config.yaml") -> Config:
    """Load configuration from YAML file."""
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(config_path) as f:
        data = yaml.safe_load(f)

    return Config.model_validate(data)
