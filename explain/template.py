"""The fixed wording used whenever a generated one cannot be verified."""

from explain.labels import Item


def sentence(item: Item) -> str:
    name = item.factor[0].upper() + item.factor[1:]
    return f"{name}: {item.value}. Esse fator {item.effect} o risco estimado."
