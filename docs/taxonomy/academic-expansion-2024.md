# Expansão Histórica e Consolidação da Inteligência Acadêmica (2024–Atual)
Autorizada em 18/12/2026. PR #75. Preservar 48 instituições e edição auditada 2025-12-01 a 2026-11-30.
## Execução
Mapeamento integral do inventário Gold via academic-topic-discovery.yml, job taxonomy, sem nova coleta. Validar 4389 IDs e persistir candidatos privados com hash e SHA; não publicar como classificação aprovada.
## Expansão histórica
Recuperar 2024-01-01 a 2025-11-30 e 2026-12-01 até a data da execução. Particionar por mês e instituição, preservar checkpoints independentes da edição anual. Reutilizar openalex.py e openalex_silver.py. A automação openalex-annual-calendar.yml está em modo auditoria e vinculada à branch antiga: não reativar indiscriminadamente. Antes de coletar, confirmar quota e orçamento efetivos, estimar chamadas por instituição/mês, verificar disponibilidade de checkpoints privados e adaptar parâmetros e auditoria. Não usar artefatos públicos para dados privados. Não sobrescrever edição auditada.
## Aceite
Contagem por mês e instituição, cobertura observada, IDs únicos OpenAlex, integridade referencial, URLs, quarentena, reconciliação de ambas as páginas, taxonomia geral e estratégica independentes. Dezembro corrente parcial. Atualização semanal após validação. Produção depende de aprovação explícita.
## Estado
Adaptador Parquet e job privado implementados; execução e resultado a verificar. Coleta histórica ainda não iniciada; quota e custo não confirmados.
