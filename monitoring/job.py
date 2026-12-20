"""Entrypoint for the scheduled monitoring consumer job."""

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from monitoring.report import evaluate_window
from monitoring.storage import AzureMonitoringStorage
from monitoring.window import RollingWindowPolicy


def main() -> None:
    """Consume a bounded batch; a future statistical stage reads persisted windows."""
    storage = AzureMonitoringStorage(
        queue_url=os.environ["MONITORING_QUEUE_URL"],
        blob_service_url=os.environ["MONITORING_BLOB_SERVICE_URL"],
        events_container=os.environ.get(
            "MONITORING_EVENTS_CONTAINER", "monitoring-events"
        ),
        reports_container=os.environ.get(
            "MONITORING_REPORTS_CONTAINER", "monitoring-reports"
        ),
    )
    maximum_messages = int(os.environ.get("MONITORING_MAX_MESSAGES", "1000"))
    if not 1 <= maximum_messages <= 1000:
        raise ValueError("MONITORING_MAX_MESSAGES must be between 1 and 1000")
    counts = storage.process(maximum_messages)
    execution_id = os.environ.get("CONTAINER_APP_JOB_EXECUTION_NAME", str(uuid.uuid4()))
    baseline_path = Path(
        os.environ.get(
            "MONITORING_BASELINE_PATH", "monitoring/baselines/fraud-v1/baseline.parquet"
        )
    )
    baseline_evidence = storage.publish_baseline_evidence(baseline_path)
    evaluation_end = datetime.now(UTC)
    cutover_value = os.environ.get("MONITORING_OPERATIONAL_CUTOVER_UTC")
    cutover = (
        datetime.fromisoformat(cutover_value.replace("Z", "+00:00"))
        if cutover_value
        else None
    )
    policy = RollingWindowPolicy(operational_cutover_utc=cutover)
    selection = storage.recent_events(
        maximum_events=10000,
        evaluation_end=evaluation_end,
        policy=policy,
    )
    report = evaluate_window(
        selection.events,
        baseline_path,
        execution_id,
        window_metadata=selection.metadata,
    )
    report["processing"] = counts
    report["baseline_evidence"] = baseline_evidence
    storage.write_report(execution_id, report)
    print(
        json.dumps(
            {
                "event": "monitoring_job_completed",
                "execution_id": execution_id,
                "processing": counts,
                "baseline_evidence": baseline_evidence,
                "decision_state": report["decision"]["state"],
                "evidently_state": report["evidently"]["state"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
