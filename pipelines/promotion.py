"""Moving the champion alias, with the trail that lets it move back.

An alias keeps no history, so the previous champion is written on the new version
and every move is appended to a log file.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from mlflow import MlflowClient

from data.evidence import reports_root
from decision.profit import recorded_decision
from training.registry import CHALLENGER, CHAMPION, MODEL_NAME, version_of

LOG = reports_root() / "pipelines" / "promotions.jsonl"
PREVIOUS = "previous_champion"


class RollbackError(RuntimeError):
    """There is no earlier champion to return to."""


def _append(log: Path, entry: dict[str, str]) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    stamped = {"at": datetime.now(UTC).isoformat(timespec="seconds"), **entry}
    with log.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(stamped) + "\n")


def promote(
    client: MlflowClient, version: str, model_name: str, reason: str, log: Path = LOG
) -> None:
    current = version_of(client, CHAMPION, model_name)
    if current == version:
        raise ValueError(f"version {version} is already the champion")
    # Serving refuses a version without a cutoff, so it must exist before the alias moves.
    recorded_decision(client.get_model_version(model_name, version).tags)
    if current is not None:
        client.set_model_version_tag(model_name, version, PREVIOUS, current)
    client.set_registered_model_alias(model_name, CHAMPION, version)
    # A promoted version is no longer challenging anyone.
    if version_of(client, CHALLENGER, model_name) == version:
        client.delete_registered_model_alias(model_name, CHALLENGER)
    _append(
        log,
        {
            "action": "promote",
            "model": model_name,
            "from": current or "",
            "to": version,
            "reason": reason,
        },
    )


def rollback(client: MlflowClient, model_name: str = MODEL_NAME, log: Path = LOG) -> str:
    current = version_of(client, CHAMPION, model_name)
    if current is None:
        raise RollbackError("there is no champion")
    previous = client.get_model_version(model_name, current).tags.get(PREVIOUS)
    if not previous:
        raise RollbackError(f"version {current} has no previous champion recorded")
    recorded_decision(client.get_model_version(model_name, previous).tags)
    client.set_registered_model_alias(model_name, CHAMPION, previous)
    _append(
        log,
        {
            "action": "rollback",
            "model": model_name,
            "from": current,
            "to": previous,
            "reason": "command",
        },
    )
    return str(previous)
