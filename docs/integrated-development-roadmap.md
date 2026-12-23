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


## Auditoria de equivalência — seis PRs divergentes

18/12/2026. Comparação de blobs dos arquivos alterados desde o ancestral comum contra baseline ee20d3da388b25a9700f4e2cf95c81cee8ef05fa, #75 32705febc357dd47b3064f367e85d092fca83373 e #77 e75f9a22ac52cba6d77feb27225bf54b121a4658. Resultados de identidade/ausência iguais nas três bases. Contagens por PR incluem arquivos sobrepostos.

| PR | Idênticos / diferentes / ausentes | Decisão técnica preliminar |
|---|---|---|
| #59 | 1/0/2 | Validador Dropbox idêntico; dois workflows exclusivos ausentes. Candidata a substituição pelo fluxo R2, confirmar que não há dependência ativa da segunda conta; não reativar acesso live. |
| #63 | 3/2/2 | Abstração object_store, testes e documento idênticos. Reutilizar baseline; comparar delta do validador e cobertura dos testes antes de encerrar; não restaurar workflows Dropbox automaticamente. |
| #65 | 0/3/6 | Preservar recuperação offline de referências e testes, adaptar contrato à #75 e UI atual; não copiar dashboards antigos nem publicar JSON sem validação. |
| #66 | 0/0/4 | Piloto GKG v1 fixo em novembro, não equivalente ao BigQuery; preservar como evidência histórica, sem integrar por padrão. Reavaliar somente se houver requisito de cobertura por arquivo. |
| #68 | 0/1/1 | Controle de ancestralidade e proteção do cabeçalho ausente no workflow atual; adaptar à baseline unificada, sem restaurar guarda da branch antiga. |
| #70 | 0/3/16 | Manter frente histórica como fonte de componentes; priorizar quarentena e reconciliação AFP na #75; separar contratos de ingestão e pilotos Reuters/copyright para avaliação posterior, sem reativar consultas. |

### Evidência funcional e lacunas

- #59/#63: baseline possui testes de object_store, migração R2 e validador Dropbox em knowledge-hub-tests.yml; não prova equivalência do delta do validador #63 ou acesso live.
- #65: recover_afp_references.py valida URL, mês/canal, TOP-001..019 e excesso de incidências; não garante igualdade por tema quando totais coincidem. #75 topic_discovery_r2.py lê subconjunto estratégico e produz agregados não publicáveis; não substitui recuperação e exibição de links. Adaptar reconciliação exata por tema/eixo e identidade antes de publicar.
- #66: gkg_month_coverage.py mede dias de lançamento do índice, não datas editoriais, com manifesto fixo e limite de 850 MiB. Não executar novamente para esta auditoria.
- #68: observatorio-baseline-unificada.yml valida indicadores e separação de produção, mas não ancestralidade nem alterações de SiteHeader/CSS; incorporar controle adaptado em workflow existente, com exceções revisadas.
- #70: afp_links.py histórico mais recente inclui partition_rows e reconcile_with_quarantine, preservação privada de rejeitados e resultados parciais; não assumir equivalência com versão divergente da baseline. Adaptar funções puras e testes, revisar contrato e evitar disparar workflow BigQuery. Pilotos Reuters e enriquecimento não são pré-requisitos para AFP.

### Execuções existentes consultadas (conclusão success)

Baseline: 50325168556 (regressão), 50325168507 (integridade). #75: 50414531653 e 50414538077 (qualidade), 50414538044 (Hub), 50414538036 (regressão), 50414538082 (integridade). #59: 49826553409, 49826553321. #63: 49826623373. #65: 50345076987, 50345093337, 50345093380, 50345093333. #66: 49826734946, 49826734766. #68: 49827132319, 49827132943. #70: 50397810552, 50397817462. Consultar https://github.com/IMGestao/imgestao-site/actions/runs/<id>. Sucesso histórico não comprova equivalência cruzada; nenhum novo teste disparado nesta auditoria.

### Próximas ações e gates

1. #75: adaptar recuperação offline #65 e quarentena #70, testes sintéticos e contrato de referências; verificar R2 autorizado antes de qualquer consulta. Não integrar PRs inteiras.
2. Baseline: adaptar proteção de cabeçalho #68 em workflow existente e validar regressão visual.
3. #59/#63: comparar delta do validador, confirmar dependências de armazenamento e cobertura dos testes; documentar substituição por R2 antes de fechar.
4. #66: registrar substituição metodológica se responsável confirmar que diagnóstico GKG v1 não é requisito; preservar histórico.
5. #70: avaliar componentes restantes de ingestão e Reuters separadamente no roadmap, sem nova PR enquanto houver frente compatível.
6. Reexecutar testes aplicáveis após integração seletiva e obter aceite antes de fechar qualquer PR. Nenhuma equivalência integral ou conflito de merge foi confirmado; nenhuma PR encerrada.


## Meta de consolidação autorizada

Reduzir 13 PRs de desenvolvimento a 3 (#75 Observatório e qualidade, #76 governança, #77 infraestrutura), redução de 76,92%. Absorção: #21/#58/#64/#65/#66/#67 em #75; #59/#63 em #77; #68 em #76 com aplicação técnica na baseline; #70 em #75/#77. Não fechar antes de equivalência e testes. Em 18/12/2026 foram recuperados os helpers puros de quarentena e reconciliação AFP da #70 em #75 (1a2301fa), testes (0165433b) e inclusão no workflow de qualidade existente (765250f5). O caminho de coleta e persistência não foi alterado; CI e integração operacional pendentes. #77 deverá ser sincronizada com #75 antes de aceite. Nenhum encerramento nesta etapa.

### Onda 1 — evidências adicionais

#58, #64 e #67 são ancestrais da baseline ee20d3da (159, 154 e 149 commits à frente, zero atrás). Comparação dos arquivos de cada PR com baseline, #75 d9ca4aec e #77 e75f9a22: #64 três arquivos idênticos (workflow discovery, discovery_poc, gkg_probe); #67 corpus, testes e contrato idênticos, workflow Hub ampliado mantém test_news_corpus; #58 dois arquivos divergentes, ambos presentes na #64 e idênticos à versão #64 nas três bases. Encerramento #64/#67 candidato após checagem de dependências de PRs ainda abertas; #58 requer revisão do delta. Não excluir branches históricas. #75 CI 50423797499 e 50423891546 concluídos com sucesso; recuperação offline e integração de quarentena no código, sem execução real de coleta ou persistência.

## Diretriz autorizada: coleta nova exclusivamente R2

A nova geração acadêmica e de mercado parte das fontes originais, sem leitura, escrita, credenciais, checkpoints ou artefatos Dropbox e sem dependência de resultados de pilotos. R2 privado é o armazenamento persistente; BigQuery processa mercado e OpenAlex fornece dados acadêmicos. Preservar histórico sem exclusão. #77 implementa coleta e persistência isoladas; #75 classificação, reconciliação e apresentação; #76 inventário e governança. Inventariar e retirar dependências Dropbox dos caminhos ativos, inclusive CI, configurações e documentação operacional; não revogar credenciais nem apagar dados históricos sem autorização específica. Demonstração limitada por quotas verificadas, com referências individuais, manifestos, hashes, checkpoints e publicação somente em homologação após validação. Não abrir nova PR. Critério de aceite: execução ponta a ponta sem configuração Dropbox, sem leitura de pilotos, persistência R2 verificada e indicadores reconciliados nas duas páginas.

### Nova geração acadêmica — evidência de execução

PR #77: execução 50440272880, commit bef4ded, FGV novembro/2026, 138 obras únicas de 138 observadas, zero rejeições, uma chamada, 206149 bytes persistidos e verificados no R2 acadêmico. Não publicável ainda. Commit 2e331e5 substitui repetição da amostra por consulta de quota sem exposição de credenciais. Expansão para 48 instituições condicionada ao orçamento confirmado, checkpoints, deduplicação global, classificação, reconciliação e homologação. Não reutilizar dados de pilotos antigos.

## Reavaliação operacional — 23/12/2026

Evidência atual (não substitui os resultados e limitações históricos acima):

| Frente | Evidência | Próximo gate |
|---|---|---|
| #75 — homologação integrada | Commit `1c62688f91ce5606e640df0f820122b4b3b9e4e9`; 921.327 URLs únicas observadas na edição 2026, incluindo 227 referências tecnicamente aptas de 11 novas agências; 17 de 20 agências com dados. [CI de qualidade](https://github.com/IMGestao/imgestao-site/actions/runs/51457601406) concluído com sucesso e [preview](https://25dd410c.imgestao-site.pages.dev/observatorio/?dados=mercado&edicao=2026) registrado na PR. | IPTC dos novos registros, condições de uso, validação semântica e aceite de produção continuam pendentes. |
| #70 — aquisição e processamento | Commit `f088be0a9b75b97987b5b14fcad75760bef14d89`; [integração piloto](https://github.com/IMGestao/imgestao-site/actions/runs/51457181717) concluída com sucesso. | Reutilizar dados existentes; não repetir consultas de mercado sem necessidade. |
| #77 — infraestrutura acadêmica | [Backfill anterior](https://github.com/IMGestao/imgestao-site/actions/runs/50677586025) confirmou 1.000 chamadas, janeiro a maio/2024 encerrados nas 48 instituições (236/240 combinações reconciliadas), junho parcial; 269.735 incidências não deduplicadas. Retomada autorizada pelo arquivo de controle existente no commit `c1d36554ace254440b98dfdf4c84a32777d0e9f6`, [run 51466116836](https://github.com/IMGestao/imgestao-site/actions/runs/51466116836), em execução na hora da consulta. | Verificar resultado, quota e espaço; reconciliar obras únicas, quarentena e cada período antes de integrar. |

Comparação GitHub entre os heads acima de #75 e #77: divergentes, #77 com 36 commits à frente e 72 atrás do head #75; ancestral comum `32705febc357dd47b3064f367e85d092fca83373`. Não efetuar merge indiscriminado. Preservar a edição de mercado da #75 e os contratos acadêmicos da #77; revisar os arquivos divergentes, gatilhos e testes antes da integração seletiva. A nova rodada acadêmica mantém o orçamento de 1.000 chamadas, a reserva de 760 créditos, o cap local de 8 GB, o cutoff fixado em 20/12/2026 e os checkpoints privados. Nenhuma nova PR nem publicação em produção.
