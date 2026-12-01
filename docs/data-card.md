# Data card

## Origem

| Item | Valor |
|---|---|
| Dataset | `wordsforthewise/lending-club` (Kaggle), versão publicada em 2019 |
| Arquivo | `accepted_2007_to_2018Q4.csv.gz` |
| Tamanho | 392.582.231 bytes |
| SHA-256 | `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d` |
| Conta | não exigida no download de 30/11/2026 |
| Licença | "CC0: Public Domain" segundo a API do Kaggle |
| Ressalva | quem declarou a licença foi o autor do upload, não a LendingClub, e ele registra que o site original passou a exigir aceite de termos. Uso restrito a estudo e portfólio; o dado não é redistribuído |

O download do dataset inteiro anuncia 1.356.507.910 bytes (a API de metadados informava 648 MB). Este projeto baixa só o arquivo de empréstimos aprovados.

## Conteúdo medido

| Item | Valor |
|---|---|
| Colunas | 151 |
| Linhas lidas | 2.260.701 |
| Linhas de rodapé (não são empréstimo) | 33 |
| Excluídas por prazo de 60 meses | 650.914 |
| Excluídas por estar fora da política de crédito | 2.438 |
| Mantidas | 1.607.316 |
| Safras | 2007-06 a 2018-12 |
| Último pagamento registrado | 2019-03 |
| Ids duplicados | 0 |
| `member_id` preenchido | nenhum |

Contagens por período: [ADR-0002](adr/0002-temporal-split-label-maturity.md) e `reports/data/split_counts.json`. Comando: `uv run python -m data.prepare`.

## Faltantes relevantes por período

| Feature | train | validation | gap | production |
|---|---|---|---|---|
| `mort_acc` | 100% | 25,96% | 0% | 0% |
| `pub_rec_bankruptcies` | 2,40% | 0% | 0% | 0% |
| `emp_length` | 2,78% | 3,73% | 6,09% | 8,11% |

## Cobertura das features por período

Medida por `uv run python -m features.training --all` (`reports/features/join_all.json`). Parcela vazia:

| Feature | train | validation | gap | production |
|---|---|---|---|---|
| `zip_stats__bad_rate_known` | 70,43% | 11,70% | 1,76% | 0,68% |
| `state_stats__bad_rate_known` | 54,55% | 0% | 0,06% | 0,22% |
| `purpose_stats__bad_rate_known` | 48,74% | 0,03% | 0% | 0% |
| `zip_stats__loan_amnt_mean_12m` (e demais médias por CEP) | 3,99% | 0,23% | 0,06% | 0,01% |

## Privacidade

Sem nome, documento ou contato. `zip_code` vem truncado em três dígitos. Texto livre (`desc`, `title`, `emp_title`) e `url` não são lidos pelo preparo.

## Vieses e limites

- Só empréstimos aprovados têm resultado.
- Mercado dos EUA, de uma única plataforma, entre 2007 e 2018.
- A data da decisão tem precisão de mês.
- `annual_inc` é autodeclarada; em pedido conjunto, só a renda do titular é usada.
