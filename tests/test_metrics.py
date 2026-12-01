"""Hand-made cases for the metrics that decide which model is used."""

import numpy as np
import pytest

from training.metrics import bootstrap_auc_gain, expected_calibration_error, ks_statistic, summary


def test_ks_is_one_when_scores_separate_the_classes() -> None:
    assert ks_statistic(np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9])) == 1.0


def test_ks_is_zero_when_every_score_is_equal() -> None:
    assert ks_statistic(np.array([0, 1, 0, 1]), np.full(4, 0.3)) == 0.0


def test_ks_by_hand() -> None:
    # Thresholds: at >=0.9 one of two bads and no good; best gap is 0.5.
    labels = np.array([1, 0, 1, 0])
    scores = np.array([0.9, 0.8, 0.7, 0.1])

    assert ks_statistic(labels, scores) == pytest.approx(0.5)


def test_calibration_error_is_zero_when_probability_equals_frequency() -> None:
    labels = np.array([1, 0, 0, 0, 0])

    assert expected_calibration_error(labels, np.full(5, 0.2), bins=1) == pytest.approx(0.0)


def test_calibration_error_weighs_each_bin_by_its_size() -> None:
    labels = np.array([0, 0, 1, 1])
    scores = np.array([0.1, 0.3, 0.6, 0.8])

    # Bin 1: mean 0.2 vs 0.0 observed. Bin 2: mean 0.7 vs 1.0 observed.
    assert expected_calibration_error(labels, scores, bins=2) == pytest.approx(0.25)


def test_summary_reports_the_four_metrics() -> None:
    result = summary(np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9]))

    assert result["auc"] == 1.0
    assert result["ks"] == 1.0
    assert result["brier"] == pytest.approx(0.025)
    assert set(result) == {"auc", "ks", "ece", "brier", "rows", "bad_rate"}


def test_bootstrap_interval_excludes_zero_for_a_clearly_better_score() -> None:
    rng = np.random.default_rng(0)
    labels = rng.integers(0, 2, 2000)
    noise = rng.random(2000)
    better = labels * 0.6 + noise

    gain = bootstrap_auc_gain(labels, better, noise, resamples=200, seed=1)

    assert gain.low > 0
    assert gain.low <= gain.point <= gain.high


def test_bootstrap_of_identical_scores_is_exactly_zero() -> None:
    labels = np.array([0, 1] * 50)
    scores = np.linspace(0, 1, 100)

    gain = bootstrap_auc_gain(labels, scores, scores, resamples=50, seed=1)

    assert (gain.point, gain.low, gain.high) == (0.0, 0.0, 0.0)
