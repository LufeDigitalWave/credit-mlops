"""Where reports go, and the rule that committed ones are not quietly replaced.

The reports under `reports/` are the evidence the documents cite. To reproduce the
project without touching them, set `REPORTS_DIR=reports/local` (ignored by git).
"""

import os
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]


def reports_root() -> Path:
    configured = os.environ.get("REPORTS_DIR")
    if not configured:
        return REPOSITORY / "reports"
    # An absolute path stays as it is; a relative one is taken from the repository.
    return REPOSITORY / configured


def refuse_overwrite(path: Path, hint: str) -> None:
    if path.exists():
        raise SystemExit(
            f"{path} already records an earlier run: {hint} "
            "(to reproduce elsewhere, set REPORTS_DIR=reports/local)"
        )
