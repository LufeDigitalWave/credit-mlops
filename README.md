# credit-mlops

Pipeline de MLOps para risco de crédito, rodando todo em uma máquina: feature store sem vazamento, treino rastreado, serving online e em lote, monitoramento de drift e retreino com portão de promoção.

Projeto de portfólio. **Não serve para decidir crédito de ninguém.**

## Estado

Fase 7 de 8 (mais uma extensão com LLM local). Prontos: base, dados com split temporal, feature store sem vazamento, treino, registro, decisão por lucro, serving, drift e retreino com portão. Falta a documentação final. Detalhe em [docs/backlog.md](docs/backlog.md).

## Como rodar

Requisitos: Docker com Compose, [uv](https://docs.astral.sh/uv/) e gitleaks. Python 3.12 é instalado pelo uv.

```bash
uv sync
uv run python -m data.download      # ~393 MB, sem conta no Kaggle
uv run python -m data.prepare
docker compose up -d --build --wait                  # Postgres, Redis, MLflow, API, Prometheus, Grafana
uv run python -m scripts.smoke_services
uv run python -m features.run --as-of 2016-01        # features, Redis e paridade
uv run python -m features.training --as-of 2016-01   # point-in-time join do treino
uv run python -m features.audit                      # prova contra vazamento
uv run python -m training.golden                     # confere o conjunto golden
uv run python -m training.train --as-of 2016-01      # treina, calibra e registra no MLflow
uv run python -m training.backtest --as-of 2016-01   # backtest a posteriori, uma vez
uv run python -m decision.choose --as-of 2016-01     # corte por lucro e curva
uv run python -m decision.backtest --as-of 2016-01
curl --retry 20 --retry-delay 3 --retry-all-errors -sf http://127.0.0.1:8000/ready
uv run python -m serving.batch.score                 # pontua a produção inteira
uv run python -m serving.parity                      # API contra o lote, mês carregado
uv run python -m serving.loadtest
uv run python -m monitoring.drift --control            # sem drift: sem alerta
uv run python -m monitoring.drift --control --inject   # drift injetado: alerta
uv run python -m monitoring.drift                      # os 36 meses de produção
uv run python -m pipelines.retrain --as-of 2016-01 --scenario t1-2016-01
uv run python -m pipelines.retrain --as-of 2017-11 --scenario t2-2017-11
uv run python -m pipelines.hindsight --scenario t2-2017-11
uv run python -m pipelines.rollback                    # volta à campeã anterior
uv run python -m scripts.verify
```

A API sobe antes de haver dados e modelo; ela só responde `200` em `/ready` depois de `features.run` e do primeiro treino com corte.

Endereços locais: API http://127.0.0.1:8000/docs · MLflow http://127.0.0.1:5000 · Grafana http://127.0.0.1:3000 (somente leitura) · Prometheus http://127.0.0.1:9090.

Portas e senha local do Postgres podem ser trocadas copiando `.env.example` para `.env`.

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

## Decisão por lucro

Parâmetros medidos em D0: US$ 1.568,21 de ganho por bom pagador aprovado e US$ 4.224,66 de custo por mau (`decision.economics`). Regra no [ADR-0011](docs/adr/0011-decision-by-profit.md).

![Curva de lucro do campeão](reports/decision/profit_curve_2016-01_champion.png)

| Medição | Aprova | Lucro no corte 0,257 | Aprovando todos |
|---|---|---|---|
| Seleção em D0 (13.531), onde o corte foi escolhido | 95,4% | US$ 9,77 mi | US$ 9,57 mi |
| Backtest a posteriori (510.296) | 93,3% | US$ 384,8 mi | US$ 389,3 mi |

**O corte não se sustentou.** Na fatia em que foi escolhido ganha 2,1%; depois, perde US$ 4,5 milhões. Os recusados no backtest tiveram 24,8% de maus, abaixo do ponto de equilíbrio de 27,1%: com esses parâmetros, valia aprová-los. Todos os pedidos já tinham passado pelo crivo da plataforma, e o modelo discrimina pouco para cortar dentro deles.

Sensibilidade na seleção, mudando só o custo do mau pagador:

| Custo | Equilíbrio | Corte | Aprovação | Ganho sobre aprovar todos (US$) |
|---|---|---|---|---|
| 0,5x | 0,426 | 0,392 | 99,6% | 17 mil |
| 1x | 0,271 | 0,257 | 95,4% | 202 mil |
| 1,5x | 0,198 | 0,182 | 78,6% | 1.420 mil |
| 2x | 0,157 | 0,148 | 60,6% | 3.245 mil |
| 3x | 0,110 | 0,096 | 25,1% | 9.820 mil |

## Serving

```bash
curl -s -H 'Content-Type: application/json' -d '{"loan_id": 70600297}' http://127.0.0.1:8000/v1/score
```

| Medição | Valor | Comando |
|---|---|---|
| API contra o lote, todos os 22.675 pedidos de 2016-01 | diferença máxima 2,2e-16; nenhuma decisão diferente | `serving.parity` |
| Lote em 2016-01 a 2018-12 | 988.585 pedidos, 94,1% aprovados | `serving.batch.score` |

Latência medida por `serving.loadtest` (modelo versão 2, um processo uvicorn em contêiner, cliente na mesma máquina, conexão nova por requisição, Windows 11, 16 CPUs lógicas):

| Requisições simultâneas | p50 (ms) | p95 (ms) | p99 (ms) | Requisições/s | Erros |
|---|---|---|---|---|---|
| 1 | 24,7 | 44,5 | 57,9 | 37,1 | 0 |
| 8 | 145,2 | 218,7 | 336,8 | 53,2 | 0 |
| 32 | 552,8 | 752,0 | 822,2 | 56,6 | 0 |

Com 1 requisição por vez a tabela mostra a latência; com 8 e 32 mostra fila: há um só processo, e a vazão para perto de 55 requisições por segundo. Nenhuma meta foi definida.

Pedido que não está no mês carregado devolve `404`, sem probabilidade. Detalhes no [ADR-0012](docs/adr/0012-serving.md).

## Drift

PSI calculado pelo Evidently sobre o que o modelo em serviço recebe e sobre o score. Referência: o período de 2012 que não ajustou o modelo. Limites fixados antes de olhar qualquer mês ([ADR-0013](docs/adr/0013-drift-rule.md)): 0,25 por feature e 0,10 no score.

| Janela | PSI do score | Features acima do limite | Alerta |
|---|---|---|---|
| Metade da referência contra a outra metade | 0,002 | nenhuma | não |
| A mesma metade com drift injetado (simulado) | 1,061 | `dti` (2,85), `fico_mean` (3,09), `app_purpose` (0,81) | sim |
| Meses reais de 2016 a 2018 | de 0,011 a 0,147 | `pub_rec` em 19, `revol_util` em 15, `loan_amnt` em 13 | 34 de 36 |

![PSI por mês de produção](reports/monitoring/v2/psi_series.png)

Os dados reais já alertam no primeiro mês de produção, por mudança em uma única coluna (`pub_rec`); o score só passa do limite em 2017-11. A coluna `pub_rec` mudou de fato: a fatia de pedidos sem nenhum registro público caiu de 97,1% na referência para 82,3% em 2016-01 e 85,7% em 2017-08; com dois ou mais, passou de 0,07% para 3,6% e 1,1%. A faixa de dois ou mais é minúscula na referência, o que também aumenta o PSI. A causa não foi investigada.

Os relatórios HTML do Evidently ficam em `reports/monitoring/v<versão>/html/` (cerca de 5 MB cada, fora do git). O veredito "dataset drift" do relatório segue a mesma regra do alerta.

## Drift, retreino e depois

Datas simuladas; modelos, dados e números reais. Portão fixado antes ([ADR-0014](docs/adr/0014-promotion-gate.md)): ganho de AUC de pelo menos 0,005, além do ruído, sem piorar a calibração em mais de 0,01, nas 4 safras maduras mais recentes, que o candidato não usou.

**Antes.** O campeão de 2016-01 (regressão logística, versão 2) passa a alertar desde o primeiro mês; o score ultrapassa o limite em 2017-11.

| Retreino | Safras do portão (linhas) | AUC campeão | AUC candidato | Ganho (intervalo de 95%) | Decisão |
|---|---|---|---|---|---|
| T1, alerta de 2016-01 | 2012-05 a 2012-08 (13.531) | 0,6555 | 0,6544 | -0,0011 (-0,0027 a 0,0005) | **recusado** |
| T2, alerta de 2017-11 | 2014-03 a 2014-06 (49.471) | 0,6254 | 0,6551 | 0,0297 (0,0260 a 0,0339) | **promovido** |

Em T1 quase não havia rótulo novo, e as safras do portão eram as mesmas em que o campeão tinha sido escolhido, o que favorece o campeão. Em T2 o candidato (LightGBM, versão 7) venceu e passou a `champion`; a API trocou de versão sozinha.

**Depois**, a posteriori, em 317.841 empréstimos de 2014-07 a 2015-10 que nenhuma das duas versões tinha usado (`pipelines.hindsight`):

| | Versão 2 | Versão 7 |
|---|---|---|
| AUC | 0,6346 | 0,6592 |
| KS | 0,1948 | 0,2317 |
| Erro de calibração | 0,0103 | 0,0199 |
| Lucro no próprio corte (US$ mi) | 227,9 | 230,7 |
| Aprovando todos (US$ mi) | 229,4 | 229,4 |

A versão 7 separa melhor e o corte dela supera aprovar todos; a calibração ficou pior.

**Drift depois da troca**, nos 13 meses de 2017-12 a 2018-12, cada versão contra a própria referência:

| | Versão 2 | Versão 7 |
|---|---|---|
| Meses com alerta | 13 | 13 |
| Meses com score acima do limite | 13 | 0 |

**Rollback.** `uv run python -m pipelines.rollback` devolveu o alias à versão 2 e a API acompanhou; depois a versão 7 foi restaurada. Cada movimento está em `reports/pipelines/promotions.jsonl`.

## Resultados

| Item | Valor |
|---|---|

## Real e simulado

- **Real:** o dataset, as contagens, os serviços locais e os testes.
- **Simulado:** o relógio de produção (2016 em diante) e, nas próximas fases, o drift injetado.

## Documentos

[Especificação](docs/spec.md) · [Arquitetura](docs/architecture.md) · [Decisões](docs/adr) · [Avaliação](docs/eval-plan.md) · [Riscos](docs/threat-model.md) · [Mudanças](CHANGELOG.md)

## Limitações

- Só há resultado de empréstimos aprovados.
- Um mercado, uma plataforma, dados até 2018.
- Sem repositório remoto: o workflow de CI está escrito e nunca rodou.
- API, MLflow, Redis e Prometheus sem autenticação, e Grafana com leitura anônima: acessíveis só na própria máquina.
- O prazo de validade das features vale no join offline; a leitura online devolve o que foi carregado.
