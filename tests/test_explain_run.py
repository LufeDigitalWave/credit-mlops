"""The report a credit analyst reads: facts from the code, wording from either source."""

import json

import pandas as pd
import pytest

from decision.profit import Economics
from explain.run import report, use_model
from serving.core import Decider
from tests.test_explain_reasons import trained
from training.model import fit_lightgbm


def decider_and_row(cutoff: float) -> tuple[Decider, pd.DataFrame]:
    model, frame = trained(fit_lightgbm)
    row = frame.iloc[[0]].assign(loan_id=42)
    return Decider(model, cutoff, Economics(1.0, 4.0)), row


@pytest.mark.parametrize(("cutoff", "decision"), [(1.0, "aprovado"), (0.0, "recusado")])
def test_the_code_states_the_decision_and_the_numbers(cutoff: float, decision: str) -> None:
    decider, row = decider_and_row(cutoff)

    text = report(decider, row, None)

    probability = float(decider.model.score(row)[0])
    assert "Pedido 42" in text and "versão 9" in text
    assert f"Decisão: {decision}." in text
    assert f"{probability * 100:.1f}%".replace(".", ",") in text
    assert "texto padrão" in text
    assert "Esse fator" in text
    assert "Não são causas" in text


def test_a_refused_generated_text_is_reported_as_such() -> None:
    decider, row = decider_and_row(0.5)

    text = report(decider, row, lambda items: json.dumps({"motivos": []}))

    assert "texto padrão (o texto gerado foi recusado: ids)" in text


@pytest.mark.parametrize(
    ("configured", "flag", "expected"),
    [(False, None, False), (True, None, True), (False, True, True), (True, False, False)],
)
def test_the_flag_overrides_the_recorded_setting(
    configured: bool, flag: bool | None, expected: bool
) -> None:
    assert use_model(flag, configured) is expected
