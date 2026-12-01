"""End-to-end check of the running stack, using only the standard library.

Writes one run and one artifact to MLflow, reads both back, and pings Redis.
Run after `docker compose up -d --wait`.
"""

import json
import os
import socket
import time
import urllib.request
from typing import Any

MLFLOW = f"http://127.0.0.1:{os.environ.get('MLFLOW_PORT', '5000')}"
REDIS = ("127.0.0.1", int(os.environ.get("REDIS_PORT", "6379")))
EXPERIMENT = "smoke"


def call(path: str, body: dict[str, Any] | None = None, method: str | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(  # noqa: S310 - constant local http endpoint
        MLFLOW + path, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        payload: bytes = response.read()
    return payload


def experiment_id() -> str:
    api = "/api/2.0/mlflow/experiments"
    found = json.loads(call(f"{api}/search", {"max_results": 100})).get("experiments", [])
    for experiment in found:
        if experiment["name"] == EXPERIMENT:
            return str(experiment["experiment_id"])
    return str(json.loads(call(f"{api}/create", {"name": EXPERIMENT}))["experiment_id"])


def check_mlflow() -> None:
    now = int(time.time() * 1000)
    created = json.loads(
        call("/api/2.0/mlflow/runs/create", {"experiment_id": experiment_id(), "start_time": now})
    )
    run_id = created["run"]["info"]["run_id"]
    call(
        "/api/2.0/mlflow/runs/log-metric",
        {"run_id": run_id, "key": "smoke", "value": 1.0, "timestamp": now},
    )
    stored = json.loads(call(f"/api/2.0/mlflow/runs/get?run_id={run_id}"))
    metrics = {m["key"]: m["value"] for m in stored["run"]["data"]["metrics"]}
    if metrics != {"smoke": 1.0}:
        raise SystemExit(f"mlflow metric round trip failed: {metrics}")

    artifact = f"/api/2.0/mlflow-artifacts/artifacts/smoke/{run_id}.txt"
    call(artifact, {"run_id": run_id}, method="PUT")
    if json.loads(call(artifact)) != {"run_id": run_id}:
        raise SystemExit("mlflow artifact round trip failed")
    call("/api/2.0/mlflow/runs/update", {"run_id": run_id, "status": "FINISHED", "end_time": now})
    print(f"mlflow ok: run {run_id} metric and artifact read back")


def check_redis() -> None:
    with socket.create_connection(REDIS, timeout=10) as connection:
        connection.sendall(b"PING\r\n")
        reply = connection.recv(64)
    if reply != b"+PONG\r\n":
        raise SystemExit(f"redis ping failed: {reply!r}")
    print("redis ok: PONG")


if __name__ == "__main__":
    check_mlflow()
    check_redis()
