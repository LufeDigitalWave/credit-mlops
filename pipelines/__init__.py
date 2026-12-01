"""Orchestrated flows."""

import os
from pathlib import Path

from data.telemetry import disable_telemetry

disable_telemetry()
# Prefect keeps state under the user profile by default; keep it inside the project.
os.environ.setdefault(
    "PREFECT_HOME", str(Path(__file__).resolve().parents[1] / "data" / "processed" / "prefect")
)
os.environ.setdefault("PREFECT_API_URL", "http://127.0.0.1:4200/api")
