"""Stand-ins for the model registry and the online store."""

import numpy as np
import pandas as pd

from decision.profit import Economics
from serving.core import Decider
from training.registry import LoadedModel

COLUMNS = ["application_features__dti", "application_features__emp_length"]


class _Model:
    """Probability of default is dti / 100; a missing dti scores 0.5."""

    def predict_proba(self, frame: pd.DataFrame) -> np.ndarray:
        bad = frame["application_features__dti"].fillna(50.0).to_numpy() / 100
        return np.column_stack([1 - bad, bad])


def decider(version: str = "7", cutoff: float = 0.2) -> Decider:
    model = LoadedModel(version=version, columns=COLUMNS, tags={}, model=_Model())
    return Decider(model, cutoff, Economics(1.0, 4.0))


class Features:
    def __init__(self) -> None:
        self.rows: dict[int, tuple[float | None, str]] = {
            1: (10.0, "2016-01"),
            2: (30.0, "2016-01"),
            3: (None, "2016-01"),
            4: (10.0, "2015-12"),
        }
        self.month: str | None = "2016-01"
        self.error: Exception | None = None

    def loaded_month(self) -> str | None:
        if self.error:
            raise self.error
        return self.month

    def fetch(self, loan_ids: list[int], columns: list[str]) -> pd.DataFrame:
        if self.error:
            raise self.error
        found = [i for i in loan_ids if i in self.rows]
        return pd.DataFrame(
            {
                "loan_id": found,
                "application_features__dti": [self.rows[i][0] for i in found],
                "application_features__emp_length": [None for _ in found],
                "feature_month": [self.rows[i][1] for i in found],
            }
        )
