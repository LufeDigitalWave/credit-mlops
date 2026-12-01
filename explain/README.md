# explain

Motivos do score e explicação para o analista ([ADR-0016](../docs/adr/0016-explanation-rule.md)). Opcional: o pipeline funciona sem o modelo de linguagem.

```bash
uv run python -m explain.run --loan-id 70600297              # texto fixo ou o padrão registrado
docker compose --profile llm up -d --wait ollama
docker compose exec ollama ollama pull qwen3.5:4b            # 3,32 GB, só na primeira vez
uv run python -m explain.run --loan-id 70600297 --model
uv run python -m explain.evaluate --split dev
uv run pytest -m llm
```
