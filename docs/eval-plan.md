# Plano de avaliação e golden dataset

## Três conjuntos golden

| Conjunto | Conteúdo | Versionado | Usado em | Status |
|---|---|---|---|---|
| Sintético | linhas feitas à mão com o resultado calculado por uma pessoa: split e maturidade, vazamento, lucro | inteiro no git, dentro dos testes | todo `pytest` | split e features prontos (`tests/test_prepare.py`, `tests/world.py`) |
| Real congelado | amostra de pedidos sorteada com seed fixa, de validação e de safras maduras do `gap` | script e manifesto com hash; as linhas ficam fora do git | paridade offline/online, paridade online/lote, regressão do portão de promoção | Sprint 3 |
| LLM | motivos de score com as afirmações que a explicação pode e não pode fazer | inteiro no git | Fase 9 | Sprint 9 |

O conjunto real congelado nunca entra no treino. Se a fonte mudar, o hash falha antes de qualquer métrica.

## Métricas

| Pergunta | Métrica | Critério | Valor |
|---|---|---|---|
| Separa bom de mau? | AUC e KS fora do tempo | boosting comparado à regressão logística | pendente |
| A probabilidade é confiável? | erro de calibração e Brier | antes e depois de calibrar | pendente |
| Vaza informação? | colunas que mudam no detector por invariância | zero | zero nos construtores e nas tabelas servidas, em 4 meses de corte (`features.audit`) |
| Offline e online concordam? | colunas diferentes numa amostra | zero | zero, 1.000 pedidos em 2016-01 e em 2014-01 |
| Online e lote concordam? | diferença absoluta máxima de score | até 1e-9 | pendente |
| Decide bem? | lucro esperado no corte escolhido na validação | medido no backtest | pendente |
| Responde rápido? | p50 e p95 | registrar, sem meta inventada | pendente |
| Drift é detectado? | alerta com e sem injeção | sem falso alerta na janela da referência; alerta com injeção | pendente |
| Vale trocar de modelo? | ganho do candidato no mesmo conjunto | margem mínima configurável, definida na Sprint 7 | pendente |

Limiares numéricos são fixados na sprint correspondente, antes de olhar o resultado do candidato.

## Cuidados de leitura

- Só há rótulo para empréstimo aprovado: a avaliação do corte não vale para quem foi recusado.
- Resultado no `gap` é backtest a posteriori; o modelo em D0 não conhecia esses rótulos.
- Drift real entre safras existe e é reportado separado do injetado.
