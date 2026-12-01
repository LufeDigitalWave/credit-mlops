"""Registration and alias rules, on a local store and (marked) on the running server."""

import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import mlflow
import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from tests.test_model import sample
from training.features import columns_for
from training.model import calibrate, fit_logistic, probability
from training.registry import CHALLENGER, CHAMPION, connect, load, trusted_types, version_of
from training.train import register


def candidates_for(frame: pd.DataFrame, labels: pd.Series, columns: list[str], plot: Path) -> Any:
    model = fit_logistic(
        frame.iloc[:300], labels.iloc[:300], frame.iloc[300:400], labels.iloc[300:400], columns
    )
    calibrated = calibrate(model, frame.iloc[400:], labels.iloc[400:], columns, "sigmoid")
    plot.write_bytes(b"not a real plot")
    candidate = {
        "model": calibrated,
        "calibration": "sigmoid",
        "metrics": {"sigmoid": {"auc": 0.7}},
        "params": {"C": 0.1},
        "scores": probability(calibrated, frame, columns),
        "plot": plot,
    }
    return {"logistic": dict(candidate), "lightgbm": dict(candidate)}


def report_for(winner: str) -> dict[str, Any]:
    return {
        "as_of": "2016-01",
        "seed": 42,
        "rows": 600,
        "winner": winner,
        "source_sha256": "s",
        "frame_sha256": "f",
        "git": {"commit": "c", "dirty": "False"},
        "chosen_groups": [],
        "group_gains": {},
        "slices": {},
        "adversarial_validation": {},
        "candidates": {"logistic": {}, "lightgbm": {}},
    }


def exercise_aliases(tmp_path: Path, name: str, experiment: str) -> None:
    columns = columns_for([])
    frame, labels = sample()
    candidates = candidates_for(frame, labels, columns, tmp_path / "plot.png")

    first = report_for("logistic")
    register(first, candidates, frame, columns, model_name=name, experiment=experiment)
    client = connect()
    champion = version_of(client, CHAMPION, name)

    assert first["alias_set"] == CHAMPION
    assert champion == first["candidates"]["logistic"]["registry_version"]
    assert (
        version_of(client, CHALLENGER, name) == first["candidates"]["lightgbm"]["registry_version"]
    )

    second = report_for("lightgbm")
    register(second, candidates, frame, columns, model_name=name, experiment=experiment)

    # A later training never replaces the champion by itself.
    assert second["alias_set"] == CHALLENGER
    assert version_of(client, CHAMPION, name) == champion
    assert (
        version_of(client, CHALLENGER, name) == second["candidates"]["lightgbm"]["registry_version"]
    )

    loaded = load(client, CHAMPION, name)
    assert loaded.columns == columns
    assert loaded.tags["candidate"] == "logistic"
    assert loaded.tags["gate_months"] == "0"
    np.testing.assert_allclose(loaded.score(frame), candidates["logistic"]["scores"], atol=1e-12)


@pytest.fixture
def local_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.create_experiment("unit", artifact_location=(tmp_path / "artifacts").as_uri())
    yield uri
    mlflow.set_tracking_uri("")


def test_first_training_crowns_a_champion_and_later_ones_only_challenge(
    tmp_path: Path, local_store: str
) -> None:
    exercise_aliases(tmp_path, "unit-model", "unit")


def test_missing_alias_is_reported_as_none(local_store: str) -> None:
    assert version_of(connect(), CHAMPION, "never-registered") is None


def _foreign(values: Any) -> Any:
    return values


def test_a_model_with_unknown_code_is_refused() -> None:
    model = Pipeline([("custom", FunctionTransformer(_foreign))]).fit([[1.0]])

    with pytest.raises(ValueError, match="unexpected types"):
        trusted_types(model)


@pytest.mark.integration
def test_aliases_against_the_running_server(tmp_path: Path) -> None:
    suffix = uuid.uuid4().hex[:8]
    name, experiment = f"test-model-{suffix}", f"test-{suffix}"
    try:
        exercise_aliases(tmp_path, name, experiment)
    finally:
        client = connect()
        # Removes only what this test created.
        if version_of(client, CHAMPION, name) is not None:
            client.delete_registered_model(name)
        found = client.get_experiment_by_name(experiment)
        if found is not None:
            client.delete_experiment(found.experiment_id)
