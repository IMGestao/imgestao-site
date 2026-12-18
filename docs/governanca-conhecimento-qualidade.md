# Governança do Conhecimento e Qualidade de Dados do Observatório IM

Versão documental 0.1.0 — 18/12/2026. Diretriz autorizada pelo responsável; implementação e aceite técnico pendentes. Complementa AGENTS.md e fluxo-publicacao.md, sem autorizar produção, custos ou acesso a dados privados.

## Mandato e integração
Função transversal, não novo sistema: coleta acadêmica e jornalística, classificação, qualidade, indicadores, custos e rastreabilidade. PR #76 é a referência documental; PR #75 é a frente técnica de qualidade na baseline unificada; #70 fornece componentes de mercado e #65 integra as visões. Não mesclar branches históricas automaticamente. Reutilizar GitHub Actions, BigQuery, R2 e armazenamento acadêmico autorizado. Manter diagnósticos privados.

## Taxonomia
Inventariar docs/taxonomy, classificadores e contratos na baseline autorizada antes de definir catálogo v1.0.0. Catálogo computacional único versionado, IDs estáveis, relações hierárquicas, definições, sinônimos, estado e histórico. Origem acadêmica/jornalística é dimensão independente; taxonomia geral abrange também assuntos não estratégicos; dimensão estratégica preserva três eixos e 19 temas. Registrar versão do catálogo e do classificador, método, confiança quando calibrada, abstenção e proveniência. Preservar estados multidisciplinar e não classificado existentes até validação de equivalência. Totais exclusivos e incidências multilabel separados. Não inferir precisão sem amostra independente. Alterações incompatíveis exigem análise de impacto e migração explícita; não reprocessar toda a base automaticamente.

## Indicadores operacionais
Cada métrica deve registrar período, origem, edição, denominador, versão, execução e estado (medido, indisponível ou não verificado). Denominador zero gera indisponível, não zero. Metas abaixo são propostas iniciais a calibrar com baseline real.

| Métrica | Apuração | Meta proposta |
| --- | --- | --- |
| Classificação geral | registros únicos elegíveis com categoria válida / elegíveis | >=95% |
| Não classificados | elegíveis sem categoria válida / elegíveis | <=5% |
| Precisão amostral | classificações corretas / classificações avaliadas em amostra independente, por origem, idioma e categoria | >=90% |
| Baixa confiança | classificações abaixo de limiar calibrado / classificações com confiança mensurável | <=10%; indisponível sem calibração |
| Integridade referencial | registros com IDs válidos / registros sujeitos ao contrato | 100% |
| Completude | registros com todos os campos obrigatórios / registros elegíveis | >=99% |
| URLs presentes | registros com URL individual válida sintaticamente / registros que exigem URL | >=99%; acesso e proveniência medidos separadamente |
| Duplicidade residual | registros excedentes por identidade técnica / registros persistidos | <=0,1% |
| Reconciliação | invariantes aprovadas / invariantes aplicáveis entre snapshots e páginas | 100% |
| Rastreabilidade | classificações com versão e proveniência / classificações | 100% |
| Atualidade | tempo desde última edição válida por origem | cadência semanal; exceções explícitas |
| Sucesso operacional | execuções concluídas com sucesso / execuções terminadas elegíveis | baseline |
| Incrementalidade | registros novos ou alterados processados / registros processados | baseline |
| Eficiência | bytes BigQuery, bytes R2, duração e custo efetivamente atribuível por milhão de registros | baseline |
| Governança | versão vigente, categorias ativas, candidatos pendentes e idade do backlog | monitorar |
| Aderência estratégica | registros únicos com >=1 tema estratégico / registros analisados | informativo, sem meta |

Preservar publicações legítimas por veículo; cobertura observada não equivale a cobertura editorial integral. Separar métricas de operação de tendências públicas. Ausência de coleta não equivale a zero publicações.

## Controles e responsabilidades
Proprietário aprova mudanças de escopo, temas estratégicos, custos e produção. Agentes mantêm contratos e evidências; workflows executam validações e geram relatórios agregados. A cada execução: esquema, integridade, contagens, proveniência e reconciliação. Semanal: atualização incremental e métricas. Mensal: amostragem e candidatos taxonômicos. Trimestral: revisão de catálogo; semestral: revisão estratégica; anual: auditoria. Frequências propostas, dependentes de capacidade e validação.
Falhas de integridade, reconciliação ou contrato bloqueiam promoção da edição afetada; preservar última edição válida. Metas de qualidade ainda não calibradas geram alertas, não aprovação automática. Relatórios privados, sem dados brutos ou segredos no GitHub público. Central administrativa somente após desenho de acesso autorizado; começar por relatórios existentes.

## Backlog e critérios de aceite
- [ ] Inventariar taxonomias acadêmica, mercado e estratégica, IDs, regras e contratos; mapear divergências.
- [ ] Reparar e validar workflow de qualidade da PR #75; confirmar sintaxe, testes e execução.
- [ ] Consolidar catálogo geral versionado e mapeamentos, testes de esquema e compatibilidade.
- [ ] Recuperar e reconciliar referências AFP em armazenamento autorizado; validar Market Topic Discovery e Academic Topic Discovery com amostras independentes.
- [ ] Instrumentar métricas nos pipelines existentes, calibrar metas e registrar baseline por origem.
- [ ] Validar totais exclusivos, incidências, períodos, URLs e consistência entre as duas páginas.
- [ ] Gerar relatório operacional privado e processo de revisão de candidatos com PR e changelog.
- [ ] Avaliar Central de Governança restrita sem introduzir infraestrutura desnecessária.
- [ ] Registrar SHA, PR, runs, testes, limitações e aceite; aprovação explícita antes de produção.

Referências: [PR 75](https://github.com/IMGestao/imgestao-site/pull/75), [PR 76](https://github.com/IMGestao/imgestao-site/pull/76), [PR 70](https://github.com/IMGestao/imgestao-site/pull/70), [PR 65](https://github.com/IMGestao/imgestao-site/pull/65), [índice operacional](operational-index.md), [catálogo de automações](automation-catalog.md).
