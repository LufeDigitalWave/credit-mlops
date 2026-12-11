"""Single local quality gate. Every step runs; any non-zero exit fails the gate."""

import subprocess
import sys

STEPS: list[tuple[str, list[str]]] = [
    ("lint", ["uv", "run", "ruff", "check", "."]),
    ("format", ["uv", "run", "ruff", "format", "--check", "."]),
    ("types", ["uv", "run", "mypy"]),
    (
        "tests",
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "--cov=data",
            "--cov=features",
            "--cov=training",
            "--cov=decision",
            "--cov=serving",
            "--cov=monitoring",
            "--cov=pipelines",
            "--cov=explain",
            "--cov=scripts",
            "--cov-report=term",
        ],
    ),
    # Needs `docker compose up -d --wait`; an unreachable Redis fails the gate on purpose.
    ("integration", ["uv", "run", "pytest", "-q", "-m", "integration"]),
    # orjson 3.13.0, no fixed release (ADR-0007). Drop all four once one exists.
    (
        "audit-app",
        ["uv", "run", "pip-audit"]
        + [a for n in (4403, 4404, 4405, 4406) for a in ("--ignore-vuln", f"PYSEC-2026-{n}")],
    ),
    (
        "audit-mlflow-image",
        ["uv", "run", "pip-audit", "--disable-pip", "-r", "docker/mlflow/requirements.txt"],
    ),
    ("secrets-history", ["gitleaks", "git", "--redact", "--no-banner", "."]),
    ("secrets-staged", ["gitleaks", "git", "--staged", "--redact", "--no-banner", "."]),
    ("compose", ["docker", "compose", "config", "--quiet"]),
]


def run_steps(steps: list[tuple[str, list[str]]]) -> dict[str, int]:
    results: dict[str, int] = {}
    for name, command in steps:
        print(f"\n=== {name}: {' '.join(command)}", flush=True)
        try:
            results[name] = subprocess.run(command, check=False).returncode
        except FileNotFoundError:
            print(f"tool not found: {command[0]}")
            results[name] = 127
    return results


def main() -> int:
    results = run_steps(STEPS)
    print("\n=== summary")
    for name, code in results.items():
        print(f"{'PASS' if code == 0 else 'FAIL'}  {name} (exit {code})")
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
