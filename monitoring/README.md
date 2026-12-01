# monitoring

Drift do que o modelo em serviço recebe ([ADR-0013](../docs/adr/0013-drift-rule.md)).

| Item | Papel |
|---|---|
| `drift.py` | PSI pelo Evidently, alerta, relatório HTML e série mensal |
| `drift.toml` | limites |
| `inject.py` | drift controlado para demonstração |
| `prometheus/`, `grafana/` | coleta e painel da API |

Saídas em `reports/monitoring/v<versão>/`: `alerts/*.json`, `series.json`, `psi_series.png` e `html/` (fora do git).
