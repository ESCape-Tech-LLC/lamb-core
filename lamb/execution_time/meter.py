from __future__ import annotations

import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


__all__ = ["ExecutionTimeMeter"]


class ExecutionTimeMeter:
    """Collect timing markers for a single request execution.

    Attributes:
        _markers: List of appended `Marker` instances.
        start_time: Unix timestamp captured at instantiation.
        context: Optional arbitrary context payload (list/tuple/set/dict).
    """

    class Marker:
        """Single timing marker.

        Attributes:
            message: Marker label (may be None).
            timestamp: Unix timestamp captured at creation.
        """

        def __init__(self, message=None):
            """Create a marker stamped with the current time.

            Args:
                message: Optional marker label.

            Raises:
                Nothing.
            """
            self.message = message
            self.timestamp = time.time()

    def __init__(self):
        """Initialize an empty meter stamped with the current time.

        Raises:
            Nothing.
        """
        self._markers = []
        self.start_time = time.time()
        self.context = None

    def append_marker(self, message: str | None = None):
        """Append a new marker to the measures series.

        Args:
            message: Optional marker label.

        Returns:
            None.

        Raises:
            Nothing.
        """
        self._markers.append(ExecutionTimeMeter.Marker(message))

    def get_total_time(self) -> float:
        """Total elapsed time between meter start and the last marker.

        Returns:
            Elapsed seconds (last marker timestamp minus start time).

        Raises:
            IndexError: if no markers have been appended yet.
        """
        return self._markers[len(self._markers) - 1].timestamp - self.start_time

    def get_measurements(self) -> list[tuple[str, float, float, float]]:
        """List of measured values per marker.

        Returns:
            List of tuples (message, absolute, relative, percentage), where
            absolute/relative are seconds from start / from the previous
            marker, and percentage is the share of the total elapsed time.

        Raises:
            ZeroDivisionError: if the total elapsed time is zero.
        """

        total_elapsed = self.get_total_time()

        result = []

        previous_timestamp = self.start_time
        for marker in self._markers:
            elapsed_absolute = marker.timestamp - self.start_time
            elapsed_relative = marker.timestamp - previous_timestamp
            percentage = elapsed_relative / total_elapsed * 100
            m = (marker.message, elapsed_absolute, elapsed_relative, percentage)
            result.append(m)
            previous_timestamp = marker.timestamp
        return result

    def get_log_list(self) -> list[dict[str, Any]]:
        """Return measurements as a list of dicts for log rendering.

        Returns:
            List of dicts with "title", "elapsed", "total", "share" keys.

        Raises:
            ZeroDivisionError: delegated from `get_measurements` if the total
                elapsed time is zero.
        """
        measurements = self.get_measurements()
        result = [
            {"title": m[0], "elapsed": f"{m[2]:.6f}", "total": f"{m[1]:.6f}", "share": f"{m[3]:.2f}%"}
            for m in measurements
        ]
        return result

    def get_log_messages(self, header: str | None = None):
        """Render collected measurements as log message lines.

        Args:
            header: Optional header prefix; defaults to "Time measures: ".

        Returns:
            List of message lines (header, total time, per-marker lines).

        Raises:
            ZeroDivisionError: delegated from `get_measurements` if the total
                elapsed time is zero.
        """
        total_elapsed = self.get_total_time()
        measurements = self.get_measurements()

        message_elements = []
        final_header = header + " measures: " if isinstance(header, str) else "Time measures: "
        message_elements.append(final_header)
        message_elements.append(f"Total time: {total_elapsed:.6f} sec.")

        # print values
        for m in measurements:
            message_elements.append(f"\t{m[0]}: {m[2]:.6f} sec. [{m[3]:.2f} %%] ({m[1]:.6f} sec.)")

        return message_elements

    def log_marks(self, header: str | None = None):
        """Log collected markers via the standard logging module.

        Args:
            header: Optional header prefix forwarded to `get_log_messages`.

        Returns:
            None.

        Raises:
            Nothing - all failures are suppressed (best-effort instrumentation).
        """
        try:
            message_elements = self.get_log_messages(header)
            message = "\n".join(message_elements)
            logger.info(message)
        except Exception:  # noqa: S110
            pass
