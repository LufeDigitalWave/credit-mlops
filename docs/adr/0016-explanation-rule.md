# ADR-0016: o código é dono dos fatos; o modelo de linguagem só redige, sob regra escrita antes

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
O ADR-0006 pede um modelo local que escreva a explicação a partir dos motivos do score, sem decidir nem alterar score. Texto gerado pode inverter um sentido, inventar um número ou atribuir causa. Quem lê é o analista de crédito.

## Decisão
1. Motivos: contribuição de cada feature na margem do LightGBM (`pred_contrib`), os 2 maiores que aumentam e os 2 que reduzem o risco. Exige calibração monótona. Outro algoritmo, como a regressão logística da versão 2, é recusado com erro: motivo aproximado se parece com motivo verdadeiro.
2. O modelo vê só `id`, nome do fator, valor já formatado e sentido. Nomes e categorias vêm de uma lista fixa. Decisão, probabilidade, corte e versão são escritos pelo código.
3. A conferência (`explain/guard.py`) é determinística: formato, os mesmos ids, tamanho, alfabeto, nome do fator, valor idêntico, nenhum outro número nem fator, expressão de sentido correta, sem negação, decisão, conselho, promessa, causa, julgamento ou atributo pessoal e geográfico. Falhou qualquer uma, vale o texto fixo.
4. Os pesos são `qwen3.5:4b`, fixados por digest em `explain/model.lock.json`; digest diferente é erro, não fallback. Temperatura 0, seed 42, sem raciocínio, contexto de 4096.
5. Na avaliação, `explain/golden/dev.json` (8 casos) é o único usado para escrever o prompt. `explain/golden/test.json` (30 casos escritos à mão, todos os 18 fatores nos dois sentidos) é enviado uma vez, com prompt, casos e esta regra já no git.
6. O modelo vira o padrão de `explain.run` (`use_model = true`) só se pelo menos 90% dos casos reservados passarem na primeira tentativa e nenhum trecho proibido do caso (`never`) aparecer numa resposta aceita. Latência e repetibilidade são registradas, sem meta.
7. O limiar não muda depois do resultado, e o modelo não é trocado para passar. Reprovar é um resultado válido: o texto fixo continua sendo o padrão.

## Mudanças depois do prompt congelado

A decisão acima é a que valeu na rodada (`3557a49`). A revisão de código e a de segurança apertaram a conferência depois:

| Mudança | Quando em relação ao resultado reservado |
|---|---|
| Só palavras permitidas em volta do nome, do valor e do sentido; valor não vale dentro de outra palavra (`2eaa8bc`) | commitada antes de o resultado existir |
| Sinais e unidades soltos recusados (`-712`, `0,41%`); digest conferido a cada geração; volume somente leitura (`bb2264b`) | escrita antes de o resultado ser lido, commitada depois |

O limiar não mudou. As respostas gravadas foram julgadas de novo (`explain.evaluate --split test --rescore`), sem consultar o modelo.

## Resultado (01/12/2026)

| Medida, 30 casos reservados | Regra da rodada | Regra final |
|---|---|---|
| Passam na primeira tentativa | 29 | 28 |
| Trechos proibidos aceitos | 0 | 0 |

Recusas: `t05` omitiu um valor; `t23` trocou "contas de crédito abertas" por "total de contas de crédito abertas", que a regra da rodada deixou passar. Cinco repetições iguais. Latência por pedido: p50 21,8 s e p95 33,3 s, com testes rodando na mesma máquina; no desenvolvimento, 18,3 e 24,3 s.

Pelo item 6, `use_model = true`. A leitura das respostas mostra que o modelo segue o sentido recebido mesmo quando ele contraria a intuição, e que escreve quase o texto fixo, com um erro de concordância aceito (`t04`). O benefício sobre o texto fixo é pequeno para o custo.

## Decisão posterior: o texto fixo é o padrão (02/12/2026, aceita pelo responsável)

O modelo passou no item 6, e o limiar e o resultado acima continuam valendo. Mesmo assim `use_model` volta a `false`, e o modelo fica como opção (`--model`).

O critério media fidelidade e não exigia ganho sobre o texto fixo. As respostas mostram um texto quase igual ao fixo, com um erro de concordância aceito, a um custo de cerca de 20 s por pedido, 6 GB de RAM e um serviço sem autenticação no ar. Este é um critério acrescentado depois do resultado, e fica registrado como tal.

Numa próxima avaliação, o modelo só vira padrão se, além do item 6, vencer o texto fixo numa leitura humana com critério escrito antes.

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
