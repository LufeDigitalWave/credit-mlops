"""Portuguese copies of three recorded charts, for the README.

    uv run python -m scripts.readme_charts      # needs MLflow and data/processed

The reports stay as they are. Every redrawn number is compared with the report
that recorded it, and a difference stops the run.
"""

import json
import math
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from decision.choose import CUTOFFS, choose_cutoff
from decision.profit import Economics, curve
from monitoring.drift import Limits
from training.data import read_tables, training_window
from training.metrics import summary
from training.model import probability
from training.registry import connect, load
from training.split import make_slices

matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUTPUT = Path("reports/images")
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e5e4df"
BLUE, ORANGE, AQUA, RED = "#2a78d6", "#eb6834", "#1baf7a", "#e34948"


def br(value: float, decimals: int) -> str:
    return f"{value:.{decimals}f}".replace(".", ",")


def check(name: str, redrawn: float, recorded: float) -> None:
    if not math.isclose(redrawn, recorded, rel_tol=1e-9, abs_tol=1e-9):
        raise SystemExit(f"{name}: redrawn {redrawn} differs from the report, {recorded}")


def _comma(decimals: int) -> FuncFormatter:
    return FuncFormatter(lambda value, _: br(value, decimals))


def _style(axis: Axes, ylabel: str) -> None:
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(GRID)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(colors=MUTED, length=0, labelsize=9)
    axis.set_ylabel(ylabel, color=MUTED, fontsize=9)


def _save(figure: Figure, title: str, path: Path) -> None:
    figure.suptitle(title, x=0.01, ha="left", color=INK, fontsize=12, fontweight="bold")
    figure.tight_layout()
    figure.savefig(path, dpi=130, facecolor="white")
    plt.close(figure)


def _legend(axis: Axes, **options: Any) -> None:
    axis.legend(frameon=False, fontsize=9, labelcolor=MUTED, **options)


def drift_chart(
    series: list[dict[str, Any]], score_limit: float, feature_limit: float, path: Path
) -> None:
    months = [row["window"] for row in series]
    figure, axes = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True)
    panels = (
        (axes[0], "score_psi", score_limit, "PSI do score"),
        (axes[1], "max_feature_psi", feature_limit, "maior PSI entre as colunas"),
    )
    for axis, key, limit, label in panels:
        axis.plot(months, [row[key] for row in series], color=BLUE, linewidth=2, marker="o", ms=4)
        axis.axhline(limit, color=RED, linewidth=1, linestyle="--")
        axis.annotate(
            f"limite {br(limit, 2)}",
            (0, limit),
            xytext=(0, 4),
            textcoords="offset points",
            color=MUTED,
            fontsize=8,
        )
        axis.set_ylim(bottom=0, top=max(limit, *(row[key] for row in series)) * 1.18)
        axis.yaxis.set_major_formatter(_comma(2))
        _style(axis, label)
    axes[1].set_xticks(range(0, len(months), max(1, len(months) // 12)))
    _save(figure, "Drift por mês de produção, contra a referência do modelo", path)


def profit_chart(table: pd.DataFrame, choice: dict[str, Any], path: Path) -> None:
    figure, axis = plt.subplots(figsize=(9, 5))
    shown = table[table["cutoff"] <= 0.6]
    axis.plot(shown["cutoff"], shown["realized_profit"] / 1e6, color=BLUE, lw=2, label="realizado")
    axis.plot(
        shown["cutoff"],
        shown["expected_profit"] / 1e6,
        color=ORANGE,
        lw=2,
        label="esperado pelo modelo",
    )
    axis.axhline(
        choice["approve_all_profit"] / 1e6, color=MUTED, lw=1, ls=":", label="aprovando todos"
    )
    marks: tuple[tuple[str, str, str], ...] = (
        ("cutoff", "corte escolhido", "-"),
        ("breakeven", "equilíbrio", "--"),
    )
    for key, label, line in marks:
        axis.axvline(choice[key], color=INK, lw=1, ls=line, label=f"{label} {br(choice[key], 3)}")
    axis.xaxis.set_major_formatter(_comma(1))
    axis.set_xlabel("aprova quando a probabilidade de calote é no máximo", color=MUTED, fontsize=9)
    _style(axis, "lucro, US$ milhões")
    _legend(axis, loc="lower right")
    _save(figure, "Lucro por ponto de corte, na fatia que escolheu o corte (2016-01)", path)


def reliability_chart(truth: np.ndarray, curves: dict[str, np.ndarray], path: Path) -> None:
    figure, axis = plt.subplots(figsize=(6.4, 5.2))
    top = 0.0
    colours = (ORANGE, BLUE)
    for colour, (name, scores) in zip(colours, curves.items(), strict=True):
        chunks = np.array_split(np.argsort(scores, kind="stable"), 10)
        predicted = [float(scores[chunk].mean()) for chunk in chunks]
        observed = [float(truth[chunk].mean()) for chunk in chunks]
        axis.plot(predicted, observed, color=colour, lw=2, marker="o", ms=5, label=name)
        top = max(top, *predicted, *observed)
    axis.plot([0, top], [0, top], color=MUTED, lw=1, ls="--", label="calibração perfeita")
    for ticks in (axis.xaxis, axis.yaxis):
        ticks.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0%}"))
    axis.set_xlabel("probabilidade de calote prevista", color=MUTED, fontsize=9)
    _style(axis, "calote observado")
    _legend(axis, loc="upper left")
    _save(figure, "Calibração da regressão logística, por decil", path)


def _read(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    limits = Limits.from_toml()
    series = _read("reports/monitoring/v2/series.json")["series"]
    drift_chart(series, limits.score_psi, limits.feature_psi, OUTPUT / "drift-series.png")

    recorded = _read("reports/decision/decision_2016-01.json")
    champion = recorded["models"]["champion"]
    model = load(connect(), champion["version"])
    frame, _ = training_window(read_tables(), pd.Timestamp("2016-01-01"), 0)
    selection = frame[make_slices(frame["issue_d"]).selection]
    truth = selection["is_bad"].to_numpy("int64")
    calibrated = model.score(selection)
    money = Economics.from_toml()
    choice = choose_cutoff(truth, calibrated, money)
    for key in ("cutoff", "realized_profit", "approve_all_profit", "expected_profit"):
        check(key, choice[key], champion[key])
    profit_chart(curve(truth, calibrated, money, CUTOFFS), choice, OUTPUT / "profit-curve.png")

    uncalibrated = model.model.calibrated_classifiers_[0].estimator
    raw = probability(uncalibrated, selection, model.columns)
    metrics = _read("reports/training/train_2016-01.json")["candidates"]["logistic"]["metrics"]
    check("raw brier", summary(truth, raw)["brier"], metrics["raw"]["brier"])
    check("sigmoid brier", summary(truth, calibrated)["brier"], metrics["sigmoid"]["brier"])
    curves = {"sem calibrar": raw, "calibrado (sigmoide)": calibrated}
    reliability_chart(truth, curves, OUTPUT / "reliability.png")
    print(f"3 charts written to {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
