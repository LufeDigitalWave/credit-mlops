"""The two candidates. Encoders and imputers are fitted on training rows only."""

from collections.abc import Sequence
from typing import Any

import lightgbm
import numpy as np
import numpy.typing as npt
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.frozen import FrozenEstimator
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from training.features import CATEGORICAL, model_input

SEED = 42
LOGISTIC_PARAMS: dict[str, Any] = {"C": 0.1, "max_iter": 5000}
LIGHTGBM_PARAMS: dict[str, Any] = {
    "n_estimators": 2000,
    "learning_rate": 0.02,
    "num_leaves": 15,
    "min_child_samples": 200,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 5.0,
    "random_state": SEED,
    "deterministic": True,
    "force_row_wise": True,
    # One thread: with bagging, several threads are not bit-for-bit repeatable on Linux.
    "n_jobs": 1,
    "verbosity": -1,
}
EARLY_STOPPING_ROUNDS = 100


def _split_columns(columns: Sequence[str]) -> tuple[list[str], list[str]]:
    categorical = [c for c in columns if c in CATEGORICAL]
    return categorical, [c for c in columns if c not in CATEGORICAL]


def _both(first: pd.DataFrame, second: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([first, second])


def fit_logistic(
    x_fit: pd.DataFrame,
    y_fit: pd.Series,
    x_stop: pd.DataFrame,
    y_stop: pd.Series,
    columns: Sequence[str],
) -> Pipeline:
    """Baseline. The early-stopping slice has no role here, so it is fitted on too."""
    categorical, numeric = _split_columns(columns)
    encoder = OneHotEncoder(
        handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False
    )
    numbers = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]
    )
    pipeline = Pipeline(
        [
            (
                "prepare",
                ColumnTransformer([("cat", encoder, categorical), ("num", numbers, numeric)]),
            ),
            ("model", LogisticRegression(**LOGISTIC_PARAMS)),
        ]
    )
    x = model_input(_both(x_fit, x_stop), columns)
    return pipeline.fit(x, _both(y_fit.to_frame(), y_stop.to_frame()).iloc[:, 0].astype(int))


def _boosting_preparation(columns: Sequence[str]) -> ColumnTransformer:
    categorical, numeric = _split_columns(columns)
    # Unknown categories become -1, which LightGBM treats as missing.
    encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    return ColumnTransformer([("cat", encoder, categorical), ("num", "passthrough", numeric)])


def fit_lightgbm(
    x_fit: pd.DataFrame,
    y_fit: pd.Series,
    x_stop: pd.DataFrame,
    y_stop: pd.Series,
    columns: Sequence[str],
) -> Pipeline:
    """Pick the number of trees on the later slice, then refit on both slices."""
    categorical = list(range(len(_split_columns(columns)[0])))
    preparation = _boosting_preparation(columns)
    first = preparation.fit_transform(model_input(x_fit, columns))
    probe = LGBMClassifier(**LIGHTGBM_PARAMS)
    probe.fit(
        first,
        y_fit.astype(int),
        eval_set=[(preparation.transform(model_input(x_stop, columns)), y_stop.astype(int))],
        callbacks=[lightgbm.early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)],
        categorical_feature=categorical,
    )
    trees = probe.best_iteration_ or LIGHTGBM_PARAMS["n_estimators"]
    pipeline = Pipeline(
        [
            ("prepare", _boosting_preparation(columns)),
            ("model", LGBMClassifier(**{**LIGHTGBM_PARAMS, "n_estimators": trees})),
        ]
    )
    x = model_input(_both(x_fit, x_stop), columns)
    y = _both(y_fit.to_frame(), y_stop.to_frame()).iloc[:, 0].astype(int)
    return pipeline.fit(x, y, model__categorical_feature=categorical)


def calibrate(
    model: Pipeline, x: pd.DataFrame, y: pd.Series, columns: Sequence[str], method: str
) -> CalibratedClassifierCV:
    """Fit only the calibrator; the pipeline underneath stays as trained."""
    calibrated = CalibratedClassifierCV(FrozenEstimator(model), method=method)
    return calibrated.fit(model_input(x, columns), y.astype(int))


def probability(model: Any, frame: pd.DataFrame, columns: Sequence[str]) -> npt.NDArray[np.float64]:
    """Probability of the loan going bad."""
    scores: npt.NDArray[np.float64] = model.predict_proba(model_input(frame, columns))[:, 1]
    return scores
