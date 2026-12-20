"""Controlled statistical scenarios; all data here is explicitly synthetic."""

import pandas as pd
import pytest

from monitoring.contract import validate_report_frames
from monitoring.drift import (
    CATEGORICAL_COLUMNS,
    NUMERIC_COLUMNS,
    DriftPolicy,
    evaluate_drift,
)
from monitoring.report import evaluate_window, event_frame


def stable_frame(rows: int = 1200) -> pd.DataFrame:
    """Create deterministic, non-drifting synthetic data for unit tests."""
    data = {
        column: [float(index % 17) for index in range(rows)]
        for column in NUMERIC_COLUMNS
    }
    data["fraud_probability"] = [float(index % 17) / 17 for index in range(rows)]
    data.update({column: [0 for _ in range(rows)] for column in CATEGORICAL_COLUMNS})
    for index in range(rows):
        data["type_PAYMENT"][index] = 1 if index % 2 else 0
        data["type_TRANSFER"][index] = 0 if index % 2 else 1
        data["dest_is_merchant"][index] = index % 2
    return pd.DataFrame(data)


def test_drift_requires_sufficient_observations() -> None:
    frame = stable_frame()
    result = evaluate_drift(frame, frame.head(100), DriftPolicy(minimum_rows=1000))
    assert result["state"] == "insufficient_data"


def test_stable_synthetic_window_is_normal() -> None:
    frame = stable_frame()
    result = evaluate_drift(frame, frame.copy())
    assert result["state"] == "normal"


def test_controlled_numeric_and_categorical_drift_is_material() -> None:
    reference = stable_frame()
    current = stable_frame()
    current["amount"] = current["amount"] + 1000
    current["type_TRANSFER"] = 1
    current["type_PAYMENT"] = 0

    result = evaluate_drift(reference, current)

    assert result["state"] == "critical"
    assert sum(bool(row["material"]) for row in result["features"]) >= 2


def test_event_window_without_enough_rows_is_explicitly_insufficient(tmp_path) -> None:
    baseline = stable_frame(1200)
    baseline["fraud_probability"] = 0.1
    baseline.to_parquet(tmp_path / "baseline.parquet", index=False)
    event = {
        "type": "TRANSFER",
        "amount": 1.0,
        "oldbalanceOrg": 1.0,
        "oldbalanceDest": 1.0,
        "amount_to_oldbalanceOrg": 1.0,
        "orig_balance_zero": 0,
        "orig_balance_emptied": 1,
        "dest_is_merchant": 0,
        "fraud_probability": 0.1,
        "is_fraud": False,
    }
    assert "type_TRANSFER" in event_frame([event]).columns
    result = evaluate_window([event], tmp_path / "baseline.parquet", "test")
    assert result["decision"]["state"] == "insufficient_data"
    assert (
        result["window"]["feature_contract_version"] == "fraud-monitoring-features/v1"
    )
    assert result["window"]["baseline"]["artifact_sha256"]


def test_constant_and_missing_values_are_reported_without_crashing() -> None:
    reference = stable_frame()
    current = stable_frame()
    reference["amount"] = 1.0
    current["amount"] = 1.0
    current.loc[:19, "oldbalanceOrg"] = float("nan")

    result = evaluate_drift(reference, current)

    assert result["state"] == "warning"
    assert result["data_quality"]["missing_rate"]["oldbalanceOrg"] > 0


def test_score_shift_is_material_and_reproducible() -> None:
    reference = stable_frame()
    current = stable_frame()
    current["fraud_probability"] = 0.99

    first = evaluate_drift(reference, current)
    second = evaluate_drift(reference, current)

    score = next(
        row for row in first["features"] if row["feature"] == "fraud_probability"
    )
    assert score["material"] is True
    assert first == second


def test_unknown_type_indicator_is_quality_warning() -> None:
    reference = stable_frame()
    current = stable_frame()
    current["type_UNKNOWN"] = 1

    result = evaluate_drift(reference, current)

    assert result["state"] in {"warning", "critical"}
    assert result["data_quality"]["unknown_type_rate"] == 1.0


def test_evidently_report_is_generated_for_a_valid_window(tmp_path) -> None:
    events = [
        {
            "type": "TRANSFER" if index % 2 else "PAYMENT",
            "amount": float(index % 17),
            "oldbalanceOrg": float(index % 19 + 1),
            "oldbalanceDest": float(index % 23),
            "amount_to_oldbalanceOrg": float(index % 17) / float(index % 19 + 1),
            "orig_balance_zero": 0,
            "orig_balance_emptied": 0,
            "dest_is_merchant": index % 2,
            "fraud_probability": float(index % 17) / 17,
            "is_fraud": bool(index % 29 == 0),
        }
        for index in range(1000)
    ]
    baseline = event_frame(events).drop(columns="type")
    baseline.to_parquet(tmp_path / "baseline.parquet", index=False)

    result = evaluate_window(events, tmp_path / "baseline.parquet", "evidently-test")

    assert result["decision"]["state"] == "normal"
    assert result["evidently"]["state"] == "completed"
    assert result["evidently"]["snapshot"]


def test_monitoring_contract_accepts_aligned_features_and_excludes_lineage() -> None:
    frame = stable_frame()
    baseline = frame.assign(step=1, is_fraud=False, historical_is_fraud=False)
    events = frame.assign(type="PAYMENT", event_id="test", threshold=0.5)
    assert validate_report_frames(baseline, events) == (
        *NUMERIC_COLUMNS[:-1],
        *CATEGORICAL_COLUMNS,
        "fraud_probability",
    )


@pytest.mark.parametrize(
    "target,column,value,error",
    [
        ("baseline", "amount", None, "missing required"),
        ("events", "amount", None, "missing required"),
        ("baseline", "unapproved", 1.0, "unapproved"),
        ("events", "amount", "bad", "nonnumeric"),
        ("events", "type_PAYMENT", 2, "nonbinary"),
    ],
)
def test_monitoring_contract_rejects_schema_drift(target, column, value, error) -> None:
    frame = stable_frame()
    baseline = frame.assign(step=1, is_fraud=False, historical_is_fraud=False)
    events = frame.assign(type="PAYMENT", event_id="test", threshold=0.5)
    selected = baseline if target == "baseline" else events
    if value is None:
        selected.drop(columns=column, inplace=True)
    else:
        selected[column] = value
    with pytest.raises(ValueError, match=error):
        validate_report_frames(baseline, events)
