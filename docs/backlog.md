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
| 10 | Publicação | Repositório público | conferências V1 a V10, CI verde e repositório público | em andamento (10.1 a 10.5 e 10.7 concluídas; post-mortem e README aguardam leitura do Luiz; 10.6 pendente) |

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

## Sprint 10

Desenho e aprovações em [publication.md](publication.md). Ordem obrigatória; "ok" é o do Luiz.

| Task | Entrega | Arquivos prováveis | Depende de | Pronto quando | Risco | Ok |
|---|---|---|---|---|---|---|
| 10.1 | Decidir os ADRs 0003, 0004, 0007, 0008 e 0010 a 0016, um por vez | `docs/adr/`, `STATE.md` | nenhuma | cada um aceito ou recusado; recusa registrada reabre a spec | decisão recusada muda código | decisão |
| 10.2 | Aceitar o ADR-0017 e ajustar a constituição | `docs/adr/0017-public-repository.md`, `AGENTS.md` | 10.1 | três mudanças do ADR aplicadas | constituição | A1 |
| 10.3 | Varredura do que será publicado | `scripts/scan_publication.py`, teste | 10.1 | teste pega id e caminho plantados; V5 e V6 no original registradas | falso positivo com contagens | não |
| 10.4 | Licença MIT e nota sobre a licença do dado | `LICENSE`, `README.md` | 10.2 | arquivo na raiz e seção no README | nome do titular | nome |
| 10.5 | Post-mortem da recarga do Redis que mantinha valores antigos | `docs/post-mortem.md`, `README.md`, `docs/spec.md` (C9) | nenhuma | cada fato apontando para ADR-0008, `docs/changes/2026-11-30-fase-2.md`, teste ou commit; declarado como achado em desenvolvimento | escrever de memória | leitura |
| 10.6 | Imagens capturadas pelo Luiz e no README | `reports/images/`, `README.md` | 10.4 | só links para arquivos que existem; regras de `docs/imagens.md` | dado visível na tela | Luiz captura |
| 10.7 | Primeira tela do README para leitura de cinco minutos | `README.md` | 10.5, 10.6 | problema, resultado, o que é simulado e como rodar logo no começo; todo número com comando | promessa sem evidência | leitura |
| 10.8 | Fechar a linhagem original | `CHANGELOG.md` (1.2.0), `docs/changes/` | 10.2 a 10.7 | gate verde, revisão do diff, `/security-review`, merge em `main` e tag `v1.2.0` | gate lento | não |
| 10.9 | Copiar e reescrever; tabela de hashes | na cópia: `.gitignore`, `docs/history-rewrite.md` | 10.8 | antes: varredura com lista revisada de coincidências aceitas, que falha sempre em e-mail ou caminho, e lendo objetos de tag (ou tag leve); V1 a V4 e V7 a V10 passam; V5 e V6 repetidas na cópia | corte incompleto | A2, A3 |
| 10.10 | Ensaio do CI no WSL e gate na cópia | `docs/changes/` na cópia | 10.9 | passos sem serviço verdes no clone limpo; gate com o stack subido pela cópia | volumes compartilhados | não |
| 10.11 | Repositório privado, primeiro push e CI | `.github/workflows/ci.yml` | 10.10 | execução verde no commit enviado | primeira execução em Linux pode falhar | A4 |
| 10.12 | Trocar as frases de "CI nunca rodou" pela evidência | `README.md`, `ci.yml`, `STATE.md`, `docs/backlog.md` | 10.11 | link da execução citado | afirmar antes de rodar | A4 |
| 10.13 | Tornar público e conferir sem login | nenhum | 10.12 | README, imagens e CI visíveis a anônimo | sem volta na prática | A5 |
| 10.14 | Encerrar o corte | `STATE.md`, `proxima-conversa/`, memória | 10.13 | trabalho apontado para a cópia; original marcado como arquivo | duas linhagens em uso | não |

## Entradas já conhecidas para as próximas sprints

- **Extensão possível:** lucro por valor emprestado e juros no lugar de valores fixos por empréstimo; o resultado do corte indica que essa simplificação pesa.
- **Extensão possível:** agendar o monitor e o flow; hoje rodam por comando.
- **Extensão possível:** vários processos na API, com métricas em modo multiprocesso, se a vazão importar.
- **Sprint 7:** o retreino só vê safras maduras na data simulada, então o cenário "promovido" precisa ser desenhado e medido, não presumido.

## Dívida e pendências

- Sem remoto: o CI nunca rodou e o repositório só existe neste disco.
- Modelo de linguagem fora do padrão (02/12): para voltar, precisa vencer o texto fixo numa leitura humana com critério escrito antes (ADR-0016).
- Sem explicação para a regressão logística (rollback).
- Remover a exceção `exclude-newer-package` do `semver` quando o `exclude-newer` geral passar de 26/11 (ADR-0007).
- Antes de um primeiro push: o histórico tem um caminho do perfil local em versões antigas de um arquivo de repasse e o e-mail pessoal nos metadados dos commits. Tratado na Sprint 10 (ADR-0017).
- Contêineres alcançam as portas do host por `host.docker.internal`; fechar isso pede autenticação nos serviços.
