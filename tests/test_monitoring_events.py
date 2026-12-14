"""Tests for the reusable durable-monitoring boundary."""

import pytest

from app.fraud.monitoring import build_monitoring_event
from app.fraud.schemas import TransactionRequest
from monitoring.events import validate_monitoring_event


def transaction() -> TransactionRequest:
    """Return a contract-valid row with a destination identifier to exclude."""
    return TransactionRequest(
        step=401,
        amount=10.0,
        oldbalanceOrg=100.0,
        oldbalanceDest=50.0,
        nameDest="C-sensitive-destination",
        type="TRANSFER",
    )


def test_monitoring_event_is_minimized_and_schema_valid() -> None:
    event = build_monitoring_event(
        transaction(),
        event_id="event-1",
        score=0.25,
        is_fraud=False,
        threshold=0.5,
        model_version="1.0.0-local-parity",
        deployment_id="digest-test",
    )

    validated = validate_monitoring_event(event)

    assert "nameDest" not in validated
    assert validated["event_id"] == "event-1"
    assert validated["dest_is_merchant"] == 0
    assert validated["amount_to_oldbalanceOrg"] == 0.1


def test_monitoring_event_rejects_extra_fields_and_threshold_changes() -> None:
    event = build_monitoring_event(
        transaction(),
        event_id="event-1",
        score=0.25,
        is_fraud=False,
        threshold=0.5,
        model_version="1.0.0-local-parity",
        deployment_id="digest-test",
    )

    with pytest.raises(ValueError, match="approved schema"):
        validate_monitoring_event({**event, "nameDest": "forbidden"})
    with pytest.raises(ValueError, match="threshold"):
        validate_monitoring_event({**event, "threshold": 0.9})
