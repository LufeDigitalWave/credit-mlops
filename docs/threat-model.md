# Threat model curto

Escopo: máquina local, dado público, sem usuário externo.

| Risco | Onde | Controle | Resta |
|---|---|---|---|
| Arquivo baixado adulterado ou trocado | `data.download` | HTTPS, checksum fixado, checagem de gzip, nada é executado | a primeira cópia é confiada como veio |
| Dependência maliciosa recém-publicada | uv, pip, CI | lockfile, `exclude-newer` de 2 semanas, hashes na imagem do MLflow, `pip-audit`, imagens por digest e ações por commit | vulnerabilidade ainda não catalogada |
| Serviço exposto na rede | Compose | portas só em `127.0.0.1`; Postgres sem porta e em rede interna | outro processo local alcança Redis e MLflow |
| MLflow, Redis, API e Prometheus sem autenticação | Compose | acesso só local; MLflow recusa `Host` estranho | quem tiver shell na máquina altera modelo e features |
| Grafana com leitura anônima | Compose | só leitura, sem conta criada, porta local | qualquer processo local lê as métricas |
| Requisição maliciosa à API | `serving.online` | corpo até 1 KiB, tipos estritos, campos extras recusados, erros sem detalhe interno | sem limite de taxa; um cliente local pode saturar o processo único |
| Id de pedido ou score em log | API | log só com rota, status e duração; teste cobre | |
| Score plausível para pedido inexistente | `serving` | 404 quando o Feast não tem a entidade; 409 se o mês não bate | |
| Senha padrão do Postgres | `docker-compose.yml` | só vale na rede interna; substituível por `.env` | não usar este Compose fora da máquina local |
| Modelo serializado malicioso | MLflow | formato skops, com lista de prefixos de tipos permitidos; teste recusa código desconhecido | quem escreve no MLflow ainda controla qual modelo é servido |
| Vazamento temporal | features | allowlist, arquivos separados, `label_available_at`, detector por invariância | vazamento dentro da própria fonte; grupo "assumido" do ADR-0003 |
| Valor velho servido sem erro | Redis | carga reconstruída do zero; paridade; TTL no join offline | a leitura online não aplica o TTL; conferir a data da carga na Fase 5 |
| Proxy de característica protegida | `zip_code`, `addr_state` | medir na Sprint 3 e registrar no model card | sem atributo protegido para medir diretamente |
| Biblioteca enviando telemetria | MLflow, Evidently | desligada antes do import (`data/telemetry.py`), no Compose e no CI; teste cobre | o MLflow rodou com a telemetria padrão ligada nas fases 3 a 5 |
| Troca de campeão indevida | MLflow, `pipelines` | portão com regra em arquivo, só rótulos da data, corte exigido, trilha e rollback | sem autenticação, quem alcança o MLflow move o alias direto |
| Prefect sem autenticação, contêiner como root | Compose, porta 4200 | só `127.0.0.1`, sem capacidades Linux, sem escalada de privilégio | quem alcança a porta lê execuções e pode disparar ações pela API do Prefect |
| Segredo no git | todo o repositório | `.gitignore`, `.env.example`, gitleaks no gate | |
| Dado pessoal em log | todos | texto livre não é lido; dataset anonimizado | |

## Segredos

Nenhum segredo real é necessário. Se um dia houver, vai para `.env` (ignorado) e para o gerenciador de senhas, nunca para o git.
