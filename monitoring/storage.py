"""At-least-once Queue-to-Blob persistence with event-id deduplication."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from itertools import islice
from pathlib import Path
from typing import Any

from azure.core.exceptions import ResourceExistsError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueClient

from monitoring.events import validate_monitoring_event
from monitoring.window import (
    DEFAULT_WINDOW_POLICY,
    RollingWindowPolicy,
    parse_utc_timestamp,
)

MAX_QUEUE_MESSAGES_PER_RECEIVE = 32
MESSAGE_VISIBILITY_TIMEOUT_SECONDS = 120


@dataclass(frozen=True)
class WindowSelection:
    """Selected immutable events and the evidence needed to reproduce them."""

    events: list[dict[str, Any]]
    metadata: dict[str, Any]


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

    def recent_events(
        self,
        maximum_events: int,
        *,
        evaluation_end: datetime,
        policy: RollingWindowPolicy = DEFAULT_WINDOW_POLICY,
    ) -> WindowSelection:
        """Select a bounded, deterministic UTC window without scanning all history.

        Blobs are partitioned by the event's observed day.  Only the prefixes
        intersecting the seven-day interval are enumerated; physical Blob
        retention never changes the analytical time window.  Late arrivals are
        included only when their *event timestamp* is in the interval. Future,
        malformed, duplicate and out-of-window records are retained physically
        but excluded from this report with an auditable counter.
        """
        if maximum_events < 1:
            raise ValueError("maximum_events must be positive")
        start, end = policy.bounds(evaluation_end)
        rejected = {
            "invalid_observed_at": 0,
            "future_timestamp": 0,
            "outside_window": 0,
            "duplicate_event_id": 0,
        }
        candidates: list[tuple[datetime, str, str, dict[str, Any]]] = []
        for prefix in self._window_prefixes(start, end):
            blobs = sorted(
                self.events.list_blobs(name_starts_with=prefix),
                key=lambda blob: blob.name,
            )
            for blob in blobs:
                try:
                    raw = self.events.download_blob(blob.name).readall()
                    event = validate_monitoring_event(json.loads(raw))
                    observed_at = parse_utc_timestamp(event["observed_at_utc"])
                except TypeError, ValueError, json.JSONDecodeError:
                    rejected["invalid_observed_at"] += 1
                    continue
                if observed_at >= end:
                    rejected["future_timestamp"] += 1
                    continue
                if observed_at < start:
                    rejected["outside_window"] += 1
                    continue
                candidates.append((observed_at, event["event_id"], blob.name, event))

        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        events: list[dict[str, Any]] = []
        seen_event_ids: set[str] = set()
        for _, event_id, _, event in candidates:
            if event_id in seen_event_ids:
                rejected["duplicate_event_id"] += 1
                continue
            seen_event_ids.add(event_id)
            if len(events) < maximum_events:
                events.append(event)
        identity_rows = [
            {"event_id": event["event_id"], "observed_at_utc": event["observed_at_utc"]}
            for event in events
        ]
        data_identity = sha256(
            json.dumps(identity_rows, separators=(",", ":"), sort_keys=True).encode(
                "utf-8"
            )
        ).hexdigest()
        return WindowSelection(
            events=events,
            metadata={
                "kind": "rolling_observed_event_time",
                "policy_version": policy.version,
                "start_inclusive_utc": start.isoformat(),
                "end_exclusive_utc": end.isoformat(),
                "observations": len(events),
                "minimum_observations": policy.minimum_observations,
                "selection_limit": maximum_events,
                "truncated": len(seen_event_ids) > maximum_events,
                "rejected": rejected,
                "data_identity_sha256": data_identity,
                "late_event_policy": "include_if_observed_at_is_within_window",
                "future_event_policy": "exclude_and_count",
                "reprocessing_policy": "same_bounds_and_immutable_event_ids_reproduce_the_same_selection",
                "operational_cutover_utc": (
                    policy.operational_cutover_utc.astimezone(UTC).isoformat()
                    if policy.operational_cutover_utc is not None
                    else None
                ),
                "eligibility_criteria": "observed_at_utc is within [start_inclusive_utc, end_exclusive_utc)",
            },
        )

    @staticmethod
    def _window_prefixes(start: datetime, end: datetime) -> list[str]:
        """Return day partitions that intersect a non-empty half-open interval."""
        if start >= end:
            return []
        current_day = start.replace(hour=0, minute=0, second=0, microsecond=0)
        final_day = (end - timedelta(microseconds=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        prefixes: list[str] = []
        while current_day <= final_day:
            prefixes.append(
                "events/year="
                f"{current_day.year:04d}/month={current_day.month:02d}/day={current_day.day:02d}/"
            )
            current_day += timedelta(days=1)
        return prefixes

    def write_report(self, execution_id: str, report: dict[str, Any]) -> None:
        """Persist an immutable report and its reproducible analysis manifest."""
        path = f"reports/{execution_id}.json"
        self.reports.upload_blob(
            name=path,
            data=json.dumps(report, sort_keys=True),
            overwrite=False,
        )
        self.reports.upload_blob(
            name=f"manifests/analysis/{execution_id}.json",
            data=json.dumps(
                {
                    "schema_version": "monitoring-analysis-manifest/v1",
                    "execution_id": execution_id,
                    "report_path": path,
                    "feature_contract_version": report["feature_contract_version"],
                    "window": report["window"],
                },
                sort_keys=True,
            ),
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
