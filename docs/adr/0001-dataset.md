# ADR-0001: Lending Club completo, só o arquivo de aprovados

- **Status:** aceita
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O projeto precisa de data de decisão, resultado e data em que o resultado passou a ser conhecido. Só dado público.

## Decisão
Usar `accepted_2007_to_2018Q4.csv.gz` do dataset `wordsforthewise/lending-club` (Kaggle), baixado sem conta e fixado por SHA-256.

## Alternativas consideradas
- Lending Club "granting" no Zenodo (CC BY 4.0): não lista prazo nem data do último pagamento, e remove empréstimos em aberto.
- Home Credit Credit Risk Model Stability: licença, tamanho e exigência de conta não foram verificados.

## Consequências
- A licença CC0 foi declarada por quem subiu o arquivo, não pela LendingClub. Isso fica no data card, e o dado não é redistribuído.
- Só há resultado de empréstimo aprovado: viés de seleção em qualquer análise de corte.
- Não existe id de cliente; a entidade é o pedido.
