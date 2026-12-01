# ADR-0003: lista de permissão para features, sem a avaliação da própria LendingClub

- **Status:** proposta
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O arquivo tem 151 colunas e muitas só existem depois da concessão. Uma lista de exclusão deixa passar coluna esquecida.

## Decisão
Só entra em `applications` a coluna listada em `data/prepare.py` (`FEATURE_COLUMNS`). Ficam de fora `int_rate`, `grade`, `sub_grade`, `installment` e `funded_amnt`, que vão para `outcomes` quando necessários ao cálculo de lucro. Texto livre (`desc`, `title`, `emp_title`) não é lido. Colunas de solicitação conjunta ficam fora.

## Alternativas consideradas
- Usar juros e nota da plataforma: o modelo aprenderia a repetir a decisão de preço de quem concedeu.
- Lista de exclusão: falha aberta.

## Consequências
- AUC provavelmente menor do que em projetos que usam a nota da plataforma.
- Suposição não verificada: os atributos de birô permitidos refletem a data do pedido. Conferir no dicionário de dados na Fase 2.
- `mort_acc` está vazio em 100% do treino e 25,96% da validação, e preenchido depois. Usá-la criaria drift artificial; a Fase 2 decide excluir ou tratar.
- `zip_code` e `addr_state` podem funcionar como proxy de característica protegida. A Fase 3 mede o efeito antes de mantê-las.
