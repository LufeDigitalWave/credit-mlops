# ADR-0015: o registro de modelos é dado não confiável, e as redes locais são separadas

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-12-01
- **Decisor:** Luiz

## Contexto
A revisão de segurança da Fase 8 mostrou que `mlflow.pyfunc.load_model` obedece ao próprio artefato quanto a formato (inclusive pickle), tipos confiáveis e código. Quem escrevesse no MLflow executaria código na API e no host. A API do Prefect aceitava qualquer origem de navegador, e a API de score aceitava qualquer `Host`.

## Decisão
1. O carregador (`training/registry.py`) baixa o artefato, lê só `model.skops` e aceita uma lista fechada de tipos. Do `MLmodel` sai apenas o esquema de entrada.
2. Corte, ganho e custo gravados no modelo só valem se finitos; o corte fica entre 0 e 1.
3. A API aceita só os hosts `localhost`, `127.0.0.1` e `api`, sem `/docs` e `/redoc`.
4. O Prefect aceita no navegador só a própria origem, exige token CSRF e fica em rede própria. Painéis não alcançam MLflow nem Redis. O Postgres perde as capacidades que não usa.

## Alternativas consideradas
- Desligar as opções do MLflow por variável de ambiente: o carregamento por pyfunc passa a recusar todo modelo, e a lista de tipos continuaria vindo do artefato.
- Autenticação nos serviços: não resolve o carregador e é desproporcional para uma pilha local.

## Consequências
- Um tipo novo de modelo exige mudar a lista, com teste.
- A API deixa de passar pela conversão de tipos do pyfunc; `training.features.model_input` faz esse papel, como no treino.
- Resta que um contêiner alcança as portas do host por `host.docker.internal`, e quem escreve no MLflow ainda escolhe o modelo servido. Ver [riscos](../threat-model.md).
