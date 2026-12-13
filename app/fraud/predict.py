"""Score a JSON array of raw transactions locally."""

import argparse
import json
from pathlib import Path

import pandas as pd
from xgboost.core import XGBoostError

from app.fraud.predictor import FraudPredictor


def main() -> None:
    """Read synthetic or authorized local input and emit predictions on stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", type=Path, help="JSON file containing a nonempty array of rows"
    )
    args = parser.parse_args()
    try:
        rows = json.loads(args.input.read_text(encoding="utf-8"))
        if (
            not isinstance(rows, list)
            or not rows
            or not all(isinstance(row, dict) for row in rows)
        ):
            raise ValueError("Expected a nonempty JSON array of objects")
        predictor = FraudPredictor()
        predictions = predictor.predict(pd.DataFrame.from_records(rows))
    except (OSError, ValueError, TypeError, XGBoostError) as error:
        parser.exit(2, f"Scoring failed: {error}\n")
    print(predictions.to_json(orient="records", double_precision=15))


if __name__ == "__main__":
    main()
