"""The promotion rule, the gate window, the alert condition and the rollback trail."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd
import pytest
from mlflow.exceptions import MlflowException
from mlflow.protos.databricks_pb2 import RESOURCE_DOES_NOT_EXIST

from data.evidence import refuse_overwrite
from pipelines.gate import GateConfig, compare
from pipelines.promotion import RollbackError, promote, rollback
from pipelines.retrain import alert_allows_retraining
from training.split import gate_window

RULE = GateConfig(min_auc_gain=0.005, max_ece_increase=0.01, gate_months=4, resamples=200)


def scores(strength: float, labels: np.ndarray, seed: int = 1) -> np.ndarray:
    """Probability-like scores that separate the classes more as strength grows."""
    noise = np.random.default_rng(seed).normal(size=len(labels))
    raw = strength * labels + noise
    # Logistic link fitted by hand is not needed: rank matters for AUC.
    z = (raw - raw.mean()) / raw.std()
    return 1 / (1 + np.exp(-(z - 2)))


def labels(rows: int = 20000) -> np.ndarray:
    return (np.random.default_rng(0).random(rows) < 0.15).astype("int64")


def test_a_clearly_better_candidate_is_promoted() -> None:
    truth = labels()

    result = compare(truth, scores(0.5, truth), scores(0.9, truth), RULE)

    assert result["promote"] is True
    assert all(result["checks"].values())


def test_an_identical_candidate_is_refused() -> None:
    truth = labels()
    same = scores(0.5, truth)

    result = compare(truth, same, same, RULE)

    assert result["promote"] is False
    assert result["checks"]["auc_gain"] is False


def test_a_better_ranking_with_broken_probabilities_is_refused() -> None:
    truth = labels()
    champion = scores(0.5, truth)
    inflated = np.clip(scores(0.9, truth) + 0.4, 0, 1)

    result = compare(truth, champion, inflated, RULE)

    assert (result["checks"]["auc_gain"], result["checks"]["calibration"]) == (True, False)
    assert result["promote"] is False


def test_a_worse_candidate_is_refused() -> None:
    truth = labels()

    assert compare(truth, scores(0.9, truth), scores(0.3, truth), RULE)["promote"] is False


def test_gate_window_holds_out_the_latest_months_and_nothing_else() -> None:
    months = pd.date_range("2012-01-01", "2012-12-01", freq="MS")
    frame = pd.DataFrame({"loan_id": range(12), "issue_d": months})

    train, gate = gate_window(frame, 4)

    assert gate["issue_d"].min() == pd.Timestamp("2012-09-01")
    assert train["issue_d"].max() == pd.Timestamp("2012-08-01")
    assert not set(train["loan_id"]) & set(gate["loan_id"])
    assert len(train) + len(gate) == 12


def test_no_gate_months_means_everything_trains() -> None:
    frame = pd.DataFrame({"loan_id": [1], "issue_d": [pd.Timestamp("2012-01-01")]})

    train, gate = gate_window(frame, 0)

    assert (len(train), len(gate)) == (1, 0)


@pytest.mark.parametrize(
    ("alert", "allowed"),
    [
        (None, False),
        ({"alert": False, "injected": False}, False),
        ({"alert": True, "injected": True}, False),
        ({"alert": True, "injected": False}, True),
    ],
)
def test_only_a_real_alert_starts_a_retraining(alert: Any, allowed: bool) -> None:
    assert alert_allows_retraining(alert) is allowed


class Registry:
    def __init__(self, champion: str) -> None:
        self.aliases = {"champion": champion}
        self.tags: dict[str, dict[str, str]] = {}

    @property
    def alias(self) -> str:
        return self.aliases["champion"]

    def get_model_version_by_alias(self, name: str, alias: str) -> Any:
        if not self.aliases.get(alias):
            raise MlflowException("no alias", RESOURCE_DOES_NOT_EXIST)
        return SimpleNamespace(version=self.aliases[alias])

    def delete_registered_model_alias(self, name: str, alias: str) -> None:
        del self.aliases[alias]

    def get_model_version(self, name: str, version: str) -> Any:
        return SimpleNamespace(tags=dict(self.tags.get(version, {})))

    def set_model_version_tag(self, name: str, version: str, key: str, value: str) -> None:
        self.tags.setdefault(version, {})[key] = value

    def set_registered_model_alias(self, name: str, alias: str, version: str) -> None:
        self.aliases[alias] = version


def tagged(registry: Registry, version: str) -> None:
    for key in ("decision_cutoff", "decision_gain_per_good", "decision_cost_per_bad"):
        registry.set_model_version_tag("m", version, key, "0.5")


def test_promotion_records_who_was_champion_and_rollback_returns(tmp_path: Path) -> None:
    registry, log = Registry("2"), tmp_path / "promotions.jsonl"
    tagged(registry, "2")
    tagged(registry, "5")

    promote(registry, "5", "m", "won the gate", log)  # type: ignore[arg-type]
    assert (registry.alias, registry.tags["5"]["previous_champion"]) == ("5", "2")

    assert rollback(registry, "m", log) == "2"  # type: ignore[arg-type]
    assert registry.alias == "2"
    actions = [json.loads(line)["action"] for line in log.read_text().splitlines()]
    assert actions == ["promote", "rollback"]


def test_a_version_without_a_cutoff_cannot_be_promoted(tmp_path: Path) -> None:
    registry = Registry("2")

    with pytest.raises(ValueError, match="no recorded decision"):
        promote(registry, "5", "m", "r", tmp_path / "log")  # type: ignore[arg-type]
    assert registry.alias == "2"


def test_promoting_the_champion_again_is_refused(tmp_path: Path) -> None:
    registry = Registry("2")
    tagged(registry, "2")

    with pytest.raises(ValueError, match="already"):
        promote(registry, "2", "m", "r", tmp_path / "log")  # type: ignore[arg-type]


def test_rollback_without_a_previous_champion_is_refused_and_so_is_a_repeat(
    tmp_path: Path,
) -> None:
    registry, log = Registry("2"), tmp_path / "log"
    with pytest.raises(RollbackError):
        rollback(registry, "m", log)  # type: ignore[arg-type]

    tagged(registry, "2")
    tagged(registry, "5")
    promote(registry, "5", "m", "r", log)  # type: ignore[arg-type]
    rollback(registry, "m", log)  # type: ignore[arg-type]
    with pytest.raises(RollbackError):
        rollback(registry, "m", log)  # type: ignore[arg-type]
    assert registry.alias == "2"


def test_a_promoted_version_stops_being_the_challenger(tmp_path: Path) -> None:
    registry = Registry("2")
    registry.aliases["challenger"] = "5"
    tagged(registry, "5")

    promote(registry, "5", "m", "r", tmp_path / "log")  # type: ignore[arg-type]

    assert registry.aliases == {"champion": "5"}


def test_evidence_of_an_earlier_run_is_not_overwritten(tmp_path: Path) -> None:
    report = tmp_path / "decision.json"
    refuse_overwrite(report, "pick another name")

    report.write_text("{}", encoding="utf-8")

    with pytest.raises(SystemExit, match="earlier run"):
        refuse_overwrite(report, "pick another name")


def test_rollback_checks_that_the_target_can_be_served(tmp_path: Path) -> None:
    registry, log = Registry("2"), tmp_path / "log"
    tagged(registry, "5")
    promote(registry, "5", "m", "r", log)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="no recorded decision"):
        rollback(registry, "m", log)  # type: ignore[arg-type]
    assert registry.alias == "5"
