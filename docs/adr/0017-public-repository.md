# ADR-0017: repositório público a partir de uma cópia reescrita

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-12-02
- **Decisor:** Luiz

## Contexto
O projeto só existe num disco e a constituição proíbe repositório remoto. Para ser avaliado, precisa ser aberto por um link, e o CI precisa rodar de verdade. O histórico leva um e-mail pessoal nos metadados dos commits, e versões antigas de um arquivo de repasse (`proxima-conversa/`) levam um caminho do perfil local. Em 02/12/2026 o responsável escolheu: publicar no GitHub, na conta `LufeDigitalWave`, a partir de uma cópia com histórico reescrito, sem `proxima-conversa/`, com licença MIT.

## Decisão
- O repositório público nasce de uma cópia reescrita com `git-filter-repo`: e-mail trocado pelo endereço noreply da conta, `proxima-conversa/` removida de todos os commits, ordem, datas e merges preservados. Uma tabela liga cada hash antigo ao novo; relatórios já gravados não são editados.
- Sobem `main` e as tags de versão. As branches de sprint ficam locais.
- O primeiro push vai para um repositório privado. Só vira público com o CI verde e a conferência feita.
- Depois do corte, o trabalho continua na cópia. A pasta original vira arquivo e não recebe commit novo.
- Ao aceitar este ADR, mudam no `AGENTS.md`: a linha "Repositórios" (remoto no GitHub; push e mudança de visibilidade com ok a cada vez), a linha de stack (inclui Ollama, opcional) e sai a referência a arquivos privados de regras.

## Alternativas consideradas
- Publicar o histórico como está: hashes continuam válidos, mas o e-mail e o caminho local ficam públicos.
- Um commit único: perde a prova de que as regras foram registradas antes dos resultados.
- Só privado: o CI roda, mas o avaliador depende de convite.

## Consequências
- Publicar não volta atrás na prática: o conteúdo pode ser copiado e indexado mesmo que o repositório seja fechado depois.
- Depois do primeiro push, o histórico não é reescrito nem forçado. Um vazamento achado depois disso exige que o responsável apague e recrie o repositório.
- Hashes citados em ADRs e relatórios passam a exigir a tabela de conversão.
- O mínimo N1 da casa pede GitHub privado como principal com espelho na VPS. Aqui o principal é público, por ser portfólio próprio sem dado de cliente, e o espelho fica como lacuna declarada.
- O trailer de coautoria do Claude, presente nos commits, aparece publicamente.
