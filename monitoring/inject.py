"""Controlled drift for demonstrations, applied to raw application data only.

It never touches the feature store: the caller recomputes features from the
returned copy and discards them (ADR-0013).
"""

import numpy as np
import pandas as pd

DTI_FACTOR = 1.5
DTI_SHIFT = 5.0
FICO_SHIFT = -30.0
MOVED_PURPOSE = "small_business"
MOVED_SHARE = 0.30


def inject(applications: pd.DataFrame, seed: int) -> pd.DataFrame:
    """A more indebted, lower-scored population asking more for business loans."""
    changed = applications.copy()
    changed["dti"] = changed["dti"] * DTI_FACTOR + DTI_SHIFT
    for column in ("fico_range_low", "fico_range_high"):
        changed[column] = changed[column] + FICO_SHIFT
    moved = np.random.default_rng(seed).random(len(changed)) < MOVED_SHARE
    changed.loc[moved, "purpose"] = MOVED_PURPOSE
    return changed
