"""HTTP contracts specific to the PaySim fraud model."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

FLOAT32_MAX = 3.4028235e38

FiniteNonNegative = Annotated[
    float,
    Field(
        ge=0,
        le=FLOAT32_MAX,
        strict=True,
        allow_inf_nan=False,
        description="Finite nonnegative monetary value representable by the champion.",
    ),
]


class TransactionRequest(BaseModel):
    """Raw values available before a PaySim transaction is executed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False, strict=True)

    step: Annotated[int, Field(ge=1, le=2_147_483_647, description="PaySim hour step.")]
    amount: FiniteNonNegative
    oldbalanceOrg: FiniteNonNegative
    oldbalanceDest: FiniteNonNegative
    nameDest: str | None = Field(
        description="Destination identifier. Only its merchant prefix is used by the model."
    )
    type: str | None = Field(
        description="PaySim transaction type. Unknown or null values map to type_UNKNOWN."
    )

    @model_validator(mode="after")
    def validate_model_matrix_range(self) -> TransactionRequest:
        """Reject ratios that would overflow the champion's float32 input matrix."""
        if self.oldbalanceOrg and self.amount / self.oldbalanceOrg > FLOAT32_MAX:
            raise ValueError("amount-to-origin-balance ratio exceeds model range")
        return self


class PredictionResponse(BaseModel):
    """Fraud-specific interpretation returned by the prediction endpoint."""

    fraud_probability: Annotated[float, Field(ge=0, le=1)]
    is_fraud: bool
    threshold: float
    model_version: str
    request_id: str


class ServiceStatus(BaseModel):
    """Minimal liveness and readiness response."""

    status: str
    model_version: str | None = None


class MonitoringStatus(BaseModel):
    """Safe operational state for the academic monitoring demonstration."""

    capture_state: str
    statistical_monitoring: str
    data_scope: str


class ErrorResponse(BaseModel):
    """Safe, stable error payload without implementation details."""

    detail: str
    request_id: str
