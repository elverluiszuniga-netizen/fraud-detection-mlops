"""Fraud-specific projection from a validated request to a minimized monitoring event."""

from datetime import UTC, datetime
from typing import Any

import pandas as pd

from app.fraud.features import engineer_features
from app.fraud.predictor import MODEL_SHA256
from app.fraud.schemas import TransactionRequest

MONITORING_EVENT_SCHEMA_VERSION = "monitoring-event/v1"


def build_monitoring_event(
    transaction: TransactionRequest,
    *,
    event_id: str,
    score: float,
    is_fraud: bool,
    threshold: float,
    model_version: str,
    deployment_id: str,
) -> dict[str, Any]:
    """Project approved features only, deliberately excluding destination identifiers."""
    raw_row = transaction.model_dump()
    engineered = engineer_features(pd.DataFrame([raw_row])).iloc[0]
    return {
        "schema_version": MONITORING_EVENT_SCHEMA_VERSION,
        "event_id": event_id,
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "source": "api",
        "model_version": model_version,
        "model_sha256": MODEL_SHA256,
        "deployment_id": deployment_id,
        "step": int(transaction.step),
        "amount": float(transaction.amount),
        "oldbalanceOrg": float(transaction.oldbalanceOrg),
        "oldbalanceDest": float(transaction.oldbalanceDest),
        "type": transaction.type,
        "dest_is_merchant": int(engineered["dest_is_merchant"]),
        "amount_to_oldbalanceOrg": float(engineered["amount_to_oldbalanceOrg"]),
        "orig_balance_zero": int(engineered["orig_balance_zero"]),
        "orig_balance_emptied": int(engineered["orig_balance_emptied"]),
        "fraud_probability": score,
        "is_fraud": is_fraud,
        "threshold": threshold,
    }
