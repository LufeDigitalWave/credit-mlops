# features

Features do modelo, sem informação do futuro. Desenho no [ADR-0008](../docs/adr/0008-feature-design.md).

| Módulo | Papel |
|---|---|
| `build.py` | tabelas de features (única transformação) |
| `leakage.py` | detector por invariância |
| `traps.py` | features vazadas de propósito; nunca registrar |
| `store.py` | definições do Feast, join, carga e paridade |
| `run.py` | monta, registra, carrega o Redis e confere a paridade |
| `training.py` | join do treino e custo em volume real |
| `audit.py` | vazamento nos dados reais |
