# ADR-0012: serving online e em lote

- **Status:** aceita (Luiz, 02/12/2026; aplicada antes do aceite, ver ADR-0009)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
A API recebe um id e precisa do mesmo score que o lote. O dataset não tem cliente: o id é do pedido. O online store guarda um mês de cada vez.

## Decisão
- **Um caminho de score:** API e lote usam `serving.core.Decider` (`LoadedModel.score` e `decision.profit.approve`). Muda só a origem das features: Redis ou offline.
- **Pedido ausente não vira score:** o Feast devolve timestamp zero para entidade que não guarda; a API responde 404. Valor nulo de um pedido existente é pontuado normalmente.
- **Frescor:** a carga grava no Redis o mês carregado (apagado durante a reconstrução). Sem ele a API responde 503; linha de outro mês, 409.
- **Modelo:** o alias `champion` é consultado em segundo plano a cada 30 s. Requisição nunca espera o MLflow; queda dele ou versão que não carrega mantém o modelo anterior.
- **Exposição:** `127.0.0.1`, sem autenticação, corpo de até 1 KiB, campos extras recusados, contêiner sem root e somente leitura, registry do Feast montado só para leitura.
- **Observabilidade:** log JSON sem id, feature ou score; métricas Prometheus com rótulos de rota fixos; painel Grafana somente leitura e sem conta.
- **Lote:** meses de produção, um Parquet por mês e versão, escrita atômica e sem relógio dentro do arquivo.

## Alternativas consideradas
- Recusar modelo que use agregados: a busca em dois passos resolve e evita travar o retreino.
- Vários processos uvicorn: exigiria métricas em modo multiprocesso; ficou um processo, e a vazão medida é consequência disso.
- Recarregar o modelo por chamada administrativa: pediria endpoint sem autenticação.

## Consequências
- Trocar o corte de uma versão já carregada não tem efeito até a API reiniciar ou o campeão mudar de versão.
- Um único processo limita a vazão: as requisições esperam umas pelas outras.
- O Feast liga o modo multiprocesso do Prometheus ao ser importado; a API força o modo em memória.
- Sem autenticação, não pode ser exposta fora da máquina.

## Medido e alterado depois (nota do aceite, 02/12/2026)

- Paridade na versão 7, mês 2016-01: 22.675 pedidos, maior diferença 5,6e-17 e nenhuma decisão diferente (`reports/serving/parity_v7_2016-01.json`).
- Latência na versão 7 com o carregador atual, um cliente: p50 de 17,0 ms e 47,9 pedidos por segundo; com 32 clientes, p50 de 526 ms e 58,9 por segundo, no mesmo computador dos contêineres (`reports/serving/latency_v7_2016-01_direct-loader.json`).
- O [ADR-0015](0015-trust-boundaries.md) acrescentou a recusa de `Host` desconhecido, tirou `/docs` e `/redoc` e trocou o carregador do modelo.
