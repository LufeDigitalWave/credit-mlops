"""The online store as the API reads it."""

import threading
from pathlib import Path

import pandas as pd
from feast import FeatureStore

from features.online import loaded_month, online_rows
from features.store import open_store


class FeastFeatures:
    def __init__(self, registry: Path, work: Path, address: str) -> None:
        self._registry = registry
        self._work = work
        self._address = address
        self._store: FeatureStore | None = None
        self._warm = False
        self._first_use = threading.Lock()

    def loaded_month(self) -> str | None:
        return loaded_month(self._address)

    def _open(self) -> FeatureStore:
        if self._store is None:
            if not self._registry.exists():
                raise FileNotFoundError("feature registry not found: run features.run")
            self._store = open_store(
                self._work,
                {"type": "redis", "connection_string": self._address},
                registry=self._registry,
            )
        return self._store

    def fetch(self, loan_ids: list[int], columns: list[str]) -> pd.DataFrame:
        if not self._warm:
            # Feast builds its provider, registry cache and Redis client on first use,
            # which is not safe from several threads: let one request do it alone.
            with self._first_use:
                rows = online_rows(self._open(), loan_ids, columns)
                self._warm = True
                return rows
        return online_rows(self._open(), loan_ids, columns)
