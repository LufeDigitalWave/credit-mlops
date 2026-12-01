"""Feast on the hand-made world: point-in-time join, training frame and parity."""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from feast import FeatureStore

from features.store import (
    differences_from_exact_merge,
    entity_frame,
    historical_features,
    materialize,
    online_differences,
    open_store,
    rebuild,
    register,
    training_frame,
    write_tables,
)
from tests.world import month, world

HORIZON = month("2014-01")


def build_store(work: Path, online: dict[str, str], project: str) -> FeatureStore:
    applications, outcomes = world()
    write_tables(applications, outcomes, HORIZON, work / "tables")
    store = open_store(work, online, project)
    register(store, work / "tables")
    return store


@pytest.fixture(scope="module")
def work(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("feast")


@pytest.fixture(scope="module")
def store(work: Path) -> FeatureStore:
    return build_store(work, {"type": "sqlite", "path": str(work / "online.db")}, "unit")


@pytest.fixture(scope="module")
def tables(work: Path, store: FeatureStore) -> Path:
    return work / "tables"


def decided_at(loan_ids: list[int], when: pd.Timestamp) -> pd.DataFrame:
    applications, _ = world()
    rows = applications.set_index("id").loc[loan_ids].reset_index()
    return entity_frame(rows).assign(event_timestamp=when.tz_localize("UTC"))


def test_join_returns_the_value_known_on_the_decision_date(store: FeatureStore) -> None:
    applications, _ = world()
    march = entity_frame(applications[applications["id"] == 3])
    later = decided_at([3], month("2013-07"))

    result = historical_features(store, pd.concat([march, later], ignore_index=True))
    result = result.sort_values("event_timestamp").reset_index(drop=True)

    assert result.loc[0, "zip_stats__loan_amnt_mean_12m"] == 1500.0
    assert pd.isna(result.loc[0, "zip_stats__bad_rate_known"])
    assert result.loc[1, "zip_stats__bad_rate_known"] == 0.5
    assert result.loc[0, "application_features__loan_amnt"] == 3000.0


def test_join_never_picks_a_row_dated_after_the_decision(store: FeatureStore) -> None:
    middle_of_march = decided_at([3], pd.Timestamp("2010-03-15"))

    result = historical_features(store, middle_of_march)

    # The April row already includes loan 3 and 4; mid-March must still read March.
    assert result.loc[0, "zip_stats__loan_amnt_mean_12m"] == 1500.0


def test_join_returns_nothing_rather_than_a_stale_month(store: FeatureStore) -> None:
    five_months_after_the_tables_end = decided_at([3], month("2014-06"))

    result = historical_features(store, five_months_after_the_tables_end)

    assert pd.isna(result.loc[0, "zip_stats__loan_amnt_mean_12m"])
    assert pd.isna(result.loc[0, "zip_stats__bad_rate_known"])


def test_facts_about_the_application_never_expire(store: FeatureStore) -> None:
    years_after_the_request = decided_at([3], month("2013-07"))

    result = historical_features(store, years_after_the_request)

    assert result.loc[0, "application_features__loan_amnt"] == 3000.0


def test_cumulative_counts_are_not_served(store: FeatureStore) -> None:
    applications, _ = world()

    result = historical_features(store, entity_frame(applications))

    # A count that only grows would tell the model what time it is.
    assert not [column for column in result.columns if column.endswith("known_outcomes")]


def test_join_equals_an_exact_month_merge(store: FeatureStore, tables: Path) -> None:
    applications, _ = world()
    entities = entity_frame(applications)

    joined = historical_features(store, entities, chunk_rows=2)

    assert differences_from_exact_merge(joined, entities, tables) == []
    joined.loc[0, "state_stats__dti_mean_12m"] = -1.0
    assert differences_from_exact_merge(joined, entities, tables) == ["state_stats__dti_mean_12m"]


def test_joining_in_chunks_gives_the_same_rows(store: FeatureStore) -> None:
    applications, _ = world()
    entities = entity_frame(applications)

    whole = historical_features(store, entities)
    chunked = historical_features(store, entities, chunk_rows=2)

    assert len(chunked) == len(applications)
    pd.testing.assert_frame_equal(
        chunked.sort_values("loan_id").reset_index(drop=True),
        whole.sort_values("loan_id").reset_index(drop=True),
        check_like=True,
        check_dtype=False,
    )


def test_training_frame_only_keeps_labels_known_on_the_training_date(store: FeatureStore) -> None:
    applications, outcomes = world()

    frame = training_frame(store, applications, outcomes, month("2013-07"))

    assert sorted(frame["loan_id"]) == [1, 2]
    assert frame.set_index("loan_id")["is_bad"].to_dict() == {1: 1, 2: 0}


def assert_parity(store: FeatureStore, as_of: pd.Timestamp) -> None:
    entities = decided_at([6], as_of)
    materialize(store, as_of, first_month=month("2010-01"))

    assert online_differences(store, entities) == []


def test_online_matches_offline_after_materializing_up_to_t(store: FeatureStore) -> None:
    assert_parity(store, month("2013-07"))


def test_parity_check_reports_a_stale_online_store(tmp_path: Path) -> None:
    online = {"type": "sqlite", "path": str(tmp_path / "online.db")}
    stale = build_store(tmp_path, online, "stale")
    materialize(stale, month("2013-06"), first_month=month("2010-01"))

    found = online_differences(stale, decided_at([6], month("2013-07")))

    assert "zip_stats__bad_rate_known" in found
    assert "application_features__loan_amnt" in found  # loan 6 was never materialized


@pytest.fixture
def redis_store(tmp_path: Path) -> Iterator[FeatureStore]:
    address = os.environ.get("FEAST_REDIS", "127.0.0.1:6379")
    online = {"type": "redis", "connection_string": address}
    store = build_store(tmp_path, online, f"test_{uuid.uuid4().hex[:8]}")
    try:
        yield store
    finally:
        store.teardown()  # type: ignore[no-untyped-call]


@pytest.mark.integration
def test_redis_online_store_matches_offline(redis_store: FeatureStore) -> None:
    assert_parity(redis_store, month("2013-07"))


@pytest.mark.integration
def test_rebuild_replaces_values_that_a_plain_reload_would_keep(tmp_path: Path) -> None:
    address = os.environ.get("FEAST_REDIS", "127.0.0.1:6379")
    online = {"type": "redis", "connection_string": address}
    project = f"test_{uuid.uuid4().hex[:8]}"
    store = build_store(tmp_path, online, project)
    entities = decided_at([6], month("2013-07"))
    try:
        materialize(store, month("2013-07"), first_month=month("2010-01"))
        # A correction upstream: same decision month, different value.
        applications, outcomes = world()
        applications.loc[applications["id"] == 6, "loan_amnt"] = 7777.0
        write_tables(applications, outcomes, HORIZON, tmp_path / "tables")

        materialize(store, month("2013-07"), first_month=month("2010-01"))
        # Feast's Redis store skips rows whose event timestamp it already holds.
        assert "application_features__loan_amnt" in online_differences(store, entities)

        store = rebuild(tmp_path, tmp_path / "tables", online, project)
        materialize(store, month("2013-07"), first_month=month("2010-01"))

        assert online_differences(store, entities) == []
    finally:
        store.teardown()  # type: ignore[no-untyped-call]
