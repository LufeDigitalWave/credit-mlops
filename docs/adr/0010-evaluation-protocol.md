# ADR-0010: protocolo de avaliação, escrito antes do primeiro treino

- **Status:** aceita (Luiz, 02/12/2026; aplicada antes do aceite, ver ADR-0009)
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O treino precisa valer em D0 (2016-01) e ser repetido pelo retreino em outras datas. A taxa de maus muda de cerca de 9% para quase 15% dentro das safras conhecidas, então escolher no olho depois de ver os números esconderia sorte.

## Decisão

### Papéis das fatias
Partindo das safras com rótulo conhecido em `as_of`, do fim para o começo:

| Fatia | Meses | Em D0 | Uso |
|---|---|---|---|
| seleção | 4 mais recentes | 2012-05 a 2012-08 | escolher features, calibração e campeão; métricas conhecidas na data |
| calibração | 4 anteriores | 2012-01 a 2012-04 | ajustar o calibrador |
| parada antecipada | 6 anteriores | 2011-07 a 2011-12 | número de árvores do boosting; depois entra no ajuste final |
| ajuste | o restante | 2007-06 a 2011-06 | ajuste de codificadores e modelos |

- O conjunto golden é retirado antes de qualquer fatia.
- O `gap` é usado uma vez, como backtest a posteriori do campeão e do outro candidato. Nunca para escolher.

### Features
Lista explícita em `training/features.py`. Fora desde já: identificadores e datas, chaves de join, `application_type` (um valor só no treino), `fico_range_low` e `fico_range_high` (fica a média) e o CEP bruto (825 níveis).

A base é o grupo "confirmado" sem geografia. Cada grupo abaixo é testado sozinho sobre a base, com a regressão logística, e entra só se o ganho de AUC na seleção for de pelo menos 0,005 **e** o limite inferior do intervalo de 95% (bootstrap pareado, 1.000 reamostras) for maior que zero:

1. `assumed`: colunas do grupo "assumido" do ADR-0003.
2. `geography`: estado do pedido e agregados por CEP e estado, sem rótulo.
3. `purpose_trends`: agregados por finalidade, sem rótulo.
4. `known_bad_rates`: as três taxas de maus conhecidas.

### Modelos e calibração
- Regressão logística e LightGBM, seed 42, LightGBM determinístico, hiperparâmetros fixos no código, sem reponderação de classes.
- Calibrações sigmoide e isotônica ajustadas na fatia de calibração; fica a de menor Brier na seleção.

### Campeão
O LightGBM só vira campeão se o limite inferior do intervalo de 95% da diferença de AUC (LightGBM menos logística, bootstrap pareado) for maior que zero. Caso contrário, a logística é campeã.

### Alarme
AUC conjunto muito acima de 0,75 na seleção ou no backtest é tratado como vazamento até prova em contrário: nenhuma coluna sozinha passa de 0,60.

## Consequências
- A seleção serve para escolher e para relatar o que se sabia na data; a medida independente é o backtest.
- Grupos são testados um a um, sem interação entre eles.
- Mudar regra depois de ver resultado exige novo ADR dizendo o que se viu.

## Ordem no git (nota do aceite, 02/12/2026)

- A frase do alarme, "nenhuma coluna sozinha passa de 0,60", é arredondada: `fico_range_low` e `fico_range_high` medem 0,6013 (`reports/features/leakage_audit.json`). O alarme de 0,75 não muda.
- Este ADR entrou em `b70f732`, antes do commit em que o treino de D0 rodou (`4d9ea22`) e do relatório gravado. `training/protocol.py` e as regras de `training/split.py` e `training/model.py` não mudaram depois dos resultados; a função `gate_window`, acrescentada depois, serve ao ADR-0014.
- O relatório `reports/training/train_2016-01.json` registra a árvore como suja (`dirty`). O que havia de não commitado naquela execução não foi guardado, então o commit sozinho não prova o código exato daquele treino.

## Alcance do "LightGBM determinístico" (11/12/2026)

- Vale para a configuração (`deterministic`, seed fixa), não para o resultado bit a bit. No Linux, com sorteio de linhas e 4 threads, 2 de 12 pares de treinos repetidos deram scores diferentes; com 1 thread, nenhum dos 12 ([registro](../changes/2026-12-02-sprint-10.md)).
- Mais tarde, no mesmo dia, o treino passou a usar 1 thread (`n_jobs`), depois de medir no dado real que os scores não mudam ([registro](../changes/2026-12-02-sprint-10.md)). Com isso a configuração volta a se repetir bit a bit nas medições feitas.
