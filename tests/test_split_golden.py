"""Time slices of the training window and the frozen golden sample."""

import pandas as pd
import pytest

from training.golden import GoldenMismatch, build_manifest, golden_sample, verify
from training.split import make_slices


def months(first: str, last: str) -> pd.Series:
    return pd.Series(pd.date_range(f"{first}-01", f"{last}-01", freq="MS"))


def span(issued: pd.Series, mask: pd.Series) -> tuple[str, str]:
    chosen = issued[mask]
    return f"{chosen.min():%Y-%m}", f"{chosen.max():%Y-%m}"


def test_slices_are_cut_from_the_end_of_the_known_cohorts() -> None:
    issued = months("2007-06", "2012-08")

    slices = make_slices(issued)

    assert span(issued, slices.selection) == ("2012-05", "2012-08")
    assert span(issued, slices.calibration) == ("2012-01", "2012-04")
    assert span(issued, slices.early_stop) == ("2011-07", "2011-12")
    assert span(issued, slices.fit) == ("2007-06", "2011-06")


def test_every_row_belongs_to_exactly_one_slice() -> None:
    issued = months("2010-01", "2013-12")

    slices = make_slices(issued)

    masks = (slices.fit, slices.early_stop, slices.calibration, slices.selection)
    assert (pd.concat(masks, axis=1).sum(axis=1) == 1).all()


def test_a_window_too_short_to_fit_is_refused() -> None:
    with pytest.raises(ValueError, match="fit"):
        make_slices(months("2012-01", "2012-12"))


def tables(count: int = 2000) -> tuple[pd.DataFrame, pd.DataFrame]:
    issued = pd.date_range("2012-01-01", "2016-06-01", freq="MS")
    applications = pd.DataFrame(
        {
            "id": range(count),
            "issue_d": [issued[i % len(issued)] for i in range(count)],
            "loan_amnt": [float(i) for i in range(count)],
        }
    )
    outcomes = pd.DataFrame(
        {
            "id": range(count),
            "is_bad": pd.array([None if i % 10 == 0 else i % 2 for i in range(count)], "Int8"),
        }
    )
    return applications, outcomes


def test_golden_sample_does_not_depend_on_row_order() -> None:
    applications, outcomes = tables()

    first = golden_sample(applications, outcomes, per_slice=20)
    shuffled = golden_sample(
        applications.sample(frac=1, random_state=3),
        outcomes.sample(frac=1, random_state=5),
        per_slice=20,
    )

    pd.testing.assert_frame_equal(first, shuffled)


def test_golden_sample_takes_only_labelled_rows_from_its_months() -> None:
    applications, outcomes = tables()

    sample = golden_sample(applications, outcomes, per_slice=20)
    joined = sample.merge(applications, on="id").merge(outcomes, on="id")

    assert sample["slice"].value_counts().to_dict() == {"selection": 20, "backtest": 20}
    assert joined["is_bad"].notna().all()
    selection = joined[joined["slice"] == "selection"]["issue_d"]
    backtest = joined[joined["slice"] == "backtest"]["issue_d"]
    assert selection.between("2012-05-01", "2012-08-01").all()
    assert backtest.between("2012-09-01", "2015-10-01").all()


def test_manifest_detects_a_changed_value() -> None:
    applications, outcomes = tables()
    manifest = build_manifest(applications, outcomes, source_sha256="abc", per_slice=20)
    verify(manifest, applications, outcomes, source_sha256="abc")

    chosen = golden_sample(applications, outcomes, per_slice=20)["id"].iloc[0]
    applications.loc[applications["id"] == chosen, "loan_amnt"] += 1

    with pytest.raises(GoldenMismatch, match="rows_sha256"):
        verify(manifest, applications, outcomes, source_sha256="abc")


def test_manifest_detects_another_source_file() -> None:
    applications, outcomes = tables()
    manifest = build_manifest(applications, outcomes, source_sha256="abc", per_slice=20)

    with pytest.raises(GoldenMismatch, match="source_sha256"):
        verify(manifest, applications, outcomes, source_sha256="other")
