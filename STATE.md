# Estado corrente

Atualizado em 30/11/2026.

- **Fase:** 3 (treino e registro) em andamento. Fases 1 e 2 em `main`.
- **Ritmo:** fases em sequência desde 30/11/2026 (ADR-0009). Próxima parada obrigatória: Fase 9 (download de pesos).
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Aguardando revisão (não bloqueia):** ADRs 0003, 0004, 0007 e 0008.
- **Serviços:** parados com `docker compose stop`; volumes preservados. O Redis guarda a carga de 2016-01.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Adiado:** Prometheus e Grafana na Fase 5.
- **Próxima fase:** 3, treino e registro. Ver [proxima-conversa](proxima-conversa/PROMPT.md).
