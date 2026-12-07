"""Feature selection, model input and the two candidate pipelines."""

import numpy as np
import pandas as pd
import pytest

from features.build import APPLICATION_CATEGORICAL, APPLICATION_NUMERIC, DERIVED
from features.store import APPLICATION_VIEW, SEGMENT_SERVED, SEGMENT_VIEWS
from training.features import BASE, EXCLUDED, GROUPS, columns_for, model_input
from training.metrics import Gain
from training.model import LIGHTGBM_PARAMS, calibrate, fit_lightgbm, fit_logistic, probability
from training.protocol import choose_champion, include_group


def served_columns() -> set[str]:
    application = [*APPLICATION_NUMERIC, *DERIVED, *APPLICATION_CATEGORICAL]
    names = {f"{APPLICATION_VIEW}__{c}" for c in application}
    names |= {f"{view}__{c}" for view in SEGMENT_VIEWS.values() for c in SEGMENT_SERVED}
    return names


def test_every_served_column_is_classified_exactly_once() -> None:
    classified = [*BASE, *(c for group in GROUPS.values() for c in group), *EXCLUDED]

    assert len(classified) == len(set(classified))
    assert set(classified) == served_columns()


def test_identifiers_clocks_and_raw_zip_never_reach_a_model() -> None:
    columns = set(columns_for(list(GROUPS)))

    assert not columns & {"loan_id", "event_timestamp", "zip3", "state", "loan_purpose"}
    assert "application_features__app_zip_code" not in columns
    assert "application_features__application_type" not in columns


def sample(rows: int = 600, seed: int = 0) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(seed)
    columns = columns_for(list(GROUPS))
    frame = pd.DataFrame(
        {
            c: rng.choice(["a", "b", "c"], rows)
            if c.endswith(
                (
                    "emp_length",
                    "home_ownership",
                    "app_purpose",
                    "verification_status",
                    "app_addr_state",
                )
            )
            else rng.normal(size=rows)
            for c in columns
        }
    )
    signal = frame["application_features__dti"] + rng.normal(size=rows)
    return frame, pd.Series((signal > 0.8).astype(int))


def test_model_input_gives_every_kind_of_missing_the_same_shape() -> None:
    columns = columns_for([])
    row = dict.fromkeys(columns, None)
    from_online = pd.DataFrame([row])
    from_offline = pd.DataFrame([row]).astype(
        {"application_features__emp_length": "string", "application_features__dti": "float64"}
    )

    left, right = model_input(from_online, columns), model_input(from_offline, columns)

    pd.testing.assert_frame_equal(left, right)
    assert left["application_features__emp_length"].iloc[0] == "missing"
    assert np.isnan(left["application_features__dti"].iloc[0])


@pytest.mark.parametrize("fit", [fit_logistic, fit_lightgbm])
def test_candidate_scores_unseen_categories_and_missing_values(fit: object) -> None:
    frame, labels = sample()
    columns = columns_for(list(GROUPS))
    model = fit(frame.iloc[:400], labels.iloc[:400], frame.iloc[400:], labels.iloc[400:], columns)  # type: ignore[operator]
    strange = frame.iloc[:3].copy()
    strange["application_features__home_ownership"] = "NEVER_SEEN"
    strange["application_features__emp_length"] = None
    strange["application_features__dti"] = np.nan

    scores = probability(model, strange, columns)

    assert scores.shape == (3,)
    assert ((scores >= 0) & (scores <= 1)).all()


@pytest.mark.parametrize("fit", [fit_logistic, fit_lightgbm])
def test_training_twice_gives_identical_scores(
    fit: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    # shortcut: with bagging and several threads LightGBM is not bit-for-bit repeatable on Linux
    # (2 of 12 pairs, 2026-12-07), so this runs on one thread; widen if the dependency fixes it.
    monkeypatch.setitem(LIGHTGBM_PARAMS, "n_jobs", 1)
    frame, labels = sample()
    columns = columns_for(list(GROUPS))
    parts = (frame.iloc[:400], labels.iloc[:400], frame.iloc[400:], labels.iloc[400:], columns)

    first = probability(fit(*parts), frame, columns)  # type: ignore[operator]
    second = probability(fit(*parts), frame, columns)  # type: ignore[operator]

    np.testing.assert_array_equal(first, second)


@pytest.mark.parametrize("method", ["sigmoid", "isotonic"])
def test_calibration_keeps_probabilities_and_their_order(method: str) -> None:
    frame, labels = sample()
    columns = columns_for([])
    model = fit_logistic(
        frame.iloc[:300], labels.iloc[:300], frame.iloc[300:400], labels.iloc[300:400], columns
    )

    calibrated = calibrate(model, frame.iloc[400:], labels.iloc[400:], columns, method)
    raw = probability(model, frame, columns)
    scores = probability(calibrated, frame, columns)

    assert ((scores >= 0) & (scores <= 1)).all()
    order = np.argsort(raw, kind="stable")
    assert (np.diff(scores[order]) >= -1e-12).all()


@pytest.mark.parametrize(
    ("gain", "expected"),
    [
        (Gain(0.010, 0.002, 0.018), True),
        (Gain(0.010, -0.001, 0.021), False),
        (Gain(0.004, 0.001, 0.007), False),
    ],
)
def test_group_enters_only_with_enough_gain_beyond_noise(gain: Gain, expected: bool) -> None:
    assert include_group(gain) is expected


@pytest.mark.parametrize(
    ("gain", "expected"),
    [(Gain(0.02, 0.001, 0.03), "lightgbm"), (Gain(0.02, -0.001, 0.04), "logistic")],
)
def test_boosting_must_beat_the_baseline_beyond_noise(gain: Gain, expected: str) -> None:
    assert choose_champion(gain) == expected
