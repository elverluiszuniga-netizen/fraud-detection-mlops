"""Regression tests preserving validated champion serving behavior."""

import numpy as np
import pandas as pd
from xgboost import DMatrix

from app.fraud.features import engineer_features, to_model_matrix
from app.fraud.predictor import EFFECTIVE_ROUNDS, FraudPredictor, classify_scores


def test_scores_and_classes_match_reference_fixture(
    original_reference: dict[str, object],
) -> None:
    predictor = FraudPredictor()
    actual = predictor.predict(
        pd.DataFrame.from_records(original_reference["raw_rows"])
    )

    np.testing.assert_allclose(
        actual["score"], original_reference["scores"], rtol=0, atol=1e-7
    )
    assert actual["prediction"].tolist() == original_reference["predictions"]


def test_effective_rounds_are_explicit_and_differ_from_full_artifact(
    original_reference: dict[str, object],
) -> None:
    predictor = FraudPredictor()
    matrix = to_model_matrix(
        engineer_features(pd.DataFrame.from_records(original_reference["raw_rows"]))
    )
    booster = predictor._model.get_booster()
    effective = booster.predict(DMatrix(matrix), iteration_range=(0, EFFECTIVE_ROUNDS))
    full_artifact = booster.predict(DMatrix(matrix))

    np.testing.assert_allclose(
        effective, original_reference["scores"], rtol=0, atol=1e-7
    )
    assert np.max(np.abs(effective - full_artifact)) > 1e-7


def test_threshold_includes_exact_boundary() -> None:
    boundary = np.float32(0.5)
    scores = np.array(
        [
            np.nextafter(boundary, np.float32(0)),
            boundary,
            np.nextafter(boundary, np.float32(1)),
        ]
    )
    assert classify_scores(scores).tolist() == [0, 1, 1]
