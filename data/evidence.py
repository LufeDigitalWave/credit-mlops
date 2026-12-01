"""Committed reports describe one run. A later run must not quietly replace them."""

from pathlib import Path


def refuse_overwrite(path: Path, hint: str) -> None:
    if path.exists():
        raise SystemExit(f"{path} already records an earlier run: {hint}")
