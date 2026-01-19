import logging

from normalization.models import OrderBookSnapshot, Signal, SignalType, WindowStats
from utils.config import ThresholdsConfig

logger = logging.getLogger("orderflow.signals")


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

    def evaluate(self, window_stats: WindowStats) -> list[Signal]:
        """
        Evaluate window statistics and return any detected signals.

        Absorption Detection Logic:
        IF abs(delta) > delta_threshold
           AND price_range < range_threshold
           AND liquidity_stable == true
        THEN emit ABSORPTION signal
        """
        signals: list[Signal] = []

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
