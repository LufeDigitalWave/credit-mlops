import sys

from scripts.verify import run_steps


def test_every_step_runs_and_reports_its_exit_code() -> None:
    results = run_steps(
        [
            ("bad", [sys.executable, "-c", "raise SystemExit(3)"]),
            ("good", [sys.executable, "-c", "pass"]),
        ]
    )

    assert results == {"bad": 3, "good": 0}


def test_missing_tool_counts_as_failure() -> None:
    results = run_steps([("ghost", ["definitely-not-installed-tool"])])

    assert results == {"ghost": 127}
