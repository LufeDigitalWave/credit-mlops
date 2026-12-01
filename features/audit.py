"""Leakage audit on the real data.

1. Runs the invariance detector on every real feature view at several decision months.
2. Compares the tables the store serves with a rebuild from what was known.
3. Runs the deliberately leaky builders on the same data: they must be caught.
4. Screens raw columns by univariate AUC. The detector cannot see leakage already
   inside a source column, and a value refreshed after the loan shows an AUC far
   above anything known at application time.

Exit code 1 if a real feature leaked or a trap went undetected.
"""

import json
import sys

import pandas as pd

from data.download import TARGET
from data.prepare import PROCESSED
from features.build import (
    APPLICATION_NUMERIC,
    SEGMENTS,
    application_features,
    segment_features,
)
from features.leakage import Builder, leaked_columns, served_table_differences
from features.reports import write_report
from features.run import TABLES
from features.store import APPLICATION_VIEW, SEGMENT_VIEWS
from features.traps import TRAPS

CUTOFFS = ("2011-01", "2012-06", "2014-01", "2016-01")
POST_ORIGINATION_CONTRAST = "last_fico_range_high"


def univariate_auc(values: pd.Series, labels: pd.Series) -> float:
    """AUC of one column as a score for the bad label; missing values are dropped."""
    frame = pd.DataFrame({"value": values, "label": labels}).dropna()
    positives = int((frame["label"] == 1).sum())
    negatives = len(frame) - positives
    if not positives or not negatives:
        return float("nan")
    rank_sum = frame["value"].rank()[frame["label"] == 1].sum()
    return float((rank_sum - positives * (positives + 1) / 2) / (positives * negatives))


def _segment_builder(segment: str) -> Builder:
    def build(
        applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
    ) -> pd.DataFrame:
        return segment_features(applications, outcomes, segment, until)

    return build


def _application_builder(
    applications: pd.DataFrame, outcomes: pd.DataFrame, until: pd.Timestamp
) -> pd.DataFrame:
    return application_features(applications)


def _screen(applications: pd.DataFrame, outcomes: pd.DataFrame) -> dict[str, float]:
    labels = applications[["id"]].merge(outcomes[["id", "is_bad"]], on="id", how="left")["is_bad"]
    scores = {c: univariate_auc(applications[c], labels) for c in APPLICATION_NUMERIC}
    raw = pd.read_csv(TARGET, usecols=["id", POST_ORIGINATION_CONTRAST], dtype=str)
    raw = raw[pd.to_numeric(raw["id"], errors="coerce").notna()]
    contrast = pd.Series(
        pd.to_numeric(raw[POST_ORIGINATION_CONTRAST]).to_numpy(),
        index=pd.to_numeric(raw["id"]).astype("int64"),
    )
    scores[f"{POST_ORIGINATION_CONTRAST} (post-origination, not a feature)"] = univariate_auc(
        applications["id"].map(contrast), labels
    )
    # Distance from 0.5: direction does not matter for the screen.
    return {name: round(max(auc, 1 - auc), 4) for name, auc in scores.items()}


def main() -> int:
    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    outcomes = pd.read_parquet(PROCESSED / "outcomes.parquet")
    cutoffs = [pd.Timestamp(f"{value}-01") for value in CUTOFFS]

    real: dict[str, dict[str, list[str]]] = {}
    for segment, key in SEGMENTS.items():
        real[segment] = {
            f"{cutoff:%Y-%m}": sorted(
                leaked_columns(_segment_builder(segment), applications, outcomes, cutoff, [key])
            )
            for cutoff in cutoffs
        }
        print(f"{segment}: {real[segment]}", flush=True)
    real["application"] = {
        f"{cutoff:%Y-%m}": sorted(
            leaked_columns(
                _application_builder,
                applications,
                outcomes,
                cutoff,
                ["loan_id"],
                month_is_visible=True,
            )
        )
        for cutoff in cutoffs
    }
    print(f"application: {real['application']}", flush=True)

    served: dict[str, dict[str, list[str]]] = {}
    sources: list[tuple[str, Builder, str, bool]] = [
        (APPLICATION_VIEW, _application_builder, "loan_id", True)
    ]
    sources += [
        (SEGMENT_VIEWS[key], _segment_builder(segment), key, False)
        for segment, key in SEGMENTS.items()
    ]
    for view, builder, key, month_is_visible in sources:
        table = pd.read_parquet(TABLES / f"{view}.parquet")
        served[view] = {
            f"{cutoff:%Y-%m}": sorted(
                served_table_differences(
                    table,
                    builder,
                    applications,
                    outcomes,
                    cutoff,
                    [key],
                    month_is_visible=month_is_visible,
                )
            )
            for cutoff in cutoffs
        }
        print(f"served {view}: {served[view]}", flush=True)

    traps = {}
    for name, trap in TRAPS.items():
        traps[name] = sorted(
            leaked_columns(trap("zip_code"), applications, outcomes, cutoffs[2], ["zip3"])
        )
        print(f"trap {name}: {traps[name]}", flush=True)

    screen = _screen(applications, outcomes)
    clean = not any(
        found for views in [*real.values(), *served.values()] for found in views.values()
    )
    caught = all(traps.values())
    write_report(
        "leakage_audit.json",
        {
            "cutoffs": list(CUTOFFS),
            "applications": len(applications),
            "real_features_leaked_columns": real,
            "served_tables_different_columns": served,
            "traps_cutoff": CUTOFFS[2],
            "traps_leaked_columns": traps,
            "univariate_auc": screen,
            "passed": clean and caught,
        },
    )
    print(json.dumps(screen, indent=2))
    print(f"real features clean: {clean}; all traps caught: {caught}")
    return 0 if clean and caught else 1


if __name__ == "__main__":
    sys.exit(main())
