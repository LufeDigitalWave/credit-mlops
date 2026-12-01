"""The golden loans must never reach a training window."""

import pandas as pd

from training.data import assemble, frame_sha256


def tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    months = pd.date_range("2012-01-01", periods=6, freq="MS")
    applications = pd.DataFrame({"id": range(6), "issue_d": months})
    frame = pd.DataFrame({"loan_id": range(6), "is_bad": [0, 1, 0, 1, 0, 1]})
    return frame, applications


def test_golden_loans_are_removed_whatever_the_window() -> None:
    frame, applications = tables()

    result = assemble(frame, applications, pd.Series([1, 4]))

    assert result["loan_id"].tolist() == [0, 2, 3, 5]
    assert result["issue_d"].notna().all()


def test_frame_hash_ignores_order_and_notices_values() -> None:
    frame, _ = tables()

    assert frame_sha256(frame) == frame_sha256(frame.sample(frac=1, random_state=1))
    changed = frame.assign(is_bad=[1, 1, 0, 1, 0, 1])
    assert frame_sha256(frame) != frame_sha256(changed)
