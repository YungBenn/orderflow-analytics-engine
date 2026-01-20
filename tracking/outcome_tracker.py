"""
Outcome tracking engine for signal performance measurement.

Tracks both real and random signals across multiple time horizons,
computing MFE/MAE and final returns for statistical analysis.
"""

import logging
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from normalization.models import Signal, TradeEvent

from .models import (
    MAX_HORIZON,
    ActiveTrackedSignal,
    CompletedSignalRecord,
    SignalSource,
)
from .poisson_generator import PoissonSignalGenerator

logger = logging.getLogger("orderflow.tracking.outcome")


@dataclass
class OutcomeTracker:
    """
    Central coordinator for signal outcome tracking.

    Manages:
    - Active signal tracking with price updates
    - Random signal generation via Poisson process
    - Completion callbacks for JSONL writing
    """

    symbol: str
    on_signal_complete: Callable[[CompletedSignalRecord], None] | None = None

    # Internal state
    poisson_generator: PoissonSignalGenerator = field(init=False)
    _active_signals: deque[ActiveTrackedSignal] = field(
        default_factory=lambda: deque(maxlen=1000)
    )
    _current_mid_price: float = 0.0
    _last_cleanup_time: float = 0.0

    # Statistics
    _real_signals_tracked: int = 0
    _random_signals_tracked: int = 0
    _signals_completed: int = 0

    def __post_init__(self) -> None:
        self.poisson_generator = PoissonSignalGenerator(symbol=self.symbol)

    def track_real_signal(self, signal: Signal) -> None:
        """
        Begin tracking a real signal emitted by SignalEngine.

        Args:
            signal: The Signal object from SignalEngine.evaluate()
        """
        direction = signal.metadata.get("direction", "bullish")

        tracked = ActiveTrackedSignal(
            signal_timestamp=signal.timestamp,
            signal_price=signal.price,
            direction=direction,
            signal_source=SignalSource.REAL,
            symbol=self.symbol,
            original_confidence=signal.confidence,
            original_delta=signal.delta,
            original_window_size=signal.window_size,
        )

        self._active_signals.append(tracked)
        self._real_signals_tracked += 1

        # Notify Poisson generator for lambda estimation
        self.poisson_generator.notify_real_signal(signal.timestamp)

        logger.debug(
            f"Tracking REAL signal | "
            f"price={signal.price:,.2f} | "
            f"direction={direction} | "
            f"active_count={len(self._active_signals)}"
        )

    def _track_random_signal(
        self, timestamp: float, price: float, direction: str
    ) -> None:
        """Begin tracking a randomly generated signal."""
        tracked = ActiveTrackedSignal(
            signal_timestamp=timestamp,
            signal_price=price,
            direction=direction,
            signal_source=SignalSource.RANDOM,
            symbol=self.symbol,
        )

        self._active_signals.append(tracked)
        self._random_signals_tracked += 1

        logger.debug(
            f"Tracking RANDOM signal | "
            f"price={price:,.2f} | "
            f"direction={direction} | "
            f"active_count={len(self._active_signals)}"
        )

    def update_price(self, trade: TradeEvent) -> list[CompletedSignalRecord]:
        """
        Update all active signals with new price observation.

        Called on every trade to:
        1. Update MFE/MAE for all active signals
        2. Check for horizon completions
        3. Generate random signals if Poisson timer fires
        4. Return any fully completed signals

        Args:
            trade: The incoming trade event

        Returns:
            List of signals that completed all horizons (120s elapsed)
        """
        self._current_mid_price = trade.price
        current_time = trade.timestamp
        completed_records: list[CompletedSignalRecord] = []

        # Check for random signal generation
        random_signal = self.poisson_generator.check_and_generate(
            current_time=current_time,
            current_mid_price=trade.price,
        )
        if random_signal:
            self._track_random_signal(
                timestamp=random_signal["timestamp"],
                price=random_signal["price"],
                direction=random_signal["direction"],
            )

        # Update all active signals
        signals_to_remove: list[int] = []

        for idx, tracked in enumerate(self._active_signals):
            # Update tracking with new price
            completed_horizons = tracked.update_price(trade.price, current_time)

            # Log horizon completions
            for horizon in completed_horizons:
                result = tracked.horizon_completed[horizon]
                if result:
                    logger.debug(
                        f"Horizon {horizon}s complete | "
                        f"source={tracked.signal_source.value} | "
                        f"return={result.return_bps:+.1f}bps | "
                        f"MFE={result.mfe_bps:.1f}bps | "
                        f"MAE={result.mae_bps:.1f}bps"
                    )

            # Check if fully complete (120s horizon done)
            if tracked.is_fully_complete():
                completed_record = tracked.to_completed_record()
                completed_records.append(completed_record)
                signals_to_remove.append(idx)
                self._signals_completed += 1

                # Invoke callback for JSONL writing
                if self.on_signal_complete:
                    self.on_signal_complete(completed_record)

        # Remove completed signals (iterate in reverse to preserve indices)
        for idx in reversed(signals_to_remove):
            del self._active_signals[idx]

        # Periodic cleanup of stale signals (safety net)
        if current_time - self._last_cleanup_time > 300:
            self._cleanup_stale_signals(current_time)
            self._last_cleanup_time = current_time

        return completed_records

    def _cleanup_stale_signals(self, current_time: float) -> None:
        """Remove signals that are way past their tracking window."""
        max_age = MAX_HORIZON + 60  # 120s + 60s buffer

        initial_count = len(self._active_signals)
        self._active_signals = deque(
            (
                s
                for s in self._active_signals
                if current_time - s.signal_timestamp < max_age
            ),
            maxlen=1000,
        )

        removed = initial_count - len(self._active_signals)
        if removed > 0:
            logger.warning(
                f"Cleaned up {removed} stale signals | "
                f"active={len(self._active_signals)}"
            )

    def get_stats(self) -> dict:
        """Get tracking statistics for periodic reporting."""
        return {
            "active_signals": len(self._active_signals),
            "real_signals_tracked": self._real_signals_tracked,
            "random_signals_tracked": self._random_signals_tracked,
            "signals_completed": self._signals_completed,
            "current_mid_price": self._current_mid_price,
            "poisson_stats": self.poisson_generator.get_stats(),
        }

    def get_current_mid_price(self) -> float:
        """Get the most recent mid-price observation."""
        return self._current_mid_price
