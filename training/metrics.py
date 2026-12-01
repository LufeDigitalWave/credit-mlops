"""Discrimination and calibration metrics, plus the noise estimate used to compare models."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve

Array = npt.NDArray[np.float64] | npt.NDArray[np.int64]


@dataclass(frozen=True)
class Gain:
    """AUC difference between two scores on the same rows, with its 95% interval."""

    point: float
    low: float
    high: float


def ks_statistic(labels: Array, scores: Array) -> float:
    """Largest gap between the cumulative score distributions of bad and good loans."""
    false_rate, true_rate, _ = roc_curve(labels, scores, drop_intermediate=False)
    return float(np.max(true_rate - false_rate))


def expected_calibration_error(labels: Array, scores: Array, bins: int = 10) -> float:
    """Mean gap between predicted and observed bad rate over equally sized score bins."""
    order = np.argsort(scores, kind="stable")
    total = 0.0
    for chunk in np.array_split(order, bins):
        if len(chunk):
            total += len(chunk) * abs(float(np.mean(scores[chunk]) - np.mean(labels[chunk])))
    return total / len(scores)


def summary(labels: Array, scores: Array) -> dict[str, float]:
    return {
        "auc": float(roc_auc_score(labels, scores)),
        "ks": ks_statistic(labels, scores),
        "ece": expected_calibration_error(labels, scores),
        "brier": float(brier_score_loss(labels, scores)),
        "rows": float(len(labels)),
        "bad_rate": float(np.mean(labels)),
    }


def bootstrap_auc_gain(
    labels: Array, candidate: Array, baseline: Array, resamples: int = 1000, seed: int = 42
) -> Gain:
    """Paired bootstrap: both scores are measured on the same resampled rows."""
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(resamples):
        rows = rng.integers(0, len(labels), len(labels))
        if labels[rows].min() == labels[rows].max():
            continue
        differences.append(
            roc_auc_score(labels[rows], candidate[rows])
            - roc_auc_score(labels[rows], baseline[rows])
        )
    low, high = np.percentile(differences, [2.5, 97.5])
    point = roc_auc_score(labels, candidate) - roc_auc_score(labels, baseline)
    return Gain(float(point), float(low), float(high))
