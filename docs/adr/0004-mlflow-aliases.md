# ADR-0004: aliases do MLflow no lugar de estágios

- **Status:** proposta
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O pedido original falava em modelo registrado como staging ou production. Os estágios do model registry estão deprecados desde o MLflow 2.9.

## Decisão
Usar os aliases `champion` e `challenger`, com a tag `stage` para leitura humana. Promover é mover o alias; rollback é devolvê-lo à versão anterior, registrada em log.

## Alternativas consideradas
- Estágios: serão removidos em versão futura.
- Um modelo registrado por ambiente: não há ambientes neste projeto.

## Consequências
O serving resolve `models:/<nome>@champion`. A trilha de promoção precisa ser gravada pelo flow, porque o alias sozinho não guarda histórico.
