# Estado corrente

Atualizado em 11/12/2026.

- **Fase:** 9 concluída; versão 1.2.0 em `main`. Sprint 10: tasks 10.1 a 10.12 concluídas. Este repositório é a cópia reescrita (pasta `credit-mlops-public`, ao lado do original) e é a linha de trabalho; o original não recebe mais commits. No GitHub: `LufeDigitalWave/credit-mlops`, privado, com CI no Actions. Exceções de dependência em ADR-0007 (revisar a do `orjson` quando sair correção). Próxima: 10.13, tornar público e conferir sem login, que espera o ok A5. Cada push pede ok. Evidência em `docs/changes/2026-12-02-sprint-10.md`; hashes antigos em `docs/history-rewrite.md`.
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Modelo de crédito:** `credit-risk` no MLflow; `champion` = versão 7 (LightGBM, promovida em T2); versão 2 é a campeã anterior.
- **Modelo de linguagem:** `qwen3.5:4b` no Ollama 0.40.16, opcional (perfil `llm`), digest em `explain/model.lock.json`; fora do padrão de `explain.run` por decisão de 02/12 (ADR-0016); usar com `--model`.
- **Aguardando revisão (não bloqueia):** nenhum ADR.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Serviços:** parados ao fim da task 10.10, com volumes preservados. `docker compose up -d --wait` volta ao mês 2016-01 carregado; o modelo de linguagem sobe e para com `--profile llm` (o `docker compose stop` simples não o alcança).
