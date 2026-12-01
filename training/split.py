"""Time slices of a training window (docs/adr/0010-evaluation-protocol.md)."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Slices:
    fit: pd.Series
    early_stop: pd.Series
    calibration: pd.Series
    selection: pd.Series


def make_slices(
    issued: pd.Series,
    selection_months: int = 4,
    calibration_months: int = 4,
    early_stop_months: int = 6,
) -> Slices:
    """Cut the window from its most recent cohort backwards."""
    last = issued.max()
    age = (last.year - issued.dt.year) * 12 + last.month - issued.dt.month
    calibration_end = selection_months + calibration_months
    early_stop_end = calibration_end + early_stop_months
    slices = Slices(
        fit=age >= early_stop_end,
        early_stop=(age >= calibration_end) & (age < early_stop_end),
        calibration=(age >= selection_months) & (age < calibration_end),
        selection=age < selection_months,
    )
    if not slices.fit.any():
        raise ValueError("training window too short: no cohort left to fit on")
    return slices


def gate_window(frame: pd.DataFrame, gate_months: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hold the most recent cohorts out of training, for the promotion gate."""
    last = frame["issue_d"].max()
    age = (last.year - frame["issue_d"].dt.year) * 12 + last.month - frame["issue_d"].dt.month
    held = age < gate_months
    return frame[~held].reset_index(drop=True), frame[held].reset_index(drop=True)
