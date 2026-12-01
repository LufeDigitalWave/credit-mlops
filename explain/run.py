"""Explain the decision on applications of the loaded history, for a credit analyst.

    uv run python -m explain.run --loan-id 70600297
    uv run python -m explain.run --loan-id 70600297 --model   # ask the language model

Offline command: the scoring API neither calls it nor waits for it. The language
model is optional (`docker compose --profile llm up -d --wait ollama`).
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path

import pandas as pd

from explain.client import OLLAMA_URL, OllamaClient
from explain.labels import items_for
from explain.reasons import contributions, strongest
from explain.service import Generate, explain
from serving.core import Decider

HERE = Path(__file__).resolve().parent
PROMPT = HERE / "prompt.md"
LOCK = HERE / "model.lock.json"
SETTINGS = HERE / "settings.toml"


def locked_client(url: str = OLLAMA_URL) -> OllamaClient:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    return OllamaClient(url, lock["model"], lock["digest"], PROMPT.read_text(encoding="utf-8"))


def use_model(flag: bool | None, configured: bool) -> bool:
    return configured if flag is None else flag


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%".replace(".", ",")


def report(decider: Decider, row: pd.DataFrame, generate: Generate | None) -> str:
    """The text for one application. `row` holds its served features and `loan_id`."""
    decided = decider.decide(row).iloc[0]
    table, _ = contributions(decider.model, row)
    items = items_for(strongest(table.iloc[0]), row.iloc[0])
    explanation = explain(items, generate)
    if explanation.source == "model":
        origin = "texto gerado pelo modelo de linguagem e conferido por regras"
    elif explanation.violations:
        refused = ", ".join(explanation.violations)
        origin = f"texto padrão (o texto gerado foi recusado: {refused})"
    else:
        origin = "texto padrão"
    decision = "aprovado" if decided["approved"] else "recusado"
    return "\n".join(
        [
            f"Pedido {int(decided['loan_id'])}, modelo versão {decider.model.version}",
            f"Decisão: {decision}. Probabilidade de inadimplência estimada: "
            f"{_percent(float(decided['probability_of_default']))} "
            f"(aprova até {_percent(decider.cutoff)}).",
            f"Motivos, {origin}:",
            *[f"- {text}" for text in explanation.sentences],
            "Os motivos mostram o que pesou no cálculo em relação à média do modelo. "
            "Não são causas e não servem para decidir crédito de verdade.",
        ]
    )


def main(arguments: list[str] | None = None) -> int:
    # Imported here: they open the registry and the feature store.
    from data.prepare import PROCESSED
    from features.run import FEAST, redis_address
    from features.store import entity_frame, historical_features, open_store
    from serving.core import load_decider
    from training.registry import CHAMPION, connect, version_of

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loan-id", type=int, action="append", required=True)
    parser.add_argument("--model", action=argparse.BooleanOptionalAction, default=None)
    options = parser.parse_args(arguments)

    client = connect()
    version = version_of(client, CHAMPION)
    if version is None:
        raise SystemExit("no champion registered: run training.train")
    decider = load_decider(client, version)
    applications = pd.read_parquet(PROCESSED / "applications.parquet")
    rows = applications[applications["id"].isin(options.loan_id)]
    missing = sorted(set(options.loan_id) - set(rows["id"]))
    if missing:
        raise SystemExit(f"unknown loan ids: {missing}")
    store = open_store(FEAST, {"type": "redis", "connection_string": redis_address()})
    features = historical_features(store, entity_frame(rows))

    configured = bool(tomllib.loads(SETTINGS.read_text(encoding="utf-8"))["use_model"])
    generate = locked_client() if use_model(options.model, configured) else None
    for loan_id in options.loan_id:
        print(report(decider, features[features["loan_id"] == loan_id], generate))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
