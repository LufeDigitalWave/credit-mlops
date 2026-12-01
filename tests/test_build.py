"""Golden expectations, worked out by hand from tests/world.py."""

import math

import pandas as pd
import pytest

from features.build import application_features, segment_features
from tests.world import month, world


def zip_row(until: str, zip_code: str, at: str) -> pd.Series | None:
    applications, outcomes = world()
    table = segment_features(applications, outcomes, "zip_code", month(until))
    rows = table[
        (table["zip3"] == zip_code) & (table["event_timestamp"] == month(at).tz_localize("UTC"))
    ]
    return None if rows.empty else rows.iloc[0]


def test_month_aggregates_see_only_earlier_months() -> None:
    row = zip_row("2013-07", "100xx", "2010-03")

    assert row is not None
    assert row["loan_amnt_mean_12m"] == 1500.0  # loans 1 and 2; loan 3 is this month
    assert row["apps_share_12m"] == 1.0  # both earlier applications are from 100xx


def test_share_is_relative_to_all_applications_in_the_window() -> None:
    row = zip_row("2013-07", "100xx", "2010-04")

    assert row is not None
    assert row["apps_share_12m"] == pytest.approx(3 / 4)
    assert row["loan_amnt_mean_12m"] == 2000.0


def test_window_covers_exactly_twelve_previous_months() -> None:
    january = zip_row("2013-07", "100xx", "2011-01")
    february = zip_row("2013-07", "100xx", "2011-02")

    assert january is not None and february is not None
    assert january["loan_amnt_mean_12m"] == 2000.0  # Jan, Feb, Mar 2010
    assert february["loan_amnt_mean_12m"] == pytest.approx((2000 + 3000 + 4000) / 3)


def test_segment_without_recent_applications_gets_a_fresh_empty_row() -> None:
    row = zip_row("2013-07", "200xx", "2012-01")

    assert row is not None  # no stale value may survive in the store
    assert row["apps_share_12m"] == 0.0
    assert math.isnan(row["loan_amnt_mean_12m"])


def test_first_row_of_a_segment_is_the_month_after_it_appears() -> None:
    assert zip_row("2013-07", "100xx", "2010-01") is None
    assert zip_row("2013-07", "100xx", "2010-02") is not None
    assert zip_row("2013-07", "200xx", "2010-03") is None


def test_bad_rate_uses_a_label_from_the_day_it_is_available() -> None:
    before = zip_row("2013-07", "100xx", "2013-05")
    first = zip_row("2013-07", "100xx", "2013-06")  # Jan-2010 + 41 months
    second = zip_row("2013-07", "100xx", "2013-07")

    assert before is not None and first is not None and second is not None
    assert before["known_outcomes"] == 0.0
    assert math.isnan(before["bad_rate_known"])
    assert (first["known_outcomes"], first["bad_rate_known"]) == (1.0, 1.0)
    assert (second["known_outcomes"], second["bad_rate_known"]) == (2.0, 0.5)


def test_horizon_decides_the_last_row_not_the_data() -> None:
    applications, outcomes = world()

    table = segment_features(applications, outcomes, "zip_code", month("2014-02"))

    assert table["event_timestamp"].max() == month("2014-02").tz_localize("UTC")


def test_application_features_derive_from_the_row_alone() -> None:
    applications, _ = world()

    table = application_features(applications).set_index("loan_id")
    alone = application_features(applications.iloc[[3]]).set_index("loan_id")
    pd.testing.assert_frame_equal(alone, table.loc[[4]])

    row = table.loc[4]
    assert row["credit_history_months"] == 122.0  # Jan-2000 to Mar-2010
    assert row["loan_to_income"] == pytest.approx(0.1)
    assert row["fico_mean"] == 666.0
    assert row["app_zip_code"] == "200xx"
    assert row["event_timestamp"] == month("2010-03").tz_localize("UTC")


def test_excluded_columns_never_reach_the_store() -> None:
    applications, _ = world()

    columns = set(application_features(applications).columns)

    assert not columns & {"mort_acc", "is_bad", "int_rate", "grade", "period"}


def test_zero_income_gives_a_missing_ratio_instead_of_infinity() -> None:
    applications, _ = world()
    applications.loc[0, "annual_inc"] = 0.0

    row = application_features(applications).set_index("loan_id").loc[1]

    assert math.isnan(row["loan_to_income"])
