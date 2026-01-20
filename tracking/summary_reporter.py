"""
Periodic statistical summary reporter for signal comparison.

Logs comparative statistics between real and random signals
at configurable intervals.
"""

import logging
from dataclasses import dataclass, field

from .models import TRACKING_HORIZONS, CompletedSignalRecord, SignalSource

logger = logging.getLogger("orderflow.tracking.summary")


@dataclass
class HorizonStats:
    """Accumulated statistics for a single horizon."""

    count: int = 0
    wins: int = 0
    total_return_bps: float = 0.0
    total_mfe_bps: float = 0.0
    total_mae_bps: float = 0.0

    def add_result(self, return_bps: float, mfe_bps: float, mae_bps: float) -> None:
        """Add a signal result to accumulator."""
        self.count += 1
        if return_bps > 0:
            self.wins += 1
        self.total_return_bps += return_bps
        self.total_mfe_bps += mfe_bps
        self.total_mae_bps += mae_bps

    @property
    def win_rate(self) -> float:
        """Calculate win rate as percentage."""
        return (self.wins / self.count * 100) if self.count > 0 else 0.0

    @property
    def avg_return_bps(self) -> float:
        """Calculate average return in basis points."""
        return self.total_return_bps / self.count if self.count > 0 else 0.0

    @property
    def avg_mfe_bps(self) -> float:
        """Calculate average MFE in basis points."""
        return self.total_mfe_bps / self.count if self.count > 0 else 0.0

    @property
    def avg_mae_bps(self) -> float:
        """Calculate average MAE in basis points."""
        return self.total_mae_bps / self.count if self.count > 0 else 0.0


@dataclass
class SignalTypeStats:
    """Statistics for a signal type (real or random)."""

    horizons: dict[int, HorizonStats] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for h in TRACKING_HORIZONS:
            self.horizons[h] = HorizonStats()

    def add_record(self, record: CompletedSignalRecord) -> None:
        """Add a completed signal record to stats."""
        for horizon, result in record.horizons.items():
            if horizon in self.horizons:
                self.horizons[horizon].add_result(
                    return_bps=result.return_bps,
                    mfe_bps=result.mfe_bps,
                    mae_bps=result.mae_bps,
                )

    @property
    def total_count(self) -> int:
        """Total signals (using max horizon as reference)."""
        max_horizon = max(TRACKING_HORIZONS)
        return self.horizons[max_horizon].count


class SummaryReporter:
    """
    Periodic summary reporter comparing real vs random signals.

    Accumulates statistics and logs comparisons at specified intervals.
    """

    def __init__(
        self,
        report_interval_seconds: float = 300.0,
    ):
        self.report_interval = report_interval_seconds

        # Accumulate stats separately for real and random
        self._real_stats = SignalTypeStats()
        self._random_stats = SignalTypeStats()

        # Timing
        self._last_report_time: float = 0.0
        self._session_start_time: float = 0.0

    def add_completed_signal(self, record: CompletedSignalRecord) -> None:
        """Add a completed signal to statistics."""
        if self._session_start_time == 0.0:
            self._session_start_time = record.timestamp

        if record.signal_source == SignalSource.REAL:
            self._real_stats.add_record(record)
        else:
            self._random_stats.add_record(record)

    def check_and_report(self, current_time: float) -> None:
        """Check if it's time to report and log summary if so."""
        if self._last_report_time == 0.0:
            self._last_report_time = current_time
            return

        elapsed = current_time - self._last_report_time
        if elapsed < self.report_interval:
            return

        self._last_report_time = current_time
        self._log_summary()

    def _log_summary(self) -> None:
        """Log comparative statistics."""
        real_count = self._real_stats.total_count
        random_count = self._random_stats.total_count

        if real_count == 0 and random_count == 0:
            logger.info("SUMMARY | No completed signals yet")
            return

        # Header
        logger.info("=" * 70)
        logger.info(
            f"SIGNAL COMPARISON SUMMARY | Real: {real_count} | Random: {random_count}"
        )
        logger.info("-" * 70)

        # Per-horizon comparison
        for horizon in TRACKING_HORIZONS:
            real_h = self._real_stats.horizons[horizon]
            random_h = self._random_stats.horizons[horizon]

            # Calculate edge (real advantage over random)
            edge_return = real_h.avg_return_bps - random_h.avg_return_bps
            edge_winrate = real_h.win_rate - random_h.win_rate

            logger.info(
                f"{horizon:3d}s | "
                f"REAL: {real_h.count:4d} signals, "
                f"WR={real_h.win_rate:5.1f}%, "
                f"Ret={real_h.avg_return_bps:+6.1f}bps, "
                f"MFE={real_h.avg_mfe_bps:5.1f}bps, "
                f"MAE={real_h.avg_mae_bps:5.1f}bps"
            )
            logger.info(
                f"    | "
                f"RAND: {random_h.count:4d} signals, "
                f"WR={random_h.win_rate:5.1f}%, "
                f"Ret={random_h.avg_return_bps:+6.1f}bps, "
                f"MFE={random_h.avg_mfe_bps:5.1f}bps, "
                f"MAE={random_h.avg_mae_bps:5.1f}bps"
            )
            logger.info(
                f"    | EDGE: WR={edge_winrate:+5.1f}pp, Ret={edge_return:+6.1f}bps"
            )

        logger.info("=" * 70)

    def get_current_stats(self) -> dict:
        """Get current statistics as dictionary."""
        return {
            "real": {
                "total_count": self._real_stats.total_count,
                "horizons": {
                    h: {
                        "count": s.count,
                        "win_rate": s.win_rate,
                        "avg_return_bps": s.avg_return_bps,
                        "avg_mfe_bps": s.avg_mfe_bps,
                        "avg_mae_bps": s.avg_mae_bps,
                    }
                    for h, s in self._real_stats.horizons.items()
                },
            },
            "random": {
                "total_count": self._random_stats.total_count,
                "horizons": {
                    h: {
                        "count": s.count,
                        "win_rate": s.win_rate,
                        "avg_return_bps": s.avg_return_bps,
                        "avg_mfe_bps": s.avg_mfe_bps,
                        "avg_mae_bps": s.avg_mae_bps,
                    }
                    for h, s in self._random_stats.horizons.items()
                },
            },
        }

    def force_report(self) -> None:
        """Force an immediate summary report."""
        self._log_summary()
