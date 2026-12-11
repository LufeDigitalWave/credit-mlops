# Especificação

Comportamento verificável, por capacidade. Stack e desenho ficam em [architecture.md](architecture.md). Se o rumo mudar, esta spec muda primeiro.

Status: C1 e C2 implementadas na Fase 1; C3 na Fase 2; C4 na Fase 3; C5 na Fase 4; C6 na Fase 5; C7 na Fase 6; C8 na Fase 7; C9 na Fase 8; C10 na Fase 9; C11 em andamento (Sprint 10: repositório privado com CI verde; publicação pendente).

## Glossário

| Termo | Significado |
|---|---|
| Safra | Empréstimos originados no mesmo mês |
| Data da decisão | Primeiro dia do mês de originação (`issue_d`); o dataset não tem o dia |
| Rótulo disponível | Data a partir da qual o resultado da safra pode ser usado (`label_available_at`) |
| D0 | Início da produção simulada: 2016-01 |
| Champion / challenger | Modelo em uso / candidato a substituí-lo |

## C1. Obter o dado (Fase 1)

- **Entrada:** endpoint público do Kaggle, sem conta.
- **Comportamento:** o primeiro download grava tamanho e SHA-256 em `data/dataset.lock.json`; os seguintes conferem. Arquivo diferente, resposta que não é gzip ou falha deixam o destino intocado.
- **Teste:** `tests/test_download.py`.

## C2. Preparar e dividir no tempo (Fase 1)

- **Comportamento:** descarta linhas que não são empréstimo, prazos diferentes de 36 meses e empréstimos fora da política de crédito, contando cada exclusão. Grava `applications` só com colunas conhecidas no pedido e `outcomes` com rótulo, data de disponibilidade e fluxo de caixa.
- **Regras:** rótulo 1 para `Charged Off` ou `Default`, 0 para `Fully Paid`, vazio nos demais e em safra não madura. `label_available_at = issue_d + 36 + 5 meses`.
- **Recusa:** configuração em que treino ou validação teriam rótulo desconhecido em D0; id duplicado.
- **Teste:** `tests/test_prepare.py`.

## C3. Features sem vazamento (Fase 2)

- Toda feature tem timestamp de evento e o treino usa point-in-time join.
- Agregado histórico só usa pedidos anteriores à data da decisão; agregado com rótulo só usa `label_available_at` menor ou igual à data.
- Teste automatizado reprova qualquer feature que use dado posterior; uma feature vazada de propósito prova que o teste detecta.
- Materializando até a data T, o valor offline em T é igual ao online. A carga reconstrói o online do zero.
- O join offline não devolve valor de segmento com mais de 40 dias; fatos do pedido não expiram.
- **Testes:** `tests/test_build.py`, `test_leakage.py`, `test_no_leakage.py`, `test_store.py`.

## C4. Treino e registro (Fase 3)

- Um comando treina regressão logística e gradient boosting, calibra e registra.
- Cada execução grava parâmetros, AUC, KS, erro de calibração, hash dos dados e versão das features.
- Modelo registrado com alias `champion` ou `challenger`. Só o primeiro treino cria o campeão; trocar é papel do portão de promoção.
- O modelo recarregado do registro dá o mesmo score do que foi medido.
- **Testes:** `tests/test_metrics.py`, `test_split_golden.py`, `test_model.py`, `test_training_data.py`, `test_registry.py`.

## C5. Decisão por lucro (Fase 4)

- Ganho de aprovar bom pagador e custo de aprovar mau pagador configuráveis.
- Aprova se `PD <= corte`. Gera a curva de lucro e escolhe na fatia de seleção o corte de maior lucro realizado; empate fica com o menor.
- Corte e parâmetros pertencem à versão do modelo, gravados como tags no registro.
- **Testes:** `tests/test_profit.py`, caso calculado à mão, e `test_economics.py`.

## C6. Serving online e em lote (Fase 5)

- API recebe o id do **pedido** (o dataset não tem id de cliente), busca features no online store e devolve probabilidade, decisão e versão do modelo.
- Entrada inválida é recusada (422, 411, 413) e `Host` desconhecido recebe 400; há `/health`, `/ready` e métricas.
- O modelo é carregado sem confiar no que o artefato declara (ADR-0015).
- Pedido fora do mês carregado: 404. Sem modelo ou sem carga: 503.
- Online e lote dão o mesmo score para o mesmo pedido, conferido em todo o mês carregado. O conjunto golden (2012 a 2015) não cabe na carga e fica como regressão do lote.
- Relatório de latência com p50 e p95.
- **Testes:** `tests/test_serving_app.py`, `test_serving_core.py`, `test_serving_startup.py`, `test_online_lookup.py`, `test_online_batch_consistency.py`, `test_batch_and_parity.py`.

## C7. Drift (Fase 6)

- PSI por feature e do score (a "população"), com limites em `monitoring/drift.toml`; ausência de valor medida como coluna própria.
- Janela sorteada da própria referência não alerta; drift injetado alerta, com log estruturado e arquivo, e relatório HTML apontando as features.
- Janelas reais da produção são reportadas à parte, porque podem ter drift verdadeiro.
- O drift injetado altera uma cópia dos dados brutos e nunca o feature store; alerta e relatório o marcam.
- **Testes:** `tests/test_drift.py`.

## C8. Retreino com portão (Fase 7)

- Alerta dispara retreino só com safras maduras na data simulada.
- Candidato e champion são comparados nas mesmas métricas e no mesmo conjunto rotulado; promoção só com margem mínima configurável.
- Dois cenários escolhidos por data, um recusado e um promovido, com os dados reais. Rollback por comando.
- O portão usa só rótulos disponíveis na data, em safras fora do treino do candidato.
- **Testes:** `tests/test_gate.py`.

## C9. Documentação (Fase 8)

README como estudo de caso, post-mortem e lista de imagens. Cada número com o comando que o gerou.

## C10. Explicação com LLM local (Fase 9)

- Comando recebe o id do pedido e escreve, para o analista, decisão, probabilidade, corte e até 4 motivos (2 de cada sentido).
- Motivos pela contribuição de cada feature no LightGBM; outro algoritmo é recusado.
- O modelo local só redige e vê apenas fator, valor e sentido. Não decide nem altera score, e fica fora da API.
- Frase que não passa na conferência vira texto fixo; sem servidor, texto fixo; pesos diferentes do registrado, erro.
- Avaliação com golden set próprio: 8 casos para o prompt, 30 reservados, limiar no ADR-0016.
- Baixar pesos depende de ok do responsável (dado em 01/12/2026 para `qwen3.5:4b`).
- **Testes:** `tests/test_explain_*.py`; os que usam o modelo real têm o marcador `llm`.

## C11. Publicação (Sprint 10)

- **Ator:** avaliador sem acesso à máquina do autor.
- **Comportamento:** abre o repositório sem convite; a primeira tela do README diz o problema, o resultado e o que é simulado; encontra a licença, as decisões com status definido, um post-mortem de uma falha real e uma execução do CI.
- **Identidade:** nenhum commit, arquivo ou mensagem publicada leva o e-mail pessoal ou o caminho do perfil local. Hashes citados têm conversão para os novos.
- **Dado:** nenhuma linha de empréstimo é publicada; o dataset continua fora do repositório.
- **Exceção:** conferência que falha impede o push; CI vermelho impede tornar público; ADR recusado volta o assunto para decisão antes de publicar.
- **Permissão:** cada push e a mudança de visibilidade pedem ok do responsável.
- **Como testar:** conferências V1 a V10 de [publication.md](publication.md) e a execução do CI.

## Fora de escopo

Nuvem, dado real de cliente, autenticação multiusuário, empréstimos de 60 meses, inferência de rejeitados e qualquer uso do resultado para decidir crédito de verdade.
