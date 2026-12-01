# pipelines

Retreino com portão de promoção ([ADR-0014](../docs/adr/0014-promotion-gate.md)).

| Módulo | Papel |
|---|---|
| `retrain.py` | flow do Prefect: alerta, candidato, corte, portão, promoção |
| `gate.py` e `gate.toml` | a regra |
| `promotion.py` | move o alias, guarda a campeã anterior, registra |
| `promote.py`, `rollback.py` | comandos manuais |
| `hindsight.py` | o que aconteceu depois, a posteriori |

Saídas em `reports/pipelines/<cenário>/`: `decision.json`, `flow.log`, relatórios do treino e `hindsight.json`.
