"""Online reads: one lookup that tells "not found" apart from "found with a null"."""

from collections.abc import Sequence
from functools import lru_cache
from typing import Any

import pandas as pd
import redis
from feast import FeatureStore

from features.build import APPLICATION_CATEGORICAL, APPLICATION_NUMERIC, DERIVED, SEGMENTS
from features.store import APPLICATION_VIEW

LOADED_KEY = "credit_mlops:loaded_month"
# Never null in the data, and Feast reports timestamp 0 for an entity it does not hold.
PRESENCE_COLUMN = f"{APPLICATION_VIEW}__loan_amnt"
_APPLICATION = (*APPLICATION_NUMERIC, *DERIVED, *APPLICATION_CATEGORICAL)


@lru_cache(maxsize=4)
def _client(address: str) -> redis.Redis:
    # One pooled client per address: a new connection per request cost about 11 ms.
    host, port = address.rsplit(":", 1)
    return redis.Redis(host=host, port=int(port), socket_timeout=2, socket_connect_timeout=2)


def mark_loaded(address: str, month: str | None) -> None:
    """Record which decision month the online store holds; None while it is being rebuilt."""
    if month is None:
        _client(address).delete(LOADED_KEY)
    else:
        _client(address).set(LOADED_KEY, month)


def loaded_month(address: str) -> str | None:
    value: Any = _client(address).get(LOADED_KEY)
    return None if value is None else value.decode()


def _request(
    store: FeatureStore, refs: list[str], rows: list[dict[str, Any]]
) -> dict[str, list[Any]]:
    response = store.get_online_features(features=refs, entity_rows=rows, full_feature_names=True)
    result: dict[str, list[Any]] = response.to_dict(include_event_timestamps=True)
    return result


def online_rows(store: FeatureStore, loan_ids: list[int], columns: Sequence[str]) -> pd.DataFrame:
    """Rows of the loans the online store holds, with the month each was loaded for.

    Segment columns are looked up in a second step with the keys of the application.
    """
    refs = [f"{APPLICATION_VIEW}:{name}" for name in _APPLICATION]
    first = _request(store, refs, [{"loan_id": int(i)} for i in loan_ids])
    stamps = pd.Series(first[f"{PRESENCE_COLUMN}__ts"], dtype="int64")
    application = pd.DataFrame({k: v for k, v in first.items() if not k.endswith("__ts")})
    application["feature_month"] = pd.to_datetime(stamps, unit="s", utc=True).dt.strftime("%Y-%m")
    application = application[stamps > 0].reset_index(drop=True)

    segment = [c for c in columns if not c.startswith(f"{APPLICATION_VIEW}__")]
    if segment and not application.empty:
        keys = [
            {
                "loan_id": int(row["loan_id"]),
                **{
                    key: row[f"{APPLICATION_VIEW}__app_{source}"] or ""
                    for source, key in SEGMENTS.items()
                },
            }
            for row in application.to_dict("records")
        ]
        second = _request(store, [c.replace("__", ":", 1) for c in segment], keys)
        for column in segment:
            application[column] = second[column]
    return application.reindex(columns=["loan_id", *columns, "feature_month"])
