"""Configurable statistical drift checks independent from serving and Evidently UI."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon
from scipy.stats import chi2_contingency, ks_2samp, wasserstein_distance

NUMERIC_COLUMNS = (
    "amount",
    "oldbalanceOrg",
    "oldbalanceDest",
    "amount_to_oldbalanceOrg",
    "fraud_probability",
)
CATEGORICAL_COLUMNS = (
    "dest_is_merchant",
    "orig_balance_zero",
    "orig_balance_emptied",
    "type_CASH_IN",
    "type_CASH_OUT",
    "type_DEBIT",
    "type_PAYMENT",
    "type_TRANSFER",
    "type_UNKNOWN",
)


@dataclass(frozen=True)
class DriftPolicy:
    """Practical thresholds frozen from historical evidence, separate from p-values."""

    minimum_rows: int = 1000
    ks_effect: float = 0.10
    total_variation_effect: float = 0.05
    psi_review: float = 0.20
    holm_alpha: float = 0.05
    missing_warning_rate: float = 0.01


def holm_adjust(p_values: list[float]) -> list[float]:
    """Control family-wise error across feature-level drift hypotheses."""
    values = np.asarray(p_values, dtype=float)
    order = np.argsort(values)
    adjusted = np.empty(len(values))
    adjusted[order] = np.minimum(
        1.0,
        np.maximum.accumulate((len(values) - np.arange(len(values))) * values[order]),
    )
    return adjusted.tolist()


def population_stability_index(reference: pd.Series, current: pd.Series) -> float:
    """Calculate PSI using bins fitted once from reference quantiles."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, 11)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    reference_counts = np.histogram(reference, bins=edges)[0].astype(float) + 0.5
    current_counts = np.histogram(current, bins=edges)[0].astype(float) + 0.5
    reference_share = reference_counts / reference_counts.sum()
    current_share = current_counts / current_counts.sum()
    return float(
        np.sum(
            (current_share - reference_share) * np.log(current_share / reference_share)
        )
    )


def evaluate_drift(
    reference: pd.DataFrame, current: pd.DataFrame, policy: DriftPolicy = DriftPolicy()
) -> dict[str, object]:
    """Return evidence states; drift is not a diagnosis of model performance."""
    if len(current) < policy.minimum_rows:
        return {
            "state": "insufficient_data",
            "observations": len(current),
            "features": [],
        }
    rows: list[dict[str, object]] = []
    quality = {
        "missing_rate": {
            column: float(current[column].isna().mean())
            for column in (*NUMERIC_COLUMNS, *CATEGORICAL_COLUMNS)
        },
        "unknown_type_rate": float(current["type_UNKNOWN"].mean()),
        "nonfinite_numeric_rows": int(
            (~np.isfinite(current.loc[:, NUMERIC_COLUMNS].to_numpy(dtype=float)))
            .any(axis=1)
            .sum()
        ),
    }
    numeric_p_values: list[float] = []
    for column in NUMERIC_COLUMNS:
        ref, cur = reference[column].dropna(), current[column].dropna()
        if ref.empty or cur.empty:
            rows.append(
                {
                    "feature": column,
                    "kind": "numeric",
                    "p_value": 1.0,
                    "effect": 0.0,
                    "psi": None,
                    "wasserstein_over_iqr": None,
                    "material": False,
                }
            )
            numeric_p_values.append(1.0)
            continue
        statistic = ks_2samp(ref, cur, method="asymp")
        iqr = float(np.subtract(*np.percentile(ref, [75, 25])))
        wasserstein = float(wasserstein_distance(ref, cur))
        rows.append(
            {
                "feature": column,
                "kind": "numeric",
                "p_value": float(statistic.pvalue),
                "effect": float(statistic.statistic),
                "psi": population_stability_index(ref, cur),
                "wasserstein_over_iqr": wasserstein / iqr if iqr else None,
            }
        )
        numeric_p_values.append(float(statistic.pvalue))
    categorical_p_values: list[float] = []
    for column in CATEGORICAL_COLUMNS:
        labels = np.union1d(
            reference[column].dropna().unique(), current[column].dropna().unique()
        )
        ref_counts = np.array([(reference[column] == value).sum() for value in labels])
        cur_counts = np.array([(current[column] == value).sum() for value in labels])
        contingency = np.vstack((ref_counts, cur_counts))
        if len(labels) < 2 or not ref_counts.sum() or not cur_counts.sum():
            chi_square, p_value = 0.0, 1.0
        else:
            chi_square, p_value, _, _ = chi2_contingency(contingency, correction=False)
        ref_share = ref_counts / ref_counts.sum()
        cur_share = cur_counts / cur_counts.sum()
        rows.append(
            {
                "feature": column,
                "kind": "categorical",
                "p_value": float(p_value),
                "effect": float(0.5 * np.abs(ref_share - cur_share).sum()),
                "js_distance": float(jensenshannon(ref_share, cur_share)),
                "chi_square": float(chi_square),
            }
        )
        categorical_p_values.append(float(p_value))
    adjusted = holm_adjust(numeric_p_values + categorical_p_values)
    material = 0
    for row, adjusted_p in zip(rows, adjusted, strict=True):
        row["holm_p_value"] = adjusted_p
        threshold = (
            policy.ks_effect
            if row["kind"] == "numeric"
            else policy.total_variation_effect
        )
        row["material"] = bool(
            adjusted_p < policy.holm_alpha and row["effect"] >= threshold
        )
        material += int(row["material"])
    quality_warning = (
        max(quality["missing_rate"].values()) >= policy.missing_warning_rate
        or quality["unknown_type_rate"] > 0
        or quality["nonfinite_numeric_rows"] > 0
    )
    state = (
        "critical"
        if material >= 2
        else "warning"
        if material or quality_warning
        else "normal"
    )
    return {
        "state": state,
        "observations": len(current),
        "features": rows,
        "data_quality": quality,
    }
