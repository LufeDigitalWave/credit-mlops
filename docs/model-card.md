# Model card: credit-risk

## Uso

Probabilidade de inadimplência de um pedido de empréstimo de 36 meses, para um exercício de portfólio. **Não serve para decidir crédito de ninguém.**

## Modelo em uso em D0 (2016-01)

| Item | Valor |
|---|---|
| Registro MLflow | `credit-risk`, versão 2, alias `champion` |
| Algoritmo | regressão logística (C = 0,1), calibração sigmoide |
| Candidato registrado | LightGBM (267 árvores), versão 3, alias `challenger` |
| Dados | safras de 2007-06 a 2012-08, sem as 1.000 do conjunto golden |
| Features | 18: grupo confirmado (8) e grupo assumido (10) do ADR-0003 |
| Comando | `uv run python -m training.train --as-of 2016-01` |

Relatório completo: `reports/training/train_2016-01.json`.

## Fatias

| Fatia | Meses | Linhas | Taxa de maus |
|---|---|---|---|
| ajuste | 2007-06 a 2011-06 | 20.775 | 11,07% |
| parada antecipada | 2011-07 a 2011-12 | 8.321 | 11,15% |
| calibração | 2012-01 a 2012-04 | 9.178 | 13,10% |
| seleção | 2012-05 a 2012-08 | 13.531 | 14,86% |

## Desempenho conhecido em D0 (fatia de seleção)

| Modelo | AUC | KS | Erro de calibração antes | depois | Brier depois |
|---|---|---|---|---|---|
| logística | 0,6555 | 0,2206 | 0,0234 | 0,0125 | 0,1218 |
| LightGBM | 0,6599 | 0,2345 | 0,0267 | 0,0121 | 0,1216 |

Diferença de AUC (LightGBM menos logística): 0,0044, intervalo de 95% de -0,0011 a 0,0098. O intervalo cruza zero, então a logística é a campeã (ADR-0010).

![Confiabilidade da logística](../reports/training/reliability_logistic.png)

## Backtest a posteriori (rótulos que não existiam em D0)

Safras de 2012-09 a 2015-10, 510.296 empréstimos, 13,90% de maus. Comando: `uv run python -m training.backtest --as-of 2016-01`.

| Ano | Logística: AUC | LightGBM: AUC | Diferença e intervalo de 95% | Logística: erro de calibração |
|---|---|---|---|---|
| 2012 (set a dez) | 0,6425 | 0,6407 | -0,0018 (-0,0062 a 0,0034) | 0,0175 |
| 2013 | 0,6344 | 0,6368 | 0,0024 (-0,0000 a 0,0050) | 0,0224 |
| 2014 | 0,6309 | 0,6349 | 0,0040 (0,0021 a 0,0057) | 0,0130 |
| 2015 (até out) | 0,6349 | 0,6382 | 0,0033 (0,0015 a 0,0048) | 0,0119 |
| Total | 0,6333 | 0,6368 | 0,0035 (0,0025 a 0,0045) | 0,0086 |

Leitura: com volume grande, o LightGBM aparece um pouco melhor. Isso não era conhecível em D0 e não muda a escolha; é material para o retreino.

## Escolha de features (só na fatia de seleção, com a logística)

| Grupo testado sobre a base | Ganho de AUC | Intervalo de 95% | Entrou |
|---|---|---|---|
| assumido (birô e verificação) | 0,0061 | 0,0002 a 0,0120 | sim, por margem mínima |
| geografia (estado e agregados por CEP e estado) | -0,0058 | -0,0105 a -0,0009 | não |
| tendências por finalidade | 0,0001 | -0,0011 a 0,0014 | não |
| taxas de maus conhecidas | 0,0008 | -0,0005 a 0,0020 | não |

Como o grupo assumido entrou por pouco, o modelo depende da suposição do ADR-0003 de que essas colunas são conhecidas no pedido.

## Decisão

Corte 0,257 (campeão) e 0,273 (desafiante), gravados nas versões. Na seleção o campeão aprova 95,4% e ganha US$ 202 mil sobre aprovar todos; no backtest a posteriori o mesmo corte perde US$ 4,5 milhões. Não usar este corte como evidência de ganho. Ver [ADR-0011](adr/0011-decision-by-profit.md).

## Versão em serviço após o retreino

A versão 7 (LightGBM, treinada em 2017-11 com safras até 2014-02) é a `champion` desde o cenário T2. No portão: AUC 0,6551 contra 0,6254 da versão 2. A posteriori, em 317.841 empréstimos: AUC 0,6592, erro de calibração 0,0199, corte 0,31. Features: confirmado e assumido, escolhidas pelo mesmo protocolo. Relatórios em `reports/pipelines/t2-2017-11/`.

## Motivos de uma decisão

`explain.run` mostra, para o LightGBM, as features que mais aumentaram e mais reduziram o risco em relação à média do modelo (`pred_contrib`). Não são causas, e um sentido pode contrariar a intuição porque o modelo combina variáveis. A regressão logística não é explicada ([ADR-0016](adr/0016-explanation-rule.md)).

## Mudança de população

Um classificador separa a fatia de seleção das anteriores com AUC 0,785 usando só as features escolhidas (puxado por `dti` e FICO): a população já mudava antes de D0. Com todos os grupos, a separação chega a 1,000, porque os agregados mensais funcionam como relógio. Nenhum deles está no modelo.

## Geografia e proxy

Estado e CEP não entram no modelo, por não ganharem desempenho. Isso reduz o risco de proxy geográfico, mas não garante tratamento igual: renda, finalidade e histórico de crédito também podem se correlacionar com característica protegida, e o dataset não traz atributo protegido para medir.

## Limites

- Treinado e avaliado só com empréstimos aprovados pela plataforma.
- Os números "em D0" vêm da fatia que também escolheu grupos, calibração e campeão, então são otimistas; a medida independente é o backtest.
- Discriminação modesta (AUC perto de 0,65): a nota de risco e os juros da própria plataforma ficaram de fora de propósito.
- Um mercado, de 2007 a 2015.
- Os rótulos mais recentes de D0 são de safras com 41 meses.
