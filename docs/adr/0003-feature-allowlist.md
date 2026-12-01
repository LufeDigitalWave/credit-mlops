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
- `mort_acc` está vazio em 100% do treino e 25,96% da validação, e preenchido depois. Fica fora das features (Fase 2).
- Parte das colunas é conhecida no pedido só por suposição (tabela abaixo). A Fase 3 mede o modelo com e sem esse grupo.
- `zip_code` e `addr_state` podem funcionar como proxy de característica protegida. A Fase 3 mede o efeito antes de mantê-las.

## Quando cada coluna é conhecida (revisão da Fase 2)

O dicionário oficial da LendingClub não foi obtido.

| Grupo | Colunas | Apoio |
|---|---|---|
| Confirmado | `loan_amnt`, `annual_inc`, `dti`, `fico_range_low`, `fico_range_high`, `emp_length`, `home_ownership`, `purpose`, `addr_state`, `zip_code` | mantidas como dados do pedido no recorte "granting" do Zenodo 11295916; um espelho do dicionário no CRAN diz que CEP e estado vêm do pedido e que a finalidade é informada pelo tomador |
| Assumido | `delinq_2yrs`, `earliest_cr_line`, `inq_last_6mths`, `open_acc`, `pub_rec`, `revol_bal`, `revol_util`, `total_acc`, `pub_rec_bankruptcies`, `verification_status`, `application_type`, e a derivada `credit_history_months` (vem de `earliest_cr_line`) | sem fonte sobre a data de referência |

Triagem nos dados (`uv run python -m features.audit`): nenhuma coluna numérica permitida passa de AUC 0,6013 sozinha, enquanto `last_fico_range_high`, atualizada depois da concessão e fora das features, chega a 0,9121. Isso indica que o grupo numérico não foi atualizado com o resultado, mas não prova a data de cada coluna.
