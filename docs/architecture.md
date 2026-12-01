# Arquitetura

Tudo no diagrama existe.

```mermaid
flowchart LR
    kaggle[(Kaggle público)] --> download[data.download<br/>checksum]
    download --> prepare[data.prepare<br/>split temporal]
    prepare --> apps[(applications.parquet)]
    prepare --> outs[(outcomes.parquet<br/>label_available_at)]

    apps --> build[features.build<br/>agregados mensais]
    outs -->|só rótulo já disponível| build
    build --> feast[Feast<br/>DuckDB offline]
    feast --> redis[(Redis<br/>online store)]
    audit[features.audit<br/>detector de vazamento] --- build
    feast --> train[training<br/>logística + boosting]
    train --> mlflow[MLflow<br/>tracking e registry]
    mlflow --- pg[(Postgres)]
    train --> decision[decision<br/>corte por lucro]

    mlflow --> api[FastAPI online]
    redis --> api
    mlflow --> batch[scoring em lote]
    api --> prom[Prometheus] --> grafana[Grafana]
    feast --> drift[Evidently + PSI]
    mlflow --> drift
    drift -->|alerta| prefect[Prefect<br/>retreino e portão]
    prefect --> mlflow
    mlflow --> explain[explain<br/>motivos e conferência]
    feast --> explain
    explain -.->|fator, valor e sentido| ollama[(Ollama<br/>opcional)]
```

## Componentes e donos do dado

| Componente | Dono de | Fase |
|---|---|---|
| `data/` | bruto, `applications`, `outcomes`, contagens | 1 |
| Postgres | metadados do MLflow | 1 |
| MLflow | execuções, artefatos e aliases | 1 (serviço), 3 (uso) |
| Redis | valores online das features, reconstruíveis | 1 (serviço), 2 (uso) |
| `features/` | definições do Feast e transformações | 2 |
| `training/`, `decision/` | modelo, calibração e corte | 3 e 4 |
| `serving/` | API, job de lote, paridade e carga | 5 |
| Prometheus e Grafana | métricas da API e painel | 5 |
| `monitoring/` | referência, janelas e alertas | 6 |
| `pipelines/` | flow de retreino, portão, promoção e rollback | 7 |
| Prefect | execuções dos flows | 7 |
| `explain/` | rótulos, conferência, prompt, golden do modelo de linguagem | 9 |
| Ollama (perfil `llm`) | pesos do modelo, em volume somente leitura enquanto serve | 9 |

## Fronteiras de confiança

1. Arquivo baixado da internet: dado não confiável; conferido por checksum e nunca executado.
2. Requisição à API: host, tamanho e formato validados na borda.
3. Registro de modelos: o artefato é dado não confiável; o carregador lê um arquivo skops com lista fechada de tipos.
4. Serviços: portas só em `127.0.0.1`; o Postgres não é publicado e fica em rede interna.
5. Redes do Compose: dados (`default`), painéis (`monitoring`), Prefect (`orchestration`), Postgres (`backend`) e modelo de linguagem (`llm`). Não impedem um contêiner de alcançar as portas do host ([riscos](threat-model.md)).
6. Texto do modelo de linguagem: não confiável até passar pela conferência.

## O que acontece quando algo cai

| Falha | Comportamento |
|---|---|
| Fonte do dado muda ou sai do ar | download falha, arquivo anterior fica como está |
| Postgres fora | MLflow não sobe (`depends_on` com healthcheck) |
| Redis fora | API responde 503, sem valor padrão |
| MLflow fora | API segue com o modelo já carregado |
| Ollama fora | `explain.run` usa o texto fixo; a API de score não depende dele |

## Onde o Python roda

No host, com uv (Windows) e no CI (Linux). A prova da Fase 1 mostrou o Feast funcionando nos dois. Serviços com estado rodam em contêiner. Ver [ADR-0007](adr/0007-runtime-and-supply-chain.md).
