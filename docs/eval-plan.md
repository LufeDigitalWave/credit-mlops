# Plano de avaliação e golden dataset

## Três conjuntos golden

| Conjunto | Conteúdo | Versionado | Usado em | Status |
|---|---|---|---|---|
| Sintético | linhas feitas à mão com o resultado calculado por uma pessoa: split e maturidade, vazamento, lucro | inteiro no git, dentro dos testes | todo `pytest` | split e features prontos (`tests/test_prepare.py`, `tests/world.py`) |
| Real congelado | 500 pedidos da fatia de seleção e 500 de safras maduras do `gap`, seed 42 | `reports/golden/manifest.json`; as linhas ficam fora do git | regressão de score por versão no lote e portão de promoção; nunca em ajuste ou escolha | pronto (`training.golden`) |
| LLM | motivos de score escritos à mão, com os trechos que a explicação não pode conter: 8 de desenvolvimento e 30 reservados | `explain/golden/` | `explain.evaluate` | pronto |

O conjunto real congelado nunca entra no treino. Se a fonte mudar, o hash falha antes de qualquer métrica.

## Métricas

| Pergunta | Métrica | Critério | Valor |
|---|---|---|---|
| Separa bom de mau? | AUC e KS fora do tempo | boosting só substitui a logística com ganho além do ruído | D0: 0,6555 e 0,2206 (logística); backtest: AUC 0,6333 |
| A probabilidade é confiável? | erro de calibração e Brier | antes e depois de calibrar | D0: 0,0234 para 0,0125 (logística); backtest: 0,0086 |
| Vaza informação? | colunas que mudam no detector por invariância | zero | zero nos construtores e nas tabelas servidas, em 4 meses de corte (`features.audit`) |
| Offline e online concordam? | colunas diferentes numa amostra | zero | zero, 1.000 pedidos em 2016-01 e em 2014-01 |
| Online e lote concordam? | diferença absoluta máxima de score no mês servido | até 1e-9, sem resposta faltando | 2,2e-16 em 22.675 pedidos |
| Decide bem? | lucro no corte escolhido contra aprovar todos | medido no backtest | seleção: +US$ 202 mil; backtest: **-US$ 4,5 milhões** |
| Responde rápido? | p50 e p95 | registrar, sem meta inventada | 1 por vez: 24,7 e 44,5 ms |
| Drift é detectado? | alerta com e sem injeção | sem falso alerta na janela da referência; alerta com injeção | controle 0,002 sem alerta; injetado 1,061 com as 3 colunas alteradas |
| Vale trocar de modelo? | ganho do candidato no mesmo conjunto | `pipelines/gate.toml`: 0,005, além do ruído, calibração até +0,01 | T1: -0,0011 (recusado); T2: 0,0297 (promovido) |
| O texto gerado respeita os motivos? | casos reservados que passam na conferência e trechos proibidos aceitos | ADR-0016: pelo menos 90% e nenhum | 29 de 30 e nenhum; com a conferência final, 28 de 30 |

Limiares numéricos são fixados na sprint correspondente, antes de olhar o resultado do candidato.

## Cuidados de leitura

- Só há rótulo para empréstimo aprovado: a avaliação do corte não vale para quem foi recusado.
- Resultado no `gap` é backtest a posteriori; o modelo em D0 não conhecia esses rótulos.
- Drift real entre safras existe e é reportado separado do injetado.
