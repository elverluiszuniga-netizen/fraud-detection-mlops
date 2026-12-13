"""Shared fixture loaders for deterministic local parity tests."""

import json
from pathlib import Path

import pytest


@pytest.fixture()
def original_reference() -> dict[str, object]:
    """Load outputs generated once from the read-only original project."""
    path = Path(__file__).parent / "fixtures" / "original_reference.json"
    return json.loads(path.read_text(encoding="utf-8"))
