"""Windowed monitoring reports, with explicit statistical decision rules.

Evidently produces an exploratory companion artifact.  Alert state comes from
the calibrated checks in :mod:`monitoring.drift`, never from library defaults.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

import pandas as pd

from monitoring.contract import (
    MONITORING_FEATURE_CONTRACT_VERSION,
    validate_report_frames,
)
from monitoring.drift import evaluate_drift


def event_frame(events: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert the approved event projection to the frozen drift feature set."""
    frame = pd.DataFrame(events)
    if frame.empty:
        return frame
    for transaction_type in ("CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"):
        frame[f"type_{transaction_type}"] = (frame["type"] == transaction_type).astype(
            int
        )
    frame["type_UNKNOWN"] = (
        ~frame["type"].isin({"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"})
    ).astype(int)
    return frame


def evaluate_window(
    events: list[dict[str, Any]],
    baseline_path: Path,
    execution_id: str,
    window_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a persisted event window without claiming production performance."""
    current = event_frame(events)
    reference = pd.read_parquet(baseline_path)
    decision = evaluate_drift(reference, current)
    window = dict(
        window_metadata
        or {
            "kind": "rolling_persisted_events",
            "observations": len(current),
            "minimum_observations": 1000,
        }
    )
    window["feature_contract_version"] = MONITORING_FEATURE_CONTRACT_VERSION
    window["baseline"] = {
        "artifact_sha256": sha256(baseline_path.read_bytes()).hexdigest(),
        "manifest_path": str(baseline_path.with_name("manifest.json")),
    }
    result: dict[str, Any] = {
        "schema_version": "monitoring-report/v1",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "execution_id": execution_id,
        "window": window,
        "feature_contract_version": MONITORING_FEATURE_CONTRACT_VERSION,
        "decision": decision,
        "prediction_summary": {},
        "performance": {
            "state": "not_evaluated",
            "reason": "No mature ground-truth labels are retained in monitoring events.",
        },
        "evidently": {
            "state": "not_run" if current.empty else "pending",
            "version": "0.7.23",
            "role": "exploratory companion; calibrated policy controls alerts",
        },
    }
    if current.empty:
        return result
    result["prediction_summary"] = {
        "positive_rate": float(current["is_fraud"].mean()),
        "score_quantiles": {
            str(q): float(current["fraud_probability"].quantile(q))
            for q in (0.01, 0.5, 0.99)
        },
        "within_0_05_of_threshold": float(
            (current["fraud_probability"].sub(0.5).abs() <= 0.05).mean()
        ),
    }
    if len(current) < 1000:
        return result
    try:
        # The import is intentionally job-only; it is absent from API runtime.
        from evidently import Report
        from evidently.presets import DataDriftPreset

        report_columns = validate_report_frames(reference, current)
        snapshot = Report([DataDriftPreset()]).run(
            current.loc[:, report_columns], reference.loc[:, report_columns]
        )
        result["evidently"] = {
            "state": "completed",
            "version": "0.7.23",
            "role": "exploratory companion; calibrated policy controls alerts",
            "snapshot": json.loads(snapshot.json()),
        }
    except Exception as error:  # Evidence generation must not delete or lose data.
        result["evidently"] = {
            "state": "failed",
            "version": "0.7.23",
            "role": "exploratory companion; calibrated policy controls alerts",
            "error_type": type(error).__name__,
        }
    return result
