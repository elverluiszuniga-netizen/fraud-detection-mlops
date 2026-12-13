"""Load and score with the immutable PaySim champion."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from xgboost import XGBClassifier

from app.fraud.features import FEATURE_NAMES, engineer_features, to_model_matrix

ARTIFACT_DIRECTORY = Path(__file__).resolve().parents[1] / "artifacts"
MODEL_SHA256 = "44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4"
THRESHOLD = 0.5
EFFECTIVE_ROUNDS = 24
STORED_ROUNDS = 44
OBJECTIVE = "binary:logistic"


def classify_scores(scores: NDArray[np.float32]) -> NDArray[np.uint8]:
    """Apply the evaluation threshold to the original precision of the scores."""
    return (scores >= THRESHOLD).astype(np.uint8)


class FraudPredictor:
    """Keep a validated classifier in memory and score batches of raw rows."""

    def __init__(self, artifact_directory: Path = ARTIFACT_DIRECTORY) -> None:
        manifest = json.loads(
            (artifact_directory / "manifest.json").read_text(encoding="utf-8")
        )
        expected = {
            "model_file": "XGBoost.ubj",
            "model_sha256": MODEL_SHA256,
            "feature_names": list(FEATURE_NAMES),
            "objective": OBJECTIVE,
            "stored_rounds": STORED_ROUNDS,
            "best_iteration": EFFECTIVE_ROUNDS - 1,
            "effective_rounds": EFFECTIVE_ROUNDS,
            "threshold": THRESHOLD,
            "model_input_dtype": "float32",
        }
        for key, value in expected.items():
            if manifest.get(key) != value:
                raise ValueError(f"Unexpected champion manifest field: {key}")
        model_bytes = (artifact_directory / expected["model_file"]).read_bytes()
        if hashlib.sha256(model_bytes).hexdigest() != MODEL_SHA256:
            raise ValueError("Champion SHA-256 mismatch")

        model = XGBClassifier(n_jobs=1, device="cpu")
        model.load_model(bytearray(model_bytes))
        booster = model.get_booster()
        if (
            booster.num_features() != len(FEATURE_NAMES)
            or booster.num_boosted_rounds() != STORED_ROUNDS
            or model.best_iteration != EFFECTIVE_ROUNDS - 1
            or model.objective != OBJECTIVE
        ):
            raise ValueError("Champion metadata does not match the serving contract")
        self.model_version: str = manifest["model_version"]
        self._model = model

    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Return scores and binary decisions in the same row order as the input."""
        matrix = to_model_matrix(engineer_features(frame))
        # Early stopping left additional rounds in the UBJ. Use the validated range.
        scores = self._model.predict_proba(
            matrix, iteration_range=(0, EFFECTIVE_ROUNDS)
        )[:, 1]
        return pd.DataFrame(
            {"score": scores, "prediction": classify_scores(scores)}, index=frame.index
        )
