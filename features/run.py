"""Build the tables, register them, load Redis as of a month and check parity.

uv run python -m features.run --as-of 2016-01
"""

import argparse
import os
import sys
import time
from typing import Any, cast

import pandas as pd
import redis

from data.prepare import PROCESSED
from features.online import mark_loaded
from features.reports import peak_memory_mb, write_report
from features.store import (
    entity_frame,
    materialize,
    online_differences,
    rebuild,
    write_tables,
)

TABLES = PROCESSED / "features"
FEAST = PROCESSED / "feast"


def redis_address() -> str:
    return os.environ.get("FEAST_REDIS", "127.0.0.1:6379")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="decision month, YYYY-MM")
    parser.add_argument("--sample", type=int, default=1000, help="applications checked for parity")
    options = parser.parse_args(arguments)
    as_of = pd.Timestamp(f"{options.as_of}-01")

    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    outcomes = pd.read_parquet(PROCESSED / "outcomes.parquet")
    seconds: dict[str, float] = {}

    def timed(name: str, started: float) -> None:
        seconds[name] = round(time.perf_counter() - started, 1)
        print(f"{name}: {seconds[name]}s", flush=True)

    decided = applications[applications["issue_d"] == as_of]
    if decided.empty:
        raise SystemExit(f"no applications issued in {options.as_of}")

    started = time.perf_counter()
    rows = write_tables(applications, outcomes, applications["issue_d"].max(), TABLES)
    timed("build_tables", started)

    online = {"type": "redis", "connection_string": redis_address()}
    # While the store is being rebuilt it holds no month, and serving says so.
    mark_loaded(redis_address(), None)
    store = rebuild(FEAST, TABLES, online)

    started = time.perf_counter()
    materialize(store, as_of, first_month=applications["issue_d"].min())
    timed("materialize", started)

    sample = decided.sample(min(options.sample, len(decided)), random_state=42)
    entities = entity_frame(sample)

    started = time.perf_counter()
    different = online_differences(store, entities)
    timed("parity_check", started)
    # Serving only ever sees a load that agreed with the offline store.
    if not different:
        mark_loaded(redis_address(), options.as_of)

    host, port = redis_address().rsplit(":", 1)
    client = redis.Redis(host=host, port=int(port))
    memory = cast(dict[str, Any], client.info("memory"))
    report = {
        "as_of": options.as_of,
        "table_rows": rows,
        "applications_decided_that_month": len(decided),
        "applications_checked": len(sample),
        "different_columns": different,
        "redis_keys": client.dbsize(),
        "redis_used_memory_mb": round(memory["used_memory"] / 1024**2, 1),
        "seconds": seconds,
        "peak_memory_mb": peak_memory_mb(),
    }
    write_report("parity.json", report)
    print(report)
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
