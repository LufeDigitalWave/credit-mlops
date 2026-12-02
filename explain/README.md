# explain

Motivos do score e explicação para o analista ([ADR-0016](../docs/adr/0016-explanation-rule.md)). Opcional: o pipeline funciona sem o modelo de linguagem.

Baixar os pesos, uma vez (3,32 GB; o volume só aceita escrita neste passo):

```bash
OLLAMA_VOLUME=rw docker compose --profile llm up -d --wait ollama
docker compose exec ollama ollama pull qwen3.5:4b
```

No PowerShell, a primeira linha são duas: `$env:OLLAMA_VOLUME = "rw"` e o `docker compose`; depois, `Remove-Item Env:OLLAMA_VOLUME`.

Usar, com o volume somente leitura:

```bash
docker compose --profile llm up -d --wait ollama
uv run python -m explain.run --loan-id 70600297 --model      # texto do modelo
uv run python -m explain.run --loan-id 70600297              # o padrão: texto fixo, sem o contêiner
REPORTS_DIR=reports/local uv run python -m explain.evaluate --split dev
uv run pytest -m llm
docker compose --profile llm stop ollama
```

Os relatórios em `reports/explain/` são a evidência citada nos documentos e não são sobrescritos. No PowerShell, defina `$env:REPORTS_DIR = "reports/local"` antes do `explain.evaluate`.

Se mudar `OLLAMA_PORT` no `.env`, exporte a mesma variável para os comandos em Python.
