"""Point-in-time training frame, with coverage per period and the cost of the join.

    uv run python -m features.training --as-of 2016-01
    uv run python -m features.training --all   # join every application, to measure it

Needs the tables and registry written by features.run.
"""

import argparse
import sys
import time

import pandas as pd

from data.prepare import PROCESSED
from features.reports import peak_memory_mb, write_report
from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store, training_frame


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--as-of", help="training date, YYYY-MM: only labels known by then")
    group.add_argument("--all", action="store_true", help="join every application, no labels")
    options = parser.parse_args(arguments)

    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    outcomes = pd.read_parquet(PROCESSED / "outcomes.parquet")
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})

    started = time.perf_counter()
    if options.all:
        frame = historical_features(store, entity_frame(applications))
        name = "join_all.json"
    else:
        frame = training_frame(store, applications, outcomes, pd.Timestamp(f"{options.as_of}-01"))
        name = f"training_{options.as_of}.json"
    seconds = round(time.perf_counter() - started, 1)

    expected = len(applications) if options.all else None
    if expected is not None and len(frame) != expected:
        raise SystemExit(f"join returned {len(frame)} rows for {expected} applications")
    periods = frame["loan_id"].map(applications.set_index("id")["period"])
    features = [c for c in frame.columns if "__" in c]
    report = {
        "as_of": options.as_of,
        "rows": len(frame),
        "features": len(features),
        "seconds": seconds,
        "peak_memory_mb": peak_memory_mb(),
        "rows_per_period": periods.value_counts().to_dict(),
        "null_share_per_period": {
            period: frame.loc[periods == period, features].isna().mean().round(4).to_dict()
            for period in sorted(periods.unique())
        },
    }
    if not options.all:
        report["bad_rate"] = round(float(frame["is_bad"].astype("float64").mean()), 4)
        frame.to_parquet(PROCESSED / "training_frame.parquet", index=False)
    write_report(name, report)
    print({key: report[key] for key in ("rows", "features", "seconds", "peak_memory_mb")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
