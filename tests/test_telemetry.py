"""No library of this project may report usage to a third party."""

import os
import subprocess
import sys

import pytest

CLEAN = {
    key: value
    for key, value in os.environ.items()
    if key not in ("DO_NOT_TRACK", "MLFLOW_DISABLE_TELEMETRY", "EVIDENTLY_DISABLE_TELEMETRY", "CI")
}
CHECKS = {
    "training": "from mlflow.telemetry.utils import is_telemetry_disabled as off; print(off())",
    "serving": "from mlflow.telemetry.utils import is_telemetry_disabled as off; print(off())",
    "monitoring": (
        "import evidently.telemetry as t, evidently.legacy._config as c; "
        "print(not t.event_logger.enabled() and not c.TELEMETRY_ENABLED)"
    ),
    "pipelines": (
        "import os; print(os.environ.get('PREFECT_SERVER_ANALYTICS_ENABLED') == 'false')"
    ),
}


@pytest.mark.parametrize("package", list(CHECKS))
def test_importing_a_package_switches_telemetry_off(package: str) -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and code
        [sys.executable, "-c", f"import {package}; {CHECKS[package]}"],
        capture_output=True,
        text=True,
        env=CLEAN,
        check=True,
    )

    assert result.stdout.strip().splitlines()[-1] == "True"
