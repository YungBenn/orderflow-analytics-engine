"""
Poisson-based random signal generator for statistical baseline.

Generates control signals using a Poisson process to create a
statistically independent baseline for comparing real signal performance.
"""

import logging
import random
from dataclasses import dataclass, field
from typing import Literal

logger = logging.getLogger("orderflow.tracking.poisson")


@dataclass
class LambdaEstimator:
    """
    Adaptive lambda (rate) estimator based on observed real signals.

    Uses exponential moving average to track signal rate over time,
    adapting to changing market conditions.
    """

    warmup_signals: int = 10
    ema_alpha: float = 0.1
    min_lambda: float = 0.001  # ~1 signal per 1000 seconds
    max_lambda: float = 0.5  # ~1 signal per 2 seconds

    # State
    signal_count: int = 0
    first_signal_time: float | None = None
    last_signal_time: float | None = None
    current_lambda: float = 0.0
    _ema_interval: float = 0.0

    def record_signal(self, timestamp: float) -> None:
        """Record observation of a real signal."""
        self.signal_count += 1

        if self.first_signal_time is None:
            self.first_signal_time = timestamp
            self.last_signal_time = timestamp
            return

        # Calculate inter-arrival time
        interval = timestamp - self.last_signal_time
        self.last_signal_time = timestamp

        if interval <= 0:
            return

        # Update EMA of intervals
        if self._ema_interval == 0:
            self._ema_interval = interval
        else:
            self._ema_interval = (
                self.ema_alpha * interval + (1 - self.ema_alpha) * self._ema_interval
            )

        # Lambda = 1 / mean_interval
        if self._ema_interval > 0:
            raw_lambda = 1.0 / self._ema_interval
            self.current_lambda = max(
                self.min_lambda, min(self.max_lambda, raw_lambda)
            )

    def is_ready(self) -> bool:
        """Check if enough signals observed to start generating randoms."""
        return self.signal_count >= self.warmup_signals

    def get_lambda(self) -> float:
        """Get current estimated lambda (signals per second)."""
        return self.current_lambda


@dataclass
class PoissonSignalGenerator:
    """
    Generates random signals following a Poisson process.

    The Poisson process is parameterized by lambda (rate), which is
    adaptively estimated from observed real signal frequency.
    """

    symbol: str
    lambda_estimator: LambdaEstimator = field(default_factory=LambdaEstimator)

    # Generator state
    _next_signal_time: float | None = None
    _generated_count: int = 0

    def notify_real_signal(self, timestamp: float) -> None:
        """Notify generator that a real signal was observed."""
        self.lambda_estimator.record_signal(timestamp)

        # Initialize next signal time after warmup
        if self.lambda_estimator.is_ready() and self._next_signal_time is None:
            self._schedule_next_signal(timestamp)

    def _schedule_next_signal(self, current_time: float) -> None:
        """Schedule the next random signal using exponential inter-arrival."""
        lam = self.lambda_estimator.get_lambda()
        if lam <= 0:
            return

        # Sample from exponential distribution
        inter_arrival = random.expovariate(lam)
        self._next_signal_time = current_time + inter_arrival

        logger.debug(
            f"Random signal scheduled | "
            f"lambda={lam:.4f}/s | "
            f"next_in={inter_arrival:.1f}s"
        )

    def check_and_generate(
        self, current_time: float, current_mid_price: float
    ) -> dict | None:
        """
        Check if a random signal should be generated.

        Returns signal dict if triggered, None otherwise.
        """
        if not self.lambda_estimator.is_ready():
            return None

        if self._next_signal_time is None:
            self._schedule_next_signal(current_time)
            return None

        if current_time < self._next_signal_time:
            return None

        # Time to generate a signal
        self._generated_count += 1

        # Random direction: 50/50 bullish/bearish
        direction: Literal["bullish", "bearish"] = random.choice(
            ["bullish", "bearish"]
        )

        signal = {
            "timestamp": current_time,
            "price": current_mid_price,
            "direction": direction,
            "source": "random",
            "generator_lambda": self.lambda_estimator.get_lambda(),
            "generator_count": self._generated_count,
        }

        logger.info(
            f"RANDOM SIGNAL | "
            f"price={current_mid_price:,.2f} | "
            f"direction={direction} | "
            f"lambda={self.lambda_estimator.get_lambda():.4f}/s | "
            f"count={self._generated_count}"
        )

        # Schedule next signal
        self._schedule_next_signal(current_time)

        return signal

    def get_stats(self) -> dict:
        """Get generator statistics for logging."""
        return {
            "real_signal_count": self.lambda_estimator.signal_count,
            "random_signal_count": self._generated_count,
            "current_lambda": self.lambda_estimator.get_lambda(),
            "is_ready": self.lambda_estimator.is_ready(),
        }
