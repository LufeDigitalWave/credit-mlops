"""The locked weights on the running server (needs the `llm` Compose profile)."""

import pytest

from explain.evaluate import GOLDEN, load_cases
from explain.guard import parse
from explain.run import locked_client


@pytest.mark.llm
def test_the_locked_model_answers_in_the_requested_shape() -> None:
    items = load_cases(GOLDEN / "dev.json")[1].items
    client = locked_client()

    pairs = parse(client(items))

    assert pairs is not None
    assert [key for key, _ in pairs] == [item.id for item in items]
