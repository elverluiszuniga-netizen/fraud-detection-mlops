"""Schema validation for durable, minimized monitoring events."""

from collections.abc import Mapping
from typing import Any

EVENT_SCHEMA_VERSION = "monitoring-event/v1"
EVENT_FIELDS = frozenset(
    {
        "schema_version",
        "event_id",
        "observed_at_utc",
        "source",
        "model_version",
        "model_sha256",
        "deployment_id",
        "step",
        "amount",
        "oldbalanceOrg",
        "oldbalanceDest",
        "type",
        "dest_is_merchant",
        "amount_to_oldbalanceOrg",
        "orig_balance_zero",
        "orig_balance_emptied",
        "fraud_probability",
        "is_fraud",
        "threshold",
    }
)


def validate_monitoring_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the versioned allowlist and reject accidental raw-payload retention."""
    if set(event) != EVENT_FIELDS:
        raise ValueError("Monitoring event fields do not match the approved schema")
    if event["schema_version"] != EVENT_SCHEMA_VERSION:
        raise ValueError("Unsupported monitoring event schema version")
    if not isinstance(event["event_id"], str) or not event["event_id"]:
        raise ValueError("Monitoring event requires a non-empty technical identifier")
    if not 0 <= float(event["fraud_probability"]) <= 1:
        raise ValueError("Monitoring score is outside the probability range")
    if float(event["threshold"]) != 0.5:
        raise ValueError("Monitoring threshold differs from the approved champion")
    return dict(event)
