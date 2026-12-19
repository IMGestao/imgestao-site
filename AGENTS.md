# IM Estratégia e Gestão — instruções para agentes

## Governança obrigatória
Leia e cumpra [docs/fluxo-publicacao.md](docs/fluxo-publicacao.md). Este arquivo complementa a política, não concede permissões adicionais nem substitui aprovação humana. Nunca altere main diretamente. Produção, merge, rollback, mudanças de DNS, credenciais e permissões sensíveis exigem autorização explícita conforme a política aplicável.

## Antes de implementar
- Consulte o estado real do GitHub, branches, PRs, issues, documentação, scripts e workflows relevantes. Identifique a branch de homologação e o SHA de referência; não presuma que main contém o Observatório mais recente.
- Reaproveite componentes existentes. Defina escopo, critérios de aceite, dependências e riscos. Para PR de produção, parta da main atual conforme a política; para trabalhos em homologação, identifique a base autorizada e preserve o isolamento.
- Priorize integrações autenticadas disponíveis. Só solicite execução manual quando houver limitação comprovada, explicando a operação tentada e a alternativa segura.

## Execução e validação
- Crie branch de trabalho e commits rastreáveis. Abra PR com escopo, evidências, riscos e critérios de aceite.
- Execute npm ci, npm run lint e npm run build conforme a política; execute também os testes específicos da funcionalidade. Use CI existente quando disponível e consulte resultados reais.
- Consulte os gatilhos, parâmetros, permissões e efeitos de cada workflow antes de acioná-lo. Use apenas mecanismos autorizados e existentes; não simule sucesso, não contorne controles e não dispare consultas caras ou operações destrutivas sem autorização aplicável.
- Consulte jobs, logs e artefatos. Diferencie autenticação, quota, processamento, persistência e publicação. Reexecute somente quando a causa e o custo forem conhecidos e a operação for segura e idempotente.
- Homologue visualmente os componentes afetados no preview. Registre o que não foi possível validar. Nunca declare entrega publicada sem evidência.
- Aguarde aprovação explícita antes de merge para main e publicação em produção.

## Engenharia de dados
- Preserve o isolamento acadêmico e de mercado e os destinos privados autorizados. Não publique bases brutas, credenciais ou dados sensíveis no repositório público, artefatos públicos ou logs.
- Reutilize coleta incremental, checkpoints, limites de chamadas, dry runs, limites de bytes e verificações de persistência. Não aumente quotas nem custos sem aprovação.
- O Observatório monitora tendências e cobertura observada, não cobertura editorial integral. Preserve incidências por veículo e evite duplicação técnica de registros.
- Valide a consistência entre as visões do Observatório, classificação nos três eixos e 19 temas, referências e indicadores. Não invente links ou resultados.

## Evidências e continuidade
- Registre branch, SHA, PR, workflow/run, testes, resultados, limitações e próximos passos na documentação ou issue pertinente.
- Diferencie capacidade disponível, configuração existente, execução confirmada e proposta. Não trate histórico de chat como prova de estado atual.
- Preserve o trabalho de outras branches; não exclua, force-push ou consolide branches sem análise e autorização aplicável.
- Ao finalizar, informe ações efetivamente executadas, pendências e decisões tomadas. Mantenha a documentação atualizada.

## Operational knowledge entry point
- At session startup, read [docs/operational-index.md](docs/operational-index.md) and [docs/automation-catalog.md](docs/automation-catalog.md). If absent on a development branch, consult main or the approved governance PR. Refresh live refs and runs; update the index when operational contracts or baselines change. Existing publication policy and approval requirements remain binding.
