import math

import pandas as pd
import pytest

from features.audit import univariate_auc


@pytest.mark.parametrize(
    ("values", "labels", "expected"),
    [
        ([1.0, 2.0, 3.0, 4.0], [0, 0, 1, 1], 1.0),
        ([4.0, 3.0, 2.0, 1.0], [0, 0, 1, 1], 0.0),
        ([5.0, 5.0, 5.0, 5.0], [0, 1, 0, 1], 0.5),
        ([1.0, 3.0, 2.0, 4.0], [0, 0, 1, 1], 0.75),
        ([1.0, None, 2.0, 9.0], [0, 1, 1, None], 1.0),
    ],
)
def test_auc_by_hand(values: list[float | None], labels: list[int | None], expected: float) -> None:
    result = univariate_auc(pd.Series(values), pd.Series(labels, dtype="Int8"))

    assert result == pytest.approx(expected)


def test_auc_needs_both_classes() -> None:
    result = univariate_auc(pd.Series([1.0, 2.0]), pd.Series([0, 0], dtype="Int8"))

    assert math.isnan(result)
