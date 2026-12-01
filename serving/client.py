"""Tiny standard-library client for the local scoring API."""

import json
import time
import urllib.error
import urllib.request
from typing import Any

API_URL = "http://127.0.0.1:8000"


def get(base: str, path: str) -> dict[str, Any]:
    with urllib.request.urlopen(base + path, timeout=30) as response:  # noqa: S310 - local URL
        result: dict[str, Any] = json.load(response)
    return result


def score(base: str, loan_id: int) -> tuple[int, dict[str, Any] | None, float]:
    """(HTTP status, body when 200, seconds). Status 0 means no answer at all."""
    request = urllib.request.Request(  # noqa: S310 - local URL
        base + "/v1/score",
        data=json.dumps({"loan_id": loan_id}).encode(),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            body: dict[str, Any] = json.load(response)
            return response.status, body, time.perf_counter() - started
    except urllib.error.HTTPError as error:
        return error.code, None, time.perf_counter() - started
    except OSError:
        return 0, None, time.perf_counter() - started
