# ADR-0009: fases em sequência

- **Status:** aceita
- **Data:** 2026-11-30
- **Decisor:** Luiz ("Sim, em sequência", em resposta a "Sigo as próximas fases em sequência, sem parar entre elas?")

## Contexto
O pedido original mandava parar ao fim de cada fase e esperar o "segue".

## Decisão
As fases seguem em sequência. Cada uma ainda fecha com gate verde, evidência em `docs/changes/` com as listas de validado e não validado, commit e merge em `main`. A execução para só no que depende do responsável: gasto, download de dataset ou de pesos de modelo, publicação ou push, ação destrutiva ou que mude a máquina fora do projeto, e decisão que os ADRs não cubram e seja cara de reverter.

## Alternativas consideradas
- Parar a cada fase: mais pontos de revisão, mais espera.

## Consequências
ADRs propostos pelo agente ficam como "proposta" até o responsável revisar e não bloqueiam. Erro de desenho pode atravessar mais de uma fase antes de ser visto; o advisor revisa antes do desenho de cada fase de risco e no fechamento.
