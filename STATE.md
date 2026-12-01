# Estado corrente

Atualizado em 01/12/2026.

- **Fase:** 7 (retreino com portão). Fases 1 a 6 em `main`.
- **Ritmo:** fases em sequência desde 30/11/2026 (ADR-0009). Próxima parada obrigatória: Fase 9 (download de pesos).
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Modelo:** `credit-risk` no MLflow; `champion` = versão 2 (logística), `challenger` = versão 3 (LightGBM).
- **Aguardando revisão (não bloqueia):** ADRs 0003, 0004, 0007, 0008, 0010, 0011, 0012 e 0013.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Serving:** API em 127.0.0.1:8000 com o mês 2016-01 carregado; lote em `data/processed/scores/model_v2`.
