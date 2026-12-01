"""Derive the two money parameters from outcomes known on a date.

    uv run python -m decision.economics --as-of 2016-01           # compare with the file
    uv run python -m decision.economics --as-of 2016-01 --write   # update the file

Uses the cohorts known on that date, without the selection slice (where the cutoff
is chosen) and without the golden sample.
"""

import argparse
import sys

import pandas as pd

from decision.profit import CONFIG, Economics
from training.data import load_training_frame, read_tables
from training.split import make_slices


def derive(outcomes: pd.DataFrame) -> Economics:
    """Mean net result per loan. `total_pymnt` already includes recoveries (ADR-0011)."""
    net = outcomes["total_pymnt"] - outcomes["funded_amnt"] - outcomes["collection_recovery_fee"]
    by_label = net.groupby(outcomes["is_bad"].astype(int)).mean()
    return Economics(
        gain_per_good=round(float(by_label.loc[0]), 2),
        cost_per_bad=round(float(-by_label.loc[1]), 2),
    )


def render(economics: Economics, as_of: str) -> str:
    return (
        "# US dollars per approved loan, measured on outcomes known on "
        f"{as_of}.\n"
        f"# Regenerate: uv run python -m decision.economics --as-of {as_of} --write\n"
        "# Edit by hand to study another business assumption (docs/adr/0011-decision-by-profit.md).\n"
        f"gain_per_good = {economics.gain_per_good}\n"
        f"cost_per_bad = {economics.cost_per_bad}\n"
    )


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="YYYY-MM")
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args(arguments)

    tables = read_tables()
    frame = load_training_frame(tables, pd.Timestamp(f"{options.as_of}-01"))
    older = frame.loc[~make_slices(frame["issue_d"]).selection, "loan_id"]
    measured = derive(tables.outcomes[tables.outcomes["id"].isin(older)])
    print(f"measured on {len(older)} loans: {measured} breakeven={measured.breakeven:.4f}")
    if options.write:
        CONFIG.write_text(render(measured, options.as_of), encoding="utf-8", newline="\n")
        return 0
    current = Economics.from_toml()
    if current != measured:
        print(f"economics.toml differs: {current}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
