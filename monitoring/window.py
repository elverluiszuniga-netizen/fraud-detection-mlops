"""Reusable, UTC-based selection rules for statistical monitoring windows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class RollingWindowPolicy:
    """Keep data retention separate from a reproducible analytical selection."""

    version: str = "monitoring-window-policy/v1"
    duration: timedelta = timedelta(days=7)
    minimum_observations: int = 1000
    operational_cutover_utc: datetime | None = None

    def bounds(self, evaluation_end: datetime) -> tuple[datetime, datetime]:
        """Return the UTC half-open interval ``[start, end)`` for one run."""
        if evaluation_end.tzinfo is None:
            raise ValueError("evaluation_end must be timezone-aware")
        end = evaluation_end.astimezone(UTC)
        horizon_start = end - self.duration
        if self.operational_cutover_utc is None:
            return horizon_start, end
        if self.operational_cutover_utc.tzinfo is None:
            raise ValueError("operational_cutover_utc must be timezone-aware")
        cutover = self.operational_cutover_utc.astimezone(UTC)
        # A future cutover is safe: no record is eligible instead of widening or
        # silently accepting historical data.
        return min(max(horizon_start, cutover), end), end


DEFAULT_WINDOW_POLICY = RollingWindowPolicy()


def parse_utc_timestamp(value: object) -> datetime:
    """Parse an ISO-8601 timestamp and normalise it to UTC without guessing."""
    if not isinstance(value, str):
        raise ValueError("observed_at_utc must be an ISO-8601 string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("observed_at_utc must include a timezone")
    return parsed.astimezone(UTC)
