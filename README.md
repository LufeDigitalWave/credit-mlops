# credit-mlops

Pipeline de MLOps para risco de crédito, rodando todo em uma máquina: feature store sem vazamento, treino rastreado, serving online e em lote, monitoramento de drift e retreino com portão de promoção.

Projeto de portfólio. **Não serve para decidir crédito de ninguém.**

## Estado

Fase 3 de 8 (mais uma extensão com LLM local). Prontos: base, dados com split temporal, serviços, feature store sem vazamento, treino e registro. Todo o resto está **pendente**. Detalhe em [docs/backlog.md](docs/backlog.md).

## Como rodar

Requisitos: Docker com Compose, [uv](https://docs.astral.sh/uv/) e gitleaks. Python 3.12 é instalado pelo uv.

```bash
uv sync
uv run python -m data.download      # ~393 MB, sem conta no Kaggle
uv run python -m data.prepare
docker compose up -d --wait
uv run python -m scripts.smoke_services
uv run python -m features.run --as-of 2016-01       # features, Redis e paridade
uv run python -m features.training --as-of 2016-01  # point-in-time join do treino
uv run python -m features.audit                     # prova contra vazamento
uv run python -m training.train --as-of 2016-01     # treina, calibra e registra no MLflow
uv run python -m training.backtest --as-of 2016-01  # backtest a posteriori, uma vez
uv run python -m scripts.verify
```

MLflow em http://127.0.0.1:5000. Portas e senha locais podem ser trocadas copiando `.env.example` para `.env`.

## Dados

Lending Club, empréstimos de 36 meses. Origem, licença e ressalvas em [docs/data-card.md](docs/data-card.md).

Gerado por `uv run python -m data.prepare` (arquivo `reports/data/split_counts.json`):

| Período | Papel | Linhas | Com rótulo | Taxa de maus |
|---|---|---|---|---|
| train (2007-06 a 2011-12) | treino | 29.096 | 29.096 | 11,09% |
| validation (2012-01 a 2012-08) | calibração e corte | 23.209 | 23.209 | 14,11% |
| gap (2012-09 a 2015-12) | retreino e backtest | 566.426 | 510.796 | 13,90% |
| production (2016 a 2018) | produção simulada | 988.585 | 0 | não há |

O rótulo de uma safra só conta 41 meses depois da originação (36 do prazo e 5 até a baixa). Por isso o primeiro modelo, em janeiro de 2016, treina com safras de até agosto de 2012. O porquê e as opções medidas estão no [ADR-0002](docs/adr/0002-temporal-split-label-maturity.md).

## Prova de ausência de vazamento

O detector recalcula cada feature num mundo em que o futuro não aconteceu e em outro em que ele aconteceu diferente. Se algo datado até a decisão muda, é vazamento.

| Verificação nos 1.607.316 pedidos (`features.audit`) | Resultado |
|---|---|
| Colunas vazadas nas quatro visões, em 2011-01, 2012-06, 2014-01 e 2016-01 | nenhuma |
| Tabelas servidas pelo Feast contra o recálculo só com o que era conhecido, nos mesmos meses | nenhuma coluna diferente |
| Armadilha: taxa de maus com rótulo ainda não maduro | detectada |
| Armadilha: mês corrente dentro da janela | detectada |
| Armadilha: target encoding sobre a base toda | detectada |

Para ver os testes que falham de propósito:

```bash
uv run pytest tests/test_no_leakage.py --runxfail
```

Limite: o detector não enxerga informação do futuro que já venha dentro de uma coluna da fonte. Ver [ADR-0003](docs/adr/0003-feature-allowlist.md).

## Feature store

| Medição | Valor | Comando |
|---|---|---|
| Paridade offline e online em 2016-01, 1.000 pedidos | nenhuma coluna diferente | `features.run --as-of 2016-01` |
| Join do treino em D0, 52.305 linhas e 41 features | 4,4 s | `features.training --as-of 2016-01` |
| Join de todos os pedidos, 1.607.316 linhas | 52,5 s, pico de 2.897 MB | `features.training --all` |
| O mesmo join contra um merge exato em pandas | nenhuma coluna diferente | `features.training --all` |

Tempos de uma única máquina (Windows, 16 threads, 31 GB). Desenho e achados no [ADR-0008](docs/adr/0008-feature-design.md).

## Treino

Regras de decisão escritas antes do primeiro treino ([ADR-0010](docs/adr/0010-evaluation-protocol.md)).

| Modelo | AUC em D0 (13.531 pedidos) | Erro de calibração | AUC no backtest (510.296) |
|---|---|---|---|
| Regressão logística (campeã) | 0,6555 | 0,0125 | 0,6333 |
| LightGBM | 0,6599 | 0,0121 | 0,6368 |

A diferença em D0 não passava do ruído, então ficou o modelo simples. O backtest, feito com rótulos que só existiram depois, mostra o LightGBM 0,0035 melhor. Detalhes no [model card](docs/model-card.md).

## Resultados

| Item | Valor |
|---|---|
| Curva de lucro | pendente |
| Latência p50 e p95 | pendente |
| História do drift | pendente |

## Real e simulado

- **Real:** o dataset, as contagens, os serviços locais e os testes.
- **Simulado:** o relógio de produção (2016 em diante) e, nas próximas fases, o drift injetado.

## Documentos

[Especificação](docs/spec.md) · [Arquitetura](docs/architecture.md) · [Decisões](docs/adr) · [Avaliação](docs/eval-plan.md) · [Riscos](docs/threat-model.md) · [Mudanças](CHANGELOG.md)

## Limitações

- Só há resultado de empréstimos aprovados.
- Um mercado, uma plataforma, dados até 2018.
- Sem repositório remoto: o workflow de CI está escrito e nunca rodou.
- MLflow e Redis sem autenticação, acessíveis só na própria máquina.
- O prazo de validade das features vale no join offline; a leitura online devolve o que foi carregado.
