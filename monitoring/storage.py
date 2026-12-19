"""At-least-once Queue-to-Blob persistence with event-id deduplication."""

import json
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from typing import Any

from azure.core.exceptions import ResourceExistsError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueClient

from monitoring.events import validate_monitoring_event

MAX_QUEUE_MESSAGES_PER_RECEIVE = 32
MESSAGE_VISIBILITY_TIMEOUT_SECONDS = 120


class AzureMonitoringStorage:
    """Use managed identity to consume events and persist immutable logical records."""

    def __init__(
        self,
        queue_url: str,
        blob_service_url: str,
        events_container: str,
        reports_container: str,
    ) -> None:
        """Create data-plane clients without storage account keys or SAS tokens."""
        credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
        self.queue = QueueClient.from_queue_url(queue_url, credential=credential)
        blobs = BlobServiceClient(account_url=blob_service_url, credential=credential)
        self.events = blobs.get_container_client(events_container)
        self.reports = blobs.get_container_client(reports_container)

    def process(self, maximum_messages: int) -> dict[str, int]:
        """Persist each event before deleting its queue message; delivery stays at-least-once."""
        if not 1 <= maximum_messages <= 1000:
            raise ValueError("maximum_messages must be between 1 and 1000")
        counts = {"received": 0, "persisted": 0, "duplicates": 0, "invalid": 0}
        # Azure Queue accepts at most 32 messages per receive request. Iterate
        # bounded pages so MONITORING_MAX_MESSAGES can remain a total batch cap.
        while counts["received"] < maximum_messages:
            page_size = min(
                MAX_QUEUE_MESSAGES_PER_RECEIVE,
                maximum_messages - counts["received"],
            )
            messages = self.queue.receive_messages(
                messages_per_page=page_size,
                visibility_timeout=MESSAGE_VISIBILITY_TIMEOUT_SECONDS,
            )
            # QueueClient returns a paged iterator. Limit the iterator too,
            # otherwise crossing a continuation page could exceed page_size.
            page = list(islice(messages, page_size))
            if not page:
                break
            for message in page:
                counts["received"] += 1
                try:
                    event = validate_monitoring_event(json.loads(message.content))
                    status = self._persist_event(event)
                    counts[status] += 1
                    self.queue.delete_message(message.id, message.pop_receipt)
                except TypeError, ValueError, json.JSONDecodeError:
                    self._persist_invalid_message(message.id)
                    self.queue.delete_message(message.id, message.pop_receipt)
                    counts["invalid"] += 1
        self._write_manifest(counts)
        return counts

    def publish_baseline_evidence(self, baseline_path: Path) -> dict[str, int]:
        """Persist the image-bundled baseline once through the Job identity."""

        artifacts = (baseline_path, baseline_path.with_name("manifest.json"))
        counts = {"uploaded": 0, "already_present": 0}
        for artifact in artifacts:
            if not artifact.is_file():
                raise FileNotFoundError(f"Baseline evidence is missing: {artifact}")
            name = f"baselines/{baseline_path.parent.name}/{artifact.name}"
            try:
                self.reports.upload_blob(
                    name=name, data=artifact.read_bytes(), overwrite=False
                )
                counts["uploaded"] += 1
            except ResourceExistsError:
                counts["already_present"] += 1
        return counts

    def recent_events(self, maximum_events: int) -> list[dict[str, Any]]:
        """Read a bounded rolling event window from immutable persisted blobs."""
        events: list[dict[str, Any]] = []
        for blob in self.events.list_blobs(name_starts_with="events/"):
            if len(events) >= maximum_events:
                break
            raw = self.events.download_blob(blob.name).readall()
            events.append(validate_monitoring_event(json.loads(raw)))
        return events

    def write_report(self, execution_id: str, report: dict[str, Any]) -> None:
        """Persist an immutable JSON report associated with the Job execution."""
        path = f"reports/{execution_id}.json"
        self.reports.upload_blob(
            name=path,
            data=json.dumps(report, sort_keys=True),
            overwrite=False,
        )

    def _persist_event(self, event: dict[str, Any]) -> str:
        """Create a deterministic event blob; an existing blob confirms a safe duplicate."""
        observed_at = datetime.fromisoformat(event["observed_at_utc"])
        path = (
            f"events/year={observed_at.year:04d}/month={observed_at.month:02d}/"
            f"day={observed_at.day:02d}/{event['event_id']}.json"
        )
        try:
            self.events.upload_blob(
                name=path, data=json.dumps(event, sort_keys=True), overwrite=False
            )
            return "persisted"
        except ResourceExistsError:
            return "duplicates"

    def _persist_invalid_message(self, message_id: str) -> None:
        """Record only safe quarantine metadata, not an untrusted malformed payload."""
        path = f"quarantine/{datetime.now(UTC).strftime('%Y%m%d')}/{message_id}.json"
        self.reports.upload_blob(
            name=path,
            data=json.dumps(
                {"message_id": message_id, "reason": "invalid_event_schema"}
            ),
            overwrite=False,
        )

    def _write_manifest(self, counts: dict[str, int]) -> None:
        """Write a traceable manifest for every execution, including no-event runs."""
        timestamp = datetime.now(UTC)
        path = f"manifests/{timestamp.strftime('%Y/%m/%d/%H%M%S')}.json"
        self.reports.upload_blob(
            name=path,
            data=json.dumps(
                {
                    "schema_version": "monitoring-manifest/v1",
                    "created_at_utc": timestamp.isoformat(),
                    "counts": counts,
                },
                sort_keys=True,
            ),
            overwrite=False,
        )
