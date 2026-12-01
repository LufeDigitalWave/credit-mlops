"""Batch scoring output and the online/batch comparison."""

import json
from pathlib import Path

import pandas as pd

from serving.batch.score import score_portfolio
from serving.parity import compare
from tests.serving_fakes import decider


def applications() -> pd.DataFrame:
    months = pd.to_datetime(["2016-01-01", "2016-01-01", "2016-02-01", "2015-12-01"])
    return pd.DataFrame(
        {
            "id": [3, 1, 2, 4],
            "issue_d": months,
            "zip_code": "100xx",
            "addr_state": "NY",
            "purpose": "car",
        }
    )


def join(entities: pd.DataFrame) -> pd.DataFrame:
    # Rows come back in another order, as a real join may do.
    shuffled = entities.sample(frac=1, random_state=4)
    return pd.DataFrame(
        {
            "loan_id": shuffled["loan_id"].to_numpy(),
            "application_features__dti": shuffled["loan_id"].to_numpy() * 10.0,
            "application_features__emp_length": None,
        }
    )


def run(out: Path) -> dict[str, object]:
    months = [pd.Timestamp("2016-01-01"), pd.Timestamp("2016-02-01")]
    return score_portfolio(decider(cutoff=0.2), applications(), join, months, out)


def test_batch_writes_one_file_per_month_with_version_and_decision(tmp_path: Path) -> None:
    run(tmp_path)

    january = pd.read_parquet(tmp_path / "month=2016-01.parquet")
    assert january.columns.tolist() == [
        "loan_id",
        "issue_month",
        "probability_of_default",
        "approved",
        "cutoff",
        "model_version",
    ]
    assert january["loan_id"].tolist() == [1, 3]
    assert january["probability_of_default"].tolist() == [0.1, 0.3]
    assert january["approved"].tolist() == [True, False]
    assert set(january["model_version"]) == {"7"}
    assert pd.read_parquet(tmp_path / "month=2016-02.parquet")["loan_id"].tolist() == [2]
    assert not (tmp_path / "month=2015-12.parquet").exists()


def test_batch_is_deterministic_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    run(tmp_path / "first")
    run(tmp_path / "second")

    for name in ("month=2016-01.parquet", "manifest.json"):
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()
    assert not list(tmp_path.rglob("*.tmp"))


def test_manifest_summarises_each_month(tmp_path: Path) -> None:
    run(tmp_path)

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["model_version"] == "7"
    assert manifest["months"]["2016-01"] == {
        "rows": 2,
        "approval_rate": 0.5,
        "mean_probability": 0.2,
    }


def batch_rows() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "loan_id": [1, 2],
            "probability_of_default": [0.1, 0.3],
            "approved": [True, False],
            "model_version": ["7", "7"],
        }
    )


def answer(probability: float, decision: str, version: str = "7") -> dict[str, object]:
    return {"probability_of_default": probability, "decision": decision, "model_version": version}


def test_identical_answers_pass() -> None:
    report = compare(batch_rows(), {1: answer(0.1, "approve"), 2: answer(0.3, "reject")})

    assert report["passed"] is True
    assert report["max_absolute_difference"] == 0.0


def test_a_different_score_decision_version_or_missing_answer_fails() -> None:
    cases = [
        {1: answer(0.1000001, "approve"), 2: answer(0.3, "reject")},
        {1: answer(0.1, "reject"), 2: answer(0.3, "reject")},
        {1: answer(0.1, "approve", "6"), 2: answer(0.3, "reject")},
        {1: answer(0.1, "approve")},
    ]

    for answers in cases:
        assert compare(batch_rows(), answers)["passed"] is False
