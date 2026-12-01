"""Tiny hand-made world shared by the feature tests. Months are decision months."""

from typing import Any

import pandas as pd

MATURITY = pd.DateOffset(months=41)


def month(value: str) -> pd.Timestamp:
    return pd.Timestamp(f"{value}-01")


def _application(loan_id: int, issued: str, zip_code: str, amount: float) -> dict[str, Any]:
    return {
        "id": loan_id,
        "issue_d": month(issued),
        "loan_amnt": amount,
        "annual_inc": amount * 10,
        "dti": amount / 100,
        "delinq_2yrs": 0.0,
        "fico_range_low": 660.0 + loan_id,
        "fico_range_high": 664.0 + loan_id,
        "inq_last_6mths": 1.0,
        "open_acc": 5.0,
        "pub_rec": 0.0,
        "revol_bal": 100.0,
        "revol_util": 50.0,
        "total_acc": 10.0,
        "mort_acc": None,
        "pub_rec_bankruptcies": 0.0,
        "emp_length": "2 years",
        "home_ownership": "RENT",
        "verification_status": "Verified",
        "purpose": "car",
        "zip_code": zip_code,
        "addr_state": "NY",
        "application_type": "Individual",
        "earliest_cr_line": month("2000-01"),
    }


# id, decision month, zip, amount, outcome (1 bad, 0 good, None never labelled)
LOANS: list[tuple[int, str, str, float, int | None]] = [
    (1, "2010-01", "100xx", 1000.0, 1),
    (2, "2010-02", "100xx", 2000.0, 0),
    (3, "2010-03", "100xx", 3000.0, 0),
    (4, "2010-03", "200xx", 5000.0, 1),
    (5, "2011-01", "100xx", 4000.0, None),
    (6, "2013-07", "100xx", 6000.0, 1),
]


def world() -> tuple[pd.DataFrame, pd.DataFrame]:
    applications = pd.DataFrame(
        [_application(i, issued, zip_code, amount) for i, issued, zip_code, amount, _ in LOANS]
    )
    outcomes = pd.DataFrame(
        {
            "id": applications["id"],
            "is_bad": pd.array([row[4] for row in LOANS], dtype="Int8"),
            "label_available_at": applications["issue_d"] + MATURITY,
            "loan_status": pd.array(["x"] * len(LOANS), dtype="string"),
            "total_pymnt": 1.0,
        }
    )
    return applications, outcomes
