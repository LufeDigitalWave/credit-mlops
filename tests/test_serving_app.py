"""The online API: contract, refusals, logs and metrics."""

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from serving.core import ModelProvider
from serving.online.app import create_app
from tests.serving_fakes import Features, decider


def client_with(features: Features, loaded: bool = True) -> TestClient:
    provider = ModelProvider(lambda: "7", decider)
    if loaded:
        provider.refresh()
    return TestClient(create_app(provider, features), base_url="http://localhost")


def score(client: TestClient, body: Any) -> Any:
    return client.post("/v1/score", json=body)


def test_score_returns_probability_decision_and_versions() -> None:
    response = score(client_with(Features()), {"loan_id": 1})

    assert response.status_code == 200
    assert response.json() == {
        "loan_id": 1,
        "probability_of_default": 0.1,
        "decision": "approve",
        "cutoff": 0.2,
        "model_version": "7",
        "feature_month": "2016-01",
    }


def test_rejection_above_the_cutoff() -> None:
    assert score(client_with(Features()), {"loan_id": 2}).json()["decision"] == "reject"


def test_unknown_loan_is_404_and_gets_no_probability() -> None:
    response = score(client_with(Features()), {"loan_id": 99})

    assert response.status_code == 404
    assert "probability_of_default" not in response.text


def test_a_loan_with_a_missing_value_is_still_scored() -> None:
    response = score(client_with(Features()), {"loan_id": 3})

    assert response.status_code == 200
    assert response.json()["probability_of_default"] == 0.5


def test_row_from_another_month_than_the_load_is_refused() -> None:
    response = score(client_with(Features()), {"loan_id": 4})

    assert response.status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"loan_id": "1"},
        {"loan_id": 1.5},
        {"loan_id": 0},
        {"loan_id": -3},
        {"loan_id": 2**70},
        {"loan_id": True},
        {"loan_id": 1, "extra": "field"},
        [1],
    ],
)
def test_invalid_input_is_rejected(body: Any) -> None:
    assert score(client_with(Features()), body).status_code == 422


def test_oversized_body_is_refused_before_parsing() -> None:
    response = score(client_with(Features()), {"loan_id": 1, "padding": "x" * 5000})

    assert response.status_code == 413


def test_without_a_model_the_service_is_alive_but_not_ready() -> None:
    client = client_with(Features(), loaded=False)

    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503
    assert score(client, {"loan_id": 1}).status_code == 503


def test_without_loaded_features_the_service_is_not_ready() -> None:
    features = Features()
    features.month = None
    client = client_with(features)

    assert client.get("/ready").status_code == 503
    assert score(client, {"loan_id": 1}).status_code == 503


def test_ready_reports_model_and_load_month() -> None:
    response = client_with(Features()).get("/ready")

    assert response.status_code == 200
    assert response.json() == {"model_version": "7", "feature_month": "2016-01", "cutoff": 0.2}


def test_store_failure_is_503_without_leaking_details() -> None:
    features = Features()
    features.error = ConnectionError("redis://secret-host:6379 refused")

    response = score(client_with(features), {"loan_id": 1})

    assert response.status_code == 503
    assert "secret-host" not in response.text


def test_logs_carry_no_loan_id_and_no_feature_value(caplog: pytest.LogCaptureFixture) -> None:
    features = Features()
    features.rows[987654321] = (13.57, "2016-01")
    with caplog.at_level(logging.INFO, logger="serving"):
        score(client_with(features), {"loan_id": 987654321})

    text = "\n".join(record.getMessage() for record in caplog.records)
    assert '"route": "/v1/score"' in text
    assert '"status": 200' in text
    assert "987654321" not in text
    assert "13.57" not in text and "0.1357" not in text


def test_metrics_count_requests_decisions_and_scores() -> None:
    client = client_with(Features())
    score(client, {"loan_id": 1})
    score(client, {"loan_id": 2})
    score(client, {"loan_id": 99})

    text = client.get("/metrics").text

    assert 'credit_requests_total{route="/v1/score",status="200"} 2.0' in text
    assert 'credit_requests_total{route="/v1/score",status="404"} 1.0' in text
    assert 'credit_decisions_total{decision="approve"} 1.0' in text
    assert "credit_score_probability_count 2.0" in text
    assert "credit_model_version 7.0" in text


def test_unknown_routes_do_not_create_new_metric_labels() -> None:
    client = client_with(Features())
    client.get("/wp-admin/anything-123")

    assert "wp-admin" not in client.get("/metrics").text


def test_each_app_counts_only_its_own_requests() -> None:
    import features.online  # noqa: F401 - importing Feast is what switched the mode

    first, second = client_with(Features()), client_with(Features())
    score(first, {"loan_id": 1})

    assert 'status="200"} 1.0' not in second.get("/metrics").text


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "api:8000"])
def test_the_names_the_stack_uses_are_accepted(host: str) -> None:
    assert client_with(Features()).get("/ready", headers={"host": host}).status_code == 200


def test_another_host_name_gets_no_score_and_no_metrics() -> None:
    client = client_with(Features())
    foreign = {"host": "attacker.example"}

    scored = client.post("/v1/score", json={"loan_id": 1}, headers=foreign)

    assert scored.status_code == 400
    assert "probability_of_default" not in scored.text
    assert client.get("/metrics", headers=foreign).status_code == 400


@pytest.mark.parametrize("path", ["/docs", "/redoc"])
def test_no_page_loads_scripts_from_elsewhere(path: str) -> None:
    assert client_with(Features()).get(path).status_code == 404
