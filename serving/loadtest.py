"""Simple load test of the running API: latency p50, p95 and p99.

    uv run python -m serving.loadtest

Loan ids come from the batch file of the loaded month. Warm-up requests are not
measured. No latency target is claimed: the numbers describe this machine.
"""

import argparse
import json
import os
import platform
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
import pandas as pd

from serving.batch.score import SCORES, SERVING_REPORTS
from serving.client import API_URL, get, score

WARMUP = 100


def summarise(statuses: list[int], seconds: list[float], elapsed: float) -> dict[str, Any]:
    milliseconds = np.array(seconds) * 1000
    p50, p95, p99 = np.percentile(milliseconds, [50, 95, 99])
    return {
        "requests": len(statuses),
        "errors": sum(status != 200 for status in statuses),
        "p50_ms": round(float(p50), 2),
        "p95_ms": round(float(p95), 2),
        "p99_ms": round(float(p99), 2),
        "max_ms": round(float(milliseconds.max()), 2),
        "requests_per_second": round(len(statuses) / elapsed, 1),
    }


def measure(url: str, ids: list[int], concurrency: int) -> dict[str, Any]:
    started = time.perf_counter()
    with ThreadPoolExecutor(concurrency) as pool:
        results = list(pool.map(lambda loan_id: score(url, loan_id), ids))
    elapsed = time.perf_counter() - started
    return summarise([r[0] for r in results], [r[2] for r in results], elapsed)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=API_URL)
    parser.add_argument("--requests", type=int, default=2000)
    options = parser.parse_args(arguments)

    ready = get(options.url, "/ready")
    path = SCORES / f"model_v{ready['model_version']}" / f"month={ready['feature_month']}.parquet"
    loans = pd.read_parquet(path, columns=["loan_id"])["loan_id"]
    ids = loans.sample(WARMUP + options.requests, replace=True, random_state=42).tolist()
    measure(options.url, ids[:WARMUP], 4)
    report = {
        "model_version": ready["model_version"],
        "month": ready["feature_month"],
        "conditions": {
            "client": "same machine as the containers, new connection per request",
            "api": "one uvicorn process in a container",
            "host": f"{platform.system()} {platform.release()}, {os.cpu_count()} logical CPUs",
            "warmup_requests": WARMUP,
        },
        "concurrency": {
            str(level): measure(options.url, ids[WARMUP:], level) for level in (1, 8, 32)
        },
    }
    SERVING_REPORTS.mkdir(parents=True, exist_ok=True)
    name = f"latency_v{report['model_version']}_{report['month']}.json"
    (SERVING_REPORTS / name).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=2))
    errors = sum(level["errors"] for level in report["concurrency"].values())
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
