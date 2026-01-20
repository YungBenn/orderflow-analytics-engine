"""
Data models for signal outcome tracking.

These models track both real and random (control) signals through
their complete lifecycle, from emission to final horizon completion.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

from pydantic import BaseModel


class SignalSource(str, Enum):
    """Origin of the signal for statistical comparison."""

    REAL = "real"
    RANDOM = "random"


class HorizonResult(BaseModel):
    """Outcome metrics for a single time horizon."""

    horizon_seconds: int
    completion_timestamp: float

    # Core metrics
    final_price: float
    return_bps: float  # Basis points return from signal price

    # Excursion metrics
    mfe: float  # Maximum Favorable Excursion (best price in signal direction)
    mfe_bps: float
    mae: float  # Maximum Adverse Excursion (worst price against direction)
    mae_bps: float

    # Additional context
    price_at_horizon: float
    trade_count: int


class CompletedSignalRecord(BaseModel):
    """
    Final record for a fully tracked signal.

    Written to JSONL when all horizons complete (120s).
    """

    # Signal identification
    timestamp: float
    symbol: str
    signal_price: float
    direction: Literal["bullish", "bearish"]
    signal_source: SignalSource

    # Original signal metadata (for real signals)
    original_confidence: float | None = None
    original_delta: float | None = None
    original_window_size: int | None = None

    # Horizon results (keyed by horizon_seconds)
    horizons: dict[int, HorizonResult]

    # Summary metrics
    final_return_bps: float
    max_mfe_bps: float
    max_mae_bps: float

    def is_winner(self, horizon: int) -> bool:
        """Check if signal was profitable at given horizon."""
        if horizon not in self.horizons:
            return False
        return self.horizons[horizon].return_bps > 0


# Time horizons in seconds
TRACKING_HORIZONS = [5, 15, 30, 60, 120]
MAX_HORIZON = max(TRACKING_HORIZONS)


@dataclass
class ActiveTrackedSignal:
    """
    In-flight signal being tracked across price updates.

    Maintains running MFE/MAE and captures prices at horizon boundaries.
    """

    # Core identification
    signal_timestamp: float
    signal_price: float
    direction: Literal["bullish", "bearish"]
    signal_source: SignalSource
    symbol: str

    # Original signal data (None for random signals)
    original_confidence: float | None = None
    original_delta: float | None = None
    original_window_size: int | None = None

    # Tracking state per horizon
    horizon_mfe: dict[int, float] = field(default_factory=dict)
    horizon_mae: dict[int, float] = field(default_factory=dict)
    horizon_trade_count: dict[int, int] = field(default_factory=dict)
    horizon_completed: dict[int, HorizonResult | None] = field(default_factory=dict)

    # Price tracking
    last_price: float = 0.0

    def __post_init__(self) -> None:
        """Initialize tracking state for all horizons."""
        for h in TRACKING_HORIZONS:
            self.horizon_mfe[h] = 0.0
            self.horizon_mae[h] = 0.0
            self.horizon_trade_count[h] = 0
            self.horizon_completed[h] = None

        self.last_price = self.signal_price

    def update_price(self, current_price: float, current_time: float) -> list[int]:
        """
        Update tracking with new price observation.

        Returns list of horizon_seconds that just completed.
        """
        self.last_price = current_price
        completed_horizons: list[int] = []

        elapsed = current_time - self.signal_timestamp

        # Calculate favorable/adverse movement based on direction
        if self.direction == "bullish":
            # Bullish: higher = favorable, lower = adverse
            favorable_move = max(0.0, current_price - self.signal_price)
            adverse_move = max(0.0, self.signal_price - current_price)
        else:
            # Bearish: lower = favorable, higher = adverse
            favorable_move = max(0.0, self.signal_price - current_price)
            adverse_move = max(0.0, current_price - self.signal_price)

        # Update per-horizon tracking and check for completions
        for horizon in TRACKING_HORIZONS:
            if self.horizon_completed[horizon] is not None:
                continue  # Already completed

            if elapsed < horizon:
                # Still within horizon - update running MFE/MAE
                self.horizon_trade_count[horizon] += 1
                self.horizon_mfe[horizon] = max(self.horizon_mfe[horizon], favorable_move)
                self.horizon_mae[horizon] = max(self.horizon_mae[horizon], adverse_move)
            else:
                # Horizon just completed
                completed_horizons.append(horizon)
                self._complete_horizon(horizon, current_price, current_time)

        return completed_horizons

    def _complete_horizon(
        self, horizon: int, price_at_horizon: float, completion_time: float
    ) -> None:
        """Finalize metrics for a completed horizon."""
        # Calculate return based on direction
        if self.direction == "bullish":
            return_value = price_at_horizon - self.signal_price
        else:
            return_value = self.signal_price - price_at_horizon

        return_bps = (return_value / self.signal_price) * 10000
        mfe_bps = (self.horizon_mfe[horizon] / self.signal_price) * 10000
        mae_bps = (self.horizon_mae[horizon] / self.signal_price) * 10000

        self.horizon_completed[horizon] = HorizonResult(
            horizon_seconds=horizon,
            completion_timestamp=completion_time,
            final_price=price_at_horizon,
            return_bps=return_bps,
            mfe=self.horizon_mfe[horizon],
            mfe_bps=mfe_bps,
            mae=self.horizon_mae[horizon],
            mae_bps=mae_bps,
            price_at_horizon=price_at_horizon,
            trade_count=self.horizon_trade_count[horizon],
        )

    def is_fully_complete(self) -> bool:
        """Check if all horizons have completed (120s elapsed)."""
        return self.horizon_completed[MAX_HORIZON] is not None

    def to_completed_record(self) -> CompletedSignalRecord:
        """Convert to final JSONL-ready record."""
        horizons = {
            h: result
            for h, result in self.horizon_completed.items()
            if result is not None
        }

        # Calculate summary metrics
        final_return = horizons[MAX_HORIZON].return_bps if MAX_HORIZON in horizons else 0.0
        max_mfe = max((r.mfe_bps for r in horizons.values()), default=0.0)
        max_mae = max((r.mae_bps for r in horizons.values()), default=0.0)

        return CompletedSignalRecord(
            timestamp=self.signal_timestamp,
            symbol=self.symbol,
            signal_price=self.signal_price,
            direction=self.direction,
            signal_source=self.signal_source,
            original_confidence=self.original_confidence,
            original_delta=self.original_delta,
            original_window_size=self.original_window_size,
            horizons=horizons,
            final_return_bps=final_return,
            max_mfe_bps=max_mfe,
            max_mae_bps=max_mae,
        )
