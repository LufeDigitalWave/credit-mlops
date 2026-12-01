"""The model writes only when it can be verified; otherwise the template speaks."""

import json
import threading
import urllib.request
from collections.abc import Sequence
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from explain.client import ModelRefused, OllamaClient, http, ollama_url, request_body
from explain.labels import Item
from explain.service import explain
from explain.template import sentence

ITEMS = [Item("m1", "pontuação FICO", "712", "reduz")]
GOOD = json.dumps(
    {"motivos": [{"id": "m1", "frase": "A pontuação FICO de 712 reduz o risco estimado."}]}
)


def test_a_verified_answer_is_used() -> None:
    result = explain(ITEMS, lambda items: GOOD)

    assert (result.source, result.violations) == ("model", [])
    assert result.sentences == ["A pontuação FICO de 712 reduz o risco estimado."]


def test_a_rejected_answer_falls_back_to_the_template_and_says_why() -> None:
    bad = GOOD.replace("reduz", "aumenta")

    result = explain(ITEMS, lambda items: bad)

    assert (result.source, result.violations) == ("template", ["direction"])
    assert result.sentences == [sentence(ITEMS[0])]


def test_a_model_that_does_not_answer_falls_back_to_the_template() -> None:
    def broken(items: Sequence[Item]) -> str:
        raise TimeoutError("no answer")

    result = explain(ITEMS, broken)

    assert (result.source, result.violations) == ("template", ["unavailable"])


def test_without_a_model_the_template_is_the_answer() -> None:
    result = explain(ITEMS, None)

    assert (result.source, result.violations) == ("template", [])


def test_nothing_to_explain_never_reaches_the_model() -> None:
    def forbidden(items: Sequence[Item]) -> str:
        raise AssertionError("called")

    assert explain([], forbidden).sentences == []


def test_sentences_follow_the_order_of_the_reasons() -> None:
    items = [*ITEMS, Item("m2", "saldo rotativo", "US$ 900", "aumenta")]
    raw = json.dumps(
        {
            "motivos": [
                {"id": "m2", "frase": "O saldo rotativo de US$ 900 aumenta o risco estimado."},
                {"id": "m1", "frase": "A pontuação FICO de 712 reduz o risco estimado."},
            ]
        }
    )

    assert explain(items, lambda _: raw).sentences[0].startswith("A pontuação")


def test_the_model_receives_the_reasons_and_nothing_else() -> None:
    body = request_body("some:model", "system text", ITEMS)

    assert json.loads(body["messages"][1]["content"]) == {
        "motivos": [
            {"id": "m1", "fator": "pontuação FICO", "valor": "712", "efeito": "reduz o risco"}
        ]
    }
    assert [message["role"] for message in body["messages"]] == ["system", "user"]
    assert (body["think"], body["stream"]) == (False, False)
    assert body["options"]["temperature"] == 0
    assert body["format"]["properties"]["motivos"]["items"]["properties"]["id"]["enum"] == ["m1"]


class Server:
    def __init__(self, digest: str = "abc") -> None:
        self.digest = digest
        self.calls: list[str] = []

    def __call__(self, url: str, body: dict[str, Any] | None) -> dict[str, Any]:
        self.calls.append(url.rsplit("/api/", 1)[1])
        if body is None:
            return {"models": [{"name": "some:model", "digest": self.digest}]}
        return {"message": {"role": "assistant", "content": GOOD}, "done_reason": "stop"}


def client(server: Server, digest: str = "abc") -> OllamaClient:
    return OllamaClient("http://127.0.0.1:11434", "some:model", digest, "system", send=server)


def test_the_weights_are_checked_before_every_generation() -> None:
    server = Server()
    model = client(server)

    assert model(ITEMS) == GOOD
    server.digest = "swapped meanwhile"
    with pytest.raises(ModelRefused):
        model(ITEMS)

    assert server.calls == ["tags", "chat", "tags"]


@pytest.mark.parametrize("server", [Server(digest="other"), Server()])
def test_weights_other_than_the_locked_ones_are_refused(server: Server) -> None:
    locked = "abc" if server.digest == "other" else "different"

    with pytest.raises(ModelRefused):
        client(server, locked)(ITEMS)

    assert server.calls == ["tags"]


def test_a_cut_off_answer_is_not_an_answer() -> None:
    class Truncated(Server):
        def __call__(self, url: str, body: dict[str, Any] | None) -> dict[str, Any]:
            reply = super().__call__(url, body)
            if body is not None:
                reply["done_reason"] = "length"
            return reply

    assert explain(ITEMS, client(Truncated())).violations == ["unavailable"]


@pytest.mark.parametrize("message", [None, "text", {"content": None}, {}])
def test_a_malformed_reply_falls_back_to_the_template(message: Any) -> None:
    class Odd(Server):
        def __call__(self, url: str, body: dict[str, Any] | None) -> dict[str, Any]:
            reply = super().__call__(url, body)
            if body is not None:
                reply["message"] = message
            return reply

    assert explain(ITEMS, client(Odd())).violations == ["unavailable"]


def test_a_connection_cut_in_the_middle_falls_back_to_the_template() -> None:
    def cut(items: Sequence[Item]) -> str:
        raise IncompleteRead(b"half")

    assert explain(ITEMS, cut).violations == ["unavailable"]


@pytest.mark.parametrize(
    ("configured", "expected"),
    [(None, "http://127.0.0.1:11434"), ("12000", "http://127.0.0.1:12000")],
)
def test_the_client_follows_the_port_given_to_compose(
    monkeypatch: pytest.MonkeyPatch, configured: str | None, expected: str
) -> None:
    monkeypatch.delenv("OLLAMA_PORT", raising=False)
    if configured:
        monkeypatch.setenv("OLLAMA_PORT", configured)

    assert ollama_url() == expected


class _Local(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"models": []}')

    def log_message(self, *arguments: Any) -> None:
        pass


def test_reasons_never_travel_through_a_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    server = HTTPServer(("127.0.0.1", 0), _Local)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # A proxy that does not exist: any request sent to it fails.
    for name in ("http_proxy", "HTTP_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(urllib.request, "_opener", None, raising=False)
    try:
        assert http(f"http://127.0.0.1:{server.server_port}/api/tags", None) == {"models": []}
    finally:
        server.shutdown()
