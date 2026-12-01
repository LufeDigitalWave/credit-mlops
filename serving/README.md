# serving

Mesma regra de score na API e no lote ([ADR-0012](../docs/adr/0012-serving.md)).

| Módulo | Papel |
|---|---|
| `core.py` | pontua e decide; mantém o campeão em memória |
| `online/` | API FastAPI, métricas e leitura do online store |
| `batch/score.py` | pontua meses inteiros e o conjunto golden |
| `parity.py` | todo o mês carregado: HTTP contra o lote |
| `loadtest.py` | latência p50, p95 e p99 |
