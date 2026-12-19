"""Exercise a running fraud API against the frozen parity fixtures."""

import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

FIXTURE_PATH = Path("tests/fixtures/original_reference.json")
SCORE_TOLERANCE = 1e-7


def request_json(
    base_url: str,
    path: str,
    body: dict[str, object] | None = None,
    decode_json: bool = True,
    headers: dict[str, str] | None = None,
) -> tuple[int, object]:
    """Call one endpoint and return its status plus an optional decoded JSON body."""
    request_body = None if body is None else json.dumps(body).encode("utf-8")
    request_headers = {"Content-Type": "application/json"} if request_body else {}
    if headers:
        request_headers.update(headers)
    request = Request(
        f"{base_url}{path}",
        data=request_body,
        headers=request_headers,
        method="POST" if request_body else "GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            raw_body = response.read()
            response_body = json.loads(raw_body) if decode_json and raw_body else None
            return response.status, response_body
    except HTTPError as error:
        raw_body = error.read()
        response_body = json.loads(raw_body) if decode_json and raw_body else None
        return error.code, response_body


def main() -> None:
    """Validate health, readiness, error safety, and fixture prediction parity."""
    base_url = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    metrics_token = os.environ["METRICS_BEARER_TOKEN"]
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    for path in ("/health", "/ready", "/openapi.json"):
        status, _ = request_json(base_url, path)
        assert status == 200, f"{path} returned {status}"
    status, _ = request_json(base_url, "/docs", decode_json=False)
    assert status == 200, f"/docs returned {status}"
    monitor_status, monitor_body = request_json(base_url, "/monitor")
    assert monitor_status == 200, f"/monitor returned {monitor_status}"
    assert isinstance(monitor_body, dict)
    assert monitor_body["capture_state"] in {"configured", "not_configured"}
    assert monitor_body["statistical_monitoring"] == "local_validated_not_continuous"
    missing_metrics_status, _ = request_json(base_url, "/metrics", decode_json=False)
    assert missing_metrics_status == 401
    invalid_metrics_status, _ = request_json(
        base_url,
        "/metrics",
        decode_json=False,
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert invalid_metrics_status == 403
    authorized_metrics_status, _ = request_json(
        base_url,
        "/metrics",
        decode_json=False,
        headers={"Authorization": f"Bearer {metrics_token}"},
    )
    assert authorized_metrics_status == 200

    sensitive_value = "SENSITIVE-CI-SENTINEL"
    invalid_status, invalid_body = request_json(
        base_url,
        "/predict",
        {"step": 1, "nameDest": sensitive_value, "type": "PAYMENT"},
    )
    assert invalid_status == 422
    assert sensitive_value not in json.dumps(invalid_body)

    for row, expected_score, expected_prediction in zip(
        fixture["raw_rows"], fixture["scores"], fixture["predictions"], strict=True
    ):
        status, response = request_json(base_url, "/predict", row)
        assert status == 200
        assert isinstance(response, dict)
        assert (
            abs(float(response["fraud_probability"]) - float(expected_score))
            <= SCORE_TOLERANCE
        )
        assert bool(response["is_fraud"]) is bool(expected_prediction)
        assert response["threshold"] == 0.5
        assert response["model_version"] == "1.0.0-local-parity"
        assert response["request_id"]


if __name__ == "__main__":
    main()
