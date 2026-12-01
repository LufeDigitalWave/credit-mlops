"""Score the production portfolio from the offline store.

    uv run python -m serving.batch.score                      # every production month
    uv run python -m serving.batch.score --months 2016-01     # one month
    uv run python -m serving.batch.score --golden             # frozen golden sample

Output is deterministic for a model version: no clock inside the files, atomic writes.
"""

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data.evidence import reports_root
from data.prepare import PROCESSED, SplitConfig
from features.run import FEAST, redis_address
from features.store import entity_frame, historical_features, open_store
from serving.core import Decider, load_decider
from training.golden import verified_golden_ids
from training.registry import CHAMPION, connect, version_of

SCORES = PROCESSED / "scores"
GOLDEN_REPORTS = reports_root() / "golden"
SERVING_REPORTS = reports_root() / "serving"
Join = Callable[[pd.DataFrame], pd.DataFrame]


def _write_atomically(target: Path, write: Callable[[Path], object]) -> None:
    temporary = target.with_name(target.name + ".tmp")
    write(temporary)
    os.replace(temporary, target)


def _write_json(target: Path, content: dict[str, Any]) -> None:
    text = json.dumps(content, indent=2) + "\n"
    _write_atomically(target, lambda p: p.write_text(text, encoding="utf-8", newline="\n"))


def _parquet(frame: pd.DataFrame) -> Callable[[Path], object]:
    return lambda path: frame.to_parquet(path, index=False)


def score_portfolio(
    decider: Decider,
    applications: pd.DataFrame,
    join: Join,
    months: list[pd.Timestamp],
    out: Path,
) -> dict[str, Any]:
    rows = applications[applications["issue_d"].isin(months)]
    if rows.empty:
        raise ValueError("no applications in the requested months")
    result = decider.decide(join(entity_frame(rows)))
    if len(result) != len(rows):
        raise ValueError(f"scored {len(result)} of {len(rows)} applications")
    issued = rows.set_index("id")["issue_d"].dt.strftime("%Y-%m")
    result.insert(1, "issue_month", result["loan_id"].map(issued))
    result = result[
        [
            "loan_id",
            "issue_month",
            "probability_of_default",
            "approved",
            "cutoff",
            "model_version",
        ]
    ]
    out.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {}
    for month, group in result.groupby("issue_month"):
        ordered = group.sort_values("loan_id", ignore_index=True)
        _write_atomically(out / f"month={month}.parquet", _parquet(ordered))
        summary[str(month)] = {
            "rows": len(ordered),
            "approval_rate": round(float(ordered["approved"].mean()), 6),
            "mean_probability": round(float(ordered["probability_of_default"].mean()), 6),
        }
    manifest = {
        "model_version": decider.model.version,
        "cutoff": decider.cutoff,
        "months": summary,
    }
    target = out / "manifest.json"
    if target.exists():
        earlier = json.loads(target.read_text(encoding="utf-8"))
        same = all(earlier.get(k) == manifest[k] for k in ("model_version", "cutoff"))
        if same:
            manifest["months"] = dict(sorted({**earlier["months"], **summary}.items()))
    _write_json(target, manifest)
    return manifest


def golden_scores(
    decider: Decider, applications: pd.DataFrame, golden: pd.Series, join: Join
) -> dict[str, Any]:
    """Fingerprint of a version's scores on the frozen sample, for regression checks."""
    rows = applications[applications["id"].isin(golden)]
    result = decider.decide(join(entity_frame(rows))).sort_values("loan_id")
    scores = np.round(result["probability_of_default"].to_numpy(), 10)
    return {
        "model_version": decider.model.version,
        "cutoff": decider.cutoff,
        "rows": len(result),
        "scores_sha256": hashlib.sha256(scores.tobytes()).hexdigest(),
        "mean_probability": round(float(scores.mean()), 6),
        "approval_rate": round(float(result["approved"].mean()), 6),
    }


def month_range(text: str) -> list[pd.Timestamp]:
    first, _, last = text.partition(":")
    return list(pd.date_range(f"{first}-01", f"{last or first}-01", freq="MS"))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--months", help="YYYY-MM or YYYY-MM:YYYY-MM; default: production")
    parser.add_argument("--alias", default=CHAMPION)
    parser.add_argument("--golden", action="store_true", help="score the golden sample")
    options = parser.parse_args(arguments)

    client = connect()
    version = version_of(client, options.alias)
    if version is None:
        raise SystemExit(f"no model with alias {options.alias}: run training.train")
    decider = load_decider(client, version)
    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})

    def join(entities: pd.DataFrame) -> pd.DataFrame:
        return historical_features(store, entities)

    if options.golden:
        outcomes = pd.read_parquet(PROCESSED / "outcomes.parquet")
        golden = verified_golden_ids(applications, outcomes)
        report = golden_scores(decider, applications, golden, join)
        GOLDEN_REPORTS.mkdir(parents=True, exist_ok=True)
        _write_json(GOLDEN_REPORTS / f"scores_v{version}.json", report)
    else:
        start = SplitConfig.from_toml().production_start
        text = options.months or f"{start}:{applications['issue_d'].max():%Y-%m}"
        report = score_portfolio(
            decider, applications, join, month_range(text), SCORES / f"model_v{version}"
        )
        SERVING_REPORTS.mkdir(parents=True, exist_ok=True)
        if options.months is None:
            _write_json(SERVING_REPORTS / f"batch_v{version}.json", report)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
