"""One explanation: generated when it passes every check, the template otherwise."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from http.client import HTTPException
from typing import Literal

from explain.client import NoAnswer
from explain.guard import parse, violations
from explain.labels import Item
from explain.template import sentence

Generate = Callable[[Sequence[Item]], str]


@dataclass(frozen=True)
class Explanation:
    source: Literal["model", "template"]
    sentences: list[str]
    # Rules the generated answer broke; empty when it was used or never asked for.
    violations: list[str]
    raw: str | None = None


def explain(items: Sequence[Item], generate: Generate | None) -> Explanation:
    fallback = [sentence(item) for item in items]
    if generate is None or not items:
        return Explanation("template", fallback, [])
    try:
        raw = generate(items)
    # Wrong weights (ModelRefused) are not caught: that must be seen, not papered over.
    except (OSError, HTTPException, ValueError, KeyError, NoAnswer):
        return Explanation("template", fallback, ["unavailable"])
    broken = violations(raw, items)
    if broken:
        return Explanation("template", fallback, broken, raw)
    written = dict(parse(raw) or [])
    return Explanation("model", [written[item.id] for item in items], [], raw)
