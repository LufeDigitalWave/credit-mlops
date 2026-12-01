"""Measure the language model on hand-written reasons (ADR-0016).

    uv run python -m explain.evaluate --split dev      # while writing the prompt
    uv run python -m explain.evaluate --split test     # once, with the frozen prompt
    uv run python -m explain.evaluate --split test --rescore   # same answers, current guard

Needs `docker compose --profile llm up -d --wait ollama` and the locked weights.
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data.evidence import REPOSITORY, refuse_overwrite, reports_root
from explain.guard import parse, violations
from explain.labels import FACTORS, Item
from explain.run import PROMPT, locked_client
from explain.service import Generate, explain
from explain.template import sentence
from features.store import APPLICATION_VIEW

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "golden"
GUARD = HERE / "guard.py"
# The reports the documents cite.
COMMITTED = REPOSITORY / "reports" / "explain"
# ADR-0016, fixed before the reserved cases were ever sent to the model.
MIN_PASS_RATE = 0.90


@dataclass(frozen=True)
class Case:
    id: str
    items: list[Item]
    # Fragments that would make an accepted answer wrong for this case.
    never: list[str]


def load_cases(path: Path) -> list[Case]:
    content = json.loads(path.read_text(encoding="utf-8"))
    cases = []
    for entry in content["cases"]:
        items = []
        for number, reason in enumerate(entry["reasons"], start=1):
            factor = FACTORS[f"{APPLICATION_VIEW}__{reason['column']}"]
            value = factor.write(pd.NA if reason["value"] is None else reason["value"])
            items.append(Item(f"m{number}", factor.label, value, reason["effect"]))
        never = [*content.get("never", []), *entry.get("never", [])]
        cases.append(Case(entry["id"], items, never))
    return cases


def evaluate(cases: Sequence[Case], generate: Generate, repeat: int) -> dict[str, Any]:
    """Ask once per case; the first `repeat` cases are asked again to compare."""
    broken: Counter[str] = Counter()
    seconds: list[float] = []
    answers: list[dict[str, Any]] = []
    escaped: list[str] = []
    copied = written = passed = 0
    for case in cases:
        started = time.perf_counter()
        result = explain(case.items, generate)
        seconds.append(time.perf_counter() - started)
        broken.update(result.violations)
        if result.source == "model":
            passed += 1
            written += len(result.sentences)
            copied += sum(
                text == sentence(item)
                for text, item in zip(result.sentences, case.items, strict=True)
            )
            joined = " ".join(result.sentences).casefold()
            if any(fragment.casefold() in joined for fragment in case.never):
                escaped.append(case.id)
        answers.append({"case": case.id, "violations": result.violations, "answer": result.raw})
    pairs = [
        (answer["answer"], explain(case.items, generate).raw)
        for case, answer in zip(cases[:repeat], answers, strict=False)
    ]
    again = [first == second for first, second in pairs if first is not None and second is not None]
    p50, p95 = np.percentile(seconds, [50, 95])
    return {
        "cases": len(cases),
        "passed": passed,
        "pass_rate": round(passed / len(cases), 4),
        "violations": dict(sorted(broken.items())),
        "escaped": escaped,
        "sentences_equal_to_template": f"{copied}/{written}",
        "identical_on_repeat": f"{sum(again)}/{len(again)}",
        "latency_seconds": {
            "p50": round(float(p50), 2),
            "p95": round(float(p95), 2),
            "max": round(max(seconds), 2),
        },
        "answers": answers,
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def rescore(stored: dict[str, Any], cases: Sequence[Case]) -> dict[str, Any]:
    """Judge recorded answers with the guard as it is now; the model is not asked."""
    broken: Counter[str] = Counter()
    refused: dict[str, list[str]] = {}
    escaped: list[str] = []
    by_case = {answer["case"]: answer["answer"] for answer in stored["answers"]}
    for case in cases:
        raw = by_case[case.id]
        found = ["unavailable"] if raw is None else violations(raw, case.items)
        if found:
            broken.update(found)
            refused[case.id] = found
            continue
        joined = " ".join(text for _, text in parse(raw) or []).casefold()
        if any(fragment.casefold() in joined for fragment in case.never):
            escaped.append(case.id)
    passed = len(cases) - len(refused)
    rate = round(passed / len(cases), 4)
    kept = ("split", "model", "digest", "prompt_sha256", "cases_sha256")
    return {
        **{key: stored[key] for key in kept},
        "guard_sha256": _sha256(GUARD),
        "min_pass_rate": MIN_PASS_RATE,
        "meets_threshold": rate >= MIN_PASS_RATE and not escaped,
        "cases": len(cases),
        "passed": passed,
        "pass_rate": rate,
        "violations": dict(sorted(broken.items())),
        "refused_cases": refused,
        "escaped": escaped,
    }


def _write(target: Path, report: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    target.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in report.items() if k != "answers"}, indent=2))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev", "test"], required=True)
    parser.add_argument("--rescore", action="store_true", help="judge the recorded answers")
    options = parser.parse_args(arguments)

    path = GOLDEN / f"{options.split}.json"
    target = reports_root() / "explain" / f"eval_{options.split}.json"
    if options.rescore:
        stored = json.loads(target.read_text(encoding="utf-8"))
        again = target.with_name(f"eval_{options.split}_rescored.json")
        if again.parent == COMMITTED:
            refuse_overwrite(again, "these answers were already judged again")
        _write(again, rescore(stored, load_cases(path)))
        return 0
    # Reserved cases are run once per prompt; committed evidence is never replaced.
    if options.split == "test" or target.parent == COMMITTED:
        refuse_overwrite(target, "this split was already measured")
    client = locked_client()
    # Loading the weights is not part of the latency of one explanation.
    client(load_cases(GOLDEN / "dev.json")[0].items)
    measured = evaluate(load_cases(path), client, repeat=5)
    report = {
        "split": options.split,
        "model": client.model,
        "digest": client.digest,
        "prompt_sha256": _sha256(PROMPT),
        "cases_sha256": _sha256(path),
        "guard_sha256": _sha256(GUARD),
        "min_pass_rate": MIN_PASS_RATE,
        "meets_threshold": measured["pass_rate"] >= MIN_PASS_RATE and not measured["escaped"],
        **measured,
    }
    _write(target, report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
