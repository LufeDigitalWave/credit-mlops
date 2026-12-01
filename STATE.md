# Estado corrente

Atualizado em 01/12/2026.

- **Fase:** 8 concluída (release 1.0 em `main`). A Fase 9 (LLM local) não foi iniciada.
- **Parada atual:** a Fase 9 depende do ok do Luiz para baixar pesos de modelo e, se preciso, instalar um runtime local (ADR-0006).
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Modelo:** `credit-risk` no MLflow; `champion` = versão 7 (LightGBM, promovida em T2); versão 2 é a campeã anterior.
- **Aguardando revisão (não bloqueia):** ADRs 0003, 0004, 0007, 0008, 0010, 0011, 0012, 0013, 0014 e 0015.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Serviços:** parados ao fim da Fase 8, com volumes preservados. `docker compose up -d --wait` volta ao mês 2016-01 carregado; lotes em `data/processed/scores/model_v2` e `model_v7`.
