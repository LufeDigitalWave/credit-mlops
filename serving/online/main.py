"""Process entry point: real registry and online store, configured by environment.

uvicorn serving.online.main:app
"""

import logging
import os
import sys
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from feast import FeatureStore

from features.online import loaded_month, online_rows
from features.run import FEAST, redis_address
from features.store import open_store
from serving.core import ModelProvider, load_decider
from serving.online.app import create_app
from training.registry import CHAMPION, connect, version_of

REFRESH_SECONDS = float(os.environ.get("MODEL_REFRESH_SECONDS", "30"))


class FeastFeatures:
    def __init__(self, registry: Path, work: Path, address: str) -> None:
        self._registry = registry
        self._work = work
        self._address = address
        self._store: FeatureStore | None = None

    def loaded_month(self) -> str | None:
        return loaded_month(self._address)

    def fetch(self, loan_ids: list[int], columns: list[str]) -> pd.DataFrame:
        if self._store is None:
            if not self._registry.exists():
                raise FileNotFoundError("feature registry not found: run features.run")
            self._store = open_store(
                self._work,
                {"type": "redis", "connection_string": self._address},
                registry=self._registry,
            )
        return online_rows(self._store, loan_ids, columns)


def build_app() -> FastAPI:
    logging.basicConfig(stream=sys.stdout, level=logging.WARNING, format="%(message)s")
    logging.getLogger("serving").setLevel(logging.INFO)
    client = connect()
    provider = ModelProvider(
        lambda: version_of(client, CHAMPION), lambda version: load_decider(client, version)
    )
    features = FeastFeatures(
        Path(os.environ.get("FEAST_REGISTRY", str(FEAST / "registry.db"))),
        Path(os.environ.get("FEAST_WORKDIR", str(FEAST / "serving"))),
        redis_address(),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        stop = threading.Event()
        thread = threading.Thread(
            target=provider.refresh_forever, args=(REFRESH_SECONDS, stop), daemon=True
        )
        thread.start()
        try:
            yield
        finally:
            stop.set()

    return create_app(provider, features, lifespan)


app = build_app()
