"""Every application of the loaded month: HTTP answers against the batch file.

uv run python -m serving.batch.score --months <loaded month>
uv run python -m serving.parity
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pandas as pd

from serving.batch.score import SCORES, SERVING_REPORTS
from serving.client import API_URL, get, score

TOLERANCE = 1e-9


def compare(batch: pd.DataFrame, answers: dict[int, dict[str, Any]]) -> dict[str, Any]:
    missing = 0
    largest = 0.0
    decisions = 0
    versions = 0
    for row in batch.to_dict("records"):
        answer = answers.get(int(row["loan_id"]))
        if answer is None:
            missing += 1
            continue
        largest = max(
            largest, abs(answer["probability_of_default"] - row["probability_of_default"])
        )
        decisions += answer["decision"] != ("approve" if row["approved"] else "reject")
        versions += answer["model_version"] != row["model_version"]
    return {
        "loans": len(batch),
        "missing_answers": missing,
        "max_absolute_difference": float(largest),
        "different_decisions": int(decisions),
        "different_versions": int(versions),
        "tolerance": TOLERANCE,
        "passed": not (missing or decisions or versions or largest > TOLERANCE),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=API_URL)
    parser.add_argument("--workers", type=int, default=8)
    options = parser.parse_args(arguments)

    ready = get(options.url, "/ready")
    path = SCORES / f"model_v{ready['model_version']}" / f"month={ready['feature_month']}.parquet"
    if not path.exists():
        raise SystemExit(f"batch file not found, run serving.batch.score first: {path}")
    batch = pd.read_parquet(path)

    def ask(loan_id: int) -> tuple[int, int, dict[str, Any] | None]:
        status, body, _ = score(options.url, loan_id)
        return loan_id, status, body

    with ThreadPoolExecutor(options.workers) as pool:
        results = list(pool.map(ask, batch["loan_id"].tolist()))
    answers = {loan_id: body for loan_id, status, body in results if status == 200 and body}
    report = {
        "model_version": ready["model_version"],
        "month": ready["feature_month"],
        # 0 means no HTTP answer at all (timeout or refused connection).
        "answer_statuses": dict(sorted(Counter(str(status) for _, status, _ in results).items())),
        **compare(batch, answers),
    }
    SERVING_REPORTS.mkdir(parents=True, exist_ok=True)
    name = f"parity_v{report['model_version']}_{report['month']}.json"
    (SERVING_REPORTS / name).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
