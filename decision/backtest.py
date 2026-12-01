"""Profit of the recorded cutoff on the gap cohorts, against approving everybody.

    uv run python -m decision.backtest --as-of 2016-01

A posteriori: these outcomes did not exist when the cutoff was chosen.
"""

import argparse
import json
import sys

import pandas as pd

from decision.choose import REPORTS
from decision.profit import Economics, approve, profit
from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store
from training.backtest import backtest_rows
from training.data import read_tables
from training.registry import CHAMPION, connect, load


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="YYYY-MM of the recorded cutoff")
    options = parser.parse_args(arguments)

    decision = json.loads((REPORTS / f"decision_{options.as_of}.json").read_text(encoding="utf-8"))
    version = decision["models"][CHAMPION]["version"]
    model = load(connect(), version)
    cutoff = float(model.tags["decision_cutoff"])
    money = Economics(
        float(model.tags["decision_gain_per_good"]), float(model.tags["decision_cost_per_bad"])
    )
    training = json.loads(
        (REPORTS.parent / "training" / f"train_{options.as_of}.json").read_text(encoding="utf-8")
    )
    after = pd.Timestamp(f"{training['slices']['selection']['last_month']}-01")
    rows = backtest_rows(read_tables(), after)
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    frame = historical_features(store, entity_frame(rows)).merge(
        rows[["id", "is_bad"]].rename(columns={"id": "loan_id"}),
        on="loan_id",
        validate="one_to_one",
    )
    scores = model.score(frame)
    bad = frame["is_bad"].to_numpy("int64")
    chosen = profit(bad, scores, cutoff, money)
    everyone = profit(bad, scores, 1.0, money)
    report = {
        "as_of": options.as_of,
        "version": version,
        "cutoff": cutoff,
        "rows": len(frame),
        "approval_rate": float(approve(scores, cutoff).mean()),
        "profit_at_cutoff": chosen,
        "profit_approving_all": everyone,
        "difference": chosen - everyone,
        "difference_per_application": (chosen - everyone) / len(frame),
        "bad_rate_all": float(bad.mean()),
        "bad_rate_approved": float(bad[approve(scores, cutoff)].mean()),
    }
    path = REPORTS / f"backtest_{options.as_of}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
