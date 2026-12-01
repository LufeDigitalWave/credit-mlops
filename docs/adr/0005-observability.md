# ADR-0005: logs estruturados, Prometheus, Grafana e Evidently

- **Status:** aceita
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
É preciso ver a API ao vivo (latência, erro, distribuição de score) e o drift por janela.

## Decisão
Logs JSON em todos os processos. Prometheus e Grafana entram no Compose na Fase 5, quando houver o que coletar. Evidently e PSI na Fase 6.

## Alternativas consideradas
- Só logs: sem painel para demonstrar.
- OpenTelemetry: mais peças sem pergunta nova para responder com um serviço só.

## Consequências
Dois contêineres a mais. Alertas ficam em log e arquivo; nenhuma mensagem externa.
