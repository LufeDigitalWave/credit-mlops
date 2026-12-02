"""The Portuguese copies of the charts shown in the README."""

from pathlib import Path

import pytest

from scripts.readme_charts import br, check, drift_chart


def test_numbers_use_the_brazilian_decimal_comma() -> None:
    assert br(0.257, 3) == "0,257"
    assert br(9.5, 1) == "9,5"


def test_a_redrawn_chart_must_match_the_recorded_report() -> None:
    check("cutoff", 0.257, 0.257)
    with pytest.raises(SystemExit, match="cutoff"):
        check("cutoff", 0.3, 0.257)


def test_the_drift_chart_is_drawn_from_the_recorded_series(tmp_path: Path) -> None:
    series = [
        {"window": "2016-01", "score_psi": 0.02, "max_feature_psi": 0.38},
        {"window": "2016-02", "score_psi": 0.12, "max_feature_psi": 0.21},
    ]

    drift_chart(series, score_limit=0.1, feature_limit=0.25, path=tmp_path / "drift.png")

    assert (tmp_path / "drift.png").stat().st_size > 10_000
