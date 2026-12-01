"""Regressions for the defects found in the code review before release."""

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from data.evidence import reports_root
from data.prepare import ROOT
from features import run as pipeline
from monitoring.drift import series_name
from serving.batch.score import score_portfolio
from tests.serving_fakes import Features, decider
from tests.test_batch_and_parity import applications, join
from tests.test_serving_app import client_with, score


def test_reports_can_be_redirected_away_from_the_versioned_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repository = ROOT.parent

    monkeypatch.delenv("REPORTS_DIR", raising=False)
    assert reports_root() == repository / "reports"
    monkeypatch.setenv("REPORTS_DIR", "reports/local")
    assert reports_root() == repository / "reports" / "local"
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    assert reports_root() == tmp_path


class Calls:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, different: list[str]) -> None:
        self.rebuilt = False
        self.marked: list[str | None] = []
        frame = pd.DataFrame({"issue_d": [pd.Timestamp("2016-01-01")], "id": [1]})
        monkeypatch.setattr("pandas.read_parquet", lambda *a, **k: frame)
        monkeypatch.setattr(pipeline, "write_tables", lambda *a, **k: {})
        monkeypatch.setattr(pipeline, "rebuild", self._rebuild)
        monkeypatch.setattr(pipeline, "materialize", lambda *a, **k: None)
        monkeypatch.setattr(pipeline, "entity_frame", lambda rows: rows)
        monkeypatch.setattr(pipeline, "online_differences", lambda *a: different)
        monkeypatch.setattr(pipeline, "mark_loaded", lambda _, month: self.marked.append(month))
        monkeypatch.setattr(pipeline, "write_report", lambda *a: None)

        class Client:
            def __init__(self, **kwargs: Any) -> None:
                pass

            def info(self, section: str) -> dict[str, int]:
                return {"used_memory": 1}

            def dbsize(self) -> int:
                return 1

        monkeypatch.setattr("redis.Redis", Client)

    def _rebuild(self, *args: Any) -> object:
        self.rebuilt = True
        return object()


def test_a_month_without_applications_leaves_the_current_load_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = Calls(monkeypatch, different=[])

    with pytest.raises(SystemExit, match="no applications"):
        pipeline.main(["--as-of", "2025-01"])

    assert (calls.rebuilt, calls.marked) == (False, [])


def test_a_load_that_fails_parity_is_never_marked_as_served(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = Calls(monkeypatch, different=["application_features__dti"])

    assert pipeline.main(["--as-of", "2016-01"]) == 1

    assert calls.marked == [None]


def test_a_good_load_is_marked_after_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = Calls(monkeypatch, different=[])

    assert pipeline.main(["--as-of", "2016-01"]) == 0

    assert calls.marked == [None, "2016-01"]


@pytest.mark.parametrize(
    ("requested", "expected"),
    [(None, "series"), ("2017-12:2018-12", "series_2017-12_2018-12")],
)
def test_only_the_full_run_writes_the_series_the_documents_cite(
    requested: str | None, expected: str
) -> None:
    assert series_name(requested, ["2017-12", "2018-12"]) == expected


def test_scoring_one_month_keeps_the_others_in_the_manifest(tmp_path: Path) -> None:
    january, february = pd.Timestamp("2016-01-01"), pd.Timestamp("2016-02-01")
    score_portfolio(decider(cutoff=0.2), applications(), join, [january, february], tmp_path)

    score_portfolio(decider(cutoff=0.2), applications(), join, [january], tmp_path)

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert list(manifest["months"]) == ["2016-01", "2016-02"]


def test_a_manifest_of_another_cutoff_is_not_merged(tmp_path: Path) -> None:
    january, february = pd.Timestamp("2016-01-01"), pd.Timestamp("2016-02-01")
    score_portfolio(decider(cutoff=0.2), applications(), join, [february], tmp_path)

    score_portfolio(decider(cutoff=0.4), applications(), join, [january], tmp_path)

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert list(manifest["months"]) == ["2016-01"]


class Reloading(Features):
    """The store is emptied between the month check and the lookup."""

    def fetch(self, loan_ids: list[int], columns: list[str]) -> pd.DataFrame:
        self.month = None
        return super().fetch([], columns)


def test_a_request_during_a_reload_is_told_to_retry() -> None:
    response = score(client_with(Reloading()), {"loan_id": 1})

    assert response.status_code == 503
