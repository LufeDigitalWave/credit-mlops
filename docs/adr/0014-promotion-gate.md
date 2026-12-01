# ADR-0014: portão de promoção, escrito antes do primeiro retreino

- **Status:** proposta (aplicada; ver ADR-0009)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
34 dos 36 meses de produção alertam drift. O alerta diz que a população mudou, não que um modelo novo é melhor. E um candidato medido nas safras em que foi escolhido leva vantagem.

## Decisão

### Quando retreina
O flow, numa data simulada T, só segue se o alerta do mês T para a versão campeã existir e estiver ligado. Alerta com drift injetado nunca dispara o retreino no registro real.

### Dados em T
Uma única função (`training.data.training_window`) define a janela: só rótulos com `label_available_at <= T`, sem o golden.

- **Fatia do portão:** as 4 safras maduras mais recentes em T. Não entram no ajuste, na calibração nem na escolha do candidato.
- **Candidato:** treinado com o restante pelo protocolo do ADR-0010, registrado como `challenger`, com o próprio corte gravado antes de qualquer promoção.

### Regra (`pipelines/gate.toml`)
Os dois modelos são carregados do registro e pontuados na fatia do portão. O candidato é promovido só se:

1. ganho de AUC de pelo menos **0,005**;
2. limite inferior do intervalo de 95% do ganho (bootstrap pareado, 1.000 reamostras) maior que zero;
3. erro de calibração não mais que **0,01** acima do campeão;
4. pontuar os 1.000 pedidos do golden sem erro.

KS, Brier e lucro no corte de cada um são relatados e não decidem.

### Promoção e rollback
Promover grava na versão nova quem era o campeão (`previous_champion`), move o alias e registra uma linha em `reports/pipelines/promotions.jsonl`. `pipelines.rollback` devolve o alias à versão anterior e registra. Sem versão anterior, recusa. Registrar e promover não têm repetição automática.

### Cenários, escolhidos por data e não por resultado
- **T1 = 2016-01**, o primeiro alerta.
- **T2 = 2017-11**, o primeiro mês em que o PSI do score passa do limite.

Rodam nessa ordem no registro real, e o desfecho é relatado como sair. A campeã final é a que o portão real deixar. Se os dois tiverem o mesmo desfecho, o caso que faltar é montado num modelo registrado à parte (`credit-risk-demo`), com um dos lados treinado em 2% das linhas sorteadas com seed 42, e marcado como **simulado**.

## Consequências
- O portão compara em safras com pelo menos 41 meses: mede o passado maduro, não a população do mês do alerta.
- Uma única fatia de 4 safras; ganho pequeno pode não passar mesmo sendo real.
- O portão roda por comando; não há agendamento.

## Depois da execução (01/12/2026)

T1 foi recusado e T2 promovido com os dados reais, então o cenário simulado não foi necessário. O código dele (modelo `credit-risk-demo` e treino em amostra), que nunca tinha rodado, foi removido.
