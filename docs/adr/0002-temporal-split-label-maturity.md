# ADR-0002: split temporal com safras maduras

- **Status:** proposta (a regra de safras maduras foi decidida pelo Luiz; as datas aguardam a revisão dele)
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O resultado de um empréstimo de 36 meses só é conhecido anos depois. Usar o rótulo antes disso é vazamento temporal. O arquivo vai até dezembro de 2018, com pagamentos até março de 2019.

## Decisão
- Só empréstimos de 36 meses dentro da política de crédito.
- Rótulo da safra disponível em `issue_d + 36 + 5 meses`. Os 5 meses aproximam o prazo até a baixa por inadimplência.
- D0 (início da produção simulada) em 2016-01. Treino até 2011-12, validação de 2012-01 a 2012-08, `gap` de 2012-09 a 2015-12, produção de 2016 a 2018.

Medido com `uv run python -m data.prepare` (`reports/data/split_counts.json`):

| Período | Linhas | Com rótulo | Taxa de maus | Meses |
|---|---|---|---|---|
| train | 29.096 | 29.096 | 11,09% | 2007-06 a 2011-12 |
| validation | 23.209 | 23.209 | 14,11% | 2012-01 a 2012-08 |
| gap | 566.426 | 510.796 | 13,90% | 2012-09 a 2015-12 |
| production | 988.585 | 0 | não há | 2016-01 a 2018-12 |

## Opções de D0 medidas

Contagem sobre os parquets da Fase 1, com a mesma regra de maturidade. "Conhecidas" soma treino e validação.

| D0 | Conhecidas em D0 (maus) | Última safra conhecida | Produção simulada | Produção com rótulo no snapshot |
|---|---|---|---|---|
| 2015-01 | 23.358 (2.572) | 2011-08 | 48 meses, 1.271.758 linhas | 227.543 |
| **2016-01** (proposta) | 52.305 (6.501) | 2012-08 | 36 meses, 988.585 linhas | 0 |
| 2017-01 | 131.849 (16.602) | 2013-08 | 24 meses, 665.090 linhas | 0 |

- 2015-01 permite conferir parte da produção a posteriori, com menos da metade dos dados de treino.
- 2017-01 tem 2,5 vezes mais dados de treino, com um ano a menos de produção.

## Alternativas consideradas
- Alvo em 12 meses e ignorar o atraso: descartados pelo Luiz na Fase 0.
- Maturidade por empréstimo (usando a data do último pagamento para escolher quem entra): selecionaria pela própria informação futura.

## Consequências
- O primeiro modelo nasce com dados de pelo menos 3 anos e 5 meses antes da produção. É o custo real de safras maduras.
- A produção simulada não tem rótulo: serve para drift de features e de score.
- O retreino usa o `gap` conforme as safras amadurecem na data simulada; o mesmo `gap` permite um backtest a posteriori, identificado como tal.
- A validação (14,1% de maus) já difere do treino (11,1%): há mudança real antes de qualquer drift injetado.
- Safras de 2015-11 e 2015-12 não amadureceram até o snapshot e ficam sem rótulo.
- Mudar datas: editar `data/split.toml`; o preparo recusa combinação com rótulo indisponível.
