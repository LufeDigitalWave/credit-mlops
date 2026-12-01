# Estado corrente

Atualizado em 30/11/2026.

- **Fase:** 3 (treino e registro) na branch `sprint/3-training`: treino, registro e backtest executados; faltam documentos, gate completo e merge. Fases 1 e 2 em `main`.
- **Ritmo:** fases em sequência desde 30/11/2026 (ADR-0009). Próxima parada obrigatória: Fase 9 (download de pesos).
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Aguardando revisão (não bloqueia):** ADRs 0003, 0004, 0007 e 0008.
- **Serviços:** parados com `docker compose stop`; volumes preservados.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Adiado:** Prometheus e Grafana na Fase 5.
- **Retomar por:** fechar a Fase 3 (itens abaixo). Resultados em `reports/training/`.

## Para fechar a Fase 3

1. `docs/model-card.md` com ablações, backtest e validação adversarial.
2. README, spec (C4), plano de avaliação, backlog, CHANGELOG e `docs/changes/` da fase.
3. `uv run python -m scripts.verify` com os serviços no ar; teste contra o MLflow com marcador `integration` (ainda não existe).
4. Merge em `main`; advisor antes do desenho das Fases 4 e 5.

## Ressalvas já conhecidas

- Campeão: regressão logística (versão 2), AUC 0,6555 na seleção; LightGBM (versão 3) 0,6599, diferença dentro do ruído (-0,0011 a 0,0098).
- Backtest em 510.296 empréstimos: campeão 0,6333, LightGBM 0,6368 (diferença de 0,0025 a 0,0045). Não muda a escolha (ADR-0010).
- Versões 1 a 3 marcadas `git_dirty=True` por causa de relatórios não rastreados; a função foi corrigida depois.
- A versão 1 e uma execução `train-2016-01` em estado RUNNING são restos da primeira tentativa, que quebrou no console do Windows.
- O grupo `assumed` entrou por pouco (limite inferior 0,0002).
