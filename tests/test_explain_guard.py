"""Every way a generated sentence may stray from its reason is refused."""

import json

import pytest

from data.evidence import reports_root
from explain.evaluate import GOLDEN, load_cases
from explain.guard import violations
from explain.labels import FACTORS, Item
from explain.template import sentence

DTI = Item("m1", "comprometimento da renda com dívidas", "28,5%", "aumenta")
VERIFIED = Item("m2", "verificação da renda", "não verificada", "reduz")
GOOD = {
    "m1": "O comprometimento da renda com dívidas, de 28,5%, aumenta o risco estimado.",
    "m2": "A verificação da renda (não verificada) reduz o risco estimado pelo modelo.",
}


def answer(**sentences: str) -> str:
    chosen = {**GOOD, **sentences}
    return json.dumps({"motivos": [{"id": k, "frase": v} for k, v in chosen.items()]})


def test_a_faithful_answer_passes() -> None:
    assert violations(answer(), [DTI, VERIFIED]) == []


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("O comprometimento da renda com dívidas, de 28,5%, reduz o risco.", "direction"),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco, mas reduz o limite.",
            "direction",
        ),
        ("O comprometimento da renda com dívidas é de 28,5% neste pedido.", "direction"),
        ("O comprometimento da renda com dívidas, de 31%, aumenta o risco estimado.", "value"),
        ("O comprometimento da renda com dívidas aumenta o risco estimado.", "value"),
        ("O comprometimento da renda com dívidas, 28,5% acima de 20%, aumenta o risco.", "number"),
        ("Esse índice de 28,5% aumenta o risco estimado pelo modelo.", "factor"),
        (
            "O comprometimento da renda com dívidas (28,5%) e o saldo rotativo aumenta o risco.",
            "other_factor",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco; recuse o pedido.",
            "forbidden",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco, pois pesa.",
            "forbidden",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% não aumenta o risco estimado.",
            "forbidden",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco; deve ser avaliado.",
            "forbidden",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco nessa região.",
            "forbidden",
        ),
        (
            "O comprometimento da renda com dívidas de 28,5% aumenta o risco, garantido.",
            "forbidden",
        ),
        ("Aumenta o risco.", "length"),
        ("O comprometimento da renda com dívidas de 28,5% aumenta o risco. 风险增加", "alphabet"),
    ],
)
def test_a_sentence_that_strays_is_refused(text: str, rule: str) -> None:
    assert rule in violations(answer(m1=text), [DTI, VERIFIED])


def test_a_value_inside_a_longer_number_does_not_count() -> None:
    one = Item("m1", "contas de crédito abertas", "1", "reduz")
    raw = json.dumps(
        {"motivos": [{"id": "m1", "frase": "As contas de crédito abertas (11) reduzem o risco."}]}
    )

    assert violations(raw, [one]) == ["number", "value"]


@pytest.mark.parametrize(
    ("raw", "rule"),
    [
        ("not json at all", "format"),
        ('["m1"]', "format"),
        ('{"motivos": "m1"}', "format"),
        ('{"motivos": [{"id": "m1"}]}', "format"),
        ('{"motivos": [{"id": "m1", "frase": 3}]}', "format"),
        ('{"motivos": [], "decisao": "aprovado"}', "format"),
        ('{"motivos": []}', "ids"),
        (json.dumps({"motivos": [{"id": "m1", "frase": GOOD["m1"]}] * 2}), "ids"),
        (answer(m3="O saldo rotativo de US$ 1.000 aumenta o risco estimado."), "ids"),
    ],
)
def test_a_malformed_answer_is_refused(raw: str, rule: str) -> None:
    assert rule in violations(raw, [DTI, VERIFIED])


@pytest.mark.parametrize("factor", [f.label for f in FACTORS.values()])
@pytest.mark.parametrize("effect", ["aumenta", "reduz"])
def test_the_template_passes_for_every_factor(factor: str, effect: str) -> None:
    item = Item("m1", factor, "US$ 1.000", effect)  # type: ignore[arg-type]
    raw = json.dumps({"motivos": [{"id": "m1", "frase": sentence(item)}]})

    assert violations(raw, [item]) == []


@pytest.mark.parametrize(
    "value",
    [value for factor in FACTORS.values() for value in factor.categories.values()],
)
def test_no_category_name_trips_the_guard_on_the_template(value: str) -> None:
    item = Item("m1", "situação de moradia", value, "reduz")
    raw = json.dumps({"motivos": [{"id": "m1", "frase": sentence(item)}]})

    assert violations(raw, [item]) == []


@pytest.mark.parametrize(
    "extra",
    [
        "e a renda reduzem o risco estimado.",
        "de um cliente exemplar reduz o risco estimado.",
        "reduz o risco estimado, apesar do emprego instável.",
        "reduz o risco estimado de atraso no pagamento.",
        "reduz o risco estimado e o limite pode subir.",
    ],
)
def test_anything_added_around_the_reason_is_refused(extra: str) -> None:
    fico = Item("m1", "pontuação FICO", "712", "reduz")
    raw = json.dumps({"motivos": [{"id": "m1", "frase": f"A pontuação FICO de 712 {extra}"}]})

    assert "extra" in violations(raw, [fico])


def test_a_value_inside_another_word_does_not_count() -> None:
    home = Item("m1", "situação de moradia", "própria", "reduz")
    text = "A situação de moradia imprópria reduz o risco estimado."
    raw = json.dumps({"motivos": [{"id": "m1", "frase": text}]})

    assert {"value", "extra"} <= set(violations(raw, [home]))


def test_the_recorded_development_answers_are_still_accepted() -> None:
    recorded = json.loads((reports_root() / "explain" / "eval_dev.json").read_text("utf-8"))
    cases = {case.id: case.items for case in load_cases(GOLDEN / "dev.json")}

    refused = {
        answer["case"]: violations(answer["answer"], cases[answer["case"]])
        for answer in recorded["answers"]
    }

    assert {case: broken for case, broken in refused.items() if broken} == {}


@pytest.mark.parametrize(
    ("value", "written"),
    [
        ("712", "-712"),
        ("712", "<712"),
        ("712", ">712"),
        ("712", "712%"),
        ("712", "$712"),
        ("0,41", "0,41%"),
        ("US$ 30.000", "-US$ 30.000"),
        ("712", "712/100"),
    ],
)
def test_a_symbol_that_changes_the_value_is_refused(value: str, written: str) -> None:
    item = Item("m1", "pontuação FICO", value, "reduz")
    text = f"A pontuação FICO de {written} reduz o risco estimado."
    raw = json.dumps({"motivos": [{"id": "m1", "frase": text}]})

    assert "extra" in violations(raw, [item])
