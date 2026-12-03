# ADR-0008: desenho das features, do store e da prova contra vazamento

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O dataset tem uma linha por pedido e nenhum histórico por cliente. O point-in-time join do Feast só garante que o carimbo de uma linha é anterior à decisão; não sabe de que dados o valor saiu.

## Decisão

### Visões
| Visão | Chave | Conteúdo |
|---|---|---|
| `application_features` | `loan_id` | dados do pedido e três derivadas (histórico de crédito em meses, empréstimo sobre renda, FICO médio) |
| `zip_stats`, `state_stats`, `purpose_stats` | `zip3`, `state`, `loan_purpose` | participação nos pedidos e médias dos 12 meses anteriores; taxa de maus dos resultados já conhecidos |

A contagem de resultados conhecidos (`known_outcomes`) fica na tabela e não é servida: só cresce, e diria a data ao modelo.

Serviço `credit_risk_v1` reúne as quatro.

### Convenção de mês
A linha do mês M usa pedidos anteriores a M e rótulos com `label_available_at` até o dia 1 de M. Pedidos do mesmo mês não se enxergam. Há uma linha por segmento e mês, a partir do mês seguinte à primeira aparição.

### Um caminho de transformação
As features são calculadas uma vez em `features/build.py` e gravadas em Parquet; offline e online leem o mesmo valor.

### Prova contra vazamento
Detector por invariância (`features/leakage.py`): o construtor roda de novo num mundo em que tudo o que não era conhecível em M foi apagado e em outro em que foi embaralhado. Valor datado até M que mudar é vazamento. Três construtores vazados de propósito (`features/traps.py`) precisam ser reprovados.

### Store
- Motor offline DuckDB, join em blocos de 50 mil linhas.
- TTL de 40 dias nas visões de segmento. Fatos do pedido não expiram.
- A carga online do `features.run` reconstrói o Redis do zero.

## Evidência

As cinco primeiras linhas comparam motores com a primeira versão do serviço (44 features); as duas últimas são do código final (41). (Nota do aceite, 02/12/2026) As cinco primeiras são medições exploratórias, sem relatório nem comando gravado, e servem só para explicar a escolha. A carga completa do código final está em `reports/features/join_all.json`.

| Medição | Valor |
|---|---|
| Motor `file` (Dask), 52.305 linhas | 139,6 s, pico de 10.024 MB |
| DuckDB sem TTL, mesmas linhas | 3,1 s; resultado idêntico em 45 colunas |
| DuckDB sem TTL, 1,6 milhão sem blocos | interrompido após cerca de 11 minutos, 12,9 GB de pico e 16,4 GB de arquivos temporários |
| DuckDB com blocos, sem TTL | não terminou em 540 s |
| DuckDB com blocos e TTL, 52.305 linhas | 1,8 s; idêntico ao motor `file` |
| Código final, 52.305 linhas | 4,4 s |
| Código final, 1.607.316 linhas | 52,5 s, pico de 2.897 MB, sem temporários; igual a um merge exato em pandas nas 41 features |

O código do Feast 0.68 explica os dois ganhos: o join do motor padrão junta todo o histórico da chave antes de filtrar a data, e no DuckDB o TTL entra na condição do join.

### Por que reconstruir o online
O Redis do Feast descarta, sem aviso, linha cujo timestamp não é mais novo que o gravado (`feast/infra/online_stores/redis.py`). Apareceu ao renomear uma coluna: a paridade acusou três colunas vazias no online. Correção de valor e volta do relógio simulado teriam o mesmo efeito. `tests/test_store.py` reproduz.

## Alternativas consideradas
- Só features por pedido: o point-in-time join ficaria trivial.
- Confiar no TTL zero com grade densa: serve valor velho quando a tabela está atrasada e custa memória no join.
- `skip_dedup` no Redis: sobrescreve, mas deixa chaves de datas posteriores depois de voltar o relógio.
- Contagens brutas por segmento: crescem com a plataforma e virariam drift; ficaram as proporções e médias.

## Consequências
- O TTL de segmento permite recuar no máximo um mês: se faltar a linha do mês corrente, a anterior ainda serve.
- O TTL vale no join offline. A leitura online devolve o que foi carregado, mesmo atrasado: o serving (Fase 5) precisa conferir a data da carga.
- Reconstruir o online serve para um ambiente local; em produção a carga seria incremental e uma mudança de definição pediria nova versão da visão.
- O detector não vê vazamento que já venha dentro de uma coluna da fonte. Para isso há a triagem por AUC em `features.audit`.
- No `application_features`, a independência entre pedidos do mesmo mês é provada por teste de unidade, não pelo detector.
- Materializar os 1,6 milhão de pedidos no Redis levaria cerca de 870 MB (extrapolação de duas cargas), perto do limite de 1 GB: o lote da Fase 5 deve ler do offline.
- `bad_rate_known` está vazia em 49% a 70% do treino (rótulos só existem a partir de 2010-11) e em menos de 1% da produção. A Fase 3 decide se entra no modelo.

## Resolvido depois (nota do aceite, 02/12/2026)

- A API confere o mês carregado no Redis e recusa o pedido quando as features não são desse mês (`serving/online/app.py`).
- `bad_rate_known` não entrou no modelo: o ganho na seleção ficou abaixo do mínimo ([ADR-0010](0010-evaluation-protocol.md), `reports/training/train_2016-01.json`).
