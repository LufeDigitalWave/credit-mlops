"""Choose the cutoff of each registered model and record it on its version (ADR-0011).

uv run python -m decision.choose --as-of 2016-01
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from mlflow import MlflowClient

from data.evidence import reports_root
from decision.profit import Economics, Labels, Scores, best_cutoff, curve
from training.data import read_tables, training_window
from training.registry import CHALLENGER, CHAMPION, MODEL_NAME, connect, load
from training.split import make_slices

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPORTS = reports_root() / "decision"
CUTOFFS = np.round(np.linspace(0.0, 1.0, 1001), 3)
COST_MULTIPLIERS = (0.5, 1.0, 1.5, 2.0, 3.0)
TAIL_ALERT_DISTANCE = 0.05


def choose_cutoff(bad: Labels, scores: Scores, economics: Economics) -> dict[str, Any]:
    table = curve(bad, scores, economics, CUTOFFS)
    cutoff = best_cutoff(table)
    chosen = table[table["cutoff"] == cutoff].iloc[0]
    everyone = table[table["cutoff"] == 1.0].iloc[0]
    distance = round(abs(cutoff - economics.breakeven), 4)
    sensitivity = []
    for multiplier in COST_MULTIPLIERS:
        other = Economics(economics.gain_per_good, economics.cost_per_bad * multiplier)
        alternative = curve(bad, scores, other, CUTOFFS)
        best = best_cutoff(alternative)
        row = alternative[alternative["cutoff"] == best].iloc[0]
        sensitivity.append(
            {
                "cost_multiplier": multiplier,
                "breakeven": round(other.breakeven, 4),
                "cutoff": best,
                "approval_rate": float(row["approval_rate"]),
                "gain_over_approve_all": float(
                    row["realized_profit"]
                    - alternative.loc[alternative["cutoff"] == 1.0, "realized_profit"].iloc[0]
                ),
            }
        )
    return {
        "cutoff": cutoff,
        "breakeven": round(economics.breakeven, 4),
        "distance_to_breakeven": distance,
        "tail_alert": bool(distance > TAIL_ALERT_DISTANCE),
        "rows": len(scores),
        "approval_rate": float(chosen["approval_rate"]),
        "realized_profit": float(chosen["realized_profit"]),
        "expected_profit": float(chosen["expected_profit"]),
        "approve_all_profit": float(everyone["realized_profit"]),
        "sensitivity": sensitivity,
    }


def profit_chart(table: pd.DataFrame, choice: dict[str, Any], title: str, path: Path) -> None:
    figure, axis = plt.subplots(figsize=(8, 5))
    # Past this point nothing changes: every score is already approved.
    shown = table[table["cutoff"] <= 0.6]
    axis.plot(shown["cutoff"], shown["realized_profit"] / 1e6, label="realised (labels)")
    axis.plot(
        shown["cutoff"], shown["expected_profit"] / 1e6, linestyle=":", label="expected (model)"
    )
    axis.axvline(choice["cutoff"], color="black", label=f"chosen cutoff {choice['cutoff']:.3f}")
    axis.axvline(
        choice["breakeven"],
        color="gray",
        linestyle="--",
        label=f"breakeven {choice['breakeven']:.3f}",
    )
    axis.axhline(
        choice["approve_all_profit"] / 1e6, color="tab:red", linewidth=0.8, label="approve all"
    )
    axis.set_xlabel("approve when probability of default <= cutoff")
    axis.set_ylabel("profit, US$ million")
    axis.set_title(title)
    axis.legend(loc="lower right")
    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def record(
    client: MlflowClient,
    version: str,
    choice: dict[str, Any],
    money: Economics,
    as_of: str,
    model_name: str = MODEL_NAME,
    overwrite: bool = False,
) -> None:
    """The cutoff belongs to the model version, so promotion carries it along."""
    tags = {
        "decision_cutoff": str(choice["cutoff"]),
        "decision_gain_per_good": str(money.gain_per_good),
        "decision_cost_per_bad": str(money.cost_per_bad),
        "decision_as_of": as_of,
    }
    current = client.get_model_version(model_name, version).tags
    changed = [key for key, value in tags.items() if current.get(key, value) != value]
    if changed and not overwrite:
        # A served version must not change its behaviour without someone asking for it.
        raise ValueError(
            f"version {version} already has a different decision ({', '.join(changed)}); "
            "pass --overwrite to replace it"
        )
    for key, value in tags.items():
        client.set_model_version_tag(model_name, version, key, value)


def run(
    as_of: str,
    aliases: tuple[str, ...] = (CHAMPION, CHALLENGER),
    overwrite: bool = False,
    gate_months: int = 0,
    model_name: str = MODEL_NAME,
    reports: Path = REPORTS,
) -> dict[str, Any]:
    money = Economics.from_toml()
    tables = read_tables()
    frame, _ = training_window(tables, pd.Timestamp(f"{as_of}-01"), gate_months)
    selection = frame[make_slices(frame["issue_d"]).selection]
    bad = selection["is_bad"].to_numpy("int64")
    client = connect()
    reports.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "as_of": as_of,
        "gain_per_good": money.gain_per_good,
        "cost_per_bad": money.cost_per_bad,
        "models": {},
    }
    path = reports / f"decision_{as_of}.json"
    recorded = json.loads(path.read_text(encoding="utf-8"))["models"] if path.exists() else {}
    models = {alias: load(client, alias, model_name) for alias in aliases}
    # Check every alias first: a refused run must not leave tags half written.
    for alias, model in models.items():
        earlier = recorded.get(alias, {}).get("version", model.version)
        if earlier != model.version and not overwrite:
            raise SystemExit(
                f"{path} records version {earlier} as {alias}, not {model.version}: left untouched"
            )
    for alias, model in models.items():
        scores = model.score(selection)
        choice = choose_cutoff(bad, scores, money)
        record(client, model.version, choice, money, as_of, model_name, overwrite)
        chart = reports / f"profit_curve_{as_of}_{alias}.png"
        profit_chart(
            curve(bad, scores, money, CUTOFFS),
            choice,
            f"{alias} (version {model.version}), selection slice of {as_of}",
            chart,
        )
        report["models"][alias] = {"version": model.version, **choice}
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="YYYY-MM")
    parser.add_argument("--overwrite", action="store_true", help="replace recorded decisions")
    options = parser.parse_args(arguments)
    print(json.dumps(run(options.as_of, overwrite=options.overwrite), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
