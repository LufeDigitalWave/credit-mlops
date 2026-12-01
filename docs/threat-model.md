# Threat model curto

Escopo: máquina local, dado público, sem usuário externo.

| Risco | Onde | Controle | Resta |
|---|---|---|---|
| Arquivo baixado adulterado ou trocado | `data.download` | HTTPS, checksum fixado, checagem de gzip, nada é executado | a primeira cópia é confiada como veio |
| Dependência maliciosa recém-publicada | uv, pip, CI | lockfile, `exclude-newer` de 2 semanas, hashes na imagem do MLflow, `pip-audit`, imagens por digest e ações por commit | vulnerabilidade ainda não catalogada |
| Serviço exposto na rede | Compose | portas só em `127.0.0.1`; Postgres sem porta e em rede interna | outro processo local alcança Redis e MLflow |
| MLflow, Redis, API e Prometheus sem autenticação | Compose | acesso só local; MLflow e API recusam `Host` estranho | quem tiver shell na máquina, ou um contêiner dela, altera modelo e features |
| Grafana com leitura anônima | Compose | só leitura, sem conta criada, porta local | qualquer processo local lê as métricas |
| Requisição maliciosa à API | `serving.online` | corpo até 1 KiB, tipos estritos, campos extras recusados, erros sem detalhe interno | sem limite de taxa; um cliente local pode saturar o processo único |
| Id de pedido ou score em log | API | log só com rota, status e duração; teste cobre | |
| Score plausível para pedido inexistente | `serving` | 404 quando o Feast não tem a entidade; 409 se o mês não bate | |
| Senha padrão do Postgres | `docker-compose.yml` | só vale na rede interna; substituível por `.env` | não usar este Compose fora da máquina local |
| Modelo serializado malicioso | MLflow, `training.registry` | o carregador lê só `model.skops`, com lista fechada de tipos, e ignora o que o artefato declara sobre formato, tipos confiáveis ou código; testes publicam pickle e skops que se declara confiável | quem escreve no MLflow ainda controla qual modelo é servido; uma falha no próprio skops ou nos tipos permitidos escapa |
| Vazamento temporal | features | allowlist, arquivos separados, `label_available_at`, detector por invariância | vazamento dentro da própria fonte; grupo "assumido" do ADR-0003 |
| Valor velho servido sem erro | Redis | carga reconstruída do zero; paridade; TTL no join offline | a leitura online não aplica o TTL; conferir a data da carga na Fase 5 |
| Proxy de característica protegida | `zip_code`, `addr_state` | medir na Sprint 3 e registrar no model card | sem atributo protegido para medir diretamente |
| Biblioteca enviando telemetria | MLflow, Evidently | desligada antes do import (`data/telemetry.py`), no Compose e no CI; teste cobre | o MLflow rodou com a telemetria padrão ligada nas fases 3 a 5 |
| Troca de campeão indevida | MLflow, `pipelines` | portão com regra em arquivo, só rótulos da data, corte exigido, trilha e rollback | sem autenticação, quem alcança o MLflow move o alias direto |
| Prefect sem autenticação, contêiner como root | Compose, porta 4200 | só `127.0.0.1`, sem capacidades Linux, sem escalada de privilégio, CORS só para a própria interface, token CSRF, rede própria | um processo local lê execuções e dispara ações pela API do Prefect |
| Página web alcançando a API pelo navegador (DNS rebinding) | porta 8000 | só os hosts `localhost`, `127.0.0.1` e `api`; sem `/docs` e `/redoc` | MLflow recusa `Host` estranho; Prometheus e Grafana não foram testados contra isso |
| Contêiner alcançando portas do host | Docker Desktop | redes separadas por necessidade | as redes não isolam isso: por `host.docker.internal` um contêiner chega às portas em `127.0.0.1`, e o MLflow aceita um `Host` forjado. Medido do contêiner do Prefect; saída para a internet também fica aberta |
| Corte inválido gravado no registro | tags do modelo | só valor finito entre 0 e 1; ganho e custo finitos e positivos | um corte válido e errado passa |
| API do Ollama sem autenticação | porta 11434, só com `--profile llm` | porta em `127.0.0.1`, rede própria, nuvem desligada, sem capacidades Linux, volume somente leitura enquanto serve | medido: com `Origin` igual a um `Host` estranho (DNS rebinding), `POST` e `DELETE` chegam ao servidor. Com o volume somente leitura, copiar e baixar modelo falham, mas a página, um processo ou um contêiner local ainda usa a CPU e lê dados do modelo. O contêiner roda como root e tem saída para a internet. Pare-o depois de usar com `docker compose --profile llm stop` (o `stop` simples não o alcança) |
| Pesos trocados no servidor | volume do Ollama | digest fixado em `explain/model.lock.json`, conferido antes de cada geração; diferença é erro; escrita só no passo manual de download | a conferência confia no digest que o próprio servidor informa; resta a janela entre conferir e gerar |
| Motivos desviados por um proxy | `explain.client` | ignora os proxies do ambiente | |
| Instrução escondida nos dados chegando ao modelo | `explain` | só nomes e categorias de lista fixa e números formatados pelo código; categoria desconhecida vira "outra categoria" | |
| Texto gerado falso ou impróprio | `explain` | só palavras de uma lista permitida em volta do nome, do valor e do sentido; sinais e unidades soltos recusados; texto fixo quando falha; decisão e números escritos pelo código (ADR-0016) | gramática e ordem das palavras permitidas não são conferidas; a lista foi apertada depois da rodada reservada |
| Segredo no git | todo o repositório | `.gitignore`, `.env.example`, gitleaks no gate | |
| Dado pessoal em log | todos | texto livre não é lido; dataset anonimizado | |

## Segredos

Nenhum segredo real é necessário. Se um dia houver, vai para `.env` (ignorado) e para o gerenciador de senhas, nunca para o git.
