"""PSI drift of what the champion sees, against its own reference period (ADR-0013).

    uv run python -m monitoring.drift --control            # same population: no alert
    uv run python -m monitoring.drift --control --inject   # injected drift: alert
    uv run python -m monitoring.drift                      # every production month
    uv run python -m monitoring.drift --months 2016-06 --inject

Writes, per model version, one deterministic JSON per window, the Evidently HTML
report and a structured log line. Nothing is sent anywhere.
"""

import argparse
import json
import logging
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

from data.evidence import reports_root
from data.prepare import SplitConfig
from features.build import application_features
from features.run import FEAST, redis_address
from features.store import APPLICATION_VIEW, entity_frame, historical_features, open_store
from monitoring.inject import inject
from serving.batch.score import month_range
from serving.core import Decider, load_decider
from training.data import Tables, read_tables, training_window
from training.features import CATEGORICAL, model_input
from training.registry import CHAMPION, connect, version_of
from training.split import make_slices

matplotlib.use("Agg")
import matplotlib.pyplot as plt

logger = logging.getLogger("monitoring")
SCORE = "score"
MISSING_SUFFIX = "__is_missing"
SEED = 42
CONFIG = Path(__file__).resolve().parent / "drift.toml"
REPORTS = reports_root() / "monitoring"


def version_reports(version: str) -> Path:
    """One folder per model version: a new champion never overwrites older evidence."""
    return REPORTS / f"v{version}"


@dataclass(frozen=True)
class Limits:
    feature_psi: float
    score_psi: float
    min_drifted_features: int

    @classmethod
    def from_toml(cls, path: Path = CONFIG) -> "Limits":
        return cls(**tomllib.loads(path.read_text(encoding="utf-8")))


def add_missing_indicators(
    reference: pd.DataFrame, current: pd.DataFrame, numeric: Sequence[str]
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Evidently drops nulls before PSI, so absence becomes a column of its own."""
    added = [c for c in numeric if reference[c].isna().any() or current[c].isna().any()]

    def extended(frame: pd.DataFrame) -> pd.DataFrame:
        flags = {f"{c}{MISSING_SUFFIX}": np.where(frame[c].isna(), "yes", "no") for c in added}
        return frame.assign(**flags)

    return extended(reference), extended(current), [f"{c}{MISSING_SUFFIX}" for c in added]


def measure(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    categorical: Sequence[str],
    limits: Limits,
) -> tuple[dict[str, float], Any]:
    """PSI per column as computed by Evidently, and the report that produced it."""
    numeric = [c for c in reference.columns if c not in categorical]
    reference, current, flags = add_missing_indicators(reference, current, numeric)
    # A column with no value at all on one side is only describable by its indicator.
    numeric = [c for c in numeric if reference[c].notna().any() and current[c].notna().any()]
    categories = [*categorical, *flags]
    columns = [*numeric, *categories]
    thresholds = {c: limits.feature_psi for c in columns}
    thresholds[SCORE] = limits.score_psi
    definition = DataDefinition(numerical_columns=numeric, categorical_columns=categories)
    # The report's own "dataset drift" verdict follows the same rule as the alert.
    share = limits.min_drifted_features / len(columns)
    preset = DataDriftPreset(method="psi", per_column_threshold=thresholds, drift_share=share)
    report = Report([preset])
    snapshot = report.run(
        Dataset.from_pandas(current[columns], data_definition=definition),
        Dataset.from_pandas(reference[columns], data_definition=definition),
    )
    psi = {
        metric["config"]["column"]: float(metric["value"])
        for metric in snapshot.dict()["metrics"]
        if metric["config"]["type"].endswith("ValueDrift")
    }
    return psi, snapshot


def evaluate(psi: dict[str, float], limits: Limits) -> dict[str, Any]:
    if SCORE not in psi:
        raise ValueError("the score PSI is required")
    features = {name: value for name, value in psi.items() if name != SCORE}
    drifted = sorted(n for n, value in features.items() if value >= limits.feature_psi)
    return {
        "alert": bool(
            psi[SCORE] >= limits.score_psi or len(drifted) >= limits.min_drifted_features
        ),
        "score_psi": round(psi[SCORE], 6),
        "drifted_features": drifted,
        "feature_psi": {name: round(features[name], 6) for name in sorted(features)},
        "limits": asdict(limits),
    }


@dataclass(frozen=True)
class Monitor:
    decider: Decider
    tables: Tables
    limits: Limits
    reference: pd.DataFrame
    reference_ids: pd.Series
    reference_features: pd.DataFrame

    def seen_by_model(self, features: pd.DataFrame) -> pd.DataFrame:
        """The model's inputs, shaped as it receives them, plus its score."""
        inputs = model_input(features, self.decider.model.columns)
        return inputs.assign(**{SCORE: self.decider.model.score(features)})

    def injected(self, features: pd.DataFrame) -> pd.DataFrame:
        """Same rows with drift injected into the raw application data."""
        raw = self.tables.applications
        rows = raw[raw["id"].isin(features["loan_id"])]
        rebuilt = application_features(inject(rows, SEED)).set_index("loan_id")
        result = features.set_index("loan_id")
        for column in rebuilt.columns.drop("event_timestamp"):
            name = f"{APPLICATION_VIEW}__{column}"
            if name in result.columns:
                result[name] = rebuilt.loc[result.index, column]
        return result.reset_index()

    def check(
        self, name: str, reference: pd.DataFrame, current: pd.DataFrame, injected: bool
    ) -> dict[str, Any]:
        categorical = [c for c in self.decider.model.columns if c in CATEGORICAL]
        psi, snapshot = measure(reference, current, categorical, self.limits)
        result = {
            "window": name,
            "injected": injected,
            "model_version": self.decider.model.version,
            "reference_rows": len(reference),
            "current_rows": len(current),
            **evaluate(psi, self.limits),
        }
        reports = version_reports(self.decider.model.version)
        (reports / "alerts").mkdir(parents=True, exist_ok=True)
        (reports / "html").mkdir(parents=True, exist_ok=True)
        stem = f"{name}_injected" if injected else name
        (reports / "alerts" / f"{stem}.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        snapshot.save_html(str(reports / "html" / f"{stem}.html"))
        logger.log(
            logging.WARNING if result["alert"] else logging.INFO,
            json.dumps(
                {
                    "event": "drift_alert" if result["alert"] else "drift_ok",
                    **{k: result[k] for k in ("window", "injected", "model_version")},
                    "score_psi": result["score_psi"],
                    "drifted_features": result["drifted_features"],
                }
            ),
        )
        return result


def build_monitor() -> tuple[Monitor, Any]:
    client = connect()
    version = version_of(client, CHAMPION)
    if version is None:
        raise SystemExit("no champion: run training.train and decision.choose")
    decider = load_decider(client, version)
    # The reference belongs to the version, like its cutoff, and so does its window.
    as_of = pd.Timestamp(f"{decider.model.tags['as_of']}-01")
    tables = read_tables()
    frame, _ = training_window(tables, as_of, int(decider.model.tags.get("gate_months", 0)))
    slices = make_slices(frame["issue_d"])
    reference = frame[slices.calibration | slices.selection].reset_index(drop=True)
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    inputs = model_input(reference, decider.model.columns)
    monitor = Monitor(
        decider=decider,
        tables=tables,
        limits=Limits.from_toml(),
        reference=inputs.assign(**{SCORE: decider.model.score(reference)}),
        reference_ids=reference["loan_id"],
        reference_features=reference,
    )
    return monitor, store


def control(monitor: Monitor, injected: bool) -> dict[str, Any]:
    """Half of the reference against the other half: drift-free by construction."""
    order = np.random.default_rng(SEED).permutation(len(monitor.reference))
    first, second = np.array_split(order, 2)
    current = monitor.reference_features.iloc[np.sort(second)]
    if injected:
        current = monitor.injected(current)
    return monitor.check(
        "control",
        monitor.reference.iloc[np.sort(first)],
        monitor.seen_by_model(current),
        injected,
    )


def windows(
    monitor: Monitor, store: Any, months: list[pd.Timestamp], injected: bool
) -> list[dict[str, Any]]:
    applications = monitor.tables.applications
    rows = applications[applications["issue_d"].isin(months)]
    if rows.empty:
        raise SystemExit("no applications in the requested months")
    features = historical_features(store, entity_frame(rows))
    issued = features["loan_id"].map(rows.set_index("id")["issue_d"])
    results = []
    for month, group in features.groupby(issued):
        current = monitor.injected(group) if injected else group
        results.append(
            monitor.check(
                f"{month:%Y-%m}", monitor.reference, monitor.seen_by_model(current), injected
            )
        )
    return results


def series_name(requested: str | None, windows_measured: list[str]) -> str:
    """Only the full production run writes the series the documents cite."""
    if requested is None:
        return "series"
    return f"series_{windows_measured[0]}_{windows_measured[-1]}"


def series_chart(results: list[dict[str, Any]], limits: Limits, path: Path) -> None:
    labels = [r["window"] for r in results]
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    top.plot(labels, [r["score_psi"] for r in results], marker="o")
    top.axhline(limits.score_psi, color="tab:red", linestyle="--", label="limit")
    top.set_ylabel("PSI of the score")
    top.set_title("Drift by production month, against the reference of the champion")
    top.legend()
    bottom.plot(labels, [max(r["feature_psi"].values()) for r in results], marker="o")
    bottom.axhline(limits.feature_psi, color="tab:red", linestyle="--", label="limit")
    bottom.set_ylabel("highest feature PSI")
    bottom.tick_params(axis="x", rotation=90)
    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", action="store_true", help="reference half against half")
    parser.add_argument("--months", help="YYYY-MM or YYYY-MM:YYYY-MM; default: production")
    parser.add_argument("--inject", action="store_true", help="inject drift (demonstration)")
    options = parser.parse_args(arguments)
    logging.basicConfig(stream=sys.stdout, level=logging.WARNING, format="%(message)s")
    logger.setLevel(logging.INFO)

    monitor, store = build_monitor()
    if options.control:
        control(monitor, options.inject)
        return 0
    start = SplitConfig.from_toml().production_start
    last = f"{monitor.tables.applications['issue_d'].max():%Y-%m}"
    results = windows(
        monitor, store, month_range(options.months or f"{start}:{last}"), options.inject
    )
    if len(results) > 1 and not options.inject:
        summary = {
            "model_version": monitor.decider.model.version,
            "months": len(results),
            "months_with_alert": sum(r["alert"] for r in results),
            "first_alert": next((r["window"] for r in results if r["alert"]), None),
            "series": [
                {
                    "window": r["window"],
                    "rows": r["current_rows"],
                    "score_psi": r["score_psi"],
                    "max_feature_psi": max(r["feature_psi"].values()),
                    "drifted_features": r["drifted_features"],
                    "alert": r["alert"],
                }
                for r in results
            ],
        }
        reports = version_reports(monitor.decider.model.version)
        name = series_name(options.months, [r["window"] for r in results])
        (reports / f"{name}.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        series_chart(results, monitor.limits, reports / f"psi_{name}.png")
        print(json.dumps({k: v for k, v in summary.items() if k != "series"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
