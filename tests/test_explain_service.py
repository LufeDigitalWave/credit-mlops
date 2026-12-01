"""The model writes only when it can be verified; otherwise the template speaks."""

import json
from collections.abc import Sequence
from typing import Any

import pytest

from explain.client import ModelRefused, OllamaClient, request_body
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


def test_the_weights_are_checked_once_before_anything_is_generated() -> None:
    server = Server()
    model = client(server)

    assert model(ITEMS) == GOOD
    model(ITEMS)

    assert server.calls == ["tags", "chat", "chat"]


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
