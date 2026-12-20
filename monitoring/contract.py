"""Versioned, explicit feature contract for durable monitoring reports."""

from __future__ import annotations

import pandas as pd

from monitoring.drift import CATEGORICAL_COLUMNS, NUMERIC_COLUMNS

MONITORING_FEATURE_CONTRACT_VERSION = "fraud-monitoring-features/v1"
INPUT_DRIFT_COLUMNS = NUMERIC_COLUMNS[:-1] + CATEGORICAL_COLUMNS
SCORE_DRIFT_COLUMNS = ("fraud_probability",)
REPORT_COLUMNS = INPUT_DRIFT_COLUMNS + SCORE_DRIFT_COLUMNS

# These are lineage, label, or event-transport fields; none are drift variables.
BASELINE_EXCLUDED_COLUMNS = frozenset({"step", "is_fraud", "historical_is_fraud"})
EVENT_EXCLUDED_COLUMNS = frozenset(
    {
        "schema_version",
        "event_id",
        "observed_at_utc",
        "source",
        "model_version",
        "model_sha256",
        "deployment_id",
        "step",
        "type",
        "is_fraud",
        "threshold",
    }
)


def validate_report_frames(
    reference: pd.DataFrame, current: pd.DataFrame
) -> tuple[str, ...]:
    """Return the approved schema or reject missing, unexpected, or nonnumeric fields."""
    required = set(REPORT_COLUMNS)
    for name, frame, excluded in (
        ("baseline", reference, BASELINE_EXCLUDED_COLUMNS),
        ("events", current, EVENT_EXCLUDED_COLUMNS),
    ):
        missing = required - set(frame.columns)
        unexpected = set(frame.columns) - required - excluded
        if missing:
            raise ValueError(
                f"{name} is missing required monitoring columns: {sorted(missing)}"
            )
        if unexpected:
            raise ValueError(
                f"{name} has unapproved monitoring columns: {sorted(unexpected)}"
            )
        invalid = [
            column
            for column in REPORT_COLUMNS
            if not pd.api.types.is_numeric_dtype(frame[column])
        ]
        if invalid:
            raise ValueError(f"{name} has nonnumeric monitoring columns: {invalid}")
    return REPORT_COLUMNS
