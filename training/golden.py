"""Frozen golden sample of real applications.

Never used to fit, calibrate or choose anything. The manifest in git pins which
loans are in it and their values; the rows themselves are rebuilt locally.

    uv run python -m training.golden            # verify against the manifest
    uv run python -m training.golden --write    # create it (once)
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data.download import LOCK
from data.prepare import PROCESSED, ROOT

MANIFEST = ROOT.parent / "reports" / "golden" / "manifest.json"
SEED = 42
PER_SLICE = 500
SLICES = {
    "selection": ("2012-05-01", "2012-08-01"),
    "backtest": ("2012-09-01", "2015-10-01"),
}


class GoldenMismatch(RuntimeError):
    """The golden sample no longer matches its manifest."""


def golden_sample(
    applications: pd.DataFrame, outcomes: pd.DataFrame, per_slice: int = PER_SLICE
) -> pd.DataFrame:
    labelled = applications[["id", "issue_d"]].merge(outcomes[["id", "is_bad"]], on="id")
    labelled = labelled[labelled["is_bad"].notna()]
    parts = []
    for name, (first, last) in SLICES.items():
        pool = np.sort(labelled.loc[labelled["issue_d"].between(first, last), "id"].to_numpy())
        chosen = np.random.default_rng(SEED).choice(pool, per_slice, replace=False)
        parts.append(pd.DataFrame({"id": chosen, "slice": name}))
    return pd.concat(parts).sort_values("id", ignore_index=True)


def build_manifest(
    applications: pd.DataFrame,
    outcomes: pd.DataFrame,
    source_sha256: str,
    per_slice: int = PER_SLICE,
) -> dict[str, Any]:
    ids = golden_sample(applications, outcomes, per_slice)["id"]
    rows = applications[applications["id"].isin(ids)].merge(outcomes[["id", "is_bad"]], on="id")
    content = rows.sort_values("id").to_csv(index=False, float_format="%.10g", lineterminator="\n")
    return {
        "seed": SEED,
        "per_slice": per_slice,
        "source_sha256": source_sha256,
        "ids_sha256": hashlib.sha256(",".join(map(str, ids)).encode()).hexdigest(),
        "rows_sha256": hashlib.sha256(content.encode()).hexdigest(),
    }


def verify(
    manifest: dict[str, Any],
    applications: pd.DataFrame,
    outcomes: pd.DataFrame,
    source_sha256: str,
) -> None:
    current = build_manifest(applications, outcomes, source_sha256, manifest["per_slice"])
    changed = sorted(key for key, value in current.items() if manifest.get(key) != value)
    if changed:
        raise GoldenMismatch(f"golden sample changed: {', '.join(changed)}")


def verified_golden_ids(
    applications: pd.DataFrame, outcomes: pd.DataFrame, manifest: Path = MANIFEST
) -> pd.Series:
    """Ids to keep out of every training window; fails if the sample drifted."""
    recorded = json.loads(manifest.read_text(encoding="utf-8"))
    source = json.loads(LOCK.read_text(encoding="utf-8"))["sha256"]
    verify(recorded, applications, outcomes, source)
    return golden_sample(applications, outcomes, recorded["per_slice"])["id"]


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="create the manifest")
    options = parser.parse_args(arguments)
    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    outcomes = pd.read_parquet(PROCESSED / "outcomes.parquet")
    if options.write:
        if MANIFEST.exists():
            raise SystemExit("manifest already exists; a golden set is not rewritten in place")
        source = json.loads(LOCK.read_text(encoding="utf-8"))["sha256"]
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(build_manifest(applications, outcomes, source), indent=2) + "\n"
        MANIFEST.write_text(content, encoding="utf-8", newline="\n")
    ids = verified_golden_ids(applications, outcomes)
    print(f"golden sample ok: {len(ids)} loans")
    return 0


if __name__ == "__main__":
    sys.exit(main())
