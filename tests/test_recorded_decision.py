"""The cutoff belongs to a model version: one reader, and no silent rewrite."""

from types import SimpleNamespace
from typing import Any

import pytest

from decision.choose import record
from decision.profit import Economics, recorded_decision

MONEY = Economics(100.0, 300.0)


class FakeRegistry:
    def __init__(self) -> None:
        self.tags: dict[str, str] = {}

    def get_model_version(self, name: str, version: str) -> Any:
        return SimpleNamespace(tags=dict(self.tags))

    def set_model_version_tag(self, name: str, version: str, key: str, value: str) -> None:
        self.tags[key] = value


def test_recorded_tags_are_read_back() -> None:
    registry = FakeRegistry()
    record(registry, "2", {"cutoff": 0.25}, MONEY, "2016-01")  # type: ignore[arg-type]

    assert recorded_decision(registry.tags) == (0.25, MONEY)


def test_a_version_without_a_decision_is_refused() -> None:
    with pytest.raises(ValueError, match="no recorded decision"):
        recorded_decision({"candidate": "logistic"})


def test_recording_the_same_decision_again_is_harmless() -> None:
    registry = FakeRegistry()
    for _ in range(2):
        record(registry, "2", {"cutoff": 0.25}, MONEY, "2016-01")  # type: ignore[arg-type]

    assert registry.tags["decision_cutoff"] == "0.25"


def test_a_different_cutoff_needs_an_explicit_overwrite() -> None:
    registry = FakeRegistry()
    record(registry, "2", {"cutoff": 0.25}, MONEY, "2016-01")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="already has"):
        record(registry, "2", {"cutoff": 0.30}, MONEY, "2016-01")  # type: ignore[arg-type]
    assert registry.tags["decision_cutoff"] == "0.25"

    record(registry, "2", {"cutoff": 0.30}, MONEY, "2016-01", overwrite=True)  # type: ignore[arg-type]
    assert registry.tags["decision_cutoff"] == "0.3"


@pytest.mark.parametrize("cutoff", ["nan", "inf", "-0.01", "1.01"])
def test_a_cutoff_outside_probabilities_is_refused(cutoff: str) -> None:
    tags = {
        "decision_cutoff": cutoff,
        "decision_gain_per_good": "100",
        "decision_cost_per_bad": "300",
    }

    with pytest.raises(ValueError, match="cutoff"):
        recorded_decision(tags)


@pytest.mark.parametrize(("gain", "cost"), [(float("inf"), 300.0), (100.0, float("inf"))])
def test_infinite_economics_are_refused(gain: float, cost: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        Economics(gain, cost)
