"""Structured logging helpers that exclude inference payloads."""

import json
import logging
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Serialize selected record fields as compact JSON log entries."""

    def format(self, record: logging.LogRecord) -> str:
        """Format operational metadata without serializing request bodies."""
        entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for name in ("request_id", "method", "path", "status_code", "duration_seconds"):
            value = getattr(record, name, None)
            if value is not None:
                entry[name] = value
        return json.dumps(entry, separators=(",", ":"))


def configure_logging() -> logging.Logger:
    """Configure the application logger once with JSON output."""
    logger = logging.getLogger("fraud_detection_api")
    if logger.handlers:
        return logger
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
