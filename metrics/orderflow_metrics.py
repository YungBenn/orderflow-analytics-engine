from normalization.models import MetricsSnapshot, TradeEvent


class OrderflowMetrics:
    """
    Stateless orderflow metrics calculator.

    Tracks bid/ask volumes and computes derived metrics like delta
    and aggression ratio. Can be reset for window-based calculations.
    """

    def __init__(self):
        self._bid_volume = 0.0  # Volume from sell aggressors (hitting bids)
        self._ask_volume = 0.0  # Volume from buy aggressors (lifting asks)
        self._trade_count = 0
        self._last_price = 0.0
        self._last_timestamp = 0.0

    def reset(self) -> None:
        """Reset metrics for new window."""
        self._bid_volume = 0.0
        self._ask_volume = 0.0
        self._trade_count = 0

    def process_trade(self, trade: TradeEvent) -> None:
        """
        Process a single trade event.

        Volume is calculated in USD notional (price * quantity).
        - "buy" side means buyer is aggressor (lifting asks) -> ask_volume
        - "sell" side means seller is aggressor (hitting bids) -> bid_volume
        """
        notional = trade.price * trade.quantity

        if trade.side == "buy":
            self._ask_volume += notional
        else:
            self._bid_volume += notional

        self._trade_count += 1
        self._last_price = trade.price
        self._last_timestamp = trade.timestamp

    @property
    def delta(self) -> float:
        """
        Delta = Ask Volume - Bid Volume.

        Positive delta = net buying pressure (more aggressive buyers).
        Negative delta = net selling pressure (more aggressive sellers).
        """
        return self._ask_volume - self._bid_volume

    @property
    def total_volume(self) -> float:
        """Total traded volume in USD notional."""
        return self._ask_volume + self._bid_volume

    @property
    def aggression_ratio(self) -> float:
        """
        Aggression ratio = Ask Volume / Bid Volume.

        > 1.0 means more aggressive buying.
        < 1.0 means more aggressive selling.
        """
        if self._bid_volume == 0:
            return float("inf") if self._ask_volume > 0 else 1.0
        return self._ask_volume / self._bid_volume

    def snapshot(self) -> MetricsSnapshot:
        """
        Get current metrics snapshot.

        Raises ValueError if no trades have been processed.
        Invariant: Never uses system time to preserve replay determinism.
        """
        if self._last_timestamp == 0.0:
            raise ValueError("No trades processed yet - cannot create snapshot")

        return MetricsSnapshot(
            timestamp=self._last_timestamp,
            price=self._last_price,
            bid_volume=self._bid_volume,
            ask_volume=self._ask_volume,
            delta=self.delta,
            trade_count=self._trade_count,
        )
