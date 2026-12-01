"""Training frame as of a date, with the golden sample held out."""

import hashlib
import subprocess
from dataclasses import dataclass

import pandas as pd

from data.prepare import PROCESSED
from features.run import FEAST, redis_address
from features.store import open_store, training_frame
from training.golden import verified_golden_ids
from training.split import gate_window


@dataclass(frozen=True)
class Tables:
    applications: pd.DataFrame
    outcomes: pd.DataFrame


def read_tables() -> Tables:
    return Tables(
        pd.read_parquet(PROCESSED / "applications.parquet"),
        pd.read_parquet(PROCESSED / "outcomes.parquet"),
    )


def assemble(frame: pd.DataFrame, applications: pd.DataFrame, golden: pd.Series) -> pd.DataFrame:
    """Drop the golden loans and attach the decision month, in a stable order."""
    kept = frame[~frame["loan_id"].isin(golden)]
    months = applications[["id", "issue_d"]].rename(columns={"id": "loan_id"})
    result = kept.merge(months, on="loan_id", validate="one_to_one")
    return result.sort_values("loan_id", ignore_index=True)


def load_training_frame(tables: Tables, as_of: pd.Timestamp) -> pd.DataFrame:
    """Features at each decision date for loans whose label was known on `as_of`.

    Needs the feature tables and registry written by `features.run`.
    """
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    frame = training_frame(store, tables.applications, tables.outcomes, as_of)
    golden = verified_golden_ids(tables.applications, tables.outcomes)
    return assemble(frame, tables.applications, golden)


def training_window(
    tables: Tables, as_of: pd.Timestamp, gate_months: int = 0
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(training rows, gate rows) as of a date. Training, cutoff and gate all use this."""
    return gate_window(load_training_frame(tables, as_of), gate_months)


def frame_sha256(frame: pd.DataFrame) -> str:
    ordered = frame.sort_values("loan_id")[sorted(frame.columns)]
    return hashlib.sha256(
        pd.util.hash_pandas_object(ordered, index=False).to_numpy().tobytes()
    ).hexdigest()


def git_state() -> dict[str, str]:
    def run(*arguments: str) -> str:
        return subprocess.run(  # noqa: S603 - fixed arguments
            ["git", *arguments],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    # Generated reports do not change what the code does.
    changed = run("status", "--porcelain", "--", ".", ":(exclude)reports")
    return {"commit": run("rev-parse", "HEAD"), "dirty": str(bool(changed))}
