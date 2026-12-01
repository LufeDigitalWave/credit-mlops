"""Standard-library client for the local Ollama server, bound to the locked weights."""

import json
import urllib.request
from collections.abc import Callable, Sequence
from typing import Any

from explain.labels import Item

OLLAMA_URL = "http://127.0.0.1:11434"
OPTIONS: dict[str, Any] = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 400}
Send = Callable[[str, "dict[str, Any] | None"], "dict[str, Any]"]


class ModelRefused(RuntimeError):
    """The server does not hold the weights that were evaluated."""


class NoAnswer(RuntimeError):
    """The model did not finish an answer."""


def http(url: str, body: dict[str, Any] | None) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(  # noqa: S310 - local URL
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
        result: dict[str, Any] = json.load(response)
    return result


def request_body(model: str, system: str, items: Sequence[Item]) -> dict[str, Any]:
    """Only the reasons leave the pipeline: no id, probability, cutoff or decision."""
    reasons = [
        {
            "id": item.id,
            "fator": item.factor,
            "valor": item.value,
            "efeito": f"{item.effect} o risco",
        }
        for item in items
    ]
    sentence = {
        "type": "object",
        "properties": {
            "id": {"type": "string", "enum": [item.id for item in items]},
            "frase": {"type": "string"},
        },
        "required": ["id", "frase"],
        "additionalProperties": False,
    }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps({"motivos": reasons}, ensure_ascii=False)},
        ],
        "format": {
            "type": "object",
            "properties": {
                "motivos": {
                    "type": "array",
                    "items": sentence,
                    "minItems": len(items),
                    "maxItems": len(items),
                }
            },
            "required": ["motivos"],
            "additionalProperties": False,
        },
        "options": OPTIONS,
        "think": False,
        "stream": False,
        "keep_alive": "5m",
    }


class OllamaClient:
    def __init__(self, url: str, model: str, digest: str, system: str, send: Send = http) -> None:
        self.url, self.model, self.digest, self.system = url, model, digest, system
        self._send = send
        self._verified = False

    def verify(self) -> None:
        listed = self._send(f"{self.url}/api/tags", None)["models"]
        found = {entry["name"]: entry["digest"] for entry in listed}
        if found.get(self.model) != self.digest:
            raise ModelRefused(
                f"{self.model} on the server is {found.get(self.model)}, "
                f"the evaluated weights are {self.digest}"
            )
        self._verified = True

    def __call__(self, items: Sequence[Item]) -> str:
        if not self._verified:
            self.verify()
        reply = self._send(f"{self.url}/api/chat", request_body(self.model, self.system, items))
        if reply.get("done_reason") != "stop":
            raise NoAnswer(f"answer ended with {reply.get('done_reason')}")
        return str(reply["message"]["content"])
