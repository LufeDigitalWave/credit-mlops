# Estado corrente

Atualizado em 01/12/2026.

- **Fase:** 8 (documentação final). Fases 1 a 7 em `main`.
- **Ritmo:** fases em sequência desde 30/11/2026 (ADR-0009). Próxima parada obrigatória: Fase 9 (download de pesos).
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Modelo:** `credit-risk` no MLflow; `champion` = versão 7 (LightGBM, promovida em T2); versão 2 é a campeã anterior.
- **Aguardando revisão (não bloqueia):** ADRs 0003, 0004, 0007, 0008, 0010, 0011, 0012, 0013 e 0014.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Serving:** API em 127.0.0.1:8000 com o mês 2016-01 carregado; lote em `data/processed/scores/model_v2`.
