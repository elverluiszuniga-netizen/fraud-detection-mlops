"""FastAPI application factory for real-time fraud inference."""

import time
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pandas as pd
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.http_security import (
    HttpSecuritySettings,
    RequestBodyLimitMiddleware,
    metrics_authentication_response,
)
from app.core.logging import configure_logging
from app.core.metrics import ApiMetrics
from app.core.monitoring_events import (
    MonitoringCaptureSettings,
    MonitoringEventPublisher,
    create_monitoring_event_publisher,
)
from app.fraud.monitoring import build_monitoring_event
from app.fraud.predictor import FraudPredictor
from app.fraud.schemas import (
    ErrorResponse,
    MonitoringStatus,
    PredictionResponse,
    ServiceStatus,
    TransactionRequest,
)

PredictorFactory = Callable[[], FraudPredictor]


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    """Attach a request ID and record endpoint-level operational metrics."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        """Measure one request without retaining its input data."""
        request_id = str(uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response: Response
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": request_id},
            )
        duration = time.perf_counter() - started
        metrics: ApiMetrics = request.app.state.metrics
        endpoint = request.url.path
        metrics.requests.labels(request.method, endpoint, response.status_code).inc()
        metrics.request_latency.labels(request.method, endpoint).observe(duration)
        request.app.state.logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": endpoint,
                "status_code": response.status_code,
                "duration_seconds": round(duration, 6),
            },
        )
        response.headers["X-Request-ID"] = request_id
        return response


def _error_response(request: Request, status_code: int, detail: str) -> JSONResponse:
    """Return an error body that identifies the request without exposing internals."""
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "request_id": request.state.request_id},
    )


def create_app(
    predictor_factory: PredictorFactory = FraudPredictor,
    security_settings: HttpSecuritySettings | None = None,
    monitoring_settings: MonitoringCaptureSettings | None = None,
    monitoring_publisher: MonitoringEventPublisher | None = None,
) -> FastAPI:
    """Build an application that initializes the champion once per process."""
    logger = configure_logging()
    resolved_security_settings = (
        security_settings or HttpSecuritySettings.from_environment()
    )
    resolved_monitoring_settings = (
        monitoring_settings or MonitoringCaptureSettings.from_environment()
    )

    app = FastAPI(
        title="Fraud Detection API",
        version="0.1.0",
        description="Real-time inference for the immutable PaySim XGBoost champion.",
    )
    app.state.metrics = ApiMetrics()
    app.state.logger = logger
    app.state.http_security = resolved_security_settings
    app.state.monitoring_settings = resolved_monitoring_settings
    app.state.monitoring_publisher = (
        monitoring_publisher
        or create_monitoring_event_publisher(resolved_monitoring_settings)
    )
    app.state.predictor = None
    app.state.startup_error = False
    try:
        # App creation occurs once at process initialization in the Uvicorn entry point.
        app.state.predictor = predictor_factory()
    except Exception:
        app.state.startup_error = True
        logger.exception("predictor_initialization_failed")
    app.add_middleware(RequestMetricsMiddleware)
    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_request_body_bytes=resolved_security_settings.max_request_body_bytes,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, _: RequestValidationError
    ) -> JSONResponse:
        return _error_response(request, 422, "Invalid request payload")

    @app.get("/health", response_model=ServiceStatus, tags=["Operations"])
    def health() -> ServiceStatus:
        """Report process liveness independently from champion readiness."""
        return ServiceStatus(status="ok")

    @app.get(
        "/ready",
        response_model=ServiceStatus,
        responses={503: {"model": ErrorResponse}},
        tags=["Operations"],
    )
    def ready(request: Request) -> ServiceStatus | JSONResponse:
        """Report whether the verified champion is available to score requests."""
        predictor: FraudPredictor | None = request.app.state.predictor
        if predictor is None:
            return _error_response(request, 503, "Model is not ready")
        return ServiceStatus(status="ready", model_version=predictor.model_version)

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request) -> Response:
        """Expose process and application metrics in Prometheus text format."""
        rejection = metrics_authentication_response(
            request.headers.get("authorization"), request.app.state.http_security
        )
        if rejection is not None:
            return rejection
        return Response(
            content=generate_latest(request.app.state.metrics.registry),
            media_type=CONTENT_TYPE_LATEST,
        )

    @app.get("/monitor", response_model=MonitoringStatus, tags=["Operations"])
    def monitor(request: Request) -> MonitoringStatus:
        """Expose safe monitoring state without events, credentials, or customer data."""
        capture_enabled = request.app.state.monitoring_settings.enabled
        return MonitoringStatus(
            capture_state="configured" if capture_enabled else "not_configured",
            statistical_monitoring="local_validated_not_continuous",
            data_scope="minimized monitoring-event/v1; no customer identifiers",
        )

    @app.post(
        "/predict",
        response_model=PredictionResponse,
        responses={
            422: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
        tags=["Inference"],
    )
    def predict(
        request: Request, transaction: TransactionRequest
    ) -> PredictionResponse | JSONResponse:
        """Score one validated transaction through the immutable champion."""
        predictor: FraudPredictor | None = request.app.state.predictor
        if predictor is None:
            return _error_response(request, 503, "Model is not ready")
        try:
            with request.app.state.metrics.inference_latency.time():
                prediction = predictor.predict(
                    pd.DataFrame([transaction.model_dump()])
                ).iloc[0]
        except TypeError, ValueError:
            request.app.state.metrics.inference_errors.inc()
            request.app.state.logger.exception(
                "inference_failed", extra={"request_id": request.state.request_id}
            )
            return _error_response(request, 500, "Inference failed")
        classification = bool(prediction["prediction"])
        request.app.state.metrics.predictions.labels(str(classification).lower()).inc()
        _capture_monitoring_event(
            request,
            transaction,
            score=float(prediction["score"]),
            is_fraud=classification,
            model_version=predictor.model_version,
        )
        return PredictionResponse(
            fraud_probability=float(prediction["score"]),
            is_fraud=classification,
            threshold=0.5,
            model_version=predictor.model_version,
            request_id=request.state.request_id,
        )

    return app


def _capture_monitoring_event(
    request: Request,
    transaction: TransactionRequest,
    *,
    score: float,
    is_fraud: bool,
    model_version: str,
) -> None:
    """Attempt capture after scoring without changing the inference availability contract."""
    settings: MonitoringCaptureSettings = request.app.state.monitoring_settings
    if not settings.enabled:
        return
    metrics: ApiMetrics = request.app.state.metrics
    try:
        with metrics.monitoring_capture_latency.time():
            event = build_monitoring_event(
                transaction,
                event_id=request.state.request_id,
                score=score,
                is_fraud=is_fraud,
                threshold=0.5,
                model_version=model_version,
                deployment_id=settings.deployment_id,
            )
            acknowledged = request.app.state.monitoring_publisher.publish(event)
    except Exception:
        acknowledged = False
    outcome = "accepted" if acknowledged else "failed"
    metrics.monitoring_capture.labels(outcome).inc()
    if not acknowledged:
        request.app.state.logger.warning(
            "monitoring_capture_failed",
            extra={"request_id": request.state.request_id},
        )


app = create_app()
