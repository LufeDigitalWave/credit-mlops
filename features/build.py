"""Feature tables, computed once and read by both the offline and the online store.

Month convention (docs/adr/0008-feature-design.md): the row of month M may use
applications issued before M and labels available on the first day of M.
"""

import pandas as pd

from data.prepare import CATEGORICAL_FEATURES, NUMERIC_FEATURES

# Segment column in `applications` -> join key of its feature view.
SEGMENTS = {"zip_code": "zip3", "addr_state": "state", "purpose": "loan_purpose"}
WINDOW_MONTHS = 12
# Empty for every training cohort, so a model would only learn that it is missing.
EXCLUDED = ("mort_acc",)

APPLICATION_NUMERIC = tuple(c for c in NUMERIC_FEATURES if c not in EXCLUDED)
DERIVED = ("credit_history_months", "loan_to_income", "fico_mean")
# Segment columns get a prefix so they do not collide with the join keys.
APPLICATION_CATEGORICAL = tuple(f"app_{c}" if c in SEGMENTS else c for c in CATEGORICAL_FEATURES)
SEGMENT_MEANS = ("loan_amnt", "annual_inc", "dti", "fico_mean")


def _mean_name(column: str) -> str:
    return f"{column.removesuffix('_mean')}_mean_12m"


SEGMENT_FEATURES = (
    "apps_share_12m",
    *(_mean_name(c) for c in SEGMENT_MEANS),
    "known_outcomes",
    "bad_rate_known",
)
TIMESTAMP = "event_timestamp"


def _fico_mean(applications: pd.DataFrame) -> pd.Series:
    return (applications["fico_range_low"] + applications["fico_range_high"]) / 2


def application_features(applications: pd.DataFrame) -> pd.DataFrame:
    """One row per application, derived from that application alone."""
    issued = applications["issue_d"]
    first_line = applications["earliest_cr_line"]
    income = applications["annual_inc"]
    columns: dict[str, pd.Series] = {
        "loan_id": applications["id"],
        TIMESTAMP: issued.dt.tz_localize("UTC"),
    }
    for column in APPLICATION_NUMERIC:
        columns[column] = applications[column].astype("float64")
    columns["credit_history_months"] = (
        (issued.dt.year - first_line.dt.year) * 12 + (issued.dt.month - first_line.dt.month)
    ).astype("float64")
    columns["loan_to_income"] = applications["loan_amnt"] / income.where(income > 0)
    columns["fico_mean"] = _fico_mean(applications)
    for source, name in zip(CATEGORICAL_FEATURES, APPLICATION_CATEGORICAL, strict=True):
        columns[name] = applications[source].astype("string")
    return pd.DataFrame(columns).reset_index(drop=True)


def segment_features(
    applications: pd.DataFrame, outcomes: pd.DataFrame, segment: str, until: pd.Timestamp
) -> pd.DataFrame:
    """Dense monthly history of one segment, up to the decision month `until`.

    Every segment has a row for every month after it first appears, so a lookup
    never returns a stale value from a quiet segment.
    """
    key = SEGMENTS[segment]
    empty = pd.DataFrame(columns=[key, TIMESTAMP, *SEGMENT_FEATURES])
    past = applications[applications["issue_d"] <= until]
    if past.empty:
        return empty
    past = past.assign(fico_mean=_fico_mean(past))
    months = pd.date_range(past["issue_d"].min(), until, freq="MS", name=TIMESTAMP)
    grouped = past.groupby([segment, "issue_d"])
    keys = past[segment].dropna().unique()

    def monthly(values: pd.Series) -> pd.DataFrame:
        wide = values.astype("float64").unstack(0)
        return wide.reindex(index=months, columns=keys).fillna(0.0)

    def previous_year(values: pd.Series) -> pd.DataFrame:
        # shift(1) is what keeps the current month out of its own aggregates.
        return monthly(values).rolling(WINDOW_MONTHS, min_periods=1).sum().shift(1).fillna(0.0)

    size = previous_year(grouped.size())
    total = size.sum(axis=1)
    tables = {"apps_share_12m": size.div(total.where(total > 0), axis=0)}
    for column in SEGMENT_MEANS:
        count = previous_year(grouped[column].count())
        tables[_mean_name(column)] = previous_year(grouped[column].sum()) / count.where(count > 0)

    labelled = outcomes.dropna(subset=["is_bad"]).merge(past[["id", segment]], on="id")
    by_availability = labelled.assign(is_bad=labelled["is_bad"].astype("float64")).groupby(
        [segment, "label_available_at"]
    )["is_bad"]
    if len(labelled):
        # Cumulative up to and including the month: available on the day counts.
        known = monthly(by_availability.count()).cumsum()
        bad = monthly(by_availability.sum()).cumsum()
    else:
        known = bad = pd.DataFrame(0.0, index=months, columns=keys)
    tables["known_outcomes"] = known
    tables["bad_rate_known"] = bad / known.where(known > 0)

    long = pd.concat(
        {
            name: table.rename_axis(columns=segment).stack(future_stack=True)
            for name, table in tables.items()
        },
        axis=1,
    ).reset_index()
    first_seen = grouped.size().reset_index().groupby(segment)["issue_d"].min()
    long = long[long[TIMESTAMP] > long[segment].map(first_seen)]
    if long.empty:
        return empty
    long = long.rename(columns={segment: key})
    long[key] = long[key].astype("string")
    long[TIMESTAMP] = long[TIMESTAMP].dt.tz_localize("UTC")
    return long[[key, TIMESTAMP, *SEGMENT_FEATURES]].reset_index(drop=True)
