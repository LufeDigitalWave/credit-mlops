# Post-mortem: a recarga do Redis mantinha valores antigos em silêncio

Achado durante o desenvolvimento, em 30/11/2026. Não houve produção, usuário nem decisão de crédito afetada. Formato sem culpados: descreve decisões e sinais.

## Resumo

Carregar de novo o Redis por cima de uma carga anterior não trocava as linhas cujo carimbo de data não fosse mais novo que o gravado. Nenhum erro aparecia. A conferência de paridade entre offline e online pegou o problema. A consequência, não observada porque a API ainda não existia na Fase 2: treino leria o valor certo no offline e um serving sobre o Redis pontuaria com o antigo.

## Como apareceu

Depois de renomear uma coluna, a paridade acusou três colunas vazias no online ([ADR-0008](adr/0008-feature-design.md)). O registro do momento não guardou quais eram as colunas nem a hora exata; a correção foi commitada em 30/11, 22:43 (`c233775`), cerca de uma hora depois da primeira versão da comparação (`17960f1`, 21:48).

## Causa

O online store de Redis do Feast descarta, sem aviso, uma linha cujo `event_timestamp` não é mais novo que o já gravado (`feast/infra/online_stores/redis.py`, versão 0.68). A premissa do projeto era que materializar de novo sobrescreveria.

O mesmo comportamento atinge três situações comuns aqui: coluna nova ou renomeada, correção de um valor na origem para o mesmo mês e volta do relógio simulado.

## Correção

`features.store.rebuild` registra as visões, apaga o online e registra de novo, e o `features.run` carrega a partir do vazio. O estado do Redis passa a ser exatamente o da data materializada.

| Alternativa | Por que não |
|---|---|
| `skip_dedup` no Redis | sobrescreve, mas deixa chaves de datas posteriores depois de voltar o relógio |

## Verificação

| O quê | Evidência |
|---|---|
| Teste que reproduz: corrige um valor, recarrega, vê a diferença, reconstrói e vê a diferença sumir | `tests/test_store.py::test_rebuild_replaces_values_that_a_plain_reload_would_keep` (integração, pede Redis) |
| Paridade depois de voltar o relógio para 2014-01 | 1.000 de 11.495 pedidos sem diferença e 12.415 chaves, sem resto da carga anterior (`features.run --as-of 2014-01`, [Fase 2](changes/2026-11-30-fase-2.md)) |
| Paridade de um mês inteiro, mais tarde, pela API | 22.675 pedidos sem decisão diferente (`reports/serving/parity_v7_2016-01.json`) |

## O que funcionou

- A paridade comparava valor a valor as duas leituras. Uma conferência só de contagem de chaves não veria o valor antigo.
- A correção veio com um teste contra o Redis real, porque o comportamento é do store de Redis.

## O que não funcionou ou ficou cego

- Nada no Feast avisou: a materialização terminava com sucesso.
- A paridade da Fase 2 é uma amostra de 1.000 pedidos.
- Durante a reconstrução o online fica vazio. A API responde 503 enquanto o mês carregado não está gravado ([ADR-0012](adr/0012-serving.md)), e a revisão do release ainda achou a carga marcada como servida antes da paridade, corrigida no commit `cde593c` ([changelog](../CHANGELOG.md), 1.0.0).

## Limite da solução

Reconstruir do zero serve para um ambiente local. Em produção a carga seria incremental, e uma mudança de definição pediria uma versão nova da visão. Isso não foi implementado.
