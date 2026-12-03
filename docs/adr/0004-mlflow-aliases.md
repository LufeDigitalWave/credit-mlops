# ADR-0004: aliases do MLflow no lugar de estágios

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O pedido original falava em modelo registrado como staging ou production. Os estágios do model registry estão deprecados desde o MLflow 2.9.

## Decisão
Usar os aliases `champion` e `challenger`. Promover é mover o alias, anotando a versão anterior na tag `previous_champion`; rollback é devolver o alias a essa versão. Cada movimento vai para `reports/pipelines/promotions.jsonl`.

No aceite (02/12/2026) saiu do texto a tag `stage` para leitura humana, prometida na proposta e nunca implementada.

## Alternativas consideradas
- Estágios: serão removidos em versão futura.
- Um modelo registrado por ambiente: não há ambientes neste projeto.

## Consequências
O serving consulta qual versão tem o alias `champion` e baixa o artefato dessa versão, lido pelo carregador restrito do ADR-0015. A trilha de promoção precisa ser gravada pelo flow, porque o alias sozinho não guarda histórico.
