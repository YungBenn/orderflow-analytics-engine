import logging
from dataclasses import dataclass, field

from normalization.models import OrderBookSnapshot, Signal, SignalType, WindowStats
from utils.config import ThresholdsConfig

logger = logging.getLogger("orderflow.signals")


@dataclass
class ActiveSignalState:
    """Tracks state of an active signal during cooldown period."""

    signal: Signal
    first_triggered_at: float
    last_updated_at: float
    initial_price: float
    confirmation_count: int = 1
    max_delta: float = 0.0
    max_window: int = 0
    max_confidence: float = 0.0
    contributing_windows: set[int] = field(default_factory=set)


class SignalEngine:
    """
    Evaluates window statistics and emits signals when patterns are detected.

    Currently implements absorption detection:
    - High delta (aggressive volume)
    - Low price range (price didn't move much)
    - Stable liquidity (orders absorbed, not cleared)
    """

    def __init__(self, thresholds: ThresholdsConfig):
        self.thresholds = thresholds
        self._last_orderbook: OrderBookSnapshot | None = None
        self._prev_bid_liquidity = 0.0
        self._prev_ask_liquidity = 0.0

        # De-duplication state: one active signal per direction
        self._active_signals: dict[str, ActiveSignalState] = {}
        self._cooldown_seconds = thresholds.signal_cooldown_seconds
        self._price_zone_percent = thresholds.price_zone_percent

    def update_orderbook(self, orderbook: OrderBookSnapshot) -> None:
        """
        Update orderbook state for liquidity analysis.

        Tracks top-of-book liquidity to detect absorption.
        """
        # Save previous liquidity levels before updating
        if self._last_orderbook:
            self._prev_bid_liquidity = sum(
                level.size for level in self._last_orderbook.bids[:5]
            )
            self._prev_ask_liquidity = sum(
                level.size for level in self._last_orderbook.asks[:5]
            )

        self._last_orderbook = orderbook

    def _is_liquidity_stable(self) -> bool:
        """
        Check if liquidity has remained stable.

        Stable liquidity during high delta = absorption (orders absorbed by resting limit orders).
        """
        if not self._last_orderbook or self._prev_bid_liquidity == 0:
            return False

        current_bid_liq = sum(level.size for level in self._last_orderbook.bids[:5])
        current_ask_liq = sum(level.size for level in self._last_orderbook.asks[:5])

        # Calculate percentage change in liquidity
        bid_change = (
            abs(current_bid_liq - self._prev_bid_liquidity) / self._prev_bid_liquidity
            if self._prev_bid_liquidity > 0
            else 0
        )
        ask_change = (
            abs(current_ask_liq - self._prev_ask_liquidity) / self._prev_ask_liquidity
            if self._prev_ask_liquidity > 0
            else 0
        )

        threshold = self.thresholds.liquidity_change_threshold
        return bid_change < threshold and ask_change < threshold

    def _is_within_price_zone(self, price: float, initial_price: float) -> bool:
        """Check if price is within ±price_zone_percent of initial price."""
        threshold = initial_price * self._price_zone_percent
        return abs(price - initial_price) <= threshold

    def _find_active_signal(
        self, direction: str, price: float, current_time: float
    ) -> ActiveSignalState | None:
        """
        Find an active signal for the given direction that is within cooldown
        and price zone.

        Returns the active signal state if found, None otherwise.
        """
        active = self._active_signals.get(direction)
        if active is None:
            return None

        # Check if cooldown has expired
        elapsed = current_time - active.first_triggered_at
        if elapsed >= self._cooldown_seconds:
            del self._active_signals[direction]
            return None

        # Check if within price zone
        if not self._is_within_price_zone(price, active.initial_price):
            # Price moved outside zone - treat as new event
            del self._active_signals[direction]
            return None

        return active

    def _update_active_signal(
        self,
        active: ActiveSignalState,
        window_stats: WindowStats,
        confidence: float,
        current_time: float,
    ) -> None:
        """Update metadata of an active signal when conditions re-trigger."""
        active.confirmation_count += 1
        active.last_updated_at = current_time
        active.contributing_windows.add(window_stats.window_size)

        # Track maximums
        current_abs_delta = abs(window_stats.delta)
        if current_abs_delta > active.max_delta:
            active.max_delta = current_abs_delta

        if window_stats.window_size > active.max_window:
            active.max_window = window_stats.window_size

        if confidence > active.max_confidence:
            active.max_confidence = confidence

        # Update the signal's metadata
        metadata = active.signal.metadata
        metadata["confirmation_count"] = active.confirmation_count
        metadata["max_delta"] = active.max_delta
        metadata["max_window"] = active.max_window
        metadata["max_confidence"] = active.max_confidence
        metadata["sustained_duration"] = current_time - active.first_triggered_at
        metadata["contributing_windows"] = sorted(active.contributing_windows)

    def _register_active_signal(
        self,
        signal: Signal,
        direction: str,
        price: float,
        window_size: int,
        confidence: float,
    ) -> None:
        """Register a newly emitted signal as active for de-duplication tracking."""
        active_state = ActiveSignalState(
            signal=signal,
            first_triggered_at=signal.timestamp,
            last_updated_at=signal.timestamp,
            initial_price=price,
            confirmation_count=1,
            max_delta=abs(signal.delta),
            max_window=window_size,
            max_confidence=confidence,
            contributing_windows={window_size},
        )

        # Initialize metadata fields
        signal.metadata["confirmation_count"] = 1
        signal.metadata["max_delta"] = abs(signal.delta)
        signal.metadata["max_window"] = window_size
        signal.metadata["max_confidence"] = confidence
        signal.metadata["sustained_duration"] = 0.0
        signal.metadata["contributing_windows"] = [window_size]

        self._active_signals[direction] = active_state

    def _cleanup_expired_signals(self, current_time: float) -> None:
        """Remove all active signals whose cooldown has expired."""
        expired = [
            direction
            for direction, active in self._active_signals.items()
            if current_time - active.first_triggered_at >= self._cooldown_seconds
        ]
        for direction in expired:
            del self._active_signals[direction]

    def evaluate(self, window_stats: WindowStats) -> list[Signal]:
        """
        Evaluate window statistics and return any detected signals.

        Absorption Detection Logic:
        IF abs(delta) > delta_threshold
           AND price_range < range_threshold
           AND liquidity_stable == true
        THEN emit ABSORPTION signal (with de-duplication)

        De-duplication: Signals with same direction and within ±0.1% of initial
        price are treated as a single logical event with a cooldown period.
        """
        signals: list[Signal] = []
        current_time = window_stats.end_time

        # Cleanup expired active signals
        self._cleanup_expired_signals(current_time)

        abs_delta = abs(window_stats.delta)

        # Check all absorption conditions
        delta_condition = abs_delta > self.thresholds.delta_threshold
        range_condition = window_stats.price_range < self.thresholds.range_threshold
        liquidity_condition = self._is_liquidity_stable()

        if delta_condition and range_condition and liquidity_condition:
            # Calculate confidence score based on how far above thresholds we are
            delta_intensity = abs_delta / (self.thresholds.delta_threshold * 2)
            price_efficiency = 1 - (
                window_stats.price_range / self.thresholds.range_threshold
            )
            confidence = min(1.0, (delta_intensity + price_efficiency) / 2)

            direction = "bullish" if window_stats.delta > 0 else "bearish"
            mid_price = (window_stats.price_high + window_stats.price_low) / 2

            # Check for de-duplication
            active = self._find_active_signal(direction, mid_price, current_time)

            if active is not None:
                # Signal is de-duplicated - update existing signal's metadata
                self._update_active_signal(active, window_stats, confidence, current_time)

                logger.debug(
                    f"ABSORPTION CONFIRMED | "
                    f"price={mid_price:,.2f} | "
                    f"delta={window_stats.delta:+,.0f} | "
                    f"window={window_stats.window_size}s | "
                    f"direction={direction} | "
                    f"confirmations={active.confirmation_count} | "
                    f"sustained={current_time - active.first_triggered_at:.1f}s"
                )
                return signals  # Empty - no new signal emitted

            # No active signal in cooldown - emit new signal
            signal = Signal(
                signal_type=SignalType.ABSORPTION,
                timestamp=window_stats.end_time,
                price=mid_price,
                window_size=window_stats.window_size,
                delta=window_stats.delta,
                price_range=window_stats.price_range,
                confidence=confidence,
                metadata={
                    "direction": direction,
                    "trade_count": window_stats.trade_count,
                    "total_volume": window_stats.total_volume,
                    "aggression_ratio": window_stats.aggression_ratio,
                },
            )

            # Register as active signal for de-duplication
            self._register_active_signal(
                signal, direction, mid_price, window_stats.window_size, confidence
            )
            signals.append(signal)

            logger.info(
                f"ABSORPTION DETECTED | "
                f"price={mid_price:,.2f} | "
                f"delta={window_stats.delta:+,.0f} | "
                f"range={window_stats.price_range:.2f} | "
                f"window={window_stats.window_size}s | "
                f"direction={direction} | "
                f"confidence={confidence:.2f}"
            )

        return signals

    def get_active_signals(self) -> list[Signal]:
        """
        Return list of currently active signals with updated metadata.

        Active signals are those within the cooldown period that have been
        confirmed by subsequent window evaluations.
        """
        return [active.signal for active in self._active_signals.values()]
