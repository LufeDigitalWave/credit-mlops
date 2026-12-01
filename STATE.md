# Estado corrente

Atualizado em 30/11/2026.

- **Fase:** 2 (feature store sem vazamento) concluída na branch `sprint/2-features`, aguardando o "segue" do Luiz.
- **`main`:** contém a Fase 1.
- **Split:** aceito em 30/11/2026 (D0 em 2016-01).
- **Aguardando decisão:** ADRs 0003, 0004, 0007 e 0008 seguem como proposta; se as próximas fases rodam sem parada entre elas.
- **Serviços:** parados com `docker compose stop`; volumes preservados. O Redis guarda a carga de 2016-01.
- **Dados:** `data/raw/` e `data/processed/` existem só neste disco; recriáveis pelos comandos do README.
- **Adiado:** Prometheus e Grafana na Fase 5.
- **Próxima fase:** 3, treino e registro. Ver [proxima-conversa](proxima-conversa/PROMPT.md).
