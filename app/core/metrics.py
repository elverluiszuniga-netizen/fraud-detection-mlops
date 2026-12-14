"""Low-cardinality Prometheus metrics shared by API adapters."""

from prometheus_client import (
    CollectorRegistry,
    Counter,
    GCCollector,
    Histogram,
    PlatformCollector,
    ProcessCollector,
)


class ApiMetrics:
    """Own one Prometheus registry and the metrics exposed by an API process."""

    def __init__(self) -> None:
        """Create process, request, inference and prediction metrics."""
        self.registry = CollectorRegistry()
        GCCollector(registry=self.registry)
        PlatformCollector(registry=self.registry)
        ProcessCollector(registry=self.registry)
        self.requests = Counter(
            "fraud_api_http_requests_total",
            "HTTP requests completed by route and status.",
            ("method", "endpoint", "status_code"),
            registry=self.registry,
        )
        self.request_latency = Histogram(
            "fraud_api_http_request_duration_seconds",
            "End-to-end request latency by route.",
            ("method", "endpoint"),
            registry=self.registry,
        )
        self.inference_latency = Histogram(
            "fraud_api_inference_duration_seconds",
            "Champion inference latency.",
            registry=self.registry,
        )
        self.predictions = Counter(
            "fraud_api_predictions_total",
            "Predictions grouped by final binary class.",
            ("classification",),
            registry=self.registry,
        )
        self.inference_errors = Counter(
            "fraud_api_inference_errors_total",
            "Inference errors that reached the business predictor.",
            registry=self.registry,
        )
        self.monitoring_capture = Counter(
            "fraud_api_monitoring_capture_events_total",
            "Monitoring event capture attempts grouped by acknowledged outcome.",
            ("outcome",),
            registry=self.registry,
        )
        self.monitoring_capture_latency = Histogram(
            "fraud_api_monitoring_capture_duration_seconds",
            "Time spent attempting durable monitoring event capture.",
            registry=self.registry,
        )
