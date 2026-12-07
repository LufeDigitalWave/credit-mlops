# credit-mlops

Um pipeline de MLOps para risco de crédito que roda inteiro em uma máquina: features sem informação do futuro, treino rastreado, decisão por lucro, serving online e em lote, monitoramento de drift e retreino com portão de promoção.

Projeto de portfólio. **Não serve para decidir crédito de ninguém.** As nove fases estão prontas; a última, que explica o score com um modelo de linguagem local, é opcional.

## Em um minuto

| O que se mediu | Resultado | De onde vem |
|---|---|---|
| Discriminação do primeiro modelo, a posteriori (510.296 empréstimos) | AUC 0,6333: modesta, sem usar a nota nem os juros da plataforma | `training.backtest`, [modelo](#modelo) |
| API contra o lote no mês servido (22.675 pedidos) | nenhuma decisão diferente | `reports/serving/parity_v7_2016-01.json` |
| Vazamento de informação do futuro | nenhuma coluna vazada nas features construídas e as três armadilhas pegas; em 10 das 18 do modelo a data de referência é suposição ([ADR-0003](docs/adr/0003-feature-allowlist.md)) | `features.audit`, [prova](#prova-contra-vazamento) |
| Retreino com portão, em duas datas simuladas | um candidato recusado e um promovido; o promovido separa melhor e calibra pior depois | `pipelines.retrain` e `pipelines.hindsight`, [drift](#a-história-do-drift) |
| O que não deu certo: o corte por lucro de 2016-01 | no período seguinte rendeu US$ 4,5 milhões a menos que aprovar todos | `decision.backtest`, [decisão](#decisão-por-lucro) |
| O que não deu certo: o alerta de drift | toca em 34 dos 36 meses | `monitoring.drift`, [ADR-0013](docs/adr/0013-drift-rule.md) |

**Real:** os empréstimos (dataset público do Lending Club) e a mudança neles ao longo do tempo. **Simulado:** o relógio de produção e o drift injetado no controle. **Não existe:** usuário, nuvem ou produção; tudo roda numa máquina.

**Para olhar o código sem baixar o dado** (testes que não precisam de dataset nem de serviços):

```bash
uv sync --frozen
uv run pytest
```

Em 03/12/2026, num clone limpo: 422 passaram, 3 são falhas esperadas (as armadilhas de vazamento) e 4 ficam de fora por precisarem de serviços ou do modelo de linguagem; cerca de 4 minutos nesta máquina.

No GitHub Actions, em 04/12/2026, o workflow passou em todos os passos num runner Linux sem o dataset: os mesmos 422 testes e 3 falhas esperadas, mais os 3 de integração contra Redis e MLflow recém-criados, `pip-audit` e `gitleaks` sem achado ([execução](https://github.com/LufeDigitalWave/credit-mlops/actions/runs/47433011281), commit `21ada3e`).

Para reproduzir os resultados, ver [Como rodar](#como-rodar). Para entender as escolhas, as [decisões](docs/adr) e o [post-mortem](docs/post-mortem.md) de uma falha real.

## O problema

Um modelo de crédito pode errar de formas que um AUC bonito não mostra:

- usar, no treino, informação que não existia no dia da decisão;
- ser medido nos mesmos dados que serviram para escolhê-lo;
- dar um score online e outro no lote;
- continuar em serviço depois que a população mudou, ou ser trocado só porque um alerta tocou.

O projeto trata cada um com um teste ou uma regra escrita antes do resultado, sobre 1,6 milhão de empréstimos de 36 meses do Lending Club (2007 a 2018). Origem, licença e ressalvas no [data card](docs/data-card.md).

O rótulo de uma safra só conta 41 meses depois da originação (36 do prazo e 5 até a baixa). Por isso o primeiro modelo, em serviço a partir de janeiro de 2016, só usa safras de até agosto de 2012.

| Período | Papel | Linhas | Com rótulo | Taxa de maus |
|---|---|---|---|---|
| 2007-06 a 2011-12 | treino | 29.096 | 29.096 | 11,09% |
| 2012-01 a 2012-08 | calibração e escolha | 23.209 | 23.209 | 14,11% |
| 2012-09 a 2015-12 | retreino e backtest | 566.426 | 510.796 | 13,90% |
| 2016 a 2018 | produção simulada | 988.585 | 0 | não há |

Fonte: `uv run python -m data.prepare` (`reports/data/split_counts.json`). A escolha do corte no tempo está no [ADR-0002](docs/adr/0002-temporal-split-label-maturity.md).

## Arquitetura

```mermaid
flowchart LR
    kaggle[(Kaggle público)] --> prep[data<br/>checksum e split no tempo]
    prep --> build[features.build<br/>agregados mensais]
    build --> feast[Feast<br/>offline DuckDB]
    feast --> redis[(Redis<br/>online)]
    audit[detector de<br/>vazamento] --- build
    feast --> train[training<br/>logística e LightGBM]
    train --> mlflow[(MLflow<br/>registro e aliases)]
    mlflow --- pg[(Postgres)]
    mlflow --> api[API FastAPI]
    redis --> api
    mlflow --> batch[scoring em lote]
    feast --> batch
    api --> prom[Prometheus] --> grafana[Grafana]
    feast --> drift[drift<br/>Evidently PSI]
    mlflow --> drift
    drift -->|alerta| flow[Prefect<br/>retreino e portão]
    flow -->|promove ou recusa| mlflow
    mlflow --> explain[explain<br/>motivos do score]
    feast --> explain
    explain -.->|opcional, só redige| ollama[(Ollama<br/>qwen3.5:4b)]
```

Detalhes em [docs/architecture.md](docs/architecture.md) e nas [decisões](docs/adr).

## Como rodar

Requisitos: Docker com Compose, [uv](https://docs.astral.sh/uv/) e gitleaks (usado pelo gate). O uv instala o Python 3.12. As imagens Docker somam cerca de 7 GB e a pasta de dados, 0,5 GB, fora o ambiente Python. O MLflow ocupa cerca de 2 GB de RAM. A explicação opcional pede mais 8,5 GB de imagem, 3,3 GB de pesos e 6 GB de RAM.

Os arquivos em `reports/` são a evidência citada aqui, e treino, decisão, backtest e retreino se recusam a sobrescrevê-los. Para reproduzir, mande os seus relatórios para outra pasta (no PowerShell: `$env:REPORTS_DIR = "reports/local"`):

```bash
export REPORTS_DIR=reports/local
uv sync
uv run python -m data.download                         # ~393 MB, sem conta no Kaggle
uv run python -m data.prepare
docker compose up -d --build --wait                    # sete serviços
uv run python -m scripts.smoke_services
uv run python -m features.run --as-of 2016-01          # features, Redis e paridade
uv run python -m features.training --as-of 2016-01
uv run python -m features.audit                        # prova contra vazamento
uv run python -m training.golden
uv run python -m training.train --as-of 2016-01        # treina, calibra e registra
uv run python -m training.backtest --as-of 2016-01
uv run python -m decision.choose --as-of 2016-01       # corte por lucro
uv run python -m decision.backtest --as-of 2016-01
curl --retry 20 --retry-delay 3 --retry-all-errors -sf http://127.0.0.1:8000/ready
uv run python -m serving.batch.score                   # pontua a produção inteira
uv run python -m serving.parity                        # API contra o lote (cerca de 7 minutos)
uv run python -m serving.loadtest
uv run python -m monitoring.drift --control            # sem drift
uv run python -m monitoring.drift --control --inject   # drift injetado
uv run python -m monitoring.drift                      # 36 meses de produção
uv run python -m pipelines.retrain --as-of 2016-01 --scenario t1-2016-01
uv run python -m pipelines.retrain --as-of 2017-11 --scenario t2-2017-11
uv run python -m pipelines.hindsight --scenario t2-2017-11
uv run python -m pipelines.rollback
uv run python -m scripts.verify                        # lint, tipos, testes, segredos, dependências
```

A API sobe antes de existir modelo; `/ready` só responde 200 depois de `features.run` e do primeiro corte.

Endereços locais: [API](http://127.0.0.1:8000/ready), [MLflow](http://127.0.0.1:5000), [Prefect](http://127.0.0.1:4200), [Grafana](http://127.0.0.1:3000) (somente leitura) e [Prometheus](http://127.0.0.1:9090). Portas e a senha local do Postgres mudam copiando `.env.example` para `.env`.

"Versão 2" e "versão 7", usadas abaixo, são os números deste registro (a 1 sobrou de uma tentativa que falhou). Num registro novo eles mudam, e com eles as pastas `reports/monitoring/v<versão>/`.

## A história do drift

Os dados e a mudança neles são reais. Só o relógio é simulado: "hoje" é uma data entre 2016 e 2018.

### Antes

Em janeiro de 2016 entra em serviço uma regressão logística (versão 2). O monitor compara, mês a mês, o que o modelo recebe e o score que ele dá com o período de 2012 que não o ajustou. Os limites de PSI (0,25 por coluna e 0,10 no score) foram fixados antes de olhar qualquer mês ([ADR-0013](docs/adr/0013-drift-rule.md)).

| Janela | PSI do score | Colunas acima do limite | Alerta |
|---|---|---|---|
| Metade da referência contra a outra metade (controle) | 0,002 | nenhuma | não |
| O mesmo controle com drift injetado (simulado) | 1,061 | `dti`, `fico_mean`, `app_purpose` (as três alteradas) | sim |
| Meses reais de 2016 a 2018 | 0,011 a 0,147 | `pub_rec` em 19 meses, `revol_util` em 15, `loan_amnt` em 13 | 34 de 36 |

![PSI por mês de produção](reports/images/drift-series.png)

O mesmo monitor no controle, sem drift e com o drift injetado (simulado), no relatório do Evidently:

| Sem drift | Com drift injetado |
|---|---|
| ![Relatório do Evidently sem drift](reports/images/evidently-control.png) | ![Relatório do Evidently com drift injetado](reports/images/evidently-injected.png) |

### Alerta

O alerta toca quase sempre, desde o primeiro mês, por causa de colunas isoladas. A que mais passa do limite é `pub_rec`: os pedidos sem nenhum registro público caíram de 97,1% na referência para 82,3% em 2016-01. A faixa de dois ou mais registros é minúscula na referência, o que infla o PSI, e a causa da mudança não foi investigada. O score só passa do limite em 2017-11.

### Retreino

O alerta dispara o treino de um candidato, que passa por um portão ([ADR-0014](docs/adr/0014-promotion-gate.md)). Para ser promovido, ele precisa ganhar pelo menos 0,005 de AUC, além do ruído, sem piorar a calibração em mais de 0,01, nas 4 safras maduras mais recentes, que ele não usou.

| Data simulada | Safras do portão (linhas) | AUC em serviço | AUC do candidato | Ganho (intervalo de 95%) | Decisão |
|---|---|---|---|---|---|
| 2016-01 | 2012-05 a 2012-08 (13.531) | 0,6555 | 0,6544 | -0,0011 (-0,0027 a 0,0005) | recusado |
| 2017-11 | 2014-03 a 2014-06 (49.471) | 0,6254 | 0,6551 | 0,0297 (0,0260 a 0,0339) | promovido |

Em 2016-01 quase não havia rótulo novo, e as safras do portão eram as mesmas em que o modelo em serviço tinha sido escolhido, o que o favorece. Em 2017-11 um LightGBM (versão 7) venceu e a API passou a servi-lo sem reinício.

As duas decisões, em linhas selecionadas dos `flow.log` gravados, desenhadas como imagem:

![Linhas do flow.log: candidato recusado em 2016-01](reports/images/gate-refused.png)

![Linhas do flow.log: candidato promovido em 2017-11](reports/images/gate-promoted.png)

![Execução do flow de 2017-11 no Prefect](reports/images/prefect-run.png)

### Depois

Como os meses de produção não têm rótulo, a comparação usa safras posteriores ao portão que nenhuma das duas versões viu: 317.841 empréstimos de 2014-07 a 2015-10, conferidos a posteriori (`pipelines.hindsight`).

| | Versão 2 | Versão 7 |
|---|---|---|
| AUC | 0,6346 | 0,6592 |
| KS | 0,1948 | 0,2317 |
| Erro de calibração | 0,0103 | 0,0199 |
| Lucro no próprio corte (US$ mi) | 227,9 | 230,7 |
| Aprovando todos (US$ mi) | 229,4 | 229,4 |

A versão 7 separa melhor e calibra pior. O corte dela supera aprovar todos em 0,6%, numa janela só e sem intervalo de confiança.

Nos 13 meses de 2017-12 a 2018-12, o PSI do score da versão 2 ficou acima do limite em todos, e o da versão 7 em nenhum. Mesmo assim o alerta continuou nos 13 meses para as duas. Na versão 7 ele vem só das colunas, porque o retreino com dados de 2014 não muda o que chega em 2018.

`pipelines.rollback` devolveu o serviço à versão 2, a API acompanhou em 26 segundos (`reports/pipelines/t2-2017-11/rollback_drill.json`) e a versão 7 foi restaurada em seguida. Cada movimento está em `reports/pipelines/promotions.jsonl`. Uma falha real achada no desenvolvimento está contada no [post-mortem](docs/post-mortem.md).

## Prova contra vazamento

O point-in-time join garante que o carimbo de uma linha é anterior à decisão, mas não diz de que dados o valor saiu. Por isso o detector recalcula cada feature num mundo em que o futuro não aconteceu e em outro em que ele aconteceu diferente: se algo datado até a decisão muda, vazou.

| Verificação nos 1.607.316 pedidos (`features.audit`) | Resultado |
|---|---|
| Colunas vazadas nas quatro visões, em 2011-01, 2012-06, 2014-01 e 2016-01 | nenhuma |
| Tabelas servidas pelo Feast contra o recálculo só com o que era conhecido | nenhuma diferença |
| Feature armadilha: taxa de maus com rótulo ainda não maduro | detectada |
| Feature armadilha: mês corrente dentro da janela | detectada |
| Feature armadilha: média do resultado sobre a base toda | detectada |

Os testes que falham de propósito:

```bash
uv run pytest tests/test_no_leakage.py --runxfail
```

Limite: o detector não vê informação do futuro que já venha dentro de uma coluna da fonte. Para 10 das 18 features do modelo, a data de referência é suposição ([ADR-0003](docs/adr/0003-feature-allowlist.md)).

| Feature store | Valor | Comando |
|---|---|---|
| Offline contra online, 1.000 pedidos de 2016-01 | nenhuma coluna diferente | `features.run --as-of 2016-01` |
| Join de todos os pedidos | 52,5 s, pico de 2.897 MB, igual a um merge exato em pandas | `features.training --all` |

## Modelo

As regras de escolha foram escritas antes do primeiro treino ([ADR-0010](docs/adr/0010-evaluation-protocol.md)). Em 2016-01:

| Modelo | AUC na seleção (13.531) | Erro de calibração | AUC no backtest (510.296) |
|---|---|---|---|
| Regressão logística (escolhida) | 0,6555 | 0,0125 | 0,6333 |
| LightGBM | 0,6599 | 0,0121 | 0,6368 |

A diferença na seleção não passava do ruído, então ficou o modelo mais simples. A fatia de seleção também serviu para escolher; o número independente é o do backtest, onde o LightGBM aparece 0,0035 melhor. Geografia ficou de fora. Ver o [model card](docs/model-card.md).

![Os dois candidatos de 2016-01 comparados no MLflow](reports/images/mlflow-compare.png)

![Registro no MLflow: a versão 7 com o alias champion](reports/images/mlflow-registry.png)

![Calibração da regressão logística na fatia de seleção](reports/images/reliability.png)

## Decisão por lucro

Parâmetros medidos nos resultados conhecidos em 2016-01: US$ 1.568,21 de ganho por bom pagador aprovado e US$ 4.224,66 de custo por mau. Aprova quando a probabilidade de inadimplência é no máximo o corte ([ADR-0011](docs/adr/0011-decision-by-profit.md)).

![Lucro por ponto de corte do modelo de 2016-01, na fatia de seleção](reports/images/profit-curve.png)

| Versão 2, corte 0,257 | Aprova | Lucro no corte | Aprovando todos |
|---|---|---|---|
| Seleção, onde o corte foi escolhido (13.531) | 95,4% | US$ 9,77 mi | US$ 9,57 mi |
| Backtest a posteriori (510.296) | 93,3% | US$ 384,8 mi | US$ 389,3 mi |

Esse corte não se sustentou. Ele ganha 2,1% onde foi escolhido e depois perde US$ 4,5 milhões: os recusados tiveram 24,8% de maus, abaixo do equilíbrio de 27,1%. Todos já tinham sido aprovados pela plataforma, e o modelo separa pouco dentro desse grupo.

O resultado depende muito dos parâmetros de negócio. Na seleção, mudando só o custo do mau pagador:

| Custo | Corte | Aprovação | Ganho sobre aprovar todos |
|---|---|---|---|
| 0,5x | 0,392 | 99,6% | US$ 17 mil |
| 1x | 0,257 | 95,4% | US$ 202 mil |
| 1,5x | 0,182 | 78,6% | US$ 1,42 mi |
| 2x | 0,148 | 60,6% | US$ 3,25 mi |
| 3x | 0,096 | 25,1% | US$ 9,82 mi |

## Serving

```bash
curl -s -H 'Content-Type: application/json' -d '{"loan_id": 70600297}' http://127.0.0.1:8000/v1/score
```

API e lote usam a mesma função de score e de decisão. Um pedido fora do mês carregado devolve 404, sem probabilidade ([ADR-0012](docs/adr/0012-serving.md)). O modelo é lido de um único arquivo skops, com lista fechada de tipos: o que o registro entrega não escolhe o próprio formato nem traz código para executar ([ADR-0015](docs/adr/0015-trust-boundaries.md)).

| Medição | Valor |
|---|---|
| API contra o lote, versão 2, 22.675 pedidos de 2016-01 | diferença máxima 2,2e-16, nenhuma decisão diferente |
| API com o carregador atual contra o lote gerado pelo anterior, versão 7, 22.675 pedidos de 2016-01 | diferença máxima 5,6e-17, nenhuma decisão diferente |
| Lote, versão 2, 2016-01 a 2018-12 | 988.585 pedidos, 94,1% aprovados |

Latência da versão 7 medida por `serving.loadtest` (`reports/serving/latency_v7_2016-01_direct-loader.json`): um processo em contêiner, cliente na mesma máquina, conexão nova por requisição, Windows 11 com 16 CPUs lógicas, 2.000 requisições por nível, nenhum erro. Nenhuma meta foi definida.

| Simultâneas | p50 (ms) | p95 (ms) | p99 (ms) | Requisições/s |
|---|---|---|---|---|
| 1 | 17,0 | 35,8 | 40,6 | 47,9 |
| 8 | 137,5 | 199,7 | 299,9 | 56,4 |
| 32 | 526,2 | 678,0 | 722,4 | 58,9 |

Com uma requisição por vez a tabela mostra latência; com 8 e 32, fila num processo só. A mesma versão, medida antes da troca do carregador (via pyfunc), deu p50 de 28,7 ms e 32,3 requisições por segundo (`latency_v7_2016-01.json`). É uma execução de cada, e a causa da diferença não foi isolada.

![Painel da API no Grafana durante um teste de carga](reports/images/grafana-api.png)

A imagem é a janela de um teste de carga de 02/12/2026 e mostra aquele instante. As repetições desse dia ficaram abaixo da tabela e variaram entre si: com um cliente, 33,8 requisições por segundo e p50 de 24,2 ms na rodada da imagem (`reports/serving/latency_v7_2016-01_2026-12-02-dashboard.json`), e 24,8 e 37,7 ms numa anterior (`latency_v7_2016-01_2026-12-02.json`). Nenhuma teve erro; a causa da variação não foi isolada.

## Explicação do score

O texto é escrito para o analista de crédito. O código escreve a decisão, a probabilidade e o corte. Os motivos vêm da contribuição de cada feature no cálculo do LightGBM, e um modelo local (`qwen3.5:4b`, no Ollama) só redige uma frase por motivo. Frase que não passa numa conferência feita por código vira um texto fixo ([ADR-0016](docs/adr/0016-explanation-rule.md)). Comandos em [explain/README.md](explain/README.md).

Resposta do modelo ao primeiro caso reservado, escrito à mão (`reports/explain/eval_test.json`):

- O comprometimento da renda com dívidas de 28,5% aumenta o risco estimado.
- A pontuação FICO de 662 aumenta o risco estimado.
- As consultas de crédito recentes de 4 aumentam o risco estimado.
- A renda anual declarada de US$ 24.000 aumenta o risco estimado.

A regra de avaliação, os casos e o prompt entraram no git antes de o modelo ver o conjunto reservado. Depois disso a conferência ficou mais estrita, por achados de revisão, e as mesmas respostas foram julgadas de novo sem perguntar nada ao modelo.

| 30 casos reservados (mínimo: 90%) | Regra registrada antes | Regra final |
|---|---|---|
| Passam na primeira tentativa | 29 (96,7%) | 28 (93,3%) |
| Trecho proibido em resposta aceita | nenhum | nenhum |

Uma das 29 respostas aceitas pela regra registrada trocava o nome de um fator ("total de contas de crédito abertas" no lugar de "contas de crédito abertas"). A regra final a recusa, e por isso conta 28.

Cinco casos repetidos deram a mesma saída. Em CPU, cada pedido levou 18,3 s no p50 e 24,3 s no p95 no conjunto de desenvolvimento (8 casos); na rodada reservada, com a máquina ocupada por testes, 21,8 e 33,3 s.

A taxa de aprovação mede obediência às regras e não diz se o texto é útil. Com o prompt e a conferência que o tornam verificável, o modelo escreve quase o texto fixo: junta tudo em uma frase, põe o artigo e às vezes começa com "Neste cálculo", a um custo de cerca de 20 segundos por pedido. Uma frase aceita ainda tem erro de concordância ("Os total de contas de crédito"). O modelo passou no limiar e mesmo assim não é o padrão: o ganho sobre o texto fixo não paga o custo. Essa decisão veio depois do resultado e está registrada no ADR-0016. Para pedir o texto do modelo, use `--model`.

## Limitações

- Só há resultado de empréstimos aprovados pela plataforma: nada aqui vale para quem foi recusado.
- Um mercado, uma plataforma, dados até 2018, discriminação modesta (AUC perto de 0,65).
- A licença CC0 do dataset foi declarada por quem o publicou no Kaggle; o dado não é redistribuído aqui.
- O portão compara em safras com pelo menos 41 meses: mede o passado maduro, não a população do mês do alerta.
- Monitor, retreino e lote rodam por comando; não há agendamento.
- O prazo de validade das features vale no join offline; a leitura online devolve o que foi carregado.
- Serviços sem autenticação, publicados só em `127.0.0.1`. Outros contêineres da mesma máquina também alcançam essas portas, e quem escreve no MLflow escolhe o modelo servido. Não exponha este Compose ([riscos](docs/threat-model.md)).
- A explicação só existe para o LightGBM: depois de um rollback para a versão 2, o comando recusa. Os motivos são relativos à média do modelo e não são causas.
- O treino do LightGBM, com sorteio de linhas e vários threads, não se repete bit a bit no Linux: em 07/12/2026, dois treinos iguais deram scores diferentes em 11 de 25 execuções do teste, e com um thread em nenhuma. No Windows, onde os resultados gravados foram gerados, não houve diferença em 12 execuções. O teste de repetição roda com um thread; ver [o registro](docs/changes/2026-12-02-sprint-10.md).
- A sequência de comandos acima nunca foi executada inteira, do zero, em outra máquina.

## Licença

Código sob a licença [MIT](LICENSE). O dataset não faz parte do repositório nem dessa licença: é o `wordsforthewise/lending-club` do Kaggle, declarado como CC0 por quem o publicou ([data card](docs/data-card.md)). O id de empréstimo nos exemplos de comando é um identificador desse dataset.

## Documentos

[Especificação](docs/spec.md) · [Arquitetura](docs/architecture.md) · [Decisões](docs/adr) · [Avaliação e golden dataset](docs/eval-plan.md) · [Model card](docs/model-card.md) · [Riscos](docs/threat-model.md) · [Post-mortem](docs/post-mortem.md) · [Imagens para capturar](docs/imagens.md) · [Mudanças](CHANGELOG.md) · [Hashes antes da reescrita](docs/history-rewrite.md)
