"""Switch off the usage reporting that several libraries enable by default.

Imported by the packages that load them, before they load them.
"""

import os

SETTINGS = {
    "DO_NOT_TRACK": "true",  # MLflow and Evidently
    "MLFLOW_DISABLE_TELEMETRY": "true",
    "EVIDENTLY_DISABLE_TELEMETRY": "1",
    "PREFECT_SERVER_ANALYTICS_ENABLED": "false",
}


def disable_telemetry() -> None:
    os.environ.update(SETTINGS)
