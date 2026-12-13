"""Pre-transaction PaySim feature contract frozen with the champion."""

import numpy as np
import pandas as pd
from numpy.typing import NDArray

BASE_COLUMNS = ("step", "amount", "oldbalanceOrg", "oldbalanceDest")
RAW_COLUMNS = (*BASE_COLUMNS, "nameDest", "type")
TRANSACTION_TYPES = ("CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER")
FEATURE_NAMES = (
    *BASE_COLUMNS,
    "amount_to_oldbalanceOrg",
    "orig_balance_zero",
    "orig_balance_emptied",
    "dest_is_merchant",
    *(f"type_{kind}" for kind in TRANSACTION_TYPES),
    "type_UNKNOWN",
)


def engineer_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Produce ordered float64 values and uint8 indicators from raw transactions."""
    missing = sorted(set(RAW_COLUMNS).difference(frame.columns))
    if missing:
        raise ValueError(f"Missing raw columns: {', '.join(missing)}")

    features = frame.loc[:, list(BASE_COLUMNS)].astype("float64").copy()
    if not np.isfinite(features.to_numpy()).all() or (features < 0).any().any():
        raise ValueError("Base features must be finite and nonnegative")

    balance = features["oldbalanceOrg"].to_numpy()
    amount = features["amount"].to_numpy()
    # The original model distinguishes a zero denominator via a separate indicator.
    with np.errstate(over="ignore"):
        features["amount_to_oldbalanceOrg"] = np.divide(
            amount, balance, out=np.zeros(len(features)), where=balance != 0
        )
    features["orig_balance_zero"] = (balance == 0).astype("uint8")
    features["orig_balance_emptied"] = (
        (balance > 0) & (np.abs(balance - amount) <= 0.01)
    ).astype("uint8")
    # In an all-null batch pandas can infer a non-string dtype.
    destination = frame["nameDest"].astype("string")
    features["dest_is_merchant"] = destination.str.startswith("M", na=False).astype(
        "uint8"
    )
    transaction_type = frame["type"]
    for kind in TRANSACTION_TYPES:
        features[f"type_{kind}"] = (
            transaction_type.eq(kind).fillna(False).astype("uint8")
        )
    features["type_UNKNOWN"] = (~transaction_type.isin(TRANSACTION_TYPES)).astype(
        "uint8"
    )
    if not np.isfinite(features.to_numpy()).all():
        raise ValueError("Nonfinite engineered features")
    return features


def to_model_matrix(features: pd.DataFrame) -> NDArray[np.float32]:
    """Verify order and reject overflow from the historical float32 conversion."""
    if tuple(features.columns) != FEATURE_NAMES:
        raise ValueError("Unexpected model feature names or order")
    with np.errstate(over="ignore", invalid="ignore"):
        matrix = features.to_numpy(dtype=np.float32)
    if not np.isfinite(matrix).all():
        raise ValueError("Nonfinite values after float32 conversion")
    return matrix
