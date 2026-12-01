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

from fastapi import FastAPI

from features.run import FEAST, redis_address
from serving.core import ModelProvider, load_decider
from serving.online.app import create_app
from serving.online.features import FeastFeatures
from training.registry import CHAMPION, connect, version_of

REFRESH_SECONDS = float(os.environ.get("MODEL_REFRESH_SECONDS", "30"))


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
