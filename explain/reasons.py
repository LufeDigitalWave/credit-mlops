"""Why the model in service scored an application the way it did.

LightGBM splits its own margin exactly into one part per feature (`pred_contrib`).
The calibrator on top only has to keep the order, which is checked here. Other
algorithms are refused: an approximate reason would look just like a true one.
"""

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier

from explain.labels import Reason, UnsupportedModel
from training.features import model_input
from training.registry import LoadedModel

__all__ = ["Reason", "UnsupportedModel", "contributions", "strongest"]


def contributions(model: LoadedModel, frame: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """(log-odds per served column and row, the constant they are added to)."""
    members = model.model.calibrated_classifiers_
    pipeline = members[0].estimator.estimator
    algorithm = pipeline.named_steps["model"]
    if len(members) != 1 or not isinstance(algorithm, LGBMClassifier):
        raise UnsupportedModel(
            f"reasons are only available for LightGBM, not {type(algorithm).__name__}"
        )
    calibrated = members[0].calibrators[0].predict(np.linspace(0.0, 1.0, 1001))
    if (np.diff(calibrated) < -1e-12).any():
        raise UnsupportedModel("calibration is not monotone: contributions may point backwards")
    preparation = pipeline.named_steps["prepare"]
    prepared = preparation.transform(model_input(frame, model.columns))
    parts = np.asarray(algorithm.booster_.predict(prepared, pred_contrib=True), dtype="float64")
    # "cat__application_features__x" and "num__..." name the encoder, then the column.
    names = [name.split("__", 1)[1] for name in preparation.get_feature_names_out()]
    return pd.DataFrame(parts[:, :-1], columns=names, index=frame.index), float(parts[0, -1])


def strongest(row: pd.Series, per_side: int = 2) -> list[Reason]:
    """The largest reasons for more risk and for less, strongest first."""
    ordered = row.sort_index()
    raising = ordered[ordered > 0].nlargest(per_side)
    lowering = ordered[ordered < 0].nsmallest(per_side)
    chosen = pd.concat([raising, lowering])
    ranked = chosen.iloc[np.argsort(-chosen.abs().to_numpy(), kind="stable")]
    return [Reason(str(column), float(value)) for column, value in ranked.items()]
