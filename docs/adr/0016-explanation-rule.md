# ADR-0016: o código é dono dos fatos; o modelo de linguagem só redige, sob regra escrita antes

- **Status:** proposta
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
O ADR-0006 pede um modelo local que escreva a explicação a partir dos motivos do score, sem decidir nem alterar score. Texto gerado pode inverter um sentido, inventar um número ou atribuir causa. Quem lê é o analista de crédito.

## Decisão
1. **Motivos.** Contribuição de cada feature na margem do LightGBM (`pred_contrib`), os 2 maiores que aumentam e os 2 que reduzem o risco. Exige calibração monótona. Outro algoritmo, como a regressão logística da versão 2, é recusado com erro: motivo aproximado se parece com motivo verdadeiro.
2. **Dados que o modelo vê.** Só `id`, nome do fator, valor já formatado e sentido. Nomes e categorias vêm de uma lista fixa. Decisão, probabilidade, corte e versão são escritos pelo código.
3. **Conferência.** `explain/guard.py`, determinística: formato, os mesmos ids, tamanho, alfabeto, nome do fator, valor idêntico, nenhum outro número nem fator, expressão de sentido correta, sem negação, decisão, conselho, promessa, causa, julgamento ou atributo pessoal e geográfico. Falhou qualquer uma, vale o texto fixo.
4. **Pesos.** `qwen3.5:4b` fixado por digest em `explain/model.lock.json`; digest diferente é erro, não fallback. Temperatura 0, seed 42, sem raciocínio, contexto de 4096.
5. **Avaliação.** `explain/golden/dev.json` (8 casos) é o único usado para escrever o prompt. `explain/golden/test.json` (30 casos escritos à mão, todos os 18 fatores nos dois sentidos) é enviado uma vez, com prompt, casos e esta regra já no git.
6. **Critério.** O modelo vira o padrão de `explain.run` (`use_model = true`) só se pelo menos **90%** dos casos reservados passarem na primeira tentativa **e nenhum** trecho proibido do caso (`never`) aparecer numa resposta aceita. Latência e repetibilidade são registradas, sem meta.
7. O limiar não muda depois do resultado, e o modelo não é trocado para passar. Reprovar é um resultado válido: o texto fixo continua sendo o padrão.

## Alternativas consideradas
- Só o texto fixo: é o baseline; não cobre o pedido de LLMOps, mas continua sendo a resposta quando o modelo falha.
- Modelo juiz: segundo texto não verificado sobre o primeiro.
- SHAP de biblioteca: dependência nova para o que o LightGBM já calcula.
- Explicar também a regressão logística: pede uma população de referência que o artefato não carrega.

## Consequências
- A conferência vê fatos e vocabulário, não a qualidade da prosa. Pode recusar frase boa.
- O texto fixo passa por construção; a taxa de aprovação só diz algo sobre o modelo.
- `never` pega apenas o que foi previsto em cada caso.
- Rollback para a versão 2 deixa a explicação indisponível.
