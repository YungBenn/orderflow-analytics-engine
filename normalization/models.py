from enum import Enum
from typing import Literal

from pydantic import BaseModel


class TradeEvent(BaseModel):
    """Normalized trade event from exchange."""

    timestamp: float  # Unix timestamp in seconds
    price: float  # Trade execution price
    quantity: float  # Volume transacted
    side: Literal["buy", "sell"]  # Aggressor side


class OrderBookLevel(BaseModel):
    """Single price level in orderbook."""

    price: float
    size: float


class OrderBookSnapshot(BaseModel):
    """Orderbook state at a point in time."""

    timestamp: float
    bids: list[OrderBookLevel]  # Sorted by price descending
    asks: list[OrderBookLevel]  # Sorted by price ascending


class MetricsSnapshot(BaseModel):
    """Point-in-time metrics snapshot."""

    timestamp: float
    price: float
    bid_volume: float  # Cumulative bid (sell) volume in USD
    ask_volume: float  # Cumulative ask (buy) volume in USD
    delta: float  # ask_volume - bid_volume
    trade_count: int


class WindowStats(BaseModel):
    """Aggregated statistics for a rolling time window."""

    window_size: int  # Window duration in seconds
    start_time: float
    end_time: float
    total_volume: float  # bid_volume + ask_volume
    delta: float  # Window delta
    cumulative_delta: float  # Running cumulative delta
    price_high: float
    price_low: float
    price_range: float  # price_high - price_low
    aggression_ratio: float  # ask_volume / bid_volume
    trade_count: int
    avg_trade_size: float


class SignalType(str, Enum):
    """Types of signals the engine can emit."""

    ABSORPTION = "ABSORPTION"
    DELTA_EXHAUSTION = "DELTA_EXHAUSTION"
    VOLUME_SPIKE = "VOLUME_SPIKE"


class Signal(BaseModel):
    """Signal emitted when pattern is detected."""

    signal_type: SignalType
    timestamp: float
    price: float
    window_size: int
    delta: float
    price_range: float
    confidence: float  # 0.0 to 1.0
    metadata: dict = {}
