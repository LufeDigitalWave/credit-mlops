"""Leakage detector by invariance.

A feature for decision month M may only depend on what was knowable then. So the
builder runs twice more, on a world where everything unknowable at M was removed,
and on one where it was scrambled. Any value dated up to M that changes leaked.
It needs no declaration from the feature author.

A point-in-time join cannot do this job: it only checks the timestamp on a row,
not which data the value came from.
"""

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

Builder = Callable[[pd.DataFrame, pd.DataFrame, pd.Timestamp], pd.DataFrame]
TIMESTAMP = "event_timestamp"
ROWS = "<rows>"


class LeakageError(AssertionError):
    """A feature changed when information from the future changed."""


def _upto(frame: pd.DataFrame, cutoff: pd.Timestamp, keys: Sequence[str]) -> pd.DataFrame:
    # to_datetime: a builder that returns no rows gives an untyped empty column.
    stamps = pd.to_datetime(frame[TIMESTAMP]).dt.as_unit("ns")
    zone = getattr(stamps.dtype, "tz", None)
    limit = cutoff.tz_localize(zone) if zone is not None else cutoff
    typed = frame.assign(**{TIMESTAMP: stamps})
    result = typed[stamps <= limit].set_index([*keys, TIMESTAMP]).sort_index()
    if result.index.has_duplicates:
        raise ValueError(f"builder returned duplicated rows for {list(keys)}")
    return result


def _scramble(frame: pd.DataFrame, rows: pd.Series, skip: str) -> pd.DataFrame:
    result = frame.copy()
    for column in result.select_dtypes("number").columns.drop(skip, errors="ignore"):
        result[column] = result[column].astype("float64")
        result.loc[rows, column] = result.loc[rows, column] * 7 + 1000
    return result


def _unknown_worlds(
    applications: pd.DataFrame, outcomes: pd.DataFrame, cutoff: pd.Timestamp, visible: pd.Series
) -> list[tuple[pd.DataFrame, pd.DataFrame]]:
    unknown = outcomes["label_available_at"] > cutoff

    # World 1: the future never happened.
    past = applications[visible]
    blanked = outcomes.copy()
    hidden = [c for c in blanked.columns if c not in ("id", "label_available_at")]
    for column in hidden:
        blanked[column] = blanked[column].mask(unknown)
    blanked = blanked[blanked["id"].isin(past["id"])]

    # World 2: the future happened differently.
    scrambled_applications = _scramble(applications, ~visible, skip="id")
    scrambled = outcomes.copy()
    flipped = (1 - scrambled["is_bad"]).fillna(1)
    scrambled["is_bad"] = scrambled["is_bad"].mask(unknown, flipped)
    for column in scrambled.columns.drop(["id", "is_bad", "label_available_at"]):
        if pd.api.types.is_numeric_dtype(scrambled[column]):
            scrambled[column] = scrambled[column].mask(unknown, scrambled[column] * 7 + 1000)
        elif pd.api.types.is_string_dtype(scrambled[column]):
            scrambled[column] = scrambled[column].mask(unknown, "Charged Off")
    return [(past, blanked), (scrambled_applications, scrambled)]


def _differences(reference: pd.DataFrame, candidate: pd.DataFrame) -> set[str]:
    found = set() if reference.index.equals(candidate.index) else {ROWS}
    common = reference.index.intersection(candidate.index)
    for column in reference.columns:
        if column not in candidate.columns:
            found.add(column)
            continue
        left, right = reference.loc[common, column], candidate.loc[common, column]
        if pd.api.types.is_numeric_dtype(left):
            same = np.isclose(
                left.to_numpy("float64", na_value=np.nan),
                right.to_numpy("float64", na_value=np.nan),
                rtol=1e-9,
                atol=1e-12,
                equal_nan=True,
            )
        else:
            same = ((left == right).fillna(False) | (left.isna() & right.isna())).to_numpy()
        if not same.all():
            found.add(column)
    return found


def leaked_columns(
    build: Builder,
    applications: pd.DataFrame,
    outcomes: pd.DataFrame,
    cutoff: pd.Timestamp,
    keys: Sequence[str],
    *,
    month_is_visible: bool = False,
) -> set[str]:
    """Columns that depend on information not knowable on the first day of `cutoff`.

    `month_is_visible` is True only for per-application features: the application
    being decided is itself known. Aggregates may use earlier months only.
    """
    issued = applications["issue_d"]
    visible = issued <= cutoff if month_is_visible else issued < cutoff
    reference = _upto(build(applications, outcomes, cutoff), cutoff, keys)
    if reference.empty:
        raise ValueError(f"no rows to check up to {cutoff:%Y-%m}")
    found: set[str] = set()
    for known_applications, known_outcomes in _unknown_worlds(
        applications, outcomes, cutoff, visible
    ):
        candidate = _upto(build(known_applications, known_outcomes, cutoff), cutoff, keys)
        found |= _differences(reference, candidate)
    return found


def served_table_differences(
    table: pd.DataFrame,
    build: Builder,
    applications: pd.DataFrame,
    outcomes: pd.DataFrame,
    cutoff: pd.Timestamp,
    keys: Sequence[str],
    *,
    month_is_visible: bool = False,
) -> set[str]:
    """Columns of a stored table that differ from a rebuild using only what was known.

    Checks the file the store actually serves, which was built with every month at
    once: it catches a builder that peeked past `cutoff` and a table out of date.
    """
    issued = applications["issue_d"]
    visible = issued <= cutoff if month_is_visible else issued < cutoff
    past, blanked = _unknown_worlds(applications, outcomes, cutoff, visible)[0]
    served = _upto(table, cutoff, keys)
    if served.empty:
        raise ValueError(f"no rows to check up to {cutoff:%Y-%m}")
    return _differences(served, _upto(build(past, blanked, cutoff), cutoff, keys))


def assert_no_leakage(
    build: Builder,
    applications: pd.DataFrame,
    outcomes: pd.DataFrame,
    cutoffs: Sequence[pd.Timestamp],
    keys: Sequence[str],
    *,
    month_is_visible: bool = False,
) -> None:
    for cutoff in cutoffs:
        found = leaked_columns(
            build,
            applications,
            outcomes,
            cutoff,
            keys,
            month_is_visible=month_is_visible,
        )
        if found:
            raise LeakageError(f"leakage at {cutoff:%Y-%m}: {', '.join(sorted(found))}")
