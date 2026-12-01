"""The shared scoring path and the model refresh behaviour."""

import pandas as pd
import pytest

from serving.core import ModelProvider, ModelUnavailable
from tests.serving_fakes import Features, decider


def test_batch_and_online_share_score_and_decision() -> None:
    frame = Features().fetch([1, 2, 3], [])

    result = decider(cutoff=0.2).decide(frame)

    assert result["probability_of_default"].tolist() == [0.1, 0.3, 0.5]
    assert result["approved"].tolist() == [True, False, False]
    assert set(result["model_version"]) == {"7"}
    assert set(result["cutoff"]) == {0.2}


class Registry:
    def __init__(self) -> None:
        self.version = "1"
        self.down = False
        self.loads = 0

    def champion(self) -> str:
        if self.down:
            raise ConnectionError("registry down")
        return self.version

    def load(self, version: str) -> object:
        self.loads += 1
        return decider(version)


def provider(registry: Registry) -> ModelProvider:
    return ModelProvider(registry.champion, registry.load)  # type: ignore[arg-type]


def test_nothing_is_served_before_the_first_load() -> None:
    with pytest.raises(ModelUnavailable):
        provider(Registry()).current()


def test_refresh_loads_once_and_again_only_when_the_champion_changes() -> None:
    registry = Registry()
    models = provider(registry)

    models.refresh()
    models.refresh()
    assert (models.current().model.version, registry.loads) == ("1", 1)

    registry.version = "2"
    models.refresh()
    assert (models.current().model.version, registry.loads) == ("2", 2)


def test_a_registry_outage_keeps_the_loaded_model() -> None:
    registry = Registry()
    models = provider(registry)
    models.refresh()

    registry.down = True
    models.refresh()

    assert models.current().model.version == "1"
    assert models.last_error == "ConnectionError"


def test_a_champion_that_cannot_be_loaded_keeps_the_previous_one() -> None:
    registry = Registry()
    models = provider(registry)
    models.refresh()

    def broken(version: str) -> object:
        raise ValueError("no recorded decision")

    models._load = broken  # type: ignore[assignment]
    registry.version = "9"
    models.refresh()

    assert models.current().model.version == "1"


def test_decide_keeps_the_row_identity() -> None:
    frame = pd.DataFrame(
        {
            "loan_id": [5],
            "application_features__dti": [20.0],
            "application_features__emp_length": [None],
        }
    )

    assert decider(cutoff=0.2).decide(frame).loc[0, "loan_id"] == 5
