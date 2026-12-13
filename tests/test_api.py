"""Integration tests for the local FastAPI inference surface."""

import asyncio
from typing import Any

import httpx
import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI

from app.fraud.predictor import FraudPredictor
from app.main import app as production_app
from app.main import create_app


@pytest.fixture(scope="module")
def predictor() -> FraudPredictor:
    """Reuse the champion initialized once by the production ASGI entry point."""
    predictor_instance = production_app.state.predictor
    assert isinstance(predictor_instance, FraudPredictor)
    return predictor_instance


@pytest.fixture()
def api(predictor: FraudPredictor) -> FastAPI:
    """Create one API surface backed by the verified champion."""
    return create_app(lambda: predictor)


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

    prediction = request(api, "POST", "/predict", json=payload()).json()
    metrics = request(api, "GET", "/metrics")
    assert metrics.status_code == 200
    assert "fraud_api_http_requests_total" in metrics.text
    assert "fraud_api_inference_duration_seconds" in metrics.text
    expected_classification = str(prediction["is_fraud"]).lower()
    assert (
        f'fraud_api_predictions_total{{classification="{expected_classification}"}} 1.0'
        in metrics.text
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
