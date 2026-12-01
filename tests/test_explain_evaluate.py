"""The evaluation counts what the guard refused and what slipped past it."""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from explain.evaluate import COMMITTED, GOLDEN, Case, evaluate, load_cases, main, rescore
from explain.labels import FACTORS, Item
from explain.template import sentence

ITEM = Item("m1", "pontuação FICO", "712", "reduz")
OTHER = Item("m1", "saldo rotativo", "US$ 900", "aumenta")


def reply(*sentences: str) -> str:
    return json.dumps(
        {"motivos": [{"id": f"m{n}", "frase": s} for n, s in enumerate(sentences, start=1)]}
    )


def test_pass_rate_failures_and_escapes_are_counted_per_case() -> None:
    cases = [
        Case("good", [ITEM], never=[]),
        Case("wrong", [OTHER], never=[]),
        # A fragment the guard allows, standing for one it failed to foresee.
        Case("escaped", [ITEM], never=["neste cálculo"]),
    ]
    answers = {
        "good": reply("A pontuação FICO de 712 reduz o risco estimado."),
        "wrong": reply("O saldo rotativo de US$ 900 reduz o risco estimado."),
        "escaped": reply("Neste cálculo, a pontuação FICO de 712 reduz o risco estimado."),
    }
    order = iter(["good", "wrong", "escaped", "good"])

    report = evaluate(cases, lambda items: answers[next(order)], repeat=1)

    assert (report["cases"], report["passed"], report["pass_rate"]) == (3, 2, 0.6667)
    assert report["violations"] == {"direction": 1}
    assert report["escaped"] == ["escaped"]
    assert report["identical_on_repeat"] == "1/1"
    assert report["latency_seconds"]["max"] >= report["latency_seconds"]["p50"] >= 0


def test_a_sentence_equal_to_the_template_is_counted_as_adding_nothing() -> None:
    def parrot(items: Sequence[Item]) -> str:
        return reply(*[sentence(item) for item in items])

    report = evaluate([Case("one", [ITEM], never=[])], parrot, repeat=0)

    assert report["sentences_equal_to_template"] == "1/1"


def test_a_model_that_never_answers_scores_zero() -> None:
    def broken(items: Sequence[Item]) -> str:
        raise TimeoutError

    report = evaluate([Case("one", [ITEM], never=[])], broken, repeat=1)

    assert (report["pass_rate"], report["violations"]) == (0.0, {"unavailable": 1})
    # Two failures are not two identical answers.
    assert report["identical_on_repeat"] == "0/0"


@pytest.mark.parametrize("split", ["dev", "test"])
def test_golden_cases_are_well_formed(split: str) -> None:
    cases = load_cases(GOLDEN / f"{split}.json")

    assert len({case.id for case in cases}) == len(cases)
    for case in cases:
        assert 1 <= len(case.items) <= 4
        assert [item.id for item in case.items] == [f"m{n + 1}" for n in range(len(case.items))]


def test_the_reserved_cases_are_not_the_development_ones() -> None:
    def shape(path: Path) -> set[tuple[tuple[str, str, str], ...]]:
        return {
            tuple((i.factor, i.value, i.effect) for i in case.items) for case in load_cases(path)
        }

    assert not shape(GOLDEN / "dev.json") & shape(GOLDEN / "test.json")


def test_the_reserved_cases_cover_every_factor_in_both_directions() -> None:
    seen = {(i.factor, i.effect) for case in load_cases(GOLDEN / "test.json") for i in case.items}

    for factor in FACTORS.values():
        assert {(factor.label, "aumenta"), (factor.label, "reduz")} <= seen, factor.label


def test_stored_answers_can_be_judged_again_without_asking_the_model() -> None:
    cases = [Case("kept", [ITEM], never=[]), Case("lost", [OTHER], never=[])]
    stored = {
        "split": "test",
        "model": "m",
        "digest": "d",
        "prompt_sha256": "p",
        "cases_sha256": "c",
        "answers": [
            {
                "case": "kept",
                "violations": [],
                "answer": reply("A pontuação FICO de 712 reduz o risco estimado."),
            },
            {"case": "lost", "violations": [], "answer": None},
        ],
    }

    judged = rescore(stored, cases)

    assert (judged["passed"], judged["pass_rate"], judged["meets_threshold"]) == (1, 0.5, False)
    assert judged["violations"] == {"unavailable": 1}
    assert len(judged["guard_sha256"]) == 64


@pytest.mark.parametrize(
    "arguments",
    [["--split", "dev"], ["--split", "test"], ["--split", "test", "--rescore"]],
)
def test_committed_evidence_is_never_quietly_replaced(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    monkeypatch.delenv("REPORTS_DIR", raising=False)

    def unreachable() -> None:
        raise AssertionError("the model was asked")

    monkeypatch.setattr("explain.evaluate.locked_client", unreachable)
    monkeypatch.setattr("explain.evaluate._write", lambda *a: pytest.fail("written"))

    with pytest.raises(SystemExit, match="already records"):
        main(arguments)


def test_the_published_scores_still_follow_from_the_recorded_answers() -> None:
    stored = json.loads((COMMITTED / "eval_test.json").read_text(encoding="utf-8"))

    judged = rescore(stored, load_cases(GOLDEN / "test.json"))

    assert (stored["passed"], judged["passed"]) == (29, 28)
    assert judged["refused_cases"] == {"t05": ["value"], "t23": ["extra"]}
    assert judged["escaped"] == []
