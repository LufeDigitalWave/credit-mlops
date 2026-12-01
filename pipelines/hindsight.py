"""What happened afterwards: both versions of a scenario on cohorts neither had used.

    uv run python -m pipelines.hindsight --scenario t2-2017-11

A posteriori: these outcomes did not exist on the scenario date, so this informs
the reader and never changes a decision.
"""

import argparse
import json
import sys
from typing import Any

import pandas as pd

from decision.profit import profit, recorded_decision
from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store
from pipelines.retrain import REPORTS
from training.backtest import backtest_rows
from training.data import read_tables
from training.metrics import bootstrap_auc_gain, summary
from training.registry import connect, load


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--resamples", type=int, default=200)
    options = parser.parse_args(arguments)

    folder = REPORTS / options.scenario
    decision = json.loads((folder / "decision.json").read_text(encoding="utf-8"))
    gate = decision["gate"]
    # Everything after the gate slice: unused by both models and by the decision.
    rows = backtest_rows(read_tables(), pd.Timestamp(f"{gate['gate_last_month']}-01"))
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    frame = historical_features(store, entity_frame(rows)).merge(
        rows[["id", "issue_d", "is_bad"]].rename(columns={"id": "loan_id"}),
        on="loan_id",
        validate="one_to_one",
    )
    labels = frame["is_bad"].to_numpy("int64")
    client = connect()
    report: dict[str, Any] = {
        "scenario": options.scenario,
        "first_month": f"{frame['issue_d'].min():%Y-%m}",
        "last_month": f"{frame['issue_d'].max():%Y-%m}",
        "rows": len(frame),
    }
    scores = {}
    for name in ("champion", "candidate"):
        model = load(client, gate[f"{name}_version"], decision["model"])
        scores[name] = model.score(frame)
        cutoff, money = recorded_decision(model.tags)
        report[name] = {
            "version": model.version,
            "cutoff": cutoff,
            "profit_at_cutoff": profit(labels, scores[name], cutoff, money),
            "profit_approving_all": profit(labels, scores[name], 1.0, money),
            **summary(labels, scores[name]),
        }
    report["candidate_minus_champion_auc"] = vars(
        bootstrap_auc_gain(labels, scores["candidate"], scores["champion"], options.resamples)
    )
    (folder / "hindsight.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
