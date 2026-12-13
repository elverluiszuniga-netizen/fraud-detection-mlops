"""Tests for model immutability and manifest validation."""

import hashlib
from pathlib import Path

import pytest

from app.fraud.predictor import ARTIFACT_DIRECTORY, MODEL_SHA256, FraudPredictor


def test_champion_hash_and_metadata_load() -> None:
    model_path = ARTIFACT_DIRECTORY / "XGBoost.ubj"
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() == MODEL_SHA256
    assert FraudPredictor().model_version == "1.0.0-local-parity"


def test_tampered_model_is_rejected(tmp_path: Path) -> None:
    for name in ("XGBoost.ubj", "manifest.json"):
        (tmp_path / name).write_bytes((ARTIFACT_DIRECTORY / name).read_bytes())
    with (tmp_path / "XGBoost.ubj").open("ab") as model:
        model.write(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        FraudPredictor(tmp_path)
