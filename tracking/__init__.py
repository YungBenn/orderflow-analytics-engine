"""
Signal outcome tracking module.

Provides:
- Poisson-based random signal generation for statistical baseline
- Multi-horizon outcome tracking with MFE/MAE metrics
- JSONL persistence for offline analysis
- Real-time summary reporting
"""

from .jsonl_writer import JSONLWriter
from .models import (
    TRACKING_HORIZONS,
    ActiveTrackedSignal,
    CompletedSignalRecord,
    HorizonResult,
    SignalSource,
)
from .outcome_tracker import OutcomeTracker
from .poisson_generator import LambdaEstimator, PoissonSignalGenerator
from .summary_reporter import SummaryReporter

__all__ = [
    # Constants
    "TRACKING_HORIZONS",
    # Models
    "SignalSource",
    "HorizonResult",
    "CompletedSignalRecord",
    "ActiveTrackedSignal",
    # Poisson generator
    "LambdaEstimator",
    "PoissonSignalGenerator",
    # Tracking
    "OutcomeTracker",
    # Output
    "JSONLWriter",
    "SummaryReporter",
]
