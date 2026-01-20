"""
JSONL file writer for signal outcome records.

Writes one record per completed signal, with automatic daily file rotation.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .models import CompletedSignalRecord

logger = logging.getLogger("orderflow.tracking.jsonl")


class JSONLWriter:
    """
    Writes completed signal records to JSONL files.

    Features:
    - One file per trading day (UTC-based)
    - Atomic writes with flush
    - Automatic directory creation
    """

    def __init__(
        self,
        output_dir: str = "data/signals",
        symbol: str = "BTCUSDT",
    ):
        self.output_dir = Path(output_dir)
        self.symbol = symbol.upper()

        self._current_file: Path | None = None
        self._current_date: str | None = None
        self._file_handle = None
        self._records_written = 0

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _get_filename_for_date(self, date_str: str) -> Path:
        """Generate filename for a given date."""
        return self.output_dir / f"signals_{self.symbol}_{date_str}.jsonl"

    def _ensure_file_open(self, timestamp: float) -> None:
        """Ensure correct file is open for the given timestamp."""
        # Convert to UTC date string
        dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        date_str = dt.strftime("%Y%m%d")

        if date_str != self._current_date:
            # Date changed - rotate file
            self._close_file()

            self._current_date = date_str
            self._current_file = self._get_filename_for_date(date_str)

            # Open in append mode
            self._file_handle = open(self._current_file, "a", encoding="utf-8")

            logger.info(f"Opened JSONL file: {self._current_file}")

    def _close_file(self) -> None:
        """Close current file if open."""
        if self._file_handle:
            self._file_handle.flush()
            self._file_handle.close()
            self._file_handle = None

    def write_record(self, record: CompletedSignalRecord) -> None:
        """
        Write a completed signal record to JSONL file.

        Args:
            record: The fully tracked signal record
        """
        self._ensure_file_open(record.timestamp)

        if not self._file_handle:
            logger.error("Failed to open file for writing")
            return

        # Serialize to JSON
        record_dict = record.model_dump(mode="json")

        # Write single line + newline
        json_line = json.dumps(record_dict, separators=(",", ":"))
        self._file_handle.write(json_line + "\n")
        self._file_handle.flush()

        self._records_written += 1

        logger.debug(
            f"Wrote signal record | "
            f"source={record.signal_source.value} | "
            f"direction={record.direction} | "
            f"return={record.final_return_bps:+.1f}bps | "
            f"file={self._current_file.name if self._current_file else 'unknown'}"
        )

    def get_stats(self) -> dict:
        """Get writer statistics."""
        return {
            "current_file": str(self._current_file) if self._current_file else None,
            "records_written": self._records_written,
        }

    def close(self) -> None:
        """Close writer and flush any pending data."""
        self._close_file()
        logger.info(f"JSONL writer closed | total_records={self._records_written}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
