# Consolidação da infraestrutura do Observatório IM
Data: 18/12/2026. Registro de decisão técnica preliminar, sem autorização de publicação.

## Baselines verificadas
- Produção: main; política docs/fluxo-publicacao.md e AGENTS.md incorporado pela PR #71.
- Homologação acadêmica: feature/observatorio-im-beta-01, PR #21, SHA 0afce144541128f9e5007f9f249961a1b4cec0fb.
- Motor de mercado: feature/market-bigquery-hf-poc, PR #70, SHA 1d826d2b286d8e39e1981892505b2f49ebbc1f44. Contém ancestralidade da beta-04 (133 commits à frente na comparação consultada).
- Interface de mercado: PR #65, branch feature/observatorio-exploracao-mercado, divergente da #70 (22 commits exclusivos, 120 atrás).
- Armazenamento: PR #63, branch codex/observatorio-r2-storage-week1, divergente (7 exclusivos, 120 atrás).
- Controle de baseline: PR #68, branch feature/observatorio-controle-baseline, divergente (1 exclusivo, 120 atrás). Já possui AGENTS.md próprio; reconciliar com #71.
- PR #67: contrato histórico explicitamente substituído pela metodologia da #70; não integrar indiscriminadamente.
- PRs #58, #59, #64 e #66: preservar evidências e componentes úteis; verificar substituições antes de integrar.

## Ordem de consolidação
1. Congelar novas funcionalidades; inventariar refs, PRs e YAML por SHA, identificar duplicatas e dependências.
2. Criar baseline de integração isolada a partir da homologação autorizada; comparar com #70 e #65, preservar edição acadêmica e interface atual. Não escolher por quantidade de commits apenas.
3. Reconciliar armazenamento #63/#59 com implementação R2 vigente e controles #68/#71; revisar gatilhos antes de qualquer push que possa executar coleta.
4. Separar autenticação, processamento, persistência e publicação; reutilizar rotinas existentes. WIF passou em cinco execuções auditadas; falhas posteriores incluem quotaExceeded, Conflict e ValueError url []. Não alterar credenciais nem aumentar quotas.
5. Validar offline e em CI sem secrets: lint, build, testes acadêmicos, mercado, armazenamento, consistência dos 3 eixos/19 temas, links e navegação. Preservar contagens e cobertura observada; não publicar dados brutos.
6. Homologar preview e comparar indicadores com a edição aprovada. Registrar SHA, runs, resultados, riscos e rollback. Aprovação explícita antes de produção.

## Critérios de aceite
- Catálogo de workflows com branch/SHA, gatilho, parâmetros, dependências, custos, destino, estado e substituições.
- Uma baseline de homologação identificada e reproduzível, sem perda de funcionalidades ou dados.
- Testes verdes, sem consultas pagas ou escritas privadas inesperadas.
- Governança e documentação coerentes; PRs históricas preservadas até decisão de encerramento.
- Nenhuma alteração em produção sem aprovação.

## Limites
Inventário anterior identificou 40 nomes de workflows em amostra de branches; não é inventário exaustivo. Comparações acima são de ancestralidade, não prova de equivalência funcional. Nenhum merge de código operacional, consulta BigQuery ou alteração de armazenamento foi realizado nesta etapa.
