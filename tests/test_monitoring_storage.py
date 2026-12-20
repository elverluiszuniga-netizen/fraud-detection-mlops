"""Durability semantics for the Queue-to-Blob monitoring consumer."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from azure.core.exceptions import ResourceExistsError

from monitoring.storage import (
    MESSAGE_VISIBILITY_TIMEOUT_SECONDS,
    AzureMonitoringStorage,
)
from monitoring.window import RollingWindowPolicy


class FakeQueue:
    """In-memory Queue spy that records only acknowledged deletions."""

    def __init__(self, messages: list[SimpleNamespace]) -> None:
        self.messages = messages
        self.deleted: list[tuple[str, str]] = []

    def receive_messages(self, **_: object) -> list[SimpleNamespace]:
        return self.messages

    def delete_message(self, message_id: str, pop_receipt: str) -> None:
        self.deleted.append((message_id, pop_receipt))


class PagingQueue(FakeQueue):
    """Queue fake that serves each message once and records requested page sizes."""

    def __init__(self, messages: list[SimpleNamespace]) -> None:
        super().__init__(messages)
        self.page_sizes: list[int] = []
        self.visibility_timeouts: list[int] = []

    def receive_messages(
        self, *, messages_per_page: int, **_: object
    ) -> list[SimpleNamespace]:
        self.page_sizes.append(messages_per_page)
        self.visibility_timeouts.append(_["visibility_timeout"])
        page = self.messages[:messages_per_page]
        self.messages = self.messages[messages_per_page:]
        return page


class FakeContainer:
    """In-memory Blob spy supporting duplicate and persistence-failure paths."""

    def __init__(self, fail_upload: bool = False) -> None:
        self.fail_upload = fail_upload
        self.blobs: dict[str, str] = {}

    def upload_blob(self, *, name: str, data: str, overwrite: bool) -> None:
        if self.fail_upload:
            raise RuntimeError("blob unavailable")
        if name in self.blobs and not overwrite:
            raise ResourceExistsError(message="duplicate")
        self.blobs[name] = data

    def list_blobs(self, *, name_starts_with: str) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(name=name)
            for name in self.blobs
            if name.startswith(name_starts_with)
        ]

    def download_blob(self, name: str) -> SimpleNamespace:
        return SimpleNamespace(readall=lambda: self.blobs[name])


class FailAfterFirstEventContainer(FakeContainer):
    """Fail a later event upload to model an interrupted Storage operation."""

    def upload_blob(self, *, name: str, data: str, overwrite: bool) -> None:
        if name.startswith("events/") and any(
            existing.startswith("events/") for existing in self.blobs
        ):
            raise RuntimeError("blob unavailable during batch")
        super().upload_blob(name=name, data=data, overwrite=overwrite)


def approved_event(event_id: str = "event-1") -> dict[str, object]:
    """Return a schema-complete event that contains no account identifiers."""
    return {
        "schema_version": "monitoring-event/v1",
        "event_id": event_id,
        "observed_at_utc": datetime(2026, 12, 14, tzinfo=UTC).isoformat(),
        "source": "api",
        "model_version": "test",
        "model_sha256": "a" * 64,
        "deployment_id": "digest",
        "step": 1,
        "amount": 1.0,
        "oldbalanceOrg": 1.0,
        "oldbalanceDest": 0.0,
        "type": "PAYMENT",
        "dest_is_merchant": 0,
        "amount_to_oldbalanceOrg": 1.0,
        "orig_balance_zero": 0,
        "orig_balance_emptied": 1,
        "fraud_probability": 0.1,
        "is_fraud": False,
        "threshold": 0.5,
    }


def window_storage(events: list[dict[str, object]]) -> AzureMonitoringStorage:
    """Build an immutable event store without Azure credentials for window tests."""
    storage = object.__new__(AzureMonitoringStorage)
    storage.events = FakeContainer()
    storage.reports = FakeContainer()
    for event in events:
        observed_at = datetime.fromisoformat(str(event["observed_at_utc"]))
        storage.events.blobs[
            "events/year="
            f"{observed_at.year:04d}/month={observed_at.month:02d}/"
            f"day={observed_at.day:02d}/{event['event_id']}.json"
        ] = json.dumps(event)
    return storage


def observed_event(event_id: str, observed_at: datetime) -> dict[str, object]:
    event = approved_event(event_id)
    event["observed_at_utc"] = observed_at.isoformat()
    return event


def storage_with(
    message_content: str, fail_upload: bool = False
) -> AzureMonitoringStorage:
    """Create the consumer without Azure credentials for behavior-level tests."""
    storage = object.__new__(AzureMonitoringStorage)
    storage.queue = FakeQueue(
        [
            SimpleNamespace(
                id="message-1", pop_receipt="receipt", content=message_content
            )
        ]
    )
    storage.events = FakeContainer(fail_upload)
    storage.reports = FakeContainer()
    return storage


def test_deletes_queue_message_only_after_blob_persistence() -> None:
    storage = storage_with(json.dumps(approved_event()))

    counts = storage.process(1)

    assert counts == {"received": 1, "persisted": 1, "duplicates": 0, "invalid": 0}
    assert storage.queue.deleted == [("message-1", "receipt")]
    assert any(name.startswith("events/") for name in storage.events.blobs)
    assert any(name.startswith("manifests/") for name in storage.reports.blobs)


def test_duplicate_blob_is_acknowledged_without_second_record() -> None:
    storage = storage_with(json.dumps(approved_event()))
    storage.events.blobs["events/year=2026/month=12/day=14/event-1.json"] = "first"

    counts = storage.process(1)

    assert counts["duplicates"] == 1
    assert storage.queue.deleted == [("message-1", "receipt")]
    assert (
        storage.events.blobs["events/year=2026/month=12/day=14/event-1.json"] == "first"
    )


def test_invalid_message_is_quarantined_without_retaining_payload() -> None:
    storage = storage_with('{"nameDest":"sensitive-value"}')

    counts = storage.process(1)

    assert counts["invalid"] == 1
    assert storage.queue.deleted == [("message-1", "receipt")]
    quarantine = next(
        value
        for name, value in storage.reports.blobs.items()
        if name.startswith("quarantine/")
    )
    assert "sensitive-value" not in quarantine


def test_blob_failure_keeps_queue_message_for_at_least_once_retry() -> None:
    storage = storage_with(json.dumps(approved_event()), fail_upload=True)

    with pytest.raises(RuntimeError, match="blob unavailable"):
        storage.process(1)

    assert storage.queue.deleted == []


def test_interrupted_batch_acknowledges_only_durably_persisted_messages() -> None:
    """A later Blob failure leaves the unpersisted Queue message available to retry."""

    storage = storage_with(json.dumps(approved_event()))
    storage.queue = PagingQueue(
        [
            SimpleNamespace(
                id=f"message-{index}",
                pop_receipt=f"receipt-{index}",
                content=json.dumps(approved_event(f"event-{index}")),
            )
            for index in range(2)
        ]
    )
    storage.events = FailAfterFirstEventContainer()

    with pytest.raises(RuntimeError, match="during batch"):
        storage.process(2)

    assert storage.queue.deleted == [("message-0", "receipt-0")]
    assert len(storage.events.blobs) == 1


@pytest.mark.parametrize(
    ("message_count", "expected_pages"),
    [
        (0, [32]),
        (1, [1]),
        (31, [31]),
        (32, [32]),
        (33, [32, 1]),
        (64, [32, 32]),
        (1000, [32] * 31 + [8]),
    ],
)
def test_process_pages_queue_requests_at_the_azure_limit(
    message_count: int, expected_pages: list[int]
) -> None:
    """Bound Queue receives for empty, partial, and 1,000-event executions."""
    storage = storage_with(json.dumps(approved_event()))
    messages = [
        SimpleNamespace(
            id=f"message-{index}",
            pop_receipt=f"receipt-{index}",
            content=json.dumps(approved_event(f"event-{index}")),
        )
        for index in range(message_count)
    ]
    storage.queue = PagingQueue(messages)

    counts = storage.process(message_count or 1000)

    assert counts["received"] == message_count
    assert counts["persisted"] == message_count
    assert storage.queue.page_sizes == expected_pages
    assert all(size <= 32 for size in storage.queue.page_sizes)
    assert storage.queue.visibility_timeouts == [
        MESSAGE_VISIBILITY_TIMEOUT_SECONDS
    ] * len(expected_pages)
    assert len(storage.queue.deleted) == message_count


def test_process_enforces_a_total_limit_across_pages() -> None:
    """Leave excess messages visible for a later bounded manual execution."""

    storage = storage_with(json.dumps(approved_event()))
    storage.queue = PagingQueue(
        [
            SimpleNamespace(
                id=f"message-{index}",
                pop_receipt=f"receipt-{index}",
                content=json.dumps(approved_event(f"event-{index}")),
            )
            for index in range(64)
        ]
    )

    counts = storage.process(33)

    assert counts["received"] == 33
    assert storage.queue.page_sizes == [32, 1]
    assert len(storage.queue.messages) == 31


@pytest.mark.parametrize("maximum_messages", [0, 1001])
def test_process_rejects_an_unsafe_total_limit(maximum_messages: int) -> None:
    storage = storage_with(json.dumps(approved_event()))

    with pytest.raises(ValueError, match="maximum_messages"):
        storage.process(maximum_messages)


def test_job_identity_publishes_baseline_evidence_idempotently(tmp_path: Path) -> None:
    """Use the Job Blob role instead of granting a human data-plane access."""

    baseline_directory = tmp_path / "fraud-v1"
    baseline_directory.mkdir()
    baseline = baseline_directory / "baseline.parquet"
    manifest = baseline_directory / "manifest.json"
    baseline.write_bytes(b"parquet-evidence")
    manifest.write_text('{"schema_version":"monitoring-baseline/v1"}', encoding="utf-8")
    storage = storage_with(json.dumps(approved_event()))

    first = storage.publish_baseline_evidence(baseline)
    second = storage.publish_baseline_evidence(baseline)

    assert first == {"uploaded": 2, "already_present": 0}
    assert second == {"uploaded": 0, "already_present": 2}
    assert set(storage.reports.blobs) == {
        "baselines/fraud-v1/baseline.parquet",
        "baselines/fraud-v1/manifest.json",
    }


def test_report_writes_a_reproducible_analysis_manifest() -> None:
    storage = storage_with(json.dumps(approved_event()))
    report = {
        "feature_contract_version": "fraud-monitoring-features/v1",
        "window": {"data_identity_sha256": "a" * 64},
    }

    storage.write_report("execution-1", report)

    manifest = json.loads(storage.reports.blobs["manifests/analysis/execution-1.json"])
    assert manifest["schema_version"] == "monitoring-analysis-manifest/v1"
    assert manifest["window"] == report["window"]


def test_recent_events_uses_utc_half_open_bounds_and_stable_order() -> None:
    end = datetime(2026, 12, 21, tzinfo=UTC)
    start = datetime(2026, 12, 14, tzinfo=UTC)
    storage = window_storage(
        [
            observed_event("later", start.replace(hour=1)),
            observed_event("first-b", start),
            observed_event("first-a", start),
            observed_event("before", start - timedelta(microseconds=1)),
            # This late-arriving record is selected by event time, not Blob arrival time.
            observed_event("late-arrival", end - timedelta(seconds=1)),
        ]
    )

    selected = storage.recent_events(10000, evaluation_end=end)

    assert [event["event_id"] for event in selected.events] == [
        "first-a",
        "first-b",
        "later",
        "late-arrival",
    ]
    assert selected.metadata["start_inclusive_utc"] == start.isoformat()
    assert selected.metadata["end_exclusive_utc"] == end.isoformat()
    assert selected.metadata["rejected"]["outside_window"] == 0


def test_recent_events_excludes_invalid_future_duplicate_and_reproduces_selection() -> (
    None
):
    end = datetime(2026, 12, 21, 12, tzinfo=UTC)
    current = end - timedelta(days=1)
    storage = window_storage([observed_event("first", current)])
    duplicate = observed_event("first", current)
    storage.events.blobs["events/year=2026/month=12/day=20/duplicate.json"] = (
        json.dumps(duplicate)
    )
    invalid = observed_event("invalid", current)
    invalid["observed_at_utc"] = "not-a-timestamp"
    storage.events.blobs["events/year=2026/month=12/day=20/invalid.json"] = json.dumps(
        invalid
    )
    future = observed_event("future", end + timedelta(hours=1))
    storage.events.blobs["events/year=2026/month=12/day=20/future.json"] = json.dumps(
        future
    )

    first = storage.recent_events(10000, evaluation_end=end)
    second = storage.recent_events(10000, evaluation_end=end)

    assert [event["event_id"] for event in first.events] == ["first"]
    assert first.metadata["rejected"] == {
        "invalid_observed_at": 1,
        "future_timestamp": 1,
        "outside_window": 0,
        "duplicate_event_id": 1,
    }
    assert (
        first.metadata["data_identity_sha256"]
        == second.metadata["data_identity_sha256"]
    )


@pytest.mark.parametrize(
    ("rows", "expected_state"), [(999, "insufficient"), (1000, "sufficient")]
)
def test_recent_events_records_the_minimum_sample_boundary(
    rows: int, expected_state: str
) -> None:
    end = datetime(2026, 12, 21, tzinfo=UTC)
    observed_at = end - timedelta(hours=1)
    storage = window_storage(
        [observed_event(f"event-{index:04d}", observed_at) for index in range(rows)]
    )

    selected = storage.recent_events(10000, evaluation_end=end)

    assert selected.metadata["observations"] == rows
    assert (
        "sufficient"
        if rows >= selected.metadata["minimum_observations"]
        else "insufficient"
    ) == expected_state


def test_recent_events_keeps_test_and_operational_containers_isolated() -> None:
    end = datetime(2026, 12, 21, tzinfo=UTC)
    operating = window_storage([observed_event("operating", end - timedelta(days=1))])
    isolated = window_storage([observed_event("synthetic", end - timedelta(days=1))])

    assert [
        event["event_id"]
        for event in operating.recent_events(10, evaluation_end=end).events
    ] == ["operating"]
    assert [
        event["event_id"]
        for event in isolated.recent_events(10, evaluation_end=end).events
    ] == ["synthetic"]


def test_recent_events_honors_an_explicit_operational_cutover() -> None:
    end = datetime(2026, 12, 21, tzinfo=UTC)
    cutover = end - timedelta(days=2)
    storage = window_storage(
        [
            observed_event("historical", end - timedelta(days=3)),
            observed_event("eligible", end - timedelta(days=1)),
        ]
    )

    selected = storage.recent_events(
        10,
        evaluation_end=end,
        policy=RollingWindowPolicy(operational_cutover_utc=cutover),
    )

    assert [event["event_id"] for event in selected.events] == ["eligible"]
    assert selected.metadata["operational_cutover_utc"] == cutover.isoformat()
    assert "observed_at_utc" in selected.metadata["eligibility_criteria"]


def test_future_operational_cutover_produces_a_safe_empty_window() -> None:
    end = datetime(2026, 12, 21, tzinfo=UTC)
    storage = window_storage([observed_event("historical", end - timedelta(days=1))])

    selected = storage.recent_events(
        10,
        evaluation_end=end,
        policy=RollingWindowPolicy(operational_cutover_utc=end + timedelta(days=1)),
    )

    assert selected.events == []
    assert selected.metadata["observations"] == 0
