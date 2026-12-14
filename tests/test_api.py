"""Integration tests for the local FastAPI inference surface."""

import asyncio
import json
from typing import Any

import httpx
import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI

from app.core.http_security import HttpSecuritySettings
from app.core.monitoring_events import MonitoringCaptureSettings
from app.fraud.predictor import FraudPredictor
from app.main import app as production_app
from app.main import create_app

METRICS_TOKEN = "test-metrics-token"
REQUEST_BODY_LIMIT = 256


class RecordingMonitoringPublisher:
    """In-memory test double that never touches durable infrastructure."""

    def __init__(self, acknowledged: bool = True) -> None:
        self.acknowledged = acknowledged
        self.events: list[dict[str, object]] = []

    def publish(self, event: dict[str, object]) -> bool:
        self.events.append(event)
        return self.acknowledged


@pytest.fixture(scope="module")
def predictor() -> FraudPredictor:
    """Reuse the champion initialized once by the production ASGI entry point."""
    predictor_instance = production_app.state.predictor
    assert isinstance(predictor_instance, FraudPredictor)
    return predictor_instance


@pytest.fixture()
def api(predictor: FraudPredictor) -> FastAPI:
    """Create one API surface backed by the verified champion."""
    return create_app(
        lambda: predictor,
        HttpSecuritySettings(
            metrics_bearer_token=METRICS_TOKEN,
            max_request_body_bytes=REQUEST_BODY_LIMIT,
        ),
    )


def request(app: FastAPI, method: str, path: str, **kwargs: Any) -> httpx.Response:
    """Issue an ASGI request against an already initialized application."""

    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def payload() -> dict[str, object]:
    """Return a minimal valid request without sensitive identifiers."""
    return {
        "step": 1,
        "amount": 1,
        "oldbalanceOrg": 1,
        "oldbalanceDest": 1,
        "nameDest": "C1",
        "type": "PAYMENT",
    }


def test_predict_matches_reference_fixture(
    api: FastAPI, original_reference: dict[str, object]
) -> None:
    response = request(api, "POST", "/predict", json=original_reference["raw_rows"][0])

    assert response.status_code == 200
    body = response.json()
    assert body["fraud_probability"] == pytest.approx(
        original_reference["scores"][0], abs=1e-7
    )
    assert body["is_fraud"] is bool(original_reference["predictions"][0])
    assert body["threshold"] == 0.5
    assert body["model_version"] == "1.0.0-local-parity"
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_api_matches_all_reference_rows(
    api: FastAPI, original_reference: dict[str, object]
) -> None:
    responses = [
        request(api, "POST", "/predict", json=row).json()
        for row in original_reference["raw_rows"]
    ]

    np.testing.assert_allclose(
        [response["fraud_probability"] for response in responses],
        original_reference["scores"],
        rtol=0,
        atol=1e-7,
    )
    assert [response["is_fraud"] for response in responses] == [
        bool(value) for value in original_reference["predictions"]
    ]


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"step": 1},
        {**payload(), "step": 0},
        {**payload(), "amount": -1},
        {**payload(), "amount": "1"},
        {**payload(), "oldbalanceOrg": 1e-45, "amount": 1e38},
        {**payload(), "unexpected": "value"},
    ],
)
def test_invalid_contract_returns_safe_422(
    api: FastAPI, invalid_payload: dict[str, object]
) -> None:
    response = request(api, "POST", "/predict", json=invalid_payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request payload"
    assert "request_id" in response.json()


def test_nonfinite_number_is_rejected(api: FastAPI) -> None:
    response = request(
        api,
        "POST",
        "/predict",
        content='{"step":1,"amount":NaN,"oldbalanceOrg":1,"oldbalanceDest":1,"nameDest":"C1","type":"PAYMENT"}',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422


def test_unknown_category_uses_validated_business_semantics(
    api: FastAPI, original_reference: dict[str, object]
) -> None:
    response = request(api, "POST", "/predict", json=original_reference["raw_rows"][5])

    assert response.status_code == 200
    assert response.json()["is_fraud"] is bool(original_reference["predictions"][5])


def test_health_ready_docs_and_metrics(api: FastAPI) -> None:
    assert request(api, "GET", "/health").json() == {
        "status": "ok",
        "model_version": None,
    }
    assert request(api, "GET", "/ready").json()["status"] == "ready"
    assert request(api, "GET", "/docs").status_code == 200
    monitor = request(api, "GET", "/monitor")
    assert monitor.status_code == 200
    assert monitor.json() == {
        "capture_state": "not_configured",
        "statistical_monitoring": "local_validated_not_continuous",
        "data_scope": "minimized monitoring-event/v1; no customer identifiers",
    }

    prediction = request(api, "POST", "/predict", json=payload()).json()
    metrics = request(
        api,
        "GET",
        "/metrics",
        headers={"authorization": f"Bearer {METRICS_TOKEN}"},
    )
    assert metrics.status_code == 200
    assert "fraud_api_http_requests_total" in metrics.text
    assert "fraud_api_inference_duration_seconds" in metrics.text
    expected_classification = str(prediction["is_fraud"]).lower()
    assert (
        f'fraud_api_predictions_total{{classification="{expected_classification}"}} 1.0'
        in metrics.text
    )


def test_metrics_rejects_missing_and_invalid_bearer_tokens(api: FastAPI) -> None:
    """Protect metrics without disclosing the configured token in HTTP responses."""
    missing_token = request(api, "GET", "/metrics")
    invalid_token = request(
        api, "GET", "/metrics", headers={"authorization": "Bearer invalid-token"}
    )

    assert missing_token.status_code == 401
    assert missing_token.headers["www-authenticate"] == "Bearer"
    assert invalid_token.status_code == 403
    assert METRICS_TOKEN not in missing_token.text
    assert METRICS_TOKEN not in invalid_token.text


def test_metrics_fail_closed_when_token_is_not_configured(
    predictor: FraudPredictor,
) -> None:
    """Do not accidentally expose metrics in an incomplete deployment."""
    unconfigured_api = create_app(
        lambda: predictor,
        HttpSecuritySettings(metrics_bearer_token=None, max_request_body_bytes=256),
    )

    response = request(unconfigured_api, "GET", "/metrics")

    assert response.status_code == 503
    assert response.json() == {"detail": "Metrics unavailable"}


def test_request_body_limit_allows_valid_fragmented_payload_without_content_length(
    api: FastAPI,
) -> None:
    """Accept a valid body delivered in ASGI fragments without Content-Length."""
    encoded_payload = json.dumps(payload()).encode("utf-8")

    async def fragmented_body() -> Any:
        yield encoded_payload[:20]
        yield encoded_payload[20:]

    response = request(
        api,
        "POST",
        "/predict",
        content=fragmented_body(),
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 200


def test_request_body_limit_rejects_declared_and_fragmented_overflow(
    api: FastAPI,
) -> None:
    """Reject oversized bodies whether their header is accurate or absent."""
    oversized_body = b"x" * (REQUEST_BODY_LIMIT + 1)
    declared_response = request(
        api,
        "POST",
        "/predict",
        content=oversized_body,
        headers={"content-type": "application/json"},
    )

    async def fragmented_body() -> Any:
        yield b"x" * 128
        yield b"x" * 129

    fragmented_response = request(
        api,
        "POST",
        "/predict",
        content=fragmented_body(),
        headers={"content-type": "application/json"},
    )

    assert declared_response.status_code == 413
    assert fragmented_response.status_code == 413
    assert declared_response.json() == {"detail": "Request body too large"}


def test_request_body_limit_rejects_inconsistent_content_length(api: FastAPI) -> None:
    """Count actual bytes even when Content-Length understates the body."""
    response = request(
        api,
        "POST",
        "/predict",
        content=b"x" * (REQUEST_BODY_LIMIT + 1),
        headers={"content-type": "application/json", "content-length": "1"},
    )

    assert response.status_code == 413


def test_concurrent_predictions_preserve_the_response_contract(api: FastAPI) -> None:
    """Serve concurrent client requests without changing the champion output."""

    async def send_concurrently() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=api)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            return await asyncio.gather(
                *(client.post("/predict", json=payload()) for _ in range(4))
            )

    responses = asyncio.run(send_concurrently())

    assert [response.status_code for response in responses] == [200, 200, 200, 200]
    assert len({response.json()["fraud_probability"] for response in responses}) == 1


def test_monitoring_capture_excludes_destination_and_records_acknowledgment(
    predictor: FraudPredictor,
) -> None:
    publisher = RecordingMonitoringPublisher()
    monitoring_api = create_app(
        lambda: predictor,
        HttpSecuritySettings(
            metrics_bearer_token=METRICS_TOKEN, max_request_body_bytes=256
        ),
        MonitoringCaptureSettings(
            queue_url="https://example.queue.core.windows.net/monitoring-events",
            deployment_id="test-deployment",
            timeout_seconds=1,
            attempts=1,
        ),
        publisher,
    )

    response = request(monitoring_api, "POST", "/predict", json=payload())

    assert response.status_code == 200
    assert len(publisher.events) == 1
    event = publisher.events[0]
    assert "nameDest" not in event
    assert event["schema_version"] == "monitoring-event/v1"
    assert event["event_id"] == response.json()["request_id"]
    assert event["deployment_id"] == "test-deployment"
    assert (
        event["model_sha256"]
        == "44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4"
    )
    assert event["fraud_probability"] == response.json()["fraud_probability"]
    assert (
        'fraud_api_monitoring_capture_events_total{outcome="accepted"} 1.0'
        in request(
            monitoring_api,
            "GET",
            "/metrics",
            headers={"authorization": f"Bearer {METRICS_TOKEN}"},
        ).text
    )


def test_monitoring_capture_failure_preserves_prediction_availability(
    predictor: FraudPredictor,
) -> None:
    publisher = RecordingMonitoringPublisher(acknowledged=False)
    monitoring_api = create_app(
        lambda: predictor,
        HttpSecuritySettings(
            metrics_bearer_token=METRICS_TOKEN, max_request_body_bytes=256
        ),
        MonitoringCaptureSettings(
            queue_url="https://example.queue.core.windows.net/monitoring-events",
            deployment_id="test-deployment",
            timeout_seconds=1,
            attempts=1,
        ),
        publisher,
    )

    response = request(monitoring_api, "POST", "/predict", json=payload())

    assert response.status_code == 200
    assert len(publisher.events) == 1
    assert (
        'fraud_api_monitoring_capture_events_total{outcome="failed"} 1.0'
        in request(
            monitoring_api,
            "GET",
            "/metrics",
            headers={"authorization": f"Bearer {METRICS_TOKEN}"},
        ).text
    )


def unavailable_predictor() -> None:
    """Simulate startup validation failure without touching model artifacts."""
    raise ValueError("fixture initialization failure")


def test_model_unavailable_keeps_liveness_but_fails_readiness() -> None:
    app = create_app(unavailable_predictor)
    assert request(app, "GET", "/health").status_code == 200
    assert request(app, "GET", "/ready").status_code == 503
    response = request(app, "POST", "/predict", json=payload())
    assert response.status_code == 503
    assert response.json()["detail"] == "Model is not ready"


class FailingPredictor:
    """Minimal predictor double used to verify safe internal error handling."""

    model_version = "test"

    def predict(self, _: pd.DataFrame) -> pd.DataFrame:
        """Fail without including request contents in the exception message."""
        raise ValueError("simulated scoring failure")


def test_internal_inference_error_is_safe() -> None:
    response = request(create_app(FailingPredictor), "POST", "/predict", json=payload())

    assert response.status_code == 500
    assert response.json()["detail"] == "Inference failed"
    assert "simulated" not in response.text
