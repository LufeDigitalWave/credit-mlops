"""The first requests after a start arrive together and must not race Feast's setup."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from serving.online import features as module


class _Setup:
    """Like Feast: building state on first use breaks if two threads do it at once."""

    def __init__(self) -> None:
        self.opened = 0
        self.ready = False
        self.building = threading.Lock()

    def open_store(self, *args: Any, **kwargs: Any) -> object:
        self.opened += 1
        return object()

    def online_rows(self, store: object, loan_ids: list[int], columns: list[str]) -> pd.DataFrame:
        if not self.ready:
            if not self.building.acquire(blocking=False):
                raise TypeError("setup raced")
            time.sleep(0.05)
            self.ready = True
            self.building.release()
        return pd.DataFrame({"loan_id": loan_ids})


def reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, setup: _Setup) -> module.FeastFeatures:
    registry = tmp_path / "registry.db"
    registry.write_bytes(b"")
    monkeypatch.setattr(module, "open_store", setup.open_store)
    monkeypatch.setattr(module, "online_rows", setup.online_rows)
    return module.FeastFeatures(registry, tmp_path, "127.0.0.1:1")


def test_concurrent_first_requests_all_succeed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _Setup()
    features = reader(tmp_path, monkeypatch, setup)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda i: features.fetch([i], []), range(32)))

    assert len(results) == 32
    assert setup.opened == 1


def test_a_failed_first_request_is_retried_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features = reader(tmp_path, monkeypatch, _Setup())
    (tmp_path / "registry.db").unlink()
    with pytest.raises(FileNotFoundError):
        features.fetch([1], [])

    (tmp_path / "registry.db").write_bytes(b"")

    assert features.fetch([1], [])["loan_id"].tolist() == [1]
