"""Deliberately leaky builders. They exist to prove the detector catches real mistakes.

Never register any of these in the feature store.
"""

import pandas as pd

from features.build import SEGMENTS, TIMESTAMP, segment_features
from features.leakage import Builder


def forgets_label_maturity(segment: str) -> Builder:
    """Right timestamps, but outcomes are used the month after the loan was issued."""

    def build(
        applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
    ) -> pd.DataFrame:
        issued = outcomes["id"].map(applications.set_index("id")["issue_d"])
        early = outcomes.assign(label_available_at=issued + pd.DateOffset(months=1))
        return segment_features(
            applications, early.dropna(subset=["label_available_at"]), segment, until
        )

    return build


def includes_current_month(segment: str) -> Builder:
    """The classic `<=` in place of `<`: same-month applications see each other."""

    def build(
        applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
    ) -> pd.DataFrame:
        known = applications[applications["issue_d"] <= until]
        shifted = known.assign(issue_d=known["issue_d"] - pd.DateOffset(months=1))
        return segment_features(shifted, outcomes, segment, until)

    return build


def encodes_target_over_everything(segment: str) -> Builder:
    """Target encoding fitted on the whole dataset, stamped as if it were history."""

    def build(
        applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
    ) -> pd.DataFrame:
        honest = segment_features(applications, outcomes, segment, until)
        labels = outcomes.merge(applications[["id", segment]], on="id")
        rate = labels.groupby(segment)["is_bad"].mean().astype("float64")
        key = SEGMENTS[segment]
        return honest.assign(bad_rate_known=honest[key].map(rate).astype("float64"))[
            [key, TIMESTAMP, "bad_rate_known"]
        ]

    return build


TRAPS = {
    "forgets_label_maturity": forgets_label_maturity,
    "includes_current_month": includes_current_month,
    "encodes_target_over_everything": encodes_target_over_everything,
}
