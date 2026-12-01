"""The one decision rule of the project and the profit it produces."""

import math
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pandas as pd

CONFIG = Path(__file__).resolve().parent / "economics.toml"
Scores = npt.NDArray[np.float64]
Labels = npt.NDArray[np.int64]


@dataclass(frozen=True)
class Economics:
    """US dollars per approved loan."""

    gain_per_good: float
    cost_per_bad: float

    def __post_init__(self) -> None:
        amounts = (self.gain_per_good, self.cost_per_bad)
        if not all(math.isfinite(amount) and amount > 0 for amount in amounts):
            raise ValueError("gain_per_good and cost_per_bad must be positive and finite")

    @classmethod
    def from_toml(cls, path: Path = CONFIG) -> "Economics":
        return cls(**tomllib.loads(path.read_text(encoding="utf-8")))

    @property
    def breakeven(self) -> float:
        """Probability of default at which approving one loan has zero expected profit."""
        return self.gain_per_good / (self.gain_per_good + self.cost_per_bad)


def approve(probabilities: Scores, cutoff: float) -> npt.NDArray[np.bool_]:
    """Approve when the probability of default is at most the cutoff."""
    values = np.asarray(probabilities, dtype="float64")
    # NaN compares as False and would look like a rejection.
    if not ((values >= 0) & (values <= 1)).all():
        raise ValueError("probabilities must be between 0 and 1")
    return values <= cutoff


def recorded_decision(tags: Mapping[str, str]) -> tuple[float, Economics]:
    """Cutoff and economics stored on a model version. API, batch and gate read only this."""
    try:
        economics = Economics(
            float(tags["decision_gain_per_good"]), float(tags["decision_cost_per_bad"])
        )
        cutoff = float(tags["decision_cutoff"])
    except KeyError as missing:
        raise ValueError(f"model version has no recorded decision (missing {missing})") from None
    # `p <= cutoff` with nan rejects everyone and with inf approves everyone.
    if not 0 <= cutoff <= 1:
        raise ValueError(f"recorded cutoff is not a probability: {cutoff}")
    return cutoff, economics


def profit(bad: Labels, probabilities: Scores, cutoff: float, economics: Economics) -> float:
    """Realised profit of approving up to `cutoff`, given the actual outcomes."""
    approved = approve(probabilities, cutoff)
    bad_approved = int(bad[approved].sum())
    good_approved = int(approved.sum()) - bad_approved
    return good_approved * economics.gain_per_good - bad_approved * economics.cost_per_bad


def curve(
    bad: Labels, probabilities: Scores, economics: Economics, cutoffs: Scores
) -> pd.DataFrame:
    rows = []
    for cutoff in cutoffs:
        approved = approve(probabilities, float(cutoff))
        chosen = probabilities[approved]
        rows.append(
            {
                "cutoff": float(cutoff),
                "approved": int(approved.sum()),
                "approval_rate": float(approved.mean()),
                "bad_approved": int(bad[approved].sum()),
                "realized_profit": profit(bad, probabilities, float(cutoff), economics),
                # What the model itself expects, before outcomes are known.
                "expected_profit": float(
                    np.sum((1 - chosen) * economics.gain_per_good - chosen * economics.cost_per_bad)
                ),
            }
        )
    return pd.DataFrame(rows)


def best_cutoff(table: pd.DataFrame) -> float:
    """Highest realised profit; among equals, the smallest cutoff."""
    best = table[table["realized_profit"] == table["realized_profit"].max()]
    return float(best["cutoff"].min())
