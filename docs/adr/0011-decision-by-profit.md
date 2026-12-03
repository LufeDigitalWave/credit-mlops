# ADR-0011: decisão por lucro, regra escrita antes de calcular o corte

- **Status:** aceita (Luiz, 02/12/2026; aplicada antes do aceite, ver ADR-0009)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
O pedido é calcular o lucro por ponto de corte com o ganho de aprovar um bom pagador e o custo de aprovar um mau pagador configuráveis, e escolher o corte.

Medido antes desta decisão: `total_pymnt` já inclui as recuperações (confere em 100% dos 163.252 empréstimos baixados de 36 meses), e só cerca de 4% dos scores do campeão na seleção passam do ponto de equilíbrio esperado.

## Decisão
- **Parâmetros:** dois, em dólares por empréstimo aprovado, em `decision/economics.toml`. `lucro(corte) = ganho × bons aprovados − custo × maus aprovados`.
- **Padrões:** média do resultado líquido (`total_pymnt − funded_amnt − collection_recovery_fee`) dos bons e dos maus conhecidos em D0, fora a fatia de seleção e o golden. Comando: `uv run python -m decision.economics --as-of 2016-01`.
- **Regra de aprovação:** aprova se `PD <= corte`. Uma única função (`decision.profit.approve`), usada pela API e pelo lote.
- **Escolha do corte:** o de maior lucro realizado na fatia de seleção, com os scores do modelo carregado do registro. Empate: o menor corte (aprova menos pelo mesmo lucro).
- **Checagem:** o ponto de equilíbrio `ganho / (ganho + custo)` é mostrado ao lado; distância maior que 0,05 é registrada como alerta de calibração na cauda.
- **O corte pertence à versão do modelo:** gravado como tag da versão no MLflow, junto com os parâmetros. Serving recusa modelo sem corte.
- **Backtest:** um número, a posteriori: lucro no corte escolhido contra aprovar todos, no `gap`.

## Limites
- Todos os pedidos já passaram pelo crivo da plataforma; o corte só recusa dentro dos aprovados dela.
- Todos os empréstimos pesam igual; valor emprestado, juros, custo de captação e prazo até o recebimento ficam de fora.

## Consequências
Se a curva sair quase plana, esse é o resultado e é relatado assim, com a sensibilidade do corte à razão entre custo e ganho. Os parâmetros não são ajustados para o gráfico ficar mais marcado.

## Resultado (nota do aceite, 02/12/2026)

- Na fatia de seleção, o corte 0,257 aprova 95,4% e rende US$ 202 mil a mais que aprovar todos (`reports/decision/decision_2016-01.json`).
- No backtest a posteriori, em 510.296 pedidos, o mesmo corte aprova 93,3% e rende **US$ 4,5 milhões a menos** que aprovar todos, cerca de US$ 8,81 por pedido (`reports/decision/backtest_2016-01.json`, `uv run python -m decision.backtest --as-of 2016-01`).
- A regra fica como mecanismo. O corte não é evidência de ganho. A causa não foi isolada; os limites acima são candidatos.
