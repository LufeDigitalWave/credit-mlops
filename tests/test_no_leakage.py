"""No feature may use data that was not knowable on the decision date.

The three `xfail(strict=True)` cases fail on purpose: they run the same assertion
on leaky features. If the detector ever stops catching one, the suite goes red.
Show the failures with: uv run pytest tests/test_no_leakage.py --runxfail
"""

import pandas as pd
import pytest

from features.build import SEGMENTS, application_features, segment_features
from features.leakage import (
    Builder,
    LeakageError,
    assert_no_leakage,
    leaked_columns,
    served_table_differences,
)
from features.traps import TRAPS
from tests.world import month, world

CUTOFFS = [
    month(value)
    for value in ("2010-02", "2010-03", "2010-04", "2011-02", "2013-06", "2013-07", "2014-01")
]


def segment_builder(segment: str) -> Builder:
    def build(
        applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
    ) -> pd.DataFrame:
        return segment_features(applications, outcomes, segment, until)

    return build


def application_builder(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
) -> pd.DataFrame:
    return application_features(applications)


@pytest.mark.parametrize("segment", list(SEGMENTS))
def test_segment_features_use_only_the_past(segment: str) -> None:
    applications, outcomes = world()

    assert_no_leakage(
        segment_builder(segment), applications, outcomes, CUTOFFS, [SEGMENTS[segment]]
    )


def test_application_features_use_only_the_application() -> None:
    applications, outcomes = world()

    assert_no_leakage(
        application_builder,
        applications,
        outcomes,
        CUTOFFS,
        ["loan_id"],
        month_is_visible=True,
    )


@pytest.mark.xfail(strict=True, raises=LeakageError, reason="deliberately leaked feature")
@pytest.mark.parametrize("trap", list(TRAPS))
def test_leaked_feature_fails_the_same_assertion(trap: str) -> None:
    applications, outcomes = world()

    assert_no_leakage(TRAPS[trap]("zip_code"), applications, outcomes, CUTOFFS, ["zip3"])


@pytest.mark.parametrize(
    ("trap", "cutoff", "column"),
    [
        ("forgets_label_maturity", "2010-04", "bad_rate_known"),
        ("includes_current_month", "2010-03", "loan_amnt_mean_12m"),
        ("encodes_target_over_everything", "2010-04", "bad_rate_known"),
    ],
)
def test_detector_names_the_leaked_column(trap: str, cutoff: str, column: str) -> None:
    applications, outcomes = world()

    found = leaked_columns(TRAPS[trap]("zip_code"), applications, outcomes, month(cutoff), ["zip3"])

    assert column in found


HORIZON = month("2014-01")


def served(builder: Builder, until: pd.Timestamp) -> pd.DataFrame:
    """The table as the store would receive it: built once, with every month, in microseconds."""
    applications, outcomes = world()
    table = builder(applications, outcomes, until)
    return table.assign(event_timestamp=table["event_timestamp"].dt.as_unit("us"))


def test_served_table_equals_a_rebuild_from_what_was_known() -> None:
    applications, outcomes = world()
    builder = segment_builder("zip_code")
    table = served(builder, HORIZON)

    for cutoff in CUTOFFS:
        assert (
            served_table_differences(table, builder, applications, outcomes, cutoff, ["zip3"])
            == set()
        )


def test_served_application_table_equals_a_rebuild() -> None:
    applications, outcomes = world()
    table = served(application_builder, HORIZON)

    found = served_table_differences(
        table,
        application_builder,
        applications,
        outcomes,
        month("2011-02"),
        ["loan_id"],
        month_is_visible=True,
    )

    assert found == set()


def test_served_table_that_peeked_ahead_is_reported() -> None:
    applications, outcomes = world()
    leaky = served(TRAPS["encodes_target_over_everything"]("zip_code"), HORIZON)
    honest = segment_builder("zip_code")

    found = served_table_differences(
        leaky[["zip3", "event_timestamp", "bad_rate_known"]],
        honest,
        applications,
        outcomes,
        month("2013-06"),
        ["zip3"],
    )

    assert found == {"bad_rate_known"}
