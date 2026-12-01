"""Deterministic checks on generated sentences. Anything not provably faithful is refused.

The rules are narrow on purpose: a refused good sentence costs a template, an
accepted wrong one misleads whoever reads it. They check facts and vocabulary,
not whether the prose is good.
"""

import json
import re
from collections.abc import Sequence

from explain.labels import FACTORS, Item

MIN_LENGTH, MAX_LENGTH = 20, 220
ALPHABET = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9 .,;:()%$'\"“”\u2018\u2019\-/<>]*")
# The phrase each direction must use, and every word that would suggest it.
PHRASE = {
    "aumenta": re.compile(r"\b(aumenta|aumentam|eleva|elevam) o risco\b"),
    "reduz": re.compile(r"\b(reduz|reduzem|diminui|diminuem) o risco\b"),
}
WORDS = {
    "aumenta": re.compile(r"\b(aument|elev|ampli|agrav)\w*"),
    "reduz": re.compile(r"\b(reduz|reduç|redut|diminu|atenu|mitig)\w*"),
}
OPPOSITE = {"aumenta": "reduz", "reduz": "aumenta"}
FORBIDDEN = re.compile(
    r"\b("
    # negation
    r"não|nem|nunca|sem|nenhum\w*|"
    # the decision belongs to the code
    r"aprov\w*|recus\w*|reprov\w*|negad\w*|negar|aceit\w*|conced\w*|"
    # advice
    r"deve|devem|deveria\w*|recomend\w*|suger\w*|sugest\w*|aconselh\w*|precisa\w*|consider\w*|"
    # promises and the future
    r"garant\w*|certamente|certeza|sempre|vai|vão|irá|irão|será|serão|"
    # causality: a contribution is not a cause
    r"caus\w*|porque|pois|devido|provoc\w*|leva a|levam a|por isso|resulta\w*|consequ\w*|"
    # judgements about the person
    r"calote\w*|inadimpl\w*|pagador\w*|confiáve\w*|fraude\w*|bom|boa|mau|ruim|"
    # personal and geographic attributes
    r"idade|gênero|sexo|raça|religi\w*|estado civil|cidade|regi[ãõ]\w*|bairro|cep|"
    r"endereço|nacionalidade|imigra\w*|mulher|homem"
    r")\b"
)
LABELS = tuple(factor.label.casefold() for factor in FACTORS.values())
# The only words allowed around the name, the value and the direction phrase. A
# list of forbidden words cannot foresee every claim; this one leaves no room for one.
FILLER = frozenset(
    # Kept as running text: a list literal would be one word per line.
    "a as o os um uma de do da dos das no na em com para por e é "  # noqa: SIM905
    "este esta esse essa neste nesta nesse nessa "
    "valor fator cálculo pedido caso modelo pelo pela estimado estimada".split()
)

SYMBOLS = re.compile(r"[%$<>/\\\-]")


def _sentence_violations(text: str, item: Item) -> set[str]:
    found: set[str] = set()
    if not MIN_LENGTH <= len(text) <= MAX_LENGTH:
        found.add("length")
    if not ALPHABET.fullmatch(text):
        found.add("alphabet")
    folded = text.casefold()
    label = item.factor.casefold()
    if label not in folded:
        found.add("factor")
    rest = folded.replace(label, " ")
    # The value counts only on its own, never inside a longer number or word.
    value = re.compile(rf"(?<![\w.,]){re.escape(item.value.casefold())}(?!\w|[.,]\d)")
    rest, mentions = value.subn(" ", rest)
    if not mentions:
        found.add("value")
    if re.search(r"\d", rest):
        found.add("number")
    if any(other != label and other in rest for other in LABELS):
        found.add("other_factor")
    if not PHRASE[item.effect].search(rest) or WORDS[OPPOSITE[item.effect]].search(rest):
        found.add("direction")
    if FORBIDDEN.search(rest):
        found.add("forbidden")
    around = rest
    for phrase in PHRASE.values():
        around = phrase.sub(" ", around)
    # A sign, a unit or a comparison next to the value changes what it says.
    if set(re.findall(r"[^\W\d_]+", around)) - FILLER or SYMBOLS.search(around):
        found.add("extra")
    return found


def parse(raw: str) -> list[tuple[str, str]] | None:
    """(id, sentence) pairs, or None when the answer has any other shape."""
    try:
        content = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(content, dict) or set(content) != {"motivos"}:
        return None
    entries = content["motivos"]
    if not isinstance(entries, list):
        return None
    pairs = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"id", "frase"}:
            return None
        if not all(isinstance(value, str) for value in entry.values()):
            return None
        pairs.append((entry["id"], entry["frase"].strip()))
    return pairs


def violations(raw: str, items: Sequence[Item]) -> list[str]:
    """Names of the rules an answer breaks; empty means it can be shown."""
    pairs = parse(raw)
    if pairs is None:
        return ["format"]
    expected = {item.id: item for item in items}
    if sorted(key for key, _ in pairs) != sorted(expected):
        return ["ids"]
    found: set[str] = set()
    for key, text in pairs:
        found |= _sentence_violations(text, expected[key])
    return sorted(found)
