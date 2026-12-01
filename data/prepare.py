"""Turn the raw Lending Club file into leakage-safe, time-split tables.

Two outputs on purpose: `applications` holds only what is known when the loan is
requested; `outcomes` holds what is learned later, with the date it became known.
"""

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from data.download import LOCK, TARGET, sha256
from data.evidence import reports_root

# Allowlist: a column is a feature only if it is known at application time.
# LC's own risk output (int_rate, grade, sub_grade) and funding data are left out.
NUMERIC_FEATURES = (
    "loan_amnt",
    "annual_inc",
    "dti",
    "delinq_2yrs",
    "fico_range_low",
    "fico_range_high",
    "inq_last_6mths",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
    "mort_acc",
    "pub_rec_bankruptcies",
)
CATEGORICAL_FEATURES = (
    "emp_length",
    "home_ownership",
    "verification_status",
    "purpose",
    "zip_code",
    "addr_state",
    "application_type",
)
DATE_FEATURES = ("earliest_cr_line",)
FEATURE_COLUMNS = (*NUMERIC_FEATURES, *CATEGORICAL_FEATURES, *DATE_FEATURES)

NUMERIC_OUTCOMES = (
    "funded_amnt",
    "int_rate",
    "installment",
    "total_pymnt",
    "recoveries",
    "collection_recovery_fee",
)
OUTCOME_COLUMNS = ("loan_status", *NUMERIC_OUTCOMES, "last_pymnt_d")
INPUT_COLUMNS = ("id", "issue_d", "term", *FEATURE_COLUMNS, *OUTCOME_COLUMNS)

LABELS = {"Fully Paid": 0, "Charged Off": 1, "Default": 1}
OUTSIDE_POLICY = "Does not meet the credit policy."
PERIODS = ("train", "validation", "gap", "production")

ROOT = Path(__file__).resolve().parent
SPLIT = ROOT / "split.toml"
PROCESSED = ROOT / "processed"
REPORT = reports_root() / "data" / "split_counts.json"


@dataclass(frozen=True)
class SplitConfig:
    term_months: int
    charge_off_grace_months: int
    train_end: str
    validation_end: str
    production_start: str

    @classmethod
    def from_toml(cls, path: Path = SPLIT) -> "SplitConfig":
        return cls(**tomllib.loads(path.read_text(encoding="utf-8")))

    @property
    def maturity(self) -> pd.DateOffset:
        return pd.DateOffset(months=self.term_months + self.charge_off_grace_months)


@dataclass(frozen=True)
class Prepared:
    applications: pd.DataFrame
    outcomes: pd.DataFrame
    report: dict[str, Any]


def _month(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values, format="%b-%Y")


def _check(config: SplitConfig) -> tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]:
    train_end, validation_end, start = (
        pd.Timestamp(f"{value}-01")
        for value in (config.train_end, config.validation_end, config.production_start)
    )
    if not train_end < validation_end < start:
        raise ValueError("split months must satisfy train_end < validation_end < production_start")
    if validation_end + config.maturity > start:
        raise ValueError(
            f"labels of cohort {config.validation_end} are not available on "
            f"{config.production_start}"
        )
    return train_end, validation_end, start


def prepare(raw: pd.DataFrame, config: SplitConfig) -> Prepared:
    train_end, validation_end, start = _check(config)

    is_loan = pd.to_numeric(raw["id"], errors="coerce").notna()
    loans = raw[is_loan]
    if loans["id"].duplicated().any():
        raise ValueError("duplicated loan id in source file")
    snapshot = _month(loans["last_pymnt_d"]).max()

    right_term = loans["term"].str.strip() == f"{config.term_months} months"
    off_policy = loans["loan_status"].str.startswith(OUTSIDE_POLICY)
    kept = loans[right_term & ~off_policy].reset_index(drop=True)

    issued = _month(kept["issue_d"])
    period = pd.Series("train", index=kept.index)
    period[issued > train_end] = "validation"
    period[issued > validation_end] = "gap"
    period[issued >= start] = "production"

    applications = pd.DataFrame(
        {"id": pd.to_numeric(kept["id"]).astype("int64"), "issue_d": issued, "period": period}
    )
    for column in NUMERIC_FEATURES:
        applications[column] = pd.to_numeric(kept[column]).astype("float64")
    for column in CATEGORICAL_FEATURES:
        applications[column] = kept[column].astype("string")
    for column in DATE_FEATURES:
        applications[column] = _month(kept[column])

    available = issued + config.maturity
    # A cohort that has not matured by the snapshot has no label, even for loans already closed.
    is_bad = kept["loan_status"].map(LABELS).where(available <= snapshot).astype("Int8")
    outcomes = pd.DataFrame(
        {
            "id": applications["id"],
            "loan_status": kept["loan_status"].astype("string"),
            "is_bad": is_bad,
            "label_available_at": available,
            "last_pymnt_d": _month(kept["last_pymnt_d"]),
        }
    )
    for column in NUMERIC_OUTCOMES:
        outcomes[column] = pd.to_numeric(kept[column]).astype("float64")

    report = {
        "snapshot_month": f"{snapshot:%Y-%m}",
        "excluded": {
            "not_a_loan_row": int((~is_loan).sum()),
            "other_term": int((~right_term).sum()),
            "outside_credit_policy": int((right_term & off_policy).sum()),
        },
        "periods": {
            name: _summary(issued[period == name], is_bad[period == name]) for name in PERIODS
        },
        "feature_null_share": {
            name: applications.loc[period == name, list(FEATURE_COLUMNS)]
            .isna()
            .mean()
            .round(4)
            .to_dict()
            for name in PERIODS
            if (period == name).any()
        },
    }
    return Prepared(applications, outcomes, report)


def _summary(issued: pd.Series, is_bad: pd.Series) -> dict[str, Any]:
    labelled = is_bad.dropna()
    return {
        "rows": len(issued),
        "labelled": len(labelled),
        "bad_rate": round(float(labelled.mean()), 4) if len(labelled) else None,
        "first_month": f"{issued.min():%Y-%m}" if len(issued) else None,
        "last_month": f"{issued.max():%Y-%m}" if len(issued) else None,
    }


def main() -> None:
    recorded = json.loads(LOCK.read_text(encoding="utf-8"))["sha256"]
    if sha256(TARGET) != recorded:
        raise SystemExit("raw file does not match data/dataset.lock.json; run data.download")
    raw = pd.read_csv(TARGET, usecols=list(INPUT_COLUMNS), dtype=str)
    result = prepare(raw, SplitConfig.from_toml())

    PROCESSED.mkdir(exist_ok=True)
    result.applications.to_parquet(PROCESSED / "applications.parquet", index=False)
    result.outcomes.to_parquet(PROCESSED / "outcomes.parquet", index=False)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {"source_sha256": recorded, **result.report}
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: report[k] for k in ("snapshot_month", "excluded", "periods")}, indent=2))


if __name__ == "__main__":
    main()
