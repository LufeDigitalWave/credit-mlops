# Estado corrente

Atualizado em 02/12/2026.

- **Fase:** 9 concluída; versão 1.2.0 em `main` (preparo da publicação). Sprint 10: tasks 10.1 a 10.8 concluídas; próxima: 10.9, copiar o repositório e reescrever o histórico, que espera os oks A2 (baixar `git-filter-repo`) e A3 (criar a cópia). Sem remoto, nada publicado. Evidência em `docs/changes/2026-12-02-sprint-10.md`. Ver `docs/publication.md`.
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Modelo de crédito:** `credit-risk` no MLflow; `champion` = versão 7 (LightGBM, promovida em T2); versão 2 é a campeã anterior.
- **Modelo de linguagem:** `qwen3.5:4b` no Ollama 0.40.16, opcional (perfil `llm`), digest em `explain/model.lock.json`; fora do padrão de `explain.run` por decisão de 02/12 (ADR-0016); usar com `--model`.
- **Aguardando revisão (não bloqueia):** nenhum ADR.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Serviços:** parados ao fim da task 10.8, com volumes preservados. `docker compose up -d --wait` volta ao mês 2016-01 carregado; o modelo de linguagem sobe e para com `--profile llm` (o `docker compose stop` simples não o alcança).
