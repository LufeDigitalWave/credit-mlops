"""Deriving the two money parameters and choosing a cutoff for a model version."""

import numpy as np
import pandas as pd

from decision.choose import choose_cutoff
from decision.economics import derive
from decision.profit import Economics


def test_gain_and_cost_are_mean_net_results_per_loan() -> None:
    outcomes = pd.DataFrame(
        {
            "is_bad": pd.array([0, 0, 1, 1], "Int8"),
            "funded_amnt": [1000.0, 2000.0, 1000.0, 3000.0],
            "total_pymnt": [1200.0, 2400.0, 500.0, 1700.0],
            "collection_recovery_fee": [0.0, 0.0, 100.0, 100.0],
        }
    )

    result = derive(outcomes)

    # Goods: +200 and +400. Bads: -600 and -1400.
    assert result == Economics(gain_per_good=300.0, cost_per_bad=1000.0)


def test_choice_reports_the_gap_to_the_breakeven() -> None:
    scores = np.array([0.1, 0.2, 0.3, 0.3, 0.4, 0.9])
    bad = np.array([0, 0, 1, 0, 1, 1])

    result = choose_cutoff(bad, scores, Economics(100.0, 300.0))

    assert result["cutoff"] == 0.2
    assert result["breakeven"] == 0.25
    assert result["distance_to_breakeven"] == 0.05
    assert result["tail_alert"] is False
    assert result["realized_profit"] == 200.0
    assert result["approve_all_profit"] == -600.0
    assert result["approval_rate"] == 2 / 6


def test_sensitivity_moves_the_breakeven_with_the_cost() -> None:
    scores = np.linspace(0.01, 0.99, 50)
    bad = (scores > 0.5).astype("int64")

    result = choose_cutoff(bad, scores, Economics(100.0, 100.0))

    breakevens = [row["breakeven"] for row in result["sensitivity"]]
    assert breakevens == sorted(breakevens, reverse=True)
    assert [row["cost_multiplier"] for row in result["sensitivity"]] == [0.5, 1.0, 1.5, 2.0, 3.0]
