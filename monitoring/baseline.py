"""Build a compact, reproducible monitoring baseline from a read-only PaySim CSV."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from app.fraud.features import RAW_COLUMNS, engineer_features
from app.fraud.predictor import FraudPredictor


def file_sha256(path: Path) -> str:
    """Calculate an artifact hash without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_baseline(
    source_csv: Path, output_directory: Path, sample_size: int = 25000
) -> None:
    """Select a deterministic uniform historical-production sample without retaining the CSV."""
    if sample_size < 1000:
        raise ValueError("Baseline sample_size must be at least 1000")
    output_directory.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(42)
    selected = pd.DataFrame()
    population_count = 0
    population_frauds = 0
    type_counts: dict[str, int] = {}
    numeric_sums = {
        column: 0.0 for column in ("amount", "oldbalanceOrg", "oldbalanceDest")
    }
    usecols = [*RAW_COLUMNS, "isFraud"]
    for chunk in pd.read_csv(source_csv, usecols=usecols, chunksize=100000):
        production = chunk.loc[chunk["step"] >= 401].copy()
        if production.empty:
            continue
        population_count += len(production)
        population_frauds += int(production["isFraud"].sum())
        for column in numeric_sums:
            numeric_sums[column] += float(production[column].sum())
        for kind, count in production["type"].value_counts(dropna=False).items():
            key = "<null>" if pd.isna(kind) else str(kind)
            type_counts[key] = type_counts.get(key, 0) + int(count)
        production["_priority"] = rng.random(len(production))
        selected = pd.concat([selected, production], ignore_index=True).nsmallest(
            sample_size, "_priority", keep="first"
        )
    if len(selected) != sample_size:
        raise ValueError("Historical production population is smaller than sample_size")
    selected = selected.drop(columns="_priority").reset_index(drop=True)
    predictor = FraudPredictor()
    scores = predictor.predict(selected.loc[:, list(RAW_COLUMNS)])
    features = engineer_features(selected.loc[:, list(RAW_COLUMNS)])
    baseline = features.assign(
        fraud_probability=scores["score"].astype(float),
        is_fraud=scores["prediction"].astype(int),
        historical_is_fraud=selected["isFraud"].astype(int),
    )
    baseline_path = output_directory / "baseline.parquet"
    baseline.to_parquet(baseline_path, index=False)
    manifest = {
        "schema_version": "monitoring-baseline/v1",
        "source_csv_name": source_csv.name,
        "source_csv_sha256": file_sha256(source_csv),
        "selection": {
            "population": "historical production rows where step >= 401",
            "sample_method": "uniform random priority sample without class balancing",
            "sample_size": sample_size,
            "random_seed": 42,
        },
        "population": {
            "rows": population_count,
            "fraud_prevalence": population_frauds / population_count,
            "numeric_means": {
                key: value / population_count for key, value in numeric_sums.items()
            },
            "type_distribution": {
                key: value / population_count for key, value in type_counts.items()
            },
        },
        "sample": {
            "fraud_prevalence": float(baseline["historical_is_fraud"].mean()),
            "numeric_means": {key: float(selected[key].mean()) for key in numeric_sums},
            "type_distribution": {
                str(key): float(value)
                for key, value in selected["type"]
                .value_counts(normalize=True, dropna=False)
                .items()
            },
        },
        "champion": {
            "model_sha256": "44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4",
            "effective_rounds": 24,
            "threshold": 0.5,
        },
        "baseline_sha256": file_sha256(baseline_path),
        "columns": list(baseline.columns),
        "limitations": [
            "Historical PaySim replay is not live production traffic.",
            "Uniform sampling preserves population prevalence but rare categories remain imprecise.",
            "Step is retained for lineage and excluded from aggregate drift alerting.",
        ],
    }
    (output_directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )


def main() -> None:
    """Parse an explicit source path so no previous project path is mutated implicitly."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-csv", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    parser.add_argument("--sample-size", type=int, default=25000)
    args = parser.parse_args()
    build_baseline(args.source_csv, args.output_directory, args.sample_size)


if __name__ == "__main__":
    main()
