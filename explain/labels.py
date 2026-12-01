"""Portuguese names and value formats of the features a model may be explained on.

Categories are translated from a fixed list, so no text coming from the dataset
reaches a prompt or an explanation.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from features.store import APPLICATION_VIEW

MISSING_VALUE = "valor ausente"
OTHER_CATEGORY = "outra categoria"
Effect = Literal["aumenta", "reduz"]


class UnsupportedModel(RuntimeError):
    """The model, or one of its columns, cannot be explained faithfully."""


@dataclass(frozen=True)
class Reason:
    column: str
    # Log-odds relative to the model's average: positive raises the risk.
    contribution: float


@dataclass(frozen=True)
class Item:
    """One reason as a person, or a language model, is allowed to see it."""

    id: str
    factor: str
    value: str
    effect: Effect


def _decimal(value: float, places: int) -> str:
    # Brazilian separators: 1.234,5
    return f"{value:,.{places}f}".translate(str.maketrans(",.", ".,"))


def _money(value: float) -> str:
    return f"US$ {_decimal(value, 0)}"


def _percent(value: float) -> str:
    return f"{_decimal(value, 1)}%"


def _ratio(value: float) -> str:
    return _decimal(value, 2)


def _count(value: float) -> str:
    return _decimal(value, 0)


def _months(value: float) -> str:
    return f"{_decimal(value, 0)} meses"


@dataclass(frozen=True)
class Factor:
    label: str
    number: Callable[[float], str] = _count
    categories: Mapping[str, str] = field(default_factory=dict)

    def write(self, value: object) -> str:
        if pd.isna(value) or value == "missing":  # type: ignore[call-overload]
            return MISSING_VALUE
        if self.categories:
            return self.categories.get(str(value), OTHER_CATEGORY)
        return self.number(float(value))  # type: ignore[arg-type]


_EMPLOYMENT = {
    "< 1 year": "menos de 1 ano",
    "1 year": "1 ano",
    **{f"{years} years": f"{years} anos" for years in range(2, 10)},
    "10+ years": "10 anos ou mais",
}
_HOUSING = {"MORTGAGE": "financiada", "OWN": "própria", "RENT": "alugada"}
_PURPOSE = {
    "car": "carro",
    "credit_card": "cartão de crédito",
    "debt_consolidation": "consolidação de dívidas",
    "educational": "educação",
    "home_improvement": "reforma da casa",
    "house": "compra de casa",
    "major_purchase": "compra de maior valor",
    "medical": "despesa médica",
    "moving": "mudança",
    "renewable_energy": "energia renovável",
    "small_business": "pequeno negócio",
    "vacation": "viagem",
    "wedding": "casamento",
}
_VERIFICATION = {
    "Not Verified": "não verificada",
    "Source Verified": "verificada na fonte",
    "Verified": "verificada",
}

FACTORS: dict[str, Factor] = {
    f"{APPLICATION_VIEW}__{name}": factor
    for name, factor in {
        "loan_amnt": Factor("valor solicitado", _money),
        "annual_inc": Factor("renda anual declarada", _money),
        "dti": Factor("comprometimento da renda com dívidas", _percent),
        "loan_to_income": Factor("peso do pedido sobre a renda", _ratio),
        "fico_mean": Factor("pontuação FICO"),
        "emp_length": Factor("tempo no emprego", categories=_EMPLOYMENT),
        "home_ownership": Factor("situação de moradia", categories=_HOUSING),
        "app_purpose": Factor("finalidade do empréstimo", categories=_PURPOSE),
        "credit_history_months": Factor("tempo de histórico de crédito", _months),
        "delinq_2yrs": Factor("atrasos nos últimos dois anos"),
        "inq_last_6mths": Factor("consultas de crédito recentes"),
        "open_acc": Factor("contas de crédito abertas"),
        "pub_rec": Factor("registros públicos negativos"),
        "revol_bal": Factor("saldo rotativo", _money),
        "revol_util": Factor("uso do limite rotativo", _percent),
        "total_acc": Factor("total de contas de crédito"),
        "pub_rec_bankruptcies": Factor("falências registradas"),
        "verification_status": Factor("verificação da renda", categories=_VERIFICATION),
    }.items()
}


def items_for(reasons: Sequence[Reason], row: pd.Series) -> list[Item]:
    """The reasons of one application, with names and values written by the code."""
    items = []
    for number, reason in enumerate(reasons, start=1):
        factor = FACTORS.get(reason.column)
        if factor is None:
            raise UnsupportedModel(f"no Portuguese name for column {reason.column}")
        items.append(
            Item(
                f"m{number}",
                factor.label,
                factor.write(row[reason.column]),
                "aumenta" if reason.contribution > 0 else "reduz",
            )
        )
    return items
