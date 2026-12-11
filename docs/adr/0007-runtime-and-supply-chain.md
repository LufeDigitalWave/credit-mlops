# ADR-0007: Python no host, serviços em contêiner, dependências fixadas

- **Status:** aceita (Luiz, 02/12/2026)
- **Data:** 2026-11-30
- **Decisor:** Luiz

## Contexto
O suporte do Feast ao Windows era desconhecido, e o stack das próximas fases podia não resolver junto.

## Evidência da Fase 1
Prova descartável (fora do repositório): `feast apply`, point-in-time join com um valor futuro armadilha, materialização até a data de corte e leitura no Redis. Offline igual ao online (`2.0`) em Linux (`python:3.12.15-slim`) e em Windows. O conjunto Feast 0.68.0, MLflow 3.18.0, Evidently 0.7.23, Prefect 3.8.8, LightGBM 4.7.0, scikit-learn 1.9.1, FastAPI 0.163.1 e pandas 2.3.3 resolveu em um único lockfile. No Linux, Feast, MLflow, Evidently, Prefect, scikit-learn, FastAPI e prometheus-client importaram. O LightGBM falhou na imagem slim por falta de `libgomp1`; com a biblioteca instalada, importou e treinou um modelo de teste. O limite `pandas<3` vem do Feast 0.68.0.

## Decisão
- Desenvolvimento e testes no host com uv; Postgres, Redis e MLflow em contêiner.
- `exclude-newer` de duas semanas no uv, imagens fixadas por digest, ações de CI por commit e imagem do MLflow instalada com hashes.
- Cada dependência entra na fase que a usa.

## Alternativas consideradas
- Tudo em contêiner: mais lento para iterar sem ganho comprovado.

## Consequências
- A imagem da API (Fase 5) precisa instalar `libgomp1`.
- A prova do Feast foi mínima; a Fase 2 repete a paridade com as features reais e vira teste.
- `pandas` fica abaixo de 3.
- (Nota do aceite, 02/12/2026) O prazo de duas semanas é uma data fixa em `exclude-newer`, movida à mão, e não uma janela que anda sozinha. Uma vulnerabilidade nova apontada pelo `pip-audit`, no gate ou no CI, pede avançar a data ou abrir exceção aprovada.

## Exceção ao prazo (02/12/2026, aprovada pelo responsável)

`semver` 3.1.3, de 26/11, entra antes das duas semanas para corrigir a CVE-2026-140095. `exclude-newer-package` limita a exceção a esse pacote, com corte que deixa de fora a 3.2.0, do mesmo dia. Remover quando o `exclude-newer` geral passar de 26/11.

## Exceções de 09/12 e 11/12/2026 (aprovadas pelo responsável)

- `filelock` 4.3.0, de 22/11, entra antes do corte para corrigir 30 avisos. Remover a exceção quando o `exclude-newer` geral passar de 23/11.
- `orjson` 3.13.0 (dependência do `prefect`) tem quatro avisos sem versão corrigida: PYSEC-2026-4403, 4404, 4405 e 4406. O `pip-audit` do ambiente ignora só esses quatro, no CI e em `scripts/verify.py`; qualquer outro continua falhando. Remover quando sair uma versão corrigida. O uso do `orjson` dentro do `prefect` não foi rastreado.
