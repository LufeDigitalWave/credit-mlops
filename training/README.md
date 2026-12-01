# training

Treino, avaliação, calibração e registro. Regras no [ADR-0010](../docs/adr/0010-evaluation-protocol.md); resultados no [model card](../docs/model-card.md).

| Módulo | Papel |
|---|---|
| `features.py` | features que um modelo pode ver, por grupo |
| `split.py` | fatias no tempo |
| `metrics.py` | AUC, KS, calibração e ruído |
| `model.py` | os dois candidatos e a calibração |
| `protocol.py` | regras de decisão e validação adversarial |
| `golden.py` | conjunto golden congelado |
| `data.py` | frame de treino, sem o golden |
| `registry.py` | MLflow, aliases e carga segura |
| `train.py` | um comando de ponta a ponta |
| `backtest.py` | avaliação a posteriori |
