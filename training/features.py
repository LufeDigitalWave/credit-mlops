"""Which served features a model may see, and the shape it receives them in.

Every column of the feature service is listed here, either in a group or in
EXCLUDED, so a new feature cannot slip into a model unnoticed.
"""

from collections.abc import Sequence

import pandas as pd

from features.build import SEGMENT_MEANS
from features.store import APPLICATION_VIEW, SEGMENT_VIEWS


def _application(*names: str) -> tuple[str, ...]:
    return tuple(f"{APPLICATION_VIEW}__{name}" for name in names)


def _segment(key: str, *names: str) -> tuple[str, ...]:
    return tuple(f"{SEGMENT_VIEWS[key]}__{name}" for name in names)


_TRENDS = ("apps_share_12m", *(f"{c.removesuffix('_mean')}_mean_12m" for c in SEGMENT_MEANS))

# Confirmed as known at application time (ADR-0003), geography left out.
BASE = _application(
    "loan_amnt",
    "annual_inc",
    "dti",
    "loan_to_income",
    "fico_mean",
    "emp_length",
    "home_ownership",
    "app_purpose",
)
GROUPS: dict[str, tuple[str, ...]] = {
    "assumed": _application(
        "credit_history_months",
        "delinq_2yrs",
        "inq_last_6mths",
        "open_acc",
        "pub_rec",
        "revol_bal",
        "revol_util",
        "total_acc",
        "pub_rec_bankruptcies",
        "verification_status",
    ),
    "geography": (
        *_application("app_addr_state"),
        *_segment("zip3", *_TRENDS),
        *_segment("state", *_TRENDS),
    ),
    "purpose_trends": _segment("loan_purpose", *_TRENDS),
    "known_bad_rates": tuple(
        column for key in SEGMENT_VIEWS for column in _segment(key, "bad_rate_known")
    ),
}
EXCLUDED = _application(
    "fico_range_low",  # collinear with fico_mean
    "fico_range_high",
    "app_zip_code",  # 825 levels for 29 thousand rows
    "application_type",  # a single value in training, a second one in production
)
CATEGORICAL = frozenset(
    _application(
        "emp_length", "home_ownership", "app_purpose", "verification_status", "app_addr_state"
    )
)
MISSING = "missing"


def columns_for(groups: Sequence[str]) -> list[str]:
    return [*BASE, *(column for group in groups for column in GROUPS[group])]


def model_input(frame: pd.DataFrame, columns: Sequence[str]) -> pd.DataFrame:
    """Same dtypes and missing markers whether the row came from offline or online."""
    result: dict[str, pd.Series] = {}
    for column in columns:
        values = frame[column]
        if column in CATEGORICAL:
            text = values.astype("object")
            result[column] = text.where(text.notna(), MISSING).astype(str)
        else:
            result[column] = pd.to_numeric(values).astype("float64")
    return pd.DataFrame(result, index=frame.index)
