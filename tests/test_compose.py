"""Who can reach whom in the local stack (docs/threat-model.md)."""

from typing import Any

import pytest

from data.prepare import ROOT

yaml = pytest.importorskip("yaml")  # installed with MLflow
SERVICES: dict[str, Any] = yaml.safe_load(
    (ROOT.parent / "docker-compose.yml").read_text(encoding="utf-8")
)["services"]


def networks(service: str) -> set[str]:
    return set(SERVICES[service].get("networks", ["default"]))


@pytest.mark.parametrize("other", ["postgres", "redis", "mlflow", "api", "prometheus", "grafana"])
def test_prefect_shares_no_network_with_any_other_service(other: str) -> None:
    assert not networks("prefect") & networks(other)


@pytest.mark.parametrize("other", sorted(set(SERVICES) - {"ollama"}))
def test_the_language_model_shares_no_network_with_any_other_service(other: str) -> None:
    assert not networks("ollama") & networks(other)


def test_the_language_model_only_runs_when_asked_and_stays_local() -> None:
    ollama = SERVICES["ollama"]

    # ADR-0006: the pipeline works without it, so a plain `up` must not start it.
    assert ollama["profiles"] == ["llm"]
    assert "@sha256:" in ollama["image"]
    assert ollama["environment"]["OLLAMA_NO_CLOUD"] == "1"
    assert ollama["cap_drop"] == ["ALL"]
    assert ollama["mem_limit"]


def test_the_weights_cannot_be_changed_while_the_model_serves() -> None:
    # A rebound web page can call every route of this API; a read-only volume
    # leaves it nothing to delete, replace or fill.
    assert SERVICES["ollama"]["volumes"] == ["ollama-models:/root/.ollama:${OLLAMA_VOLUME:-ro}"]


@pytest.mark.parametrize("viewer", ["prometheus", "grafana"])
@pytest.mark.parametrize("target", ["postgres", "redis", "mlflow"])
def test_dashboards_cannot_reach_the_registry_or_the_store(viewer: str, target: str) -> None:
    assert not networks(viewer) & networks(target)


def test_prometheus_still_reaches_the_api_and_the_api_its_dependencies() -> None:
    assert networks("prometheus") & networks("api")
    assert networks("grafana") & networks("prometheus")
    assert networks("api") & networks("redis") & networks("mlflow")


def test_the_prefect_api_is_closed_to_other_web_pages() -> None:
    environment = SERVICES["prefect"]["environment"]

    assert "*" not in environment["PREFECT_SERVER_API_CORS_ALLOWED_ORIGINS"]
    assert environment["PREFECT_SERVER_API_CSRF_PROTECTION_ENABLED"] == "true"


def test_every_published_port_stays_on_this_machine() -> None:
    published = [port for service in SERVICES.values() for port in service.get("ports", [])]

    assert published
    assert all(port.startswith("127.0.0.1:") for port in published)
