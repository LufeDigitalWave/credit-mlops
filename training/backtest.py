"""Hindsight backtest of the two registered candidates on the gap cohorts.

    uv run python -m training.backtest --as-of 2016-01

These labels did not exist on `as_of`. The result informs the reader; it never
chooses a model or a feature (ADR-0010). It is run once per pair of versions.
"""

import argparse
import json
import sys
from typing import Any

import mlflow
import pandas as pd

from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store
from training.data import Tables, read_tables
from training.golden import verified_golden_ids
from training.metrics import bootstrap_auc_gain, summary
from training.registry import CHALLENGER, CHAMPION, EXPERIMENT, LoadedModel, connect, load
from training.train import REPORTS


def backtest_rows(tables: Tables, after: pd.Timestamp) -> pd.DataFrame:
    """Applications issued after the training window whose outcome is known today."""
    golden = verified_golden_ids(tables.applications, tables.outcomes)
    labels = tables.outcomes.loc[tables.outcomes["is_bad"].notna(), ["id", "is_bad"]]
    rows = tables.applications[tables.applications["issue_d"] > after].merge(labels, on="id")
    return rows[~rows["id"].isin(golden)]


def measure(models: dict[str, LoadedModel], frame: pd.DataFrame, resamples: int) -> dict[str, Any]:
    truth = frame["is_bad"].to_numpy("int64")
    scores = {name: model.score(frame) for name, model in models.items()}
    result: dict[str, Any] = {name: summary(truth, value) for name, value in scores.items()}
    gain = bootstrap_auc_gain(truth, scores[CHALLENGER], scores[CHAMPION], resamples)
    result["challenger_minus_champion_auc"] = vars(gain)
    return result


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="training date of the models, YYYY-MM")
    parser.add_argument("--resamples", type=int, default=200)
    options = parser.parse_args(arguments)

    client = connect()
    models = {alias: load(client, alias) for alias in (CHAMPION, CHALLENGER)}
    versions = {alias: model.version for alias, model in models.items()}
    path = REPORTS / f"backtest_{options.as_of}.json"
    if path.exists():
        recorded = json.loads(path.read_text(encoding="utf-8"))["versions"]
        if recorded != versions:
            raise SystemExit(f"{path} records versions {recorded}, not {versions}: left untouched")
        print(f"backtest already recorded for versions {versions}: {path}")
        return 0

    training = json.loads((REPORTS / f"train_{options.as_of}.json").read_text(encoding="utf-8"))
    last_known = pd.Timestamp(f"{training['slices']['selection']['last_month']}-01")
    tables = read_tables()
    rows = backtest_rows(tables, last_known)
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    features = historical_features(store, entity_frame(rows))
    frame = features.merge(
        rows[["id", "issue_d", "is_bad"]].rename(columns={"id": "loan_id"}),
        on="loan_id",
        validate="one_to_one",
    )

    report: dict[str, Any] = {
        "as_of": options.as_of,
        "versions": versions,
        "candidates": {alias: model.tags.get("candidate") for alias, model in models.items()},
        "first_month": f"{frame['issue_d'].min():%Y-%m}",
        "last_month": f"{frame['issue_d'].max():%Y-%m}",
        "overall": measure(models, frame, options.resamples),
        "by_year": {
            str(year): measure(models, group, options.resamples)
            for year, group in frame.groupby(frame["issue_d"].dt.year)
        },
    }
    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"backtest-{options.as_of}"):
        mlflow.log_params(
            {"as_of": options.as_of, **{f"{a}_version": v for a, v in versions.items()}}
        )
        for alias in models:
            mlflow.log_metrics(
                {f"{alias}_backtest_{k}": v for k, v in report["overall"][alias].items()}
            )
        mlflow.log_dict(report, "backtest.json")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
