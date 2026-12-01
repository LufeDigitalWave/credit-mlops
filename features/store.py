"""Feast definitions and the few operations the pipeline needs from the store."""

from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from feast import Entity, FeatureService, FeatureStore, FeatureView, Field, FileSource
from feast.types import Float64, String
from feast.value_type import ValueType

from features.build import (
    APPLICATION_CATEGORICAL,
    APPLICATION_NUMERIC,
    DERIVED,
    SEGMENT_FEATURES,
    SEGMENTS,
    TIMESTAMP,
    application_features,
    segment_features,
)

APPLICATION_VIEW = "application_features"
SEGMENT_VIEWS = {"zip3": "zip_stats", "state": "state_stats", "loan_purpose": "purpose_stats"}
SERVICE = "credit_risk_v1"
ENTITY_KEYS = ("loan_id", *SEGMENT_VIEWS)
CHUNK_ROWS = 50_000
# Segment views only. One step of the monthly grid plus margin: a lookup can fall back
# at most one month, and the engine discards older rows inside the join instead of
# sorting all of them. Facts about an application never expire.
SEGMENT_TTL = timedelta(days=40)
# Kept in the table but not served: a count that only grows tells the model the date.
SEGMENT_SERVED = tuple(c for c in SEGMENT_FEATURES if c != "known_outcomes")


def _microseconds(frame: pd.DataFrame) -> pd.DataFrame:
    # DuckDB has no cast for nanosecond timestamps with a time zone.
    return frame.assign(**{TIMESTAMP: frame[TIMESTAMP].dt.as_unit("us")})


def write_tables(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp, target: Path
) -> dict[str, int]:
    target.mkdir(parents=True, exist_ok=True)
    tables = {APPLICATION_VIEW: application_features(applications)}
    for segment, key in SEGMENTS.items():
        tables[SEGMENT_VIEWS[key]] = segment_features(applications, outcomes, segment, until)
    for name, table in tables.items():
        table = _microseconds(table)
        table.to_parquet(target / f"{name}.parquet", index=False)
    return {name: len(table) for name, table in tables.items()}


def open_store(
    work: Path,
    online: dict[str, str],
    project: str = "credit_mlops",
    registry: Path | None = None,
) -> FeatureStore:
    work.mkdir(parents=True, exist_ok=True)
    lines = [
        f"project: {project}",
        f"registry: {(registry or work / 'registry.db').resolve().as_posix()}",
        "provider: local",
        "offline_store:",
        # The default file engine merges every monthly row before filtering by date and
        # does not fit this volume in memory (docs/adr/0008-feature-design.md).
        "  type: duckdb",
        "online_store:",
        *(
            f"  {key}: {Path(value).as_posix() if key == 'path' else value}"
            for key, value in online.items()
        ),
        "entity_key_serialization_version: 3",
    ]
    (work / "feature_store.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return FeatureStore(repo_path=str(work))


def register(store: FeatureStore, tables: Path) -> None:
    def view(name: str, entity: Entity, schema: list[Field], ttl: timedelta) -> FeatureView:
        source = FileSource(
            name=f"{name}_source",
            path=str((tables / f"{name}.parquet").resolve()),
            timestamp_field=TIMESTAMP,
        )
        return FeatureView(name=name, entities=[entity], schema=schema, source=source, ttl=ttl)

    loan = Entity(name="loan", join_keys=["loan_id"], value_type=ValueType.INT64)
    segments = {
        key: Entity(name=key, join_keys=[key], value_type=ValueType.STRING) for key in SEGMENT_VIEWS
    }
    numeric = [Field(name=c, dtype=Float64) for c in (*APPLICATION_NUMERIC, *DERIVED)]
    categorical = [Field(name=c, dtype=String) for c in APPLICATION_CATEGORICAL]
    views: list[Any] = [view(APPLICATION_VIEW, loan, numeric + categorical, timedelta(0))]
    served = [Field(name=c, dtype=Float64) for c in SEGMENT_SERVED]
    views += [view(name, segments[key], served, SEGMENT_TTL) for key, name in SEGMENT_VIEWS.items()]
    service = FeatureService(name=SERVICE, features=views)
    store.apply([loan, *segments.values(), *views, service])


def rebuild(
    work: Path, tables: Path, online: dict[str, str], project: str = "credit_mlops"
) -> FeatureStore:
    """Register the views over an empty online store.

    Feast's Redis store silently skips a row whose event timestamp is not newer
    than the stored one, so a correction, a new column or a rewind of the
    simulated clock would leave stale values behind. Loading from empty makes the
    online store exactly the state of the date being materialized.
    """
    store = open_store(work, online, project)
    register(store, tables)
    store.teardown()  # type: ignore[no-untyped-call]
    store = open_store(work, online, project)
    register(store, tables)
    return store


def entity_frame(applications: pd.DataFrame) -> pd.DataFrame:
    """Join keys of each application, dated on its decision month."""
    keys = {key: applications[segment].astype("string") for segment, key in SEGMENTS.items()}
    return pd.DataFrame(
        {
            "loan_id": applications["id"],
            **keys,
            TIMESTAMP: applications["issue_d"].dt.tz_localize("UTC"),
        }
    ).reset_index(drop=True)


def historical_features(
    store: FeatureStore, entities: pd.DataFrame, chunk_rows: int = CHUNK_ROWS
) -> pd.DataFrame:
    """Point-in-time join. Entity rows must be unique by (loan_id, event_timestamp).

    The engine pairs each entity row with every monthly row of its segments before
    filtering by date, so the join is done in chunks to keep memory and disk bounded.
    """
    if entities.empty:
        raise ValueError("no applications to join")
    ordered = _microseconds(entities).sort_values(TIMESTAMP, kind="stable")
    service = store.get_feature_service(SERVICE)
    parts = [
        store.get_historical_features(
            entity_df=ordered.iloc[start : start + chunk_rows],
            features=service,
            full_feature_names=True,
        ).to_df()
        for start in range(0, len(ordered), chunk_rows)
    ]
    return pd.concat(parts, ignore_index=True)


def training_frame(
    store: FeatureStore, applications: pd.DataFrame, outcomes: pd.DataFrame, as_of: pd.Timestamp
) -> pd.DataFrame:
    """Features as of each decision date, for loans whose label is known on `as_of`."""
    known = outcomes[(outcomes["label_available_at"] <= as_of) & outcomes["is_bad"].notna()]
    rows = applications[applications["id"].isin(known["id"])]
    features = historical_features(store, entity_frame(rows))
    labels = known[["id", "is_bad"]].rename(columns={"id": "loan_id"})
    return features.merge(labels, on="loan_id", validate="one_to_one")


def materialize(store: FeatureStore, as_of: pd.Timestamp, first_month: pd.Timestamp) -> None:
    """Load the online store with what was known on `as_of`.

    Segment views take the latest row up to `as_of`; application features are
    loaded only for the applications being decided in that month.
    """
    end = as_of.tz_localize("UTC").to_pydatetime()
    store.materialize(
        start_date=first_month.tz_localize("UTC").to_pydatetime(),
        end_date=end,
        feature_views=list(SEGMENT_VIEWS.values()),
    )
    store.materialize(start_date=end, end_date=end, feature_views=[APPLICATION_VIEW])


def online_features(store: FeatureStore, entities: pd.DataFrame) -> pd.DataFrame:
    records = entities[list(ENTITY_KEYS)].to_dict("records")
    rows = [{str(key): value for key, value in record.items()} for record in records]
    response = store.get_online_features(
        features=store.get_feature_service(SERVICE),
        entity_rows=rows,
        full_feature_names=True,
    )
    return response.to_df()


def online_differences(store: FeatureStore, entities: pd.DataFrame) -> list[str]:
    """Feature columns whose online value differs from the offline join."""
    offline = historical_features(store, entities).set_index("loan_id").sort_index()
    online = online_features(store, entities).set_index("loan_id").sort_index()
    if not offline.index.equals(online.index):
        raise ValueError("offline and online returned different applications")
    return _different_columns(offline, online)


def _different_columns(left_frame: pd.DataFrame, right_frame: pd.DataFrame) -> list[str]:
    """Feature columns that differ between two frames sharing the same index."""
    different = []
    for column in sorted(c for c in left_frame.columns if "__" in c):
        left, right = left_frame[column], right_frame[column]
        both_missing = left.isna() & right.isna()
        if pd.api.types.is_numeric_dtype(left):
            close = np.isclose(
                left.to_numpy("float64", na_value=np.nan),
                pd.to_numeric(right).to_numpy("float64", na_value=np.nan),
                rtol=1e-9,
                atol=1e-12,
            )
            same = both_missing | close
        else:
            same = both_missing | (left.astype("string") == right.astype("string")).fillna(False)
        if not same.all():
            different.append(column)
    return different


def differences_from_exact_merge(
    joined: pd.DataFrame, entities: pd.DataFrame, tables: Path
) -> list[str]:
    """Check a join against plain pandas, for entities dated on their decision month.

    On those dates the point-in-time answer is simply the row of that month, so an
    exact merge is an independent oracle for the engine, the expiry and the chunks.
    """
    expected = _microseconds(entities)
    application_columns = [*APPLICATION_NUMERIC, *DERIVED, *APPLICATION_CATEGORICAL]
    sources = [(APPLICATION_VIEW, ["loan_id"], application_columns)]
    sources += [
        (name, [key, TIMESTAMP], list(SEGMENT_SERVED)) for key, name in SEGMENT_VIEWS.items()
    ]
    for name, keys, columns in sources:
        table = pd.read_parquet(tables / f"{name}.parquet", columns=[*keys, *columns])
        renamed = table.rename(columns={c: f"{name}__{c}" for c in columns})
        expected = expected.merge(renamed, on=keys, how="left", validate="many_to_one")
    left = expected.set_index("loan_id").sort_index()
    right = joined.set_index("loan_id").sort_index()
    if not left.index.equals(right.index):
        raise ValueError("join returned different applications")
    return _different_columns(left, right)
