"""Unit tests for the immutable raw-to-feature transformation."""

import numpy as np
import pandas as pd
import pytest

from app.fraud.features import FEATURE_NAMES, engineer_features, to_model_matrix


def test_feature_names_order_and_values_match_original(
    original_reference: dict[str, object],
) -> None:
    frame = pd.DataFrame.from_records(original_reference["raw_rows"])
    actual = engineer_features(frame)
    expected = pd.DataFrame.from_records(original_reference["features"])

    assert tuple(actual.columns) == FEATURE_NAMES
    assert tuple(actual.columns) == tuple(original_reference["feature_names"])
    np.testing.assert_allclose(actual.to_numpy(), expected.to_numpy(), rtol=0, atol=0)
    assert actual.dtypes.iloc[:4].eq("float64").all()
    assert actual.dtypes.iloc[5:].eq("uint8").all()


@pytest.mark.parametrize(
    "row",
    [
        {
            "step": 1,
            "amount": np.nan,
            "oldbalanceOrg": 1,
            "oldbalanceDest": 1,
            "nameDest": "C",
            "type": "PAYMENT",
        },
        {
            "step": 1,
            "amount": -1,
            "oldbalanceOrg": 1,
            "oldbalanceDest": 1,
            "nameDest": "C",
            "type": "PAYMENT",
        },
        {
            "step": 1,
            "amount": 1e100,
            "oldbalanceOrg": 1e100,
            "oldbalanceDest": 1e100,
            "nameDest": "C",
            "type": "PAYMENT",
        },
    ],
)
def test_invalid_or_float32_overflow_values_are_rejected(
    row: dict[str, object],
) -> None:
    if row["amount"] == 1e100:
        features = engineer_features(pd.DataFrame.from_records([row]))
        with pytest.raises(ValueError, match="float32"):
            to_model_matrix(features)
    else:
        with pytest.raises(ValueError, match="finite and nonnegative"):
            engineer_features(pd.DataFrame.from_records([row]))


def test_missing_raw_value_is_not_imputed() -> None:
    row = {
        "step": 1,
        "amount": 1,
        "oldbalanceOrg": None,
        "oldbalanceDest": 1,
        "nameDest": "C",
        "type": "PAYMENT",
    }
    with pytest.raises(ValueError, match="finite and nonnegative"):
        engineer_features(pd.DataFrame.from_records([row]))


def test_missing_raw_column_is_rejected() -> None:
    with pytest.raises(ValueError, match="nameDest"):
        engineer_features(
            pd.DataFrame(
                {
                    "step": [1],
                    "amount": [1],
                    "oldbalanceOrg": [1],
                    "oldbalanceDest": [1],
                    "type": ["PAYMENT"],
                }
            )
        )
