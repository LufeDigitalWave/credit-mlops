# Imagens para capturar

Capturadas em 02/12/2026 com um navegador sem interface (`playwright-cli`) contra a pilha local, e salvas em `reports/images/`. As imagens 1, 7 e 10 são redesenhadas em português por `uv run python -m scripts.readme_charts`, que para se algum número divergir do relatório gravado; a 6 desenha linhas selecionadas dos `flow.log`; o teste de carga da 9 gravou o relatório em `reports/local/`. A 11 não foi capturada: com os valores escondidos ela mostraria pouco, e o README já traz a resposta do modelo a um caso escrito à mão.

Para refazer: `docker compose up -d --wait`, seguir o README e salvar com o nome sugerido.

| # | Imagem | Onde | Nome sugerido |
|---|---|---|---|
| 1 | Gráfico de drift por mês | arquivo pronto: `reports/monitoring/v2/psi_series.png` | `drift-series.png` |
| 2 | Tela do MLflow comparando os candidatos | http://127.0.0.1:5000, experimento `credit-risk`: marque as duas execuções filhas de um `train-*` e clique em Compare | `mlflow-compare.png` |
| 3 | Registro de modelos com os aliases | http://127.0.0.1:5000, Models, `credit-risk` | `mlflow-registry.png` |
| 4 | Relatório do Evidently com drift injetado | `reports/monitoring/v2/html/control_injected.html` aberto no navegador (cabeçalho e tabela) | `evidently-injected.png` |
| 5 | Relatório do Evidently sem drift | `reports/monitoring/v2/html/control.html` | `evidently-control.png` |
| 6 | Comparação do modelo atual contra o candidato | trecho de `reports/pipelines/<cenário>/decision.json` ou a linha `gate on` de `flow.log`, dos dois cenários | `gate-promoted.png`, `gate-refused.png` |
| 7 | Curva de lucro | arquivo pronto: `reports/decision/profit_curve_2016-01_champion.png` | `profit-curve.png` |
| 8 | Execução do flow | http://127.0.0.1:4200, Runs: abra uma execução `retrain-on-drift` | `prefect-run.png` |
| 9 | Painel da API | http://127.0.0.1:3000 enquanto `uv run python -m serving.loadtest` roda | `grafana-api.png` |
| 10 | Calibração | arquivo pronto: `reports/training/reliability_logistic.png` | `reliability.png` |
| 11 | Explicação de uma decisão | terminal com `uv run python -m explain.run --loan-id <id>`, perfil `llm` no ar; esconda os valores antes de publicar: o id é público, e valores ao lado dele publicariam uma linha do dataset | `explanation.png` |

Antes de publicar qualquer imagem: nada de dado de linha individual, caminho do seu usuário ou outra aba aberta.
