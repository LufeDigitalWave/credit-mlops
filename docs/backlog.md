# Backlog por sprint

Uma sprint por fase. Cada uma termina com evidência em `docs/changes/`, revisão do diff, commit e parada à espera do "segue". Tasks são detalhadas quando a sprint começa; abaixo, só a Sprint 1 está detalhada.

| Sprint | Marco | Fase | Pronto quando | Status |
|---|---|---|---|---|
| 1 | POC | Base e dados | gates verdes, serviços saudáveis, contagem por período | aguardando aceite |
| 2 | POC | Features sem vazamento | teste de vazamento detecta a feature armadilha; offline igual ao online | não iniciada |
| 3 | POC | Treino e registro | um comando treina e registra; execuções comparáveis no MLflow | não iniciada |
| 4 | MVP | Decisão por lucro | curva em `reports/`; teste com caso à mão | não iniciada |
| 5 | MVP | Serving | paridade online/lote no golden; entrada inválida recusada; p50 e p95 | não iniciada |
| 6 | Operação | Drift | sem drift não alerta; injetado alerta e o HTML aponta as features | não iniciada |
| 7 | Operação | Retreino | um promovido e um recusado, com seed e logs; rollback | não iniciada |
| 8 | Release 1.0 | Documentação | README, diagrama, post-mortem, lista de imagens | não iniciada |
| 9 | Extensão | LLM local | explicação avaliada por golden set; modelo aprovado antes do download | não iniciada |

## Sprint 1

| Task | Entrega | Prova |
|---|---|---|
| 1.1 | Repositório, ignore, lockfile, lint e tipos | `uv run python -m scripts.verify` |
| 1.2 | Download com checksum | `tests/test_download.py` |
| 1.3 | Preparo e split temporal | `tests/test_prepare.py`, `reports/data/split_counts.json` |
| 1.4 | Prova do Feast e do stack conjunto | ADR-0007 |
| 1.5 | Postgres, Redis e MLflow | `docker compose up -d --wait`, `scripts.smoke_services` |
| 1.6 | Gate local e workflow de CI | `scripts/verify.py`, `.github/workflows/ci.yml` (não executado) |
| 1.7 | Pacote de documentos | `docs/`, `AGENTS.md` |

## Entradas já conhecidas para as próximas sprints

- **Sprint 2:** decidir `mort_acc` (vazio no treino); conferir no dicionário de dados se os atributos de birô são da data do pedido; agregados por `zip_code`, estado e finalidade com e sem rótulo; repetir a paridade como teste.
- **Sprint 3:** treino com 29 mil linhas; medir efeito de `zip_code` e `addr_state` como proxy; model card.
- **Sprint 5:** imagem da API com `libgomp1`; Prometheus e Grafana no Compose.
- **Sprint 7:** o retreino só vê safras maduras na data simulada, então o cenário "promovido" precisa ser desenhado e medido, não presumido.

## Dívida e pendências

- Sem remoto: o CI nunca rodou e o repositório só existe neste disco.
- Datas do split e ADRs 0003, 0004 e 0007 aguardam revisão do Luiz.
