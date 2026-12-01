"""The detector itself: it must pass honest code and name leaked columns."""

import pandas as pd
import pytest

from features.leakage import LeakageError, assert_no_leakage, leaked_columns
from tests.world import month, world


def honest(applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp) -> pd.DataFrame:
    """Previous-month application count, one row for the month under test."""
    past = applications[applications["issue_d"] < until]
    return pd.DataFrame({"zip3": ["100xx"], "event_timestamp": [until], "seen": [float(len(past))]})


def counts_current_month(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
) -> pd.DataFrame:
    past = applications[applications["issue_d"] <= until]
    return pd.DataFrame({"zip3": ["100xx"], "event_timestamp": [until], "seen": [float(len(past))]})


def reads_immature_labels(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
) -> pd.DataFrame:
    earlier = applications.loc[applications["issue_d"] < until, "id"]
    labels = outcomes.loc[outcomes["id"].isin(earlier), "is_bad"].dropna()
    rate = float(labels.mean()) if len(labels) else float("nan")
    return pd.DataFrame({"zip3": ["100xx"], "event_timestamp": [until], "bad_rate": [rate]})


def row_only_when_the_month_has_data(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
) -> pd.DataFrame:
    has_current = (applications["issue_d"] == until).any()
    rows = 1 if has_current else 0
    return pd.DataFrame(
        {"zip3": ["100xx"] * rows, "event_timestamp": [until] * rows, "seen": [1.0] * rows}
    )


def test_honest_builder_has_no_leaked_columns() -> None:
    applications, outcomes = world()

    assert leaked_columns(honest, applications, outcomes, month("2010-03"), ["zip3"]) == set()


@pytest.mark.parametrize(
    ("builder", "cutoff", "expected"),
    [
        (counts_current_month, "2010-03", {"seen"}),
        (reads_immature_labels, "2010-03", {"bad_rate"}),
        (row_only_when_the_month_has_data, "2010-03", {"<rows>"}),
    ],
)
def test_each_kind_of_leak_is_named(builder: object, cutoff: str, expected: set[str]) -> None:
    applications, outcomes = world()

    found = leaked_columns(builder, applications, outcomes, month(cutoff), ["zip3"])  # type: ignore[arg-type]

    assert found == expected


def test_assertion_reports_cutoff_and_columns() -> None:
    applications, outcomes = world()

    with pytest.raises(LeakageError, match=r"2010-03.*bad_rate"):
        assert_no_leakage(
            reads_immature_labels, applications, outcomes, [month("2010-03")], ["zip3"]
        )


def test_checking_nothing_is_an_error() -> None:
    applications, outcomes = world()

    with pytest.raises(ValueError, match="no rows"):
        leaked_columns(
            row_only_when_the_month_has_data, applications, outcomes, month("1990-01"), ["zip3"]
        )
