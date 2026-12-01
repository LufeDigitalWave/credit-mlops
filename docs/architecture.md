# Arquitetura

Tudo no diagrama existe até a Fase 7.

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
    batch --> drift[Evidently + PSI]
    drift -->|alerta| prefect[Prefect<br/>retreino e portão]
    prefect --> mlflow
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

## Fronteiras de confiança

1. Arquivo baixado da internet: dado não confiável; conferido por checksum e nunca executado.
2. Requisição à API: validada na borda.
3. Serviços: portas só em `127.0.0.1`; o Postgres não é publicado e fica em rede interna.

## O que acontece quando algo cai

| Falha | Comportamento |
|---|---|
| Fonte do dado muda ou sai do ar | download falha, arquivo anterior fica como está |
| Postgres fora | MLflow não sobe (`depends_on` com healthcheck) |
| Redis fora | API responde 503, sem valor padrão |
| MLflow fora | API segue com o modelo já carregado |

## Onde o Python roda

No host, com uv (Windows) e no CI (Linux). A prova da Fase 1 mostrou o Feast funcionando nos dois. Serviços com estado rodam em contêiner. Ver [ADR-0007](adr/0007-runtime-and-supply-chain.md).
