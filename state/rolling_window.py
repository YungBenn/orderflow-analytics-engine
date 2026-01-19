from collections import deque

from normalization.models import TradeEvent, WindowStats


class RollingWindow:
    """
    Rolling time window for trade events.

    Uses a deque to efficiently maintain trades within a time window.
    Old trades are automatically pruned when new trades are added.
    """

    def __init__(self, window_seconds: int):
        self.window_seconds = window_seconds
        self._trades: deque[TradeEvent] = deque()
        self._cumulative_delta = 0.0

    def add(self, trade: TradeEvent) -> None:
        """Add a trade and prune old trades outside the window."""
        # Accumulate delta exactly once per trade at insertion time
        # Invariant: _cumulative_delta is modified ONLY here, never in aggregate()
        notional = trade.price * trade.quantity
        if trade.side == "buy":
            self._cumulative_delta += notional
        else:
            self._cumulative_delta -= notional

        self._trades.append(trade)
        self._prune(trade.timestamp)

    def _prune(self, current_time: float) -> None:
        """Remove trades outside the time window."""
        cutoff = current_time - self.window_seconds
        while self._trades and self._trades[0].timestamp < cutoff:
            self._trades.popleft()

    def aggregate(self) -> WindowStats | None:
        """
        Compute aggregate statistics for the current window.

        Returns None if there are no trades in the window.
        """
        if not self._trades:
            return None

        bid_volume = 0.0
        ask_volume = 0.0
        prices: list[float] = []

        for trade in self._trades:
            notional = trade.price * trade.quantity
            if trade.side == "buy":
                ask_volume += notional
            else:
                bid_volume += notional
            prices.append(trade.price)

        delta = ask_volume - bid_volume
        # Note: _cumulative_delta is accumulated in add(), not here
        total_volume = ask_volume + bid_volume
        trade_count = len(self._trades)

        price_high = max(prices)
        price_low = min(prices)
        price_range = price_high - price_low

        # Avoid division by zero
        aggression_ratio = (ask_volume / bid_volume) if bid_volume > 0 else float("inf")
        avg_trade_size = total_volume / trade_count if trade_count > 0 else 0.0

        return WindowStats(
            window_size=self.window_seconds,
            start_time=self._trades[0].timestamp,
            end_time=self._trades[-1].timestamp,
            total_volume=total_volume,
            delta=delta,
            cumulative_delta=self._cumulative_delta,
            price_high=price_high,
            price_low=price_low,
            price_range=price_range,
            aggression_ratio=aggression_ratio,
            trade_count=trade_count,
            avg_trade_size=avg_trade_size,
        )


class WindowManager:
    """
    Manages multiple rolling windows of different sizes.

    Provides a unified interface to add trades to all windows
    and retrieve statistics from each.
    """

    def __init__(self, window_sizes: list[int]):
        """
        Initialize manager with specified window sizes.

        Args:
            window_sizes: List of window durations in seconds (e.g., [1, 5, 30, 60])
        """
        self.windows = {size: RollingWindow(size) for size in window_sizes}

    def add_trade(self, trade: TradeEvent) -> None:
        """Add trade to all windows."""
        for window in self.windows.values():
            window.add(trade)

    def get_stats(self, window_size: int) -> WindowStats | None:
        """Get stats for a specific window size."""
        window = self.windows.get(window_size)
        if window:
            return window.aggregate()
        return None

    def get_all_stats(self) -> dict[int, WindowStats | None]:
        """Get stats from all windows."""
        return {size: window.aggregate() for size, window in self.windows.items()}
