"""Safety tests for the explicit candidate-training command."""

from pathlib import Path

import pytest

from app.fraud.predictor import ARTIFACT_DIRECTORY
from app.fraud.train import validate_output_directory


def test_training_cannot_write_under_champion_directory() -> None:
    with pytest.raises(ValueError, match="app/artifacts"):
        validate_output_directory(ARTIFACT_DIRECTORY)


def test_training_requires_new_or_empty_output_directory(tmp_path: Path) -> None:
    output = tmp_path / "candidate"
    output.mkdir()
    (output / "existing.txt").write_text("data", encoding="utf-8")
    with pytest.raises(ValueError, match="new or empty"):
        validate_output_directory(output)
