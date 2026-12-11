# Changelog

## 1.2.0 (2026-12-02)

Preparo da publicação. Na data desta versão o repositório era só local.

### Adicionado
- Licença MIT para o código, com a nota de que o dado tem termos próprios e não é redistribuído.
- Post-mortem de uma falha achada em desenvolvimento: a recarga do Redis mantinha valores antigos em silêncio.
- `scripts/scan_publication.py`: varre todos os blobs, commits e tags atrás de caminho de perfil, e-mail privado, identidade privada, binário que não é imagem e qualquer id do arquivo bruto; só passa com coincidências lidas e registradas, linha a linha, em `scripts/scan_baseline.toml`.
- Imagens da pilha local no README, com os gráficos de drift, lucro e calibração redesenhados em português (`scripts/readme_charts.py`, que para se um número divergir do relatório).
- Spec, backlog e desenho do corte para publicar (Sprint 10, ADR-0017).

### Alterado
- Painel do Grafana redesenhado em português, com tema claro como padrão.
- README abre com "Em um minuto": resultados, inclusive os negativos, o que é real e o que é simulado.
- ADRs 0003, 0004, 0007, 0008 e 0010 a 0016 aceitos; textos que divergiam do repositório foram corrigidos.

## 1.1.1 (2026-12-02)

### Alterado
- `explain.run` volta ao texto fixo como padrão; o modelo de linguagem fica como opção (`--model`). Ele passou no limiar, mas acrescenta pouco para o custo (ADR-0016).

### Segurança
- `semver` 3.1.3 (CVE-2026-140095, via Prefect), com exceção ao prazo de duas semanas só para esse pacote (ADR-0007).

## 1.1.0 (2026-12-01)

### Adicionado
- Fase 9: motivos do score a partir do LightGBM e explicação opcional por um modelo local (`qwen3.5:4b` no Ollama), com conferência determinística, texto fixo de reserva, golden set e regra registrada antes da avaliação.

### Segurança
- Pesos do modelo somente leitura enquanto ele serve, depois de confirmar que uma página com DNS rebinding conseguia chamar a API do Ollama.
- Chamadas locais ignoram proxies; digest conferido antes de cada geração.

## 1.0.0 (2026-12-01)

### Adicionado
- Fase 1: ferramentas do repositório, dependências fixadas e gate local.
- Download anônimo do dataset conferido por SHA-256.
- Preparo sem vazamento, com split temporal e data de disponibilidade do rótulo.
- Stack local com Postgres, Redis e MLflow, com healthchecks, só em 127.0.0.1.
- Teste de fumaça dos serviços, workflow de CI (ainda não executado) e documentação.
- Fase 2: feature store no Feast (DuckDB e Redis), agregados mensais sem vazamento, detector por invariância com três armadilhas, auditoria nos dados reais e paridade entre offline e online.
- Corrigido na Fase 2: a recarga do Redis mantinha valores antigos em silêncio; o join de todos os pedidos não cabia na memória.
- Fase 3: protocolo pré-registrado, treino e calibração de dois candidatos, registro no MLflow com aliases, conjunto golden congelado, backtest e model card.
- Fase 4: regra única de decisão, parâmetros medidos em D0, corte por versão do modelo, curva de lucro e backtest (o corte perde para aprovar todos no backtest).
- Fase 5: API de scoring, lote com versão do modelo, paridade entre os dois, teste de carga, Prometheus e Grafana.
- Corrigido na Fase 5: contadores do Prometheus compartilhados por causa do Feast; erro 503 nas primeiras requisições concorrentes; conexão nova ao Redis a cada requisição.
- Fase 6: drift por PSI com Evidently, regra fixada antes das janelas, controle sem drift, drift injetado e série dos 36 meses.
- Corrigido na Fase 6: telemetria do Evidently e do MLflow desligada.
- Fase 7: flow de retreino no Prefect, portão de promoção, rollback e dois cenários reais (um recusado, um promovido).
- Fase 8: README como estudo de caso, modelo de post-mortem e lista de imagens.

### Segurança
- O carregador de modelo deixou de obedecer ao artefato: antes, quem escrevesse no MLflow executava código.
- API do Prefect fechada para outras páginas do navegador; redes do Compose separadas; Postgres com menos capacidades.
- API recusa `Host` desconhecido e não serve mais `/docs` e `/redoc`.
- Corte, ganho e custo gravados no modelo passam a ser validados.

### Corrigido
- Oito achados da revisão de código antes do release, entre eles evidência sobrescrita ao reproduzir e carga marcada como servida antes da paridade.
