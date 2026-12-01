"""Train, calibrate, compare and register the candidates as of a date (ADR-0010).

    uv run python -m training.train --as-of 2016-01

The first training sets the `champion` alias. Later ones only set `challenger`;
replacing the champion belongs to the promotion gate.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
import mlflow
import numpy as np
import pandas as pd

from data.download import LOCK
from data.prepare import ROOT
from training.data import Tables, frame_sha256, git_state, read_tables, training_window
from training.features import columns_for
from training.metrics import bootstrap_auc_gain, summary
from training.model import (
    LIGHTGBM_PARAMS,
    LOGISTIC_PARAMS,
    SEED,
    calibrate,
    fit_lightgbm,
    fit_logistic,
    probability,
)
from training.protocol import ALARM_AUC, adversarial_validation, choose_champion, select_groups
from training.registry import (
    CHALLENGER,
    CHAMPION,
    EXPERIMENT,
    MODEL_NAME,
    connect,
    load,
    log_candidate,
    version_of,
)
from training.split import Slices, make_slices

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPORTS = ROOT.parent / "reports" / "training"
CANDIDATES = {
    "logistic": (fit_logistic, LOGISTIC_PARAMS),
    "lightgbm": (fit_lightgbm, LIGHTGBM_PARAMS),
}
METHODS = ("sigmoid", "isotonic")


def reliability_plot(labels: np.ndarray, curves: dict[str, np.ndarray], path: Path) -> None:
    figure, axis = plt.subplots(figsize=(6, 5))
    top = 0.0
    for name, scores in curves.items():
        chunks = np.array_split(np.argsort(scores, kind="stable"), 10)
        predicted = [float(scores[chunk].mean()) for chunk in chunks]
        observed = [float(labels[chunk].mean()) for chunk in chunks]
        axis.plot(predicted, observed, marker="o", label=name)
        top = max(top, *predicted, *observed)
    axis.plot([0, top], [0, top], linestyle="--", color="gray", label="perfect")
    axis.set_xlabel("predicted probability of default")
    axis.set_ylabel("observed default rate")
    axis.set_title("Reliability on the selection slice (deciles)")
    axis.legend()
    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def train_candidate(
    name: str, frame: pd.DataFrame, slices: Slices, columns: list[str], reports: Path
) -> dict[str, Any]:
    labels = frame["is_bad"]
    fit, parameters = CANDIDATES[name]
    model = fit(
        frame[slices.fit],
        labels[slices.fit],
        frame[slices.early_stop],
        labels[slices.early_stop],
        columns,
    )
    truth = labels[slices.selection].to_numpy("int64")
    raw = probability(model, frame[slices.selection], columns)
    metrics = {"raw": summary(truth, raw)}
    calibrated, scores = {}, {"raw": raw}
    for method in METHODS:
        calibrated[method] = calibrate(
            model, frame[slices.calibration], labels[slices.calibration], columns, method
        )
        scores[method] = probability(calibrated[method], frame[slices.selection], columns)
        metrics[method] = summary(truth, scores[method])
    method = min(METHODS, key=lambda m: metrics[m]["brier"])
    params = dict(parameters)
    if name == "lightgbm":
        params["n_estimators"] = model.named_steps["model"].n_estimators
    plot = reports / f"reliability_{name}.png"
    reliability_plot(truth, {"raw": raw, method: scores[method]}, plot)
    return {
        "model": calibrated[method],
        "calibration": method,
        "metrics": metrics,
        "params": params,
        "raw_scores": raw,
        "scores": scores[method],
        "plot": plot,
    }


def run(
    as_of_text: str,
    tables: Tables | None = None,
    resamples: int = 1000,
    gate_months: int = 0,
    reports: Path = REPORTS,
    model_name: str = MODEL_NAME,
    experiment: str = EXPERIMENT,
    sample_fraction: float = 1.0,
) -> dict[str, Any]:
    """`sample_fraction` below 1 makes a deliberately weak model for simulated scenarios."""
    as_of = pd.Timestamp(f"{as_of_text}-01")
    tables = tables or read_tables()
    frame, _ = training_window(tables, as_of, gate_months)
    if sample_fraction < 1:
        sampled = frame.sample(frac=sample_fraction, random_state=SEED)
        frame = sampled.sort_values("loan_id", ignore_index=True)
    slices = make_slices(frame["issue_d"])
    labels = frame["is_bad"]
    reports.mkdir(parents=True, exist_ok=True)

    chosen, gains = select_groups(frame, labels, slices, resamples)
    columns = columns_for(chosen)
    candidates = {
        name: train_candidate(name, frame, slices, columns, reports) for name in CANDIDATES
    }
    truth = labels[slices.selection].to_numpy("int64")
    # Discrimination is compared before calibration, which would add ties.
    versus = bootstrap_auc_gain(
        truth,
        candidates["lightgbm"]["raw_scores"],
        candidates["logistic"]["raw_scores"],
        resamples,
    )
    winner = choose_champion(versus)
    highest = max(c["metrics"]["raw"]["auc"] for c in candidates.values())
    if highest > ALARM_AUC:
        raise SystemExit(f"selection AUC {highest:.3f} above {ALARM_AUC}: look for leakage first")

    older = slices.fit | slices.early_stop
    both = older | slices.selection
    adversarial = {
        label: adversarial_validation(
            frame[both].reset_index(drop=True),
            columns_for(groups),
            slices.selection[both].reset_index(drop=True),
        )
        for label, groups in (
            ("chosen_features", chosen),
            ("all_groups", ["assumed", "geography", "purpose_trends", "known_bad_rates"]),
        )
    }

    names = ("fit", "early_stop", "calibration", "selection")
    report: dict[str, Any] = {
        "as_of": as_of_text,
        "gate_months": gate_months,
        "sample_fraction": sample_fraction,
        "seed": SEED,
        "source_sha256": json.loads(LOCK.read_text(encoding="utf-8"))["sha256"],
        "frame_sha256": frame_sha256(frame),
        "git": git_state(),
        "rows": len(frame),
        "slices": {
            name: {
                "rows": int(getattr(slices, name).sum()),
                "bad_rate": round(float(labels[getattr(slices, name)].astype(float).mean()), 4),
                "first_month": f"{frame.loc[getattr(slices, name), 'issue_d'].min():%Y-%m}",
                "last_month": f"{frame.loc[getattr(slices, name), 'issue_d'].max():%Y-%m}",
            }
            for name in names
        },
        "group_gains": {group: vars(gain) for group, gain in gains.items()},
        "chosen_groups": chosen,
        "features": columns,
        "lightgbm_minus_logistic_auc": vars(versus),
        "winner": winner,
        "candidates": {
            name: {key: c[key] for key in ("calibration", "metrics", "params")}
            for name, c in candidates.items()
        },
        "adversarial_validation": adversarial,
    }
    register(report, candidates, frame[slices.selection], columns, model_name, experiment)
    path = reports / f"train_{as_of_text}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report


def register(
    report: dict[str, Any],
    candidates: dict[str, dict[str, Any]],
    sample: pd.DataFrame,
    columns: list[str],
    model_name: str = MODEL_NAME,
    experiment: str = EXPERIMENT,
) -> None:
    client = connect()
    mlflow.set_experiment(experiment)
    versions: dict[str, str] = {}
    tags = {
        "as_of": report["as_of"],
        "gate_months": str(report.get("gate_months", 0)),
        "source_sha256": report["source_sha256"],
        "frame_sha256": report["frame_sha256"],
        "git_commit": report["git"]["commit"],
        "git_dirty": report["git"]["dirty"],
    }
    with mlflow.start_run(run_name=f"train-{report['as_of']}", tags=tags):
        mlflow.log_params(
            {"as_of": report["as_of"], "seed": report["seed"], "rows": report["rows"]}
        )
        mlflow.log_dict({"features": columns, "groups": report["chosen_groups"]}, "features.json")
        mlflow.log_dict(report["group_gains"], "group_gains.json")
        mlflow.log_dict(report["slices"], "slices.json")
        mlflow.log_dict(report["adversarial_validation"], "adversarial_validation.json")
        for name, candidate in candidates.items():
            with mlflow.start_run(run_name=name, nested=True, tags=tags) as child:
                mlflow.log_params(candidate["params"])
                mlflow.log_param("calibration", candidate["calibration"])
                for method, metrics in candidate["metrics"].items():
                    prefix = (
                        "selection" if method == candidate["calibration"] else f"selection_{method}"
                    )
                    mlflow.log_metrics({f"{prefix}_{k}": v for k, v in metrics.items()})
                mlflow.log_artifact(str(candidate["plot"]))
                mlflow.log_dict({"features": columns}, "features.json")
                versions[name] = log_candidate(
                    candidate["model"], sample.head(50), columns, model_name
                )
                for key, value in {**tags, "candidate": name, "run_id": child.info.run_id}.items():
                    client.set_model_version_tag(model_name, versions[name], key, value)

    winner = report["winner"]
    other = next(name for name in versions if name != winner)
    first_training = version_of(client, CHAMPION, model_name) is None
    if first_training:
        client.set_registered_model_alias(model_name, CHAMPION, versions[winner])
        client.set_registered_model_alias(model_name, CHALLENGER, versions[other])
    else:
        client.set_registered_model_alias(model_name, CHALLENGER, versions[winner])

    # The registered artifact must score exactly like the model that was measured.
    for name, candidate in candidates.items():
        loaded = load(client, versions[name], model_name)
        difference = np.max(np.abs(loaded.score(sample) - candidate["scores"]))
        report["candidates"][name]["registry_version"] = versions[name]
        report["candidates"][name]["registry_max_score_difference"] = float(difference)
        if difference > 1e-12:
            raise SystemExit(f"{name} version {versions[name]} scores differently after reload")
    report["alias_set"] = CHAMPION if first_training else CHALLENGER


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="training date, YYYY-MM")
    options = parser.parse_args(arguments)
    report = run(options.as_of)
    print(
        json.dumps(
            {
                "slices": report["slices"],
                "group_gains": report["group_gains"],
                "chosen_groups": report["chosen_groups"],
                "lightgbm_minus_logistic_auc": report["lightgbm_minus_logistic_auc"],
                "winner": report["winner"],
                "candidates": {
                    name: {
                        "version": c["registry_version"],
                        "calibration": c["calibration"],
                        **{
                            m: {k: round(v, 4) for k, v in c["metrics"][m].items()}
                            for m in ("raw", c["calibration"])
                        },
                    }
                    for name, c in report["candidates"].items()
                },
                "adversarial_validation": report["adversarial_validation"],
                "alias_set": report["alias_set"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
