# decision

Corte de aprovação por lucro esperado. Regra no [ADR-0011](../docs/adr/0011-decision-by-profit.md).

| Módulo | Papel |
|---|---|
| `profit.py` | a única regra de aprovação (`PD <= corte`) e a curva de lucro |
| `economics.toml` | ganho por bom e custo por mau, em dólares por empréstimo aprovado |
| `economics.py` | mede os dois parâmetros nos resultados conhecidos numa data |
| `choose.py` | escolhe o corte de cada versão, grava como tag no MLflow e desenha a curva |
| `backtest.py` | lucro do corte no `gap`, a posteriori |
