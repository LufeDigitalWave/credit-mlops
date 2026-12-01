# Post-mortem: drift em produção simulada

> Modelo para preencher com uma execução real. Os trechos entre `<...>` são seus. Não escreva número sem o comando que o gerou. Formato sem culpados: descreva decisões e sinais, não pessoas.

## Resumo

- **Data da execução:** <data em que você rodou>
- **Commit:** <`git rev-parse --short HEAD`>
- **Modelo em serviço antes:** <versão e algoritmo>
- **Desfecho:** <promovido, recusado ou revertido>
- **Em uma frase:** <o que mudou na população e o que o sistema fez>

## Contexto

- **Modelo:** <data de treino, features, corte>
- **Referência do monitor:** <safras>
- **Limites:** <`monitoring/drift.toml`>

## Linha do tempo (datas simuladas)

| Quando | O que aconteceu | Evidência |
|---|---|---|
| <mês> | Primeiro alerta | `reports/monitoring/v<v>/alerts/<mês>.json` |
| <mês> | PSI do score passa do limite | idem |
| <mês> | Retreino disparado | `reports/pipelines/<cenário>/flow.log` |
| <mês> | Portão decide | `reports/pipelines/<cenário>/decision.json` |
| <mês> | Promoção ou recusa; rollback, se houve | `reports/pipelines/promotions.jsonl` |

## O que o monitor viu

- **Colunas que mudaram:** <nomes e PSI>
- **Score:** <PSI e direção>
- **Era mudança real ou artefato?** <como você conferiu: proporções, faltantes, mudança de definição>
- **Quanto tempo até o alerta e até o score passar do limite:** <meses>

## A decisão de retreino

- **Dados disponíveis na data:** <última safra com rótulo maduro, linhas>
- **Candidato:** <algoritmo, features escolhidas>
- **Comparação no portão:**

| Métrica | Campeão | Candidato |
|---|---|---|
| AUC | <> | <> |
| KS | <> | <> |
| Erro de calibração | <> | <> |
| Lucro no corte de cada um | <> | <> |

- **Checagens:** <ganho, ruído, calibração, golden>
- **Por que esse resultado faz ou não sentido:** <>

## Depois

- **API:** <quanto levou para trocar de versão; paridade com o lote>
- **Rollback testado:** <comando, saída>

## O que funcionou

- <>

## O que não funcionou ou ficou cego

- Rótulo maduro demora 41 meses: o portão mede o passado, não a população do mês do alerta.
- <>

## Ações

| Ação | Por quê | Prioridade |
|---|---|---|
| <> | <> | <> |
