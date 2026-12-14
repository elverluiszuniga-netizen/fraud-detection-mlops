"""Reusable durable-monitoring event contracts and queue publisher."""

import json
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MonitoringCaptureSettings:
    """Validated runtime settings for optional durable event capture."""

    queue_url: str | None
    deployment_id: str
    timeout_seconds: float
    attempts: int

    @property
    def enabled(self) -> bool:
        """Return true only when a managed queue endpoint is explicitly configured."""
        return self.queue_url is not None

    @classmethod
    def from_environment(cls) -> MonitoringCaptureSettings:
        """Load non-secret capture settings and reject unsafe numeric values."""
        queue_url = os.environ.get("MONITORING_QUEUE_URL")
        timeout_seconds = float(
            os.environ.get("MONITORING_CAPTURE_TIMEOUT_SECONDS", "1")
        )
        attempts = int(os.environ.get("MONITORING_CAPTURE_ATTEMPTS", "2"))
        if timeout_seconds <= 0 or attempts < 1:
            raise ValueError("Monitoring capture timeout and attempts must be positive")
        return cls(
            queue_url=queue_url,
            deployment_id=os.environ.get("DEPLOYMENT_ID", "unknown"),
            timeout_seconds=timeout_seconds,
            attempts=attempts,
        )


class MonitoringEventPublisher(Protocol):
    """Publish a minimized event without coupling serving to a concrete transport."""

    def publish(self, event: Mapping[str, object]) -> bool:
        """Return whether the queue service acknowledged the event."""


class DisabledMonitoringEventPublisher:
    """Preserve serving behavior when durable capture is not configured."""

    def publish(self, event: Mapping[str, object]) -> bool:
        """Deliberately avoid retaining the event outside approved monitoring storage."""
        del event
        return False


class AzureQueueMonitoringEventPublisher:
    """Send minimized JSON events with Entra managed identity and bounded retries."""

    def __init__(self, settings: MonitoringCaptureSettings) -> None:
        """Create the SDK client lazily so disabled local serving has no Azure dependency use."""
        if settings.queue_url is None:
            raise ValueError("MONITORING_QUEUE_URL is required for Azure queue capture")
        from azure.identity import DefaultAzureCredential
        from azure.storage.queue import QueueClient

        self._attempts = settings.attempts
        self._timeout_seconds = settings.timeout_seconds
        self._client = QueueClient.from_queue_url(
            settings.queue_url,
            credential=DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            ),
        )

    def publish(self, event: Mapping[str, object]) -> bool:
        """Return success only after Queue Storage acknowledges the message."""
        payload = json.dumps(event, separators=(",", ":"), sort_keys=True)
        for attempt in range(self._attempts):
            try:
                self._client.send_message(payload, timeout=self._timeout_seconds)
                return True
            except Exception:
                if attempt + 1 < self._attempts:
                    time.sleep(min(0.05 * (2**attempt), 0.2))
        return False


def create_monitoring_event_publisher(
    settings: MonitoringCaptureSettings,
) -> MonitoringEventPublisher:
    """Choose a durable Azure publisher only when capture is explicitly enabled."""
    if not settings.enabled:
        return DisabledMonitoringEventPublisher()
    return AzureQueueMonitoringEventPublisher(settings)
