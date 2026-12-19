# Integrated Development Roadmap — consolidação de PRs

Auditoria inicial: 18/12/2026. PR #76. Complementa [catálogo de automações](automation-catalog.md), [índice operacional](operational-index.md) e [política de publicação](fluxo-publicacao.md). Não autoriza merge, fechamento ou produção.

## Inventário e evidência

Consulta GitHub: 19 PRs abertas, 13 de desenvolvimento e 6 Dependabot. Comparação efetiva de cada head com feature/observatorio-baseline-unificada (baseline). Ahead/behind são contagens de commits, não equivalência funcional. Atualizar refs antes de decidir.

| PR | Frente | Ahead/behind | Triagem | Dependência ou ação |
|---|---|---|---|---|
| #77 | Persistência acadêmica R2 | 28/0 | Frente atual candidata | #75; validar isolamento e persistência |
| #76 | Governança | 12/374 | Frente atual documental | main; não mesclar baseline nesta PR |
| #75 | Qualidade e taxonomia | 24/0 | Frente atual candidata | baseline; CI e referências AFP |
| #70 | BigQuery/HF | 38/42 | Histórica divergente | #67; comparar scripts e contratos |
| #68 | Cabeçalho | 1/162 | Histórica divergente | #21; testar regressão visual |
| #67 | Corpus | 0/149 | Head ancestral da baseline | #64; candidato a encerramento após aceite |
| #66 | Cobertura GKG | 3/154 | Histórica divergente | #64; verificar cobertura e testes |
| #65 | Exploração mercado | 10/140 | Histórica divergente | #21; comparar integração e UX |
| #64 | Piloto GDELT | 0/154 | Head ancestral da baseline | #58; candidato a encerramento após aceite |
| #63 | PoC R2 | 7/162 | Histórica divergente | #59; comparar contratos de armazenamento |
| #59 | Dropbox isolado | 5/162 | Histórica divergente | #21; verificar isolamento |
| #58 | Discovery GDELT | 0/159 | Head ancestral da baseline | #21; candidato a encerramento após aceite |
| #21 | Beta 0.4 | 0/162 | Head ancestral da baseline | main; avaliar substituição por release consolidada |

PRs: https://github.com/IMGestao/imgestao-site/pulls. A ancestralidade de quatro heads confirma inclusão dos commits na história da baseline, mas não garante que funcionalidades não tenham sido revertidas. Divergência não prova conflito de merge. Nenhum encerramento executado.

## Sequência e critérios de avanço

1. P0 — #76: completar Automation Registry a partir do catálogo existente, verificar contratos e evidências, vincular cada iniciativa aos workflows reais. Revisar CI documental e obter aprovação antes de merge.
2. P0 — Auditoria de equivalência: comparar arquivos e testes de #70, #68, #66, #65, #63 e #59 com baseline e main; registrar funcionalidades preservadas, diferenças úteis, conflitos reais e decisão por PR. Não mesclar branches históricas em bloco.
3. P0 — #75: validar observatorio-data-quality.yml e testes; reconciliar URLs AFP, indicadores e taxonomia. Usar afp-display.yml, market-bigquery-wif.yml e Market Topic Discovery existente somente conforme contratos e autorização. Não repetir consultas pagas para recuperar dados já persistidos.
4. P1 — #77: integrar persistência acadêmica somente após validação da base #75, contratos, segurança, custos e recuperação. Usar academic-topic-discovery.yml e pipelines acadêmicos existentes quando compatíveis.
5. P1 — Consolidação: preservar as duas páginas, três eixos, 19 temas, classificação geral independente, URLs e cobertura observada. Executar baseline-integrated-tests.yml e CI aplicável; validar UX, contagens e regressões. Registrar SHA e runs.
6. P1 — Encerramento controlado: para cada candidata, documentar comparação, substituta, testes e decisão do responsável; comentar na PR com links e fechar somente após autorização aplicável. Não excluir branches nem perder histórico.
7. P2 — Release: preparar PR de produção a partir da main atual conforme política, incorporar somente alterações aprovadas, validar lint/build, preview, dados, segurança e rollback. Obter aprovação explícita antes de merge; confirmar deploy e domínio. Avaliar #21 como substituída somente após rastreabilidade da release.
8. P2 — Expansão acadêmica desde 2024 e cobertura jornalística incremental semanal após quotas, checkpoints e qualidade validados; P3 — governança de conhecimento e métricas conforme documento existente.

## Registro obrigatório por PR

Head/base SHA, comparação com main e baseline, arquivos e contratos afetados, equivalência funcional, conflitos verificados, dependências, workflows reutilizáveis, runs/testes, responsável, decisão (manter, incorporar seletivamente, substituir, encerrar), aprovação e PR sucessora. Estado desconhecido permanece pendente. Atualizar este roadmap junto ao registry; nenhuma nova automação de execução é criada nesta etapa.

## Limitações

Triagem por ancestralidade realizada; comparação funcional arquivo a arquivo, conflitos reais, CI e aprovação ainda pendentes. Nenhuma coleta, alteração de infraestrutura, fechamento, merge ou publicação autorizada por este documento.
