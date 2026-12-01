"""The same application gets the same score online and in batch, through a real pipeline."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from decision.profit import Economics
from features.online import online_rows
from features.store import entity_frame, historical_features, materialize
from serving.core import Decider
from tests.test_model import sample
from tests.test_store import build_store
from tests.world import month, world
from training.features import columns_for
from training.model import calibrate, fit_logistic
from training.registry import LoadedModel


class _ProbabilityModel:
    """What the registry returns: predict gives both class probabilities."""

    def __init__(self, model: Any) -> None:
        self._model = model

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        result: np.ndarray = self._model.predict_proba(frame)
        return result


def real_decider() -> Decider:
    # Application and segment columns, so both online lookup steps are exercised.
    columns = columns_for(["assumed", "geography", "purpose_trends"])
    frame, labels = sample()
    model = fit_logistic(
        frame.iloc[:300], labels.iloc[:300], frame.iloc[300:400], labels.iloc[300:400], columns
    )
    calibrated = calibrate(model, frame.iloc[400:], labels.iloc[400:], columns, "sigmoid")
    loaded = LoadedModel("1", columns, {}, _ProbabilityModel(calibrated))
    return Decider(loaded, 0.3, Economics(1.0, 4.0))


def test_online_and_batch_agree_for_every_application_of_the_month(tmp_path: Path) -> None:
    online = {"type": "sqlite", "path": str(tmp_path / "online.db")}
    store = build_store(tmp_path, online, "consistency")
    materialize(store, month("2010-03"), first_month=month("2010-01"))
    applications, _ = world()
    decided = applications[applications["issue_d"] == month("2010-03")]
    ids = sorted(decided["id"].tolist())
    decider = real_decider()

    batch = decider.decide(historical_features(store, entity_frame(decided)))
    live = decider.decide(online_rows(store, ids, decider.model.columns))

    left = batch.sort_values("loan_id", ignore_index=True)
    right = live.sort_values("loan_id", ignore_index=True)
    assert left["loan_id"].tolist() == ids
    pd.testing.assert_frame_equal(left, right, check_exact=False, atol=1e-12, rtol=0)
