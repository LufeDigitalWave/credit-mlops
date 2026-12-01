"""Retraining flow: real drift alert, candidate, gate, promotion (ADR-0014).

    uv run python -m pipelines.retrain --as-of 2016-01 --scenario t1-2016-01

Needs the Compose services (Redis, MLflow, Prefect) and the feature tables.
No task is retried automatically: registering and promoting must not repeat.
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from prefect import flow, task
from prefect.logging import get_run_logger

from data.prepare import ROOT
from decision import choose
from decision.profit import profit, recorded_decision
from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store
from monitoring.drift import version_reports
from pipelines.gate import GateConfig, compare
from pipelines.promotion import promote
from training import train
from training.data import read_tables, training_window
from training.golden import verified_golden_ids
from training.registry import (
    CHALLENGER,
    CHAMPION,
    EXPERIMENT,
    MODEL_NAME,
    connect,
    load,
    version_of,
)

REPORTS = ROOT.parent / "reports" / "pipelines"
DEMO_MODEL = "credit-risk-demo"


def alert_allows_retraining(alert: dict[str, Any] | None) -> bool:
    """An alert produced with injected drift never retrains the real model."""
    return bool(alert and alert["alert"] and not alert["injected"])


def read_alert(version: str, month: str) -> dict[str, Any] | None:
    path = version_reports(version) / "alerts" / f"{month}.json"
    if not path.exists():
        return None
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return result


def _save(folder: Path, content: dict[str, Any]) -> dict[str, Any]:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "decision.json").write_text(
        json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return content


@task
def check_alert(model_name: str, as_of: str) -> dict[str, Any] | None:
    version = version_of(connect(), CHAMPION, model_name)
    if version is None:
        raise ValueError(f"no champion for {model_name}")
    return read_alert(version, as_of)


@task
def train_candidate(
    as_of: str, scenario: str, model_name: str, fraction: float, gate_months: int
) -> str:
    report = train.run(
        as_of,
        gate_months=gate_months,
        reports=REPORTS / scenario,
        model_name=model_name,
        experiment=EXPERIMENT if model_name == MODEL_NAME else DEMO_MODEL,
        sample_fraction=fraction,
    )
    winner = report["candidates"][report["winner"]]
    get_run_logger().info(
        "candidate trained: %s, version %s", report["winner"], winner["registry_version"]
    )
    return str(winner["registry_version"])


@task
def record_cutoff(as_of: str, scenario: str, model_name: str, gate_months: int) -> None:
    choose.run(
        as_of,
        aliases=(CHALLENGER,),
        gate_months=gate_months,
        model_name=model_name,
        reports=REPORTS / scenario,
    )


@task
def evaluate_gate(
    as_of: str, model_name: str, candidate: str, config: GateConfig
) -> dict[str, Any]:
    client = connect()
    champion_version = version_of(client, CHAMPION, model_name)
    if champion_version is None:
        raise ValueError(f"no champion for {model_name}")
    tables = read_tables()
    _, gate_rows = training_window(tables, pd.Timestamp(f"{as_of}-01"), config.gate_months)
    labels = gate_rows["is_bad"].to_numpy("int64")
    models = {
        "champion": load(client, champion_version, model_name),
        "candidate": load(client, candidate, model_name),
    }
    scored = {name: model.score(gate_rows) for name, model in models.items()}
    result = compare(labels, scored["champion"], scored["candidate"], config)

    golden = verified_golden_ids(tables.applications, tables.outcomes)
    rows = tables.applications[tables.applications["id"].isin(golden)]
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    golden_scores = models["candidate"].score(historical_features(store, entity_frame(rows)))
    result["golden_scored"] = int(np.isfinite(golden_scores).sum())
    result["checks"]["golden"] = result["golden_scored"] == len(golden)
    result["promote"] = all(result["checks"].values())

    for name, model in models.items():
        cutoff, money = recorded_decision(model.tags)
        result[f"{name}_version"] = model.version
        result[f"{name}_cutoff"] = cutoff
        result[f"{name}_profit_at_cutoff"] = profit(labels, scored[name], cutoff, money)
    outcomes = tables.outcomes.set_index("id").loc[gate_rows["loan_id"]]
    result["gate_labels_known_on_date"] = bool(
        (outcomes["label_available_at"] <= pd.Timestamp(f"{as_of}-01")).all()
    )
    result["gate_first_month"] = f"{gate_rows['issue_d'].min():%Y-%m}"
    result["gate_last_month"] = f"{gate_rows['issue_d'].max():%Y-%m}"
    return result


@task
def promote_candidate(model_name: str, candidate: str, scenario: str) -> None:
    promote(connect(), candidate, model_name, f"won the gate in {scenario}")


@flow(name="retrain-on-drift")
def retrain(
    as_of: str,
    scenario: str,
    model_name: str = MODEL_NAME,
    candidate_fraction: float = 1.0,
) -> dict[str, Any]:
    logger = get_run_logger()
    simulated = model_name != MODEL_NAME
    config = GateConfig.from_toml()
    folder = REPORTS / scenario
    context: dict[str, Any] = {
        "scenario": scenario,
        "as_of": as_of,
        "model": model_name,
        "simulated": simulated,
        "candidate_fraction": candidate_fraction,
    }
    if simulated:
        logger.info("SIMULATED scenario on %s: no drift alert is required", model_name)
    else:
        alert = check_alert(model_name, as_of)
        if not alert_allows_retraining(alert):
            logger.info("no real drift alert for %s: nothing to do", as_of)
            return _save(folder, {**context, "status": "no_alert"})
        context["alert"] = {k: (alert or {})[k] for k in ("score_psi", "drifted_features")}
        logger.info("drift alert for %s: %s", as_of, context["alert"])

    candidate = train_candidate(as_of, scenario, model_name, candidate_fraction, config.gate_months)
    record_cutoff(as_of, scenario, model_name, config.gate_months)
    gate = evaluate_gate(as_of, model_name, candidate, config)
    logger.info(
        "gate on %s to %s (%s rows): champion v%s AUC %.4f, candidate v%s AUC %.4f, "
        "gain %.4f [%.4f, %.4f], checks %s",
        gate["gate_first_month"],
        gate["gate_last_month"],
        gate["rows"],
        gate["champion_version"],
        gate["metrics"]["champion"]["auc"],
        gate["candidate_version"],
        gate["metrics"]["candidate"]["auc"],
        gate["auc_gain"]["point"],
        gate["auc_gain"]["low"],
        gate["auc_gain"]["high"],
        gate["checks"],
    )
    if gate["promote"]:
        promote_candidate(model_name, candidate, scenario)
        logger.info("PROMOTED version %s", candidate)
    else:
        logger.info("REFUSED version %s: the champion stays", candidate)
    status = "promoted" if gate["promote"] else "refused"
    return _save(folder, {**context, "status": status, "gate": gate})


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="simulated date, YYYY-MM")
    parser.add_argument("--scenario", required=True, help="folder name under reports/pipelines")
    parser.add_argument("--model", default=MODEL_NAME, help=f"{DEMO_MODEL} marks it simulated")
    parser.add_argument("--candidate-fraction", type=float, default=1.0)
    options = parser.parse_args(arguments)
    if options.candidate_fraction != 1.0 and options.model == MODEL_NAME:
        raise SystemExit("a candidate on a sample is only allowed in a simulated model")
    folder = REPORTS / options.scenario
    folder.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(folder / "flow.log", mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
    for name in ("prefect.flow_runs", "prefect.task_runs"):
        logging.getLogger(name).addHandler(handler)
    result = retrain(options.as_of, options.scenario, options.model, options.candidate_fraction)
    print(json.dumps({"scenario": result["scenario"], "status": result["status"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
