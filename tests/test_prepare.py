"""Hand-made golden rows: every expected value below was worked out by hand."""

from typing import Any

import pandas as pd
import pytest

from data.prepare import FEATURE_COLUMNS, OUTCOME_COLUMNS, SplitConfig, prepare

CONFIG = SplitConfig(
    term_months=36,
    charge_off_grace_months=5,
    train_end="2011-12",
    validation_end="2012-08",
    production_start="2016-01",
)


def loan(loan_id: str, issue_d: str | None, **overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = dict.fromkeys((*FEATURE_COLUMNS, *OUTCOME_COLUMNS), None)
    row.update(
        id=loan_id,
        issue_d=issue_d,
        term=" 36 months",
        loan_status="Fully Paid",
        loan_amnt="1000",
        emp_length="2 years",
        earliest_cr_line="Aug-2003",
        last_pymnt_d="Mar-2019",
    )
    row.update(overrides)
    return row


def raw(*rows: dict[str, Any]) -> pd.DataFrame:
    # One snapshot-defining row keeps "data as of March 2019" explicit in every case.
    anchor = loan("999", "Dec-2018", loan_status="Current", last_pymnt_d="Mar-2019")
    return pd.DataFrame([*rows, anchor], dtype="object")


def test_applications_never_carry_outcome_columns() -> None:
    result = prepare(raw(loan("1", "Jan-2011")), CONFIG)

    leaked = set(result.applications.columns) & set(OUTCOME_COLUMNS)
    assert leaked == set()
    assert not {"int_rate", "grade", "sub_grade", "funded_amnt"} & set(result.applications.columns)


def test_footer_rows_long_terms_and_old_policy_loans_are_excluded_and_counted() -> None:
    result = prepare(
        raw(
            loan("1", "Jan-2011"),
            loan("Total amount funded in policy code 1: 1", None),
            loan("2", "Jan-2011", term=" 60 months"),
            loan("3", "Jan-2009", loan_status="Does not meet the credit policy. Status:Fully Paid"),
        ),
        CONFIG,
    )

    assert sorted(result.applications["id"]) == [1, 999]
    assert result.report["excluded"] == {
        "not_a_loan_row": 1,
        "other_term": 1,
        "outside_credit_policy": 1,
    }


@pytest.mark.parametrize(
    ("status", "expected"),
    [("Fully Paid", 0), ("Charged Off", 1), ("Default", 1), ("Late (31-120 days)", None)],
)
def test_label_comes_from_terminal_status_only(status: str, expected: int | None) -> None:
    result = prepare(raw(loan("1", "Jan-2011", loan_status=status)), CONFIG)

    label: Any = result.outcomes.set_index("id").loc[1, "is_bad"]
    assert (None if pd.isna(label) else int(label)) == expected


def test_label_is_available_term_plus_grace_months_after_issue() -> None:
    result = prepare(raw(loan("1", "Aug-2012")), CONFIG)

    # Aug-2012 + 36 + 5 months = Jan-2016
    available = result.outcomes.set_index("id").loc[1, "label_available_at"]
    assert available == pd.Timestamp("2016-01-01")


def test_immature_cohort_has_no_label_even_when_the_loan_already_ended() -> None:
    # Dec-2015 + 41 months = May-2019, after the Mar-2019 snapshot.
    result = prepare(raw(loan("1", "Dec-2015", loan_status="Charged Off")), CONFIG)

    assert pd.isna(result.outcomes.set_index("id").loc[1, "is_bad"])


def test_periods_follow_the_configured_boundaries() -> None:
    months = ["Dec-2011", "Jan-2012", "Aug-2012", "Sep-2012", "Dec-2015", "Jan-2016"]
    rows = [loan(str(i), month) for i, month in enumerate(months, start=1)]

    result = prepare(raw(*rows), CONFIG)

    periods = result.applications.set_index("id")["period"]
    assert periods.loc[[1, 2, 3, 4, 5, 6]].tolist() == [
        "train",
        "validation",
        "validation",
        "gap",
        "gap",
        "production",
    ]


def test_split_that_would_train_on_unknown_labels_is_refused() -> None:
    too_late = SplitConfig(36, 5, "2011-12", "2012-09", "2016-01")

    with pytest.raises(ValueError, match="not available"):
        prepare(raw(loan("1", "Jan-2011")), too_late)


def test_duplicated_loan_id_is_refused() -> None:
    with pytest.raises(ValueError, match="duplicated"):
        prepare(raw(loan("1", "Jan-2011"), loan("1", "Feb-2011")), CONFIG)


def test_types_are_parsed_for_downstream_feature_work() -> None:
    result = prepare(raw(loan("1", "Jan-2011", revol_util="45.5")), CONFIG)

    row = result.applications.set_index("id").loc[1]
    assert row["issue_d"] == pd.Timestamp("2011-01-01")
    assert row["earliest_cr_line"] == pd.Timestamp("2003-08-01")
    assert row["loan_amnt"] == 1000.0
    assert row["revol_util"] == 45.5
    assert row["emp_length"] == "2 years"


def test_report_counts_rows_labels_and_bad_rate_per_period() -> None:
    result = prepare(
        raw(loan("1", "Jan-2011"), loan("2", "Feb-2011", loan_status="Charged Off")),
        CONFIG,
    )

    train = result.report["periods"]["train"]
    assert train == {
        "rows": 2,
        "labelled": 2,
        "bad_rate": 0.5,
        "first_month": "2011-01",
        "last_month": "2011-02",
    }
    assert result.report["periods"]["production"]["labelled"] == 0
    assert result.report["snapshot_month"] == "2019-03"
