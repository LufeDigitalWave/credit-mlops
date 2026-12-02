# ADR-0013: regra de drift, escrita antes de olhar qualquer janela real

- **Status:** aceita (Luiz, 02/12/2026; aplicada antes do aceite, ver ADR-0009)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
Entre o período de referência (2012) e a produção (2016 em diante) é esperado haver mudança real: a validação adversarial já separava safras vizinhas com AUC 0,785. Ajustar limite depois de ver as janelas transformaria o alerta em enfeite.

Sonda antes desta decisão (dados sintéticos): o PSI do Evidently 0.7.23 descarta nulos. Uma coluna que passou de 0% a 50% vazia mediu 0,005.

## Decisão
- **Fonte única:** o PSI vem do Evidently (`method="psi"`); o alerta e o HTML saem do mesmo relatório.
- **Ausência explícita:** coluna numérica com vazio em qualquer dos lados ganha uma coluna `__is_missing`, categórica.
- **O que se mede:** as colunas que a versão em serviço recebe, as de ausência e o score. "PSI da população" é o PSI do score. Agregados mensais fora do modelo não são medidos.
- **Referência da versão:** as fatias de calibração e de seleção do `as_of` da versão: parte do período de treino que não ajustou o modelo.
- **Limites** (`monitoring/drift.toml`), os convencionais para PSI: feature 0,25; score 0,10. Alerta se o score passar do limite ou se ao menos uma feature passar.
- **Sem drift:** metade da referência, sorteada com seed 42, contra a outra metade.
- **Drift injetado:** sobre essa mesma metade de controle, nos dados brutos do pedido (`dti` multiplicado por 1,5 e somado 5; FICO menos 30; 30% das finalidades viram `small_business`), recalculando as derivadas. Nada é escrito no feature store.
- **Janelas reais:** cada mês de produção contra a referência inteira, relatado como sair.
- **Alerta:** arquivo JSON determinístico e uma linha de log. Nada é enviado para fora.

## Consequências
- Mês real com alerta é resultado, não defeito do detector.
- PSI não diz se o modelo piorou: isso depende de rótulo maduro, e é o que o portão da Fase 7 mede.
- Amostras pequenas elevam o PSI; os meses de produção têm dezenas de milhares de linhas.

## Resultado (nota do aceite, 02/12/2026)

- Na versão 2, 34 dos 36 meses de produção alertam, desde 2016-01. O score só passa de 0,10 a partir de 2017-11; antes disso o alerta vem de colunas isoladas, em 16 meses apenas de `pub_rec` (`reports/monitoring/v2/series.json`, `uv run python -m monitoring.drift`).
- A regra de uma coluna bastar é muito sensível: um alerta que toca quase sempre separa pouco. Os limites ficam como foram fixados; mudá-los agora seria ajustar a regra ao resultado e pede novo ADR.
- Em `pub_rec` as proporções mostram mudança nos dados; a causa não foi investigada (`docs/changes/2026-12-01-fase-6.md`).
