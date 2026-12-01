"""Drift detection on synthetic data: quiet without drift, loud with the injected one."""

import numpy as np
import pandas as pd
import pytest

from monitoring.drift import (
    SCORE,
    Limits,
    add_missing_indicators,
    evaluate,
    measure,
)
from monitoring.inject import inject
from tests.world import world

LIMITS = Limits(feature_psi=0.25, score_psi=0.10, min_drifted_features=1)


def test_alert_when_the_score_moves_even_if_no_feature_does() -> None:
    result = evaluate({SCORE: 0.12, "a": 0.01}, LIMITS)

    assert (result["alert"], result["score_psi"], result["drifted_features"]) == (True, 0.12, [])


def test_alert_when_one_feature_passes_its_limit() -> None:
    result = evaluate({SCORE: 0.01, "a": 0.30, "b": 0.249}, LIMITS)

    assert (result["alert"], result["drifted_features"]) == (True, ["a"])


def test_limits_are_inclusive_and_quiet_below() -> None:
    assert evaluate({SCORE: 0.10, "a": 0.0}, LIMITS)["alert"] is True
    assert evaluate({SCORE: 0.0999, "a": 0.2499}, LIMITS)["alert"] is False


def test_a_result_without_the_score_is_refused() -> None:
    with pytest.raises(ValueError, match="score"):
        evaluate({"a": 0.5}, LIMITS)


def test_missing_values_become_their_own_column_on_both_sides() -> None:
    reference = pd.DataFrame({"x": [1.0, 2.0], "y": [1.0, 2.0], "c": ["a", "b"]})
    current = pd.DataFrame({"x": [np.nan, 2.0], "y": [1.0, 2.0], "c": ["a", "b"]})

    left, right, added = add_missing_indicators(reference, current, ["x", "y"])

    assert added == ["x__is_missing"]
    assert left["x__is_missing"].tolist() == ["no", "no"]
    assert right["x__is_missing"].tolist() == ["yes", "no"]


def frames(seed: int = 0, rows: int = 6000) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    def one() -> pd.DataFrame:
        return pd.DataFrame(
            {
                "x": rng.normal(size=rows),
                "y": rng.normal(size=rows),
                "c": rng.choice(["a", "b"], rows),
                SCORE: rng.beta(2, 12, rows),
            }
        )

    return one(), one()


def run(reference: pd.DataFrame, current: pd.DataFrame) -> dict[str, object]:
    psi, _ = measure(reference, current, categorical=["c"], limits=LIMITS)
    return evaluate(psi, LIMITS)


def test_two_samples_of_the_same_population_do_not_alert() -> None:
    result = run(*frames())

    assert result["alert"] is False


def test_a_shifted_feature_and_a_new_category_are_named() -> None:
    reference, current = frames()
    current["x"] = current["x"] + 1.0
    current.loc[current.index[:2000], "c"] = "new"

    assert run(reference, current)["drifted_features"] == ["c", "x"]


def test_values_that_disappear_are_seen_through_the_indicator() -> None:
    reference, current = frames()
    current.loc[current.index[:3000], "y"] = np.nan

    assert run(reference, current)["drifted_features"] == ["y__is_missing"]


def test_injection_changes_only_the_named_raw_columns() -> None:
    applications, _ = world()
    many = pd.concat([applications] * 200, ignore_index=True)

    changed = inject(many, seed=42)

    different = {c for c in many.columns if not many[c].equals(changed[c])}
    assert different == {"dti", "fico_range_low", "fico_range_high", "purpose"}
    assert (changed["dti"] == many["dti"] * 1.5 + 5).all()
    assert (changed["fico_range_low"] == many["fico_range_low"] - 30).all()
    share = (changed["purpose"] == "small_business").mean()
    assert 0.25 < share < 0.35


def test_injection_is_reproducible_and_leaves_the_input_alone() -> None:
    applications, _ = world()
    before = applications.copy()

    first, second = inject(applications, seed=42), inject(applications, seed=42)

    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(applications, before)


def test_report_verdict_agrees_with_the_alert() -> None:
    reference, current = frames()
    current["x"] = current["x"] + 1.0

    _, snapshot = measure(reference, current, categorical=["c"], limits=LIMITS)
    summary = next(
        m for m in snapshot.dict()["metrics"] if "DriftedColumnsCount" in m["metric_name"]
    )

    # One column out of four: the default share of 0.5 would call this "no drift".
    assert summary["value"]["share"] >= summary["config"]["drift_share"]
