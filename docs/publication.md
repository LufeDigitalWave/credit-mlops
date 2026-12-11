# Publicação (Sprint 10)

Prompt mestre, desenho do corte e verificação. Comportamento esperado em [spec.md](spec.md) (C11), tasks em [backlog.md](backlog.md), decisão em [ADR-0017](adr/0017-public-repository.md). Nível N1. Não há mudança em fluxo de modelo de linguagem, então não há plano de eval novo.

## Prompt mestre

### Missão
Tornar o credit-mlops avaliável por um link, sem expor dado pessoal do autor nem prometer o que não rodou. Dois leitores: quem tem cinco minutos e entende o projeto pela primeira tela do README, e quem clona, lê as decisões e roda.

### Não objetivos
Capacidade técnica nova, nuvem ou serviço pago, deploy, README completo em inglês, itens de N2 não pedidos, espelho na VPS.

### Princípios
1. O que vai a público foi conferido por comando antes do primeiro push, que é o ponto sem volta.
2. Número, selo ou frase sobre o CI só depois de uma execução real, com link ou comando.
3. Relatório gravado é evidência: não se edita para combinar com hashes novos.
4. Todo conteúdo muda na linhagem original; depois vem a reescrita; depois só a tabela de hashes e as correções vindas do CI.
5. Nenhum documento novo escreve o e-mail antigo ou caminho de perfil. Os comandos os leem do ambiente.

### O que pede ok do responsável, a cada vez

| Ok | Ação | Risco | Como desfazer |
|---|---|---|---|
| A1 | Aceitar o ADR-0017 e mudar o `AGENTS.md` | muda a constituição | reverter o commit |
| A2 | Baixar `git-filter-repo` (versão fixada, via `uvx`) | ferramenta de terceiros | apagar o cache do `uv` |
| A3 | Criar a cópia fora da pasta do projeto e reescrever o histórico dela | nenhum sobre o original | apagar a cópia (o responsável apaga) |
| A4 | Criar o repositório privado e dar o primeiro push; cada push seguinte | o histórico enviado não se reescreve | o responsável apaga o repositório |
| A5 | Tornar público | cópia e indexação por terceiros | fechar não recolhe cópias |

Se o guard hook bloquear algum comando, o agente para e entrega o comando ao responsável. Não contorna.

### Pronto
Repositório público, CI verde no commit publicado, verificação abaixo registrada em `docs/changes/` com a lista do validado e a do não validado.

### Como mudar este documento
Mudança de escopo ou de aprovação passa por ADR e ok do responsável. Mudança de comportamento muda primeiro a spec.

## Desenho do corte

```text
original (só local)                     cópia (../credit-mlops-public)          GitHub
sprint/10: ADRs, LICENSE, README,
post-mortem, imagens, varredura
        │ merge em main, gate verde
        └── git clone --no-local ────▶  git filter-repo
                                        conferência de identidade e conteúdo
                                        tabela de hashes + .gitignore
                                        ensaio de CI no WSL ──── push main ───▶ privado
                                        correções do CI ───────── push ───────▶ CI verde ──▶ público
```

### Reescrita
Na cópia recém-clonada, com o arquivo de mailmap criado fora dos dois repositórios:

- remover o caminho `proxima-conversa/` (`--invert-paths`);
- trocar autor e committer pelo endereço `<id>+LufeDigitalWave@users.noreply.github.com`, com o `<id>` lido por `gh api user --jq .id`;
- não podar commits vazios nem merges degenerados, para manter a contagem e a ordem;
- guardar `.git/filter-repo/commit-map` e gerar `docs/history-rewrite.md` a partir dele;
- configurar a identidade noreply **só** no repositório da cópia;
- acrescentar `proxima-conversa/` ao `.gitignore` da cópia, para o próximo repasse não republicar a pasta.

A versão do `git-filter-repo` é escolhida e lida no momento (A2), respeitando o prazo de duas semanas do ADR-0007.

### Estado preso à pasta

| Item | No corte |
|---|---|
| Volumes do Docker | o Compose declara `name: credit-mlops`, então a cópia usa os mesmos volumes e redes. Parar o stack do original (`docker compose --profile llm stop`) antes de subir pela cópia |
| `data/raw/`, `data/processed/` | copiar (não mover); a API monta `data/processed/feast`. `data/processed/feast/feature_store.yaml` guarda caminho da pasta antiga: regenerar com `features.run` na cópia (não verificado) |
| `.env` | não existe hoje; se surgir, copiar à mão e nunca versionar |
| `.venv` | recriar com `uv sync --frozen` |
| `proxima-conversa/` | copiar para a cópia, onde fica ignorada |
| Memória do agente | é por pasta: registrar o novo caminho |

### CI
Antes do primeiro push o workflow nunca tinha rodado. No WSL, a partir de um clone limpo da cópia, rodam na ordem os passos sem serviço: `uv sync --frozen`, `ruff check`, `ruff format --check`, `mypy`, `pytest` com cobertura, os dois `pip-audit`, `gitleaks` e `docker compose config`. O passo de integração pode ser ensaiado com `docker compose -p <nome temporário> up -d --build --wait redis mlflow`, que sobrepõe o `name:` do arquivo e cria volumes vazios (conferido com `docker compose -p <nome> config`). Antes, parar o stack do projeto, por causa das portas; depois, remover só o que o ensaio criou. O limite provável é a falta de faixas de rede livres nesta máquina: se a rede não subir, o ensaio é declarado como não feito e a primeira execução no repositório privado é a prova. Os três testes de integração montam o próprio estado (dados sintéticos e nomes únicos), então não dependem de Redis ou MLflow já carregados; isso foi lido no código, não executado contra serviços vazios. O `uv` do WSL pode diferir do fixado no workflow; registrar as duas versões.

## Verificação antes do primeiro push

V1 a V5: `uv run python -m scripts.scan_publication` (na cópia, com `--emails-from` apontando para o original e `--raw` para o arquivo bruto copiado). Os ids vêm do arquivo bruto inteiro, e qualquer autor, committer ou tagger privado da cópia reprova. Cada id encontrado é lido; só entra em `scripts/scan_baseline.toml`, com o padrão da linha lida, o que não for vazamento. Binário que não seja PNG reprova. Na cópia, a varredura precisa sair com código 0. Fora do Windows, passar `--user`.

| # | Conferência | Passa quando |
|---|---|---|
| V1 | Autor e committer de todos os commits | só o endereço noreply |
| V2 | E-mail antigo em metadados, mensagens e conteúdo de todo o histórico (valor lido do original) | zero ocorrências |
| V3 | Caminho de perfil (`Users` seguido de `$env:USERNAME`) em todo o histórico | zero ocorrências |
| V4 | `proxima-conversa/` em qualquer commit | ausente |
| V5 | Números de **todos os blobs de todos os commits** cruzados com os ids do arquivo bruto em `data/raw` | cada coincidência lida e explicada; nenhuma linha de empréstimo |
| V6 | Imagens PNG, os `.log` e `promotions.jsonl` abertos e lidos, em todas as versões que o histórico guarda, inclusive arquivos apagados | sem dado de linha, caminho local, segredo ou outra aba |
| V7 | `gitleaks` no histórico da cópia | sem achado |
| V8 | Árvore da cópia comparada com a do original | difere só por `proxima-conversa/`, `.gitignore` e a tabela de hashes |
| V9 | Contagem e ordem dos commits | iguais; todo hash citado em arquivo está na tabela |
| V10 | Referências a enviar | `main` e a tag `v1.2.0`, criada na task 10.8 |

## Depois de público

Abrir o repositório sem login, conferir README, imagens e execução do CI, e confirmar no GitHub que o secret scanning está ativo.

## Decisões ainda abertas (não travam o início)

Decidido pelo responsável em 02/12/2026: o aviso de copyright da MIT leva "Lufe Digital Wave", e o id real de empréstimo usado nos exemplos de comando fica (é só o identificador, sem valor do pedido ao lado).

| Decisão | Recomendação |
|---|---|
| Trailer de coautoria do Claude nos commits | manter, pois descreve como o projeto foi feito |
| Espelho na VPS | fora desta sprint, registrado como dívida |
| Nome do autor nos commits | decidido em 02/12/2026: `Lufe Digital Wave`; o primeiro nome segue no texto dos documentos, o que falta confirmar antes do primeiro push (A4) |
