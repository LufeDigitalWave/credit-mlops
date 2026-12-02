# Backlog por sprint

Uma sprint por fase, em sequência (ADR-0009). Cada uma termina com evidência em `docs/changes/`, revisão do diff, commit e merge. Tasks são detalhadas quando a sprint começa.

| Sprint | Marco | Fase | Pronto quando | Status |
|---|---|---|---|---|
| 1 | POC | Base e dados | gates verdes, serviços saudáveis, contagem por período | concluída |
| 2 | POC | Features sem vazamento | teste de vazamento detecta a feature armadilha; offline igual ao online | concluída |
| 3 | POC | Treino e registro | um comando treina e registra; execuções comparáveis no MLflow | concluída |
| 4 | MVP | Decisão por lucro | curva em `reports/`; teste com caso à mão | concluída |
| 5 | MVP | Serving | paridade online/lote no mês servido; entrada inválida recusada; p50 e p95 | concluída |
| 6 | Operação | Drift | sem drift não alerta; injetado alerta e o HTML aponta as features | concluída |
| 7 | Operação | Retreino | um promovido e um recusado, com logs; rollback | concluída |
| 8 | Release 1.0 | Documentação | README, diagrama, post-mortem, lista de imagens | concluída |
| 9 | Extensão | LLM local | explicação avaliada por golden set; modelo aprovado antes do download | concluída |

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

## Sprint 2

| Task | Entrega | Prova |
|---|---|---|
| 2.1 | Data de referência das colunas e `mort_acc` | ADR-0003 |
| 2.2 | Visões, entidades e convenção de mês | ADR-0008 |
| 2.3 | Agregados com e sem rótulo | `tests/test_build.py` |
| 2.4 | Detector e armadilhas | `tests/test_no_leakage.py`, `features.audit` |
| 2.5 | Registro, join de treino e carga no Redis | `features.run`, `features.training` |
| 2.6 | Paridade offline e online | `tests/test_store.py`, `reports/features/parity.json` |
| 2.7 | Custo do join em volume real | ADR-0008 |

## Entradas já conhecidas para as próximas sprints

- **Extensão possível:** lucro por valor emprestado e juros no lugar de valores fixos por empréstimo; o resultado do corte indica que essa simplificação pesa.
- **Extensão possível:** agendar o monitor e o flow; hoje rodam por comando.
- **Extensão possível:** vários processos na API, com métricas em modo multiprocesso, se a vazão importar.
- **Sprint 7:** o retreino só vê safras maduras na data simulada, então o cenário "promovido" precisa ser desenhado e medido, não presumido.

## Dívida e pendências

- Sem remoto: o CI nunca rodou e o repositório só existe neste disco.
- ADRs 0003, 0004, 0007, 0008, 0010, 0011, 0012, 0013, 0014, 0015 e 0016 aguardam revisão do Luiz.
- `AGENTS.md` ainda não cita o Ollama na linha de stack; mudar o documento depende do ok do Luiz.
- Modelo de linguagem fora do padrão (02/12): para voltar, precisa vencer o texto fixo numa leitura humana com critério escrito antes (ADR-0016).
- Sem explicação para a regressão logística (rollback).
- CVE-2026-140095 no `semver` 3.1.2 (via Prefect): gate vermelho em `audit-app`; a 3.1.3 completa duas semanas em 10/12.
- Antes de um primeiro push: o histórico tem um caminho do perfil local em versões antigas de `proxima-conversa/PROMPT.md` e o e-mail pessoal nos metadados dos commits. Reescrever histórico é decisão do Luiz.
- Contêineres alcançam as portas do host por `host.docker.internal`; fechar isso pede autenticação nos serviços.
