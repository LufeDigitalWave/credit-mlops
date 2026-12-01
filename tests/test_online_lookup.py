"""Online lookup on a local Feast store: absence, nulls, segment keys and load month."""

from pathlib import Path

import pandas as pd
import pytest
from feast import FeatureStore

from features.online import online_rows
from features.store import materialize
from tests.test_store import build_store
from tests.world import month

COLUMNS = ["application_features__loan_amnt", "application_features__emp_length"]
WITH_SEGMENT = [*COLUMNS, "zip_stats__loan_amnt_mean_12m"]


@pytest.fixture(scope="module")
def loaded(tmp_path_factory: pytest.TempPathFactory) -> FeatureStore:
    work: Path = tmp_path_factory.mktemp("online")
    store = build_store(work, {"type": "sqlite", "path": str(work / "online.db")}, "lookup")
    materialize(store, month("2013-07"), first_month=month("2010-01"))
    return store


def test_known_loan_comes_with_the_month_it_was_loaded_for(loaded: FeatureStore) -> None:
    found = online_rows(loaded, [6], COLUMNS)

    assert found["loan_id"].tolist() == [6]
    assert found["application_features__loan_amnt"].tolist() == [6000.0]
    assert found["feature_month"].tolist() == ["2013-07"]


def test_unknown_loan_returns_no_row_at_all(loaded: FeatureStore) -> None:
    assert online_rows(loaded, [424242], COLUMNS).empty


def test_loan_from_another_month_is_not_in_the_store(loaded: FeatureStore) -> None:
    found = online_rows(loaded, [1, 6], COLUMNS)

    assert found["loan_id"].tolist() == [6]


def test_segment_columns_are_resolved_through_the_application(loaded: FeatureStore) -> None:
    found = online_rows(loaded, [6], WITH_SEGMENT)

    assert list(found.columns) == ["loan_id", *WITH_SEGMENT, "feature_month"]
    # July 2013: the twelve previous months hold no application from this zip.
    assert pd.isna(found["zip_stats__loan_amnt_mean_12m"].iloc[0])
