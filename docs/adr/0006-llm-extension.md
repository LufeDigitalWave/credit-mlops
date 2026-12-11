# ADR-0006: LLM local como extensão, só para explicar

- **Status:** aceita
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O responsável quer LLMOps no projeto; a especificação do pipeline não precisa de LLM.

## Decisão
Fase 9, depois da 8: um modelo local escreve a explicação da decisão a partir dos motivos do score. Ele não decide, não altera score nem vê dado além dos motivos. Prompt versionado e golden set próprio.

## Alternativas consideradas
- Sem LLM: não cobre o pedido.
- API paga: gasto novo sem necessidade.

## Consequências
Escolha do modelo e download dos pesos precisam de ok. O pipeline funciona inteiro sem a Fase 9.
