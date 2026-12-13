"""Train a candidate model from an explicitly supplied PaySim CSV."""

import argparse
import json
from pathlib import Path

import pandas as pd
from xgboost import XGBClassifier

from app.fraud.features import engineer_features, to_model_matrix

TRAINING_CUTOFF = 320
DEVELOPMENT_END = 400
RAW_COLUMNS = [
    "step",
    "type",
    "amount",
    "oldbalanceOrg",
    "oldbalanceDest",
    "nameDest",
    "isFraud",
]


def validate_output_directory(output_directory: Path) -> None:
    """Reject artifact locations that could replace the immutable champion."""
    resolved = output_directory.resolve()
    champion_directory = (Path(__file__).resolve().parents[1] / "artifacts").resolve()
    if resolved == champion_directory or champion_directory in resolved.parents:
        raise ValueError(
            "Output directory cannot be app/artifacts or one of its children"
        )
    if output_directory.exists() and any(output_directory.iterdir()):
        raise ValueError("Output directory must be new or empty")


def load_development_data(
    dataset_path: Path,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    """Load an explicit dataset and preserve the documented 320/400 temporal split."""
    raw = pd.read_csv(dataset_path, usecols=RAW_COLUMNS)
    if not raw["isFraud"].isin([0, 1]).all():
        raise ValueError("isFraud must contain only 0 and 1")
    train = raw.loc[raw["step"] <= TRAINING_CUTOFF]
    validation = raw.loc[raw["step"].between(TRAINING_CUTOFF + 1, DEVELOPMENT_END)]
    if train.empty or validation.empty:
        raise ValueError("Dataset does not contain both documented development periods")
    return (
        engineer_features(train),
        train["isFraud"],
        engineer_features(validation),
        validation["isFraud"],
    )


def train_candidate(dataset_path: Path, output_directory: Path) -> None:
    """Fit a reproducible candidate only after the caller opted into training."""
    validate_output_directory(output_directory)
    train_x, train_y, validation_x, validation_y = load_development_data(dataset_path)
    model = XGBClassifier(
        n_estimators=100,
        max_depth=5,
        learning_rate=0.1,
        tree_method="hist",
        n_jobs=1,
        random_state=42,
        eval_metric="logloss",
    )
    model.fit(
        to_model_matrix(train_x),
        train_y,
        eval_set=[(to_model_matrix(validation_x), validation_y)],
        verbose=False,
    )
    output_directory.mkdir(parents=True)
    model.save_model(output_directory / "candidate.ubj")
    (output_directory / "training_metadata.json").write_text(
        json.dumps(
            {
                "dataset": dataset_path.name,
                "training_steps": [1, TRAINING_CUTOFF],
                "validation_steps": [TRAINING_CUTOFF + 1, DEVELOPMENT_END],
                "rows": {"train": len(train_x), "validation": len(validation_x)},
                "parameters": model.get_params(),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    """Require an intentional command-line acknowledgement before model fitting."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--allow-training", action="store_true")
    args = parser.parse_args()
    if not args.allow_training:
        parser.error("Training is disabled until --allow-training is provided")
    try:
        train_candidate(args.dataset, args.output_dir)
    except (OSError, ValueError, pd.errors.ParserError) as error:
        parser.exit(2, f"Training failed: {error}\n")


if __name__ == "__main__":
    main()
