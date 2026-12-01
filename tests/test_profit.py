"""Profit by cutoff, checked against a case worked out by hand.

Six loans, gain 100 per good one approved, cost 300 per bad one approved:

    score  0.1   0.2   0.3   0.3   0.4   0.9
    bad    no    no    yes   no    yes   yes
"""

import numpy as np
import pytest

from decision.profit import Economics, approve, best_cutoff, curve, profit

SCORES = np.array([0.1, 0.2, 0.3, 0.3, 0.4, 0.9])
BAD = np.array([0, 0, 1, 0, 1, 1])
MONEY = Economics(gain_per_good=100.0, cost_per_bad=300.0)


def test_a_score_equal_to_the_cutoff_is_approved() -> None:
    assert approve(SCORES, 0.3).tolist() == [True, True, True, True, False, False]


@pytest.mark.parametrize(
    ("cutoff", "expected"),
    [
        (0.05, 0.0),  # nobody approved
        (0.1, 100.0),
        (0.2, 200.0),
        (0.3, 0.0),  # 3 goods and 1 bad: 300 - 300
        (1.0, -600.0),  # everybody: 300 - 900
    ],
)
def test_profit_by_hand(cutoff: float, expected: float) -> None:
    assert profit(BAD, SCORES, cutoff, MONEY) == expected


def test_curve_reports_counts_and_expected_profit() -> None:
    row = curve(BAD, SCORES, MONEY, np.array([0.2])).iloc[0]

    assert (row["approved"], row["bad_approved"], row["approval_rate"]) == (2, 0, 2 / 6)
    assert row["realized_profit"] == 200.0
    # (0.9 * 100 - 0.1 * 300) + (0.8 * 100 - 0.2 * 300)
    assert row["expected_profit"] == pytest.approx(80.0)


def test_best_cutoff_takes_the_smallest_among_equal_profits() -> None:
    table = curve(BAD, SCORES, MONEY, np.array([0.05, 0.2, 0.25, 1.0]))

    assert best_cutoff(table) == 0.2


def test_breakeven_is_where_the_expected_profit_of_one_loan_is_zero() -> None:
    assert MONEY.breakeven == 0.25
    assert curve(BAD[:1], np.array([0.25]), MONEY, np.array([1.0]))["expected_profit"].iloc[0] == 0


@pytest.mark.parametrize(("gain", "cost"), [(0.0, 1.0), (1.0, 0.0), (-1.0, 1.0)])
def test_non_positive_economics_are_refused(gain: float, cost: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        Economics(gain, cost)


def test_missing_scores_are_refused_instead_of_silently_rejected() -> None:
    with pytest.raises(ValueError, match="probabilit"):
        approve(np.array([0.1, np.nan]), 0.3)
