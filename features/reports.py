"""Small shared helpers for the feature commands."""

import json
from pathlib import Path
from typing import Any

import psutil

from data.evidence import reports_root

REPORTS = reports_root() / "features"


def write_report(name: str, content: dict[str, Any]) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / name
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def peak_memory_mb() -> float:
    """Highest resident memory of this process so far (Windows reports it directly)."""
    info = psutil.Process().memory_info()
    return round(float(getattr(info, "peak_wset", info.rss)) / 1024**2, 1)
