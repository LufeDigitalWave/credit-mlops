"""Decision rules fixed before any result was seen (ADR-0010)."""

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from training.features import CATEGORICAL, GROUPS, columns_for, model_input
from training.metrics import Gain, bootstrap_auc_gain
from training.model import SEED, fit_logistic, probability
from training.split import Slices

MIN_GROUP_GAIN = 0.005
ALARM_AUC = 0.75


def include_group(gain: Gain) -> bool:
    return gain.point >= MIN_GROUP_GAIN and gain.low > 0


def choose_champion(boosting_over_baseline: Gain) -> str:
    return "lightgbm" if boosting_over_baseline.low > 0 else "logistic"


def select_groups(
    frame: pd.DataFrame, labels: pd.Series, slices: Slices, resamples: int = 1000
) -> tuple[list[str], dict[str, Gain]]:
    """Try each group alone on top of the base, judged by the baseline model."""
    truth = labels[slices.selection].to_numpy("int64")

    def scores(columns: Sequence[str]) -> np.ndarray:
        model = fit_logistic(
            frame[slices.fit],
            labels[slices.fit],
            frame[slices.early_stop],
            labels[slices.early_stop],
            columns,
        )
        return probability(model, frame[slices.selection], columns)

    base = scores(columns_for([]))
    gains = {
        group: bootstrap_auc_gain(truth, scores(columns_for([group])), base, resamples)
        for group in GROUPS
    }
    return [group for group, gain in gains.items() if include_group(gain)], gains


def adversarial_validation(
    frame: pd.DataFrame, columns: Sequence[str], recent: pd.Series
) -> dict[str, Any]:
    """How well the features alone tell recent rows from old ones (time proxies)."""
    x = model_input(frame, columns)
    for column in CATEGORICAL.intersection(columns):
        x[column] = x[column].astype("category")
    target = recent.astype(int)
    model = LGBMClassifier(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=15,
        random_state=SEED,
        deterministic=True,
        force_row_wise=True,
        importance_type="gain",
        verbosity=-1,
    )
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    predicted = cross_val_predict(model, x, target, cv=folds, method="predict_proba")[:, 1]
    importance = pd.Series(model.fit(x, target).feature_importances_, index=list(columns))
    top = (importance / importance.sum()).sort_values(ascending=False).head(10)
    return {
        "auc": float(roc_auc_score(target, predicted)),
        "top_features": {name: round(float(value), 4) for name, value in top.items()},
    }
