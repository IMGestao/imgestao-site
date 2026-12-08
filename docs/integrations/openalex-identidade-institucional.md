# Identidades institucionais OpenAlex / ROR

**Verificação:** 2026-12-06  
**Escopo:** 12 instituições prioritárias do catálogo do IM Knowledge Hub  
**Estado:** 11 pares ROR/OpenAlex resolvidos e conferidos; FIA pendente. As 12 instituições continuam desabilitadas para coleta.

## Pares resolvidos

Os registros foram resolvidos no endpoint oficial OpenAlex pelo ROR, evitando correspondência fuzzy por nome. Foram conferidos o identificador retornado, o nome de exibição ou nome alternativo, o ROR e o país BR.

| Código | Instituição | ROR | OpenAlex ID | Nome OpenAlex |
|---|---|---|---|---|
| INST-001 | Fundação Getulio Vargas | 01evzkn27 | I44202434 | Fundação Getulio Vargas |
| INST-002 | Universidade de São Paulo | 036rp1748 | I17974374 | Universidade de São Paulo |
| INST-003 | Insper | 02nmavx05 | I52977244 | Insper |
| INST-004 | Fundação Dom Cabral | 04mz9da58 | I65029402 | Fundação Dom Cabral |
| INST-005 | Instituto de Pesquisa Econômica Aplicada | 02d3hy418 | I3131024195 | Institute of Applied Economic Research |
| INST-006 | Universidade Estadual de Campinas | 04wffgt70 | I181391015 | Universidade Estadual de Campinas (UNICAMP) |
| INST-007 | Universidade Federal do Rio de Janeiro | 03490as77 | I122140584 | Universidade Federal do Rio de Janeiro |
| INST-008 | Universidade Federal de Minas Gerais | 0176yjw32 | I110200422 | Universidade Federal de Minas Gerais |
| INST-009 | Universidade Federal do Rio Grande do Sul | 041yk2d64 | I130442723 | Universidade Federal do Rio Grande do Sul |
| INST-010 | Pontifícia Universidade Católica do Rio de Janeiro | 01dg47b60 | I2699952 | Pontifícia Universidade Católica do Rio de Janeiro |
| INST-011 | Fundação Instituto de Administração | Não confirmado | Não confirmado | Pendente de correspondência inequívoca |
| INST-012 | Instituto de Pesquisas Tecnológicas | 041mvdf76 | I4210142765 | Instituto de Pesquisas Tecnológicas |

Os identificadores externos foram gravados em `hub/catalog/institutions.json`. `enabled` permanece `false` em todas as linhas; a verificação dos IDs não equivale à autorização para coletar ou à validação da cobertura institucional.

## Como foram resolvidos

- ROR foi consultado pela API ROR v2. A seleção exigiu Brasil e nome ou alias compatível; não foi escolhido um resultado apenas por proximidade textual.
- OpenAlex foi consultada pelo endpoint singleton `/institutions/ror:<ROR>`. A resposta para cada par foi confrontada com o catálogo antes de gravar o ID.
- A consulta de busca textual para a FIA não foi concluída: a API retornou `429 daily_budget` no orçamento anônimo compartilhado. O endpoint ROR não apresentou correspondência exata confirmada. O ID da FIA continua nulo; não associar com unidade da FGV ou organização semelhante.
- A documentação oficial da OpenAlex recomenda buscar IDs e permite resolver uma instituição por seu ROR. Os filtros de obras incluem a linhagem da instituição, permitindo consultar unidades descendentes.

## Conector OpenAlex

`hub/connectors/openalex.py` implementa o contrato do lote:

- recebe `--source`, `--database`, `--max-calls`, `--start`, `--end` e `--rows`;
- filtra por `authorships.institutions.lineage` e pela janela de publicação;
- mantém uma base SQLite privada por job, checkpoint e hash dos payloads originais;
- usa `OPENALEX_API_KEY` do ambiente quando disponível e nunca imprime a chave;
- sem chave, aceita no máximo a primeira página; retorna `partial` e preserva o cursor se a consulta precisar continuar;
- respeita orçamento por invocação, `Retry-After` e erros HTTP, sem tentar contornar limites.

A consulta piloto sugerida usa a janela Crossref já fixada, de **2025-11-29 a 2026-11-28**. O job OpenAlex fica desabilitado no manifesto até que uma chave autorizada esteja disponível e o recorte institucional seja aprovado. As obras armazenadas são registros brutos da fonte; a deduplicação entre provedores por DOI e a normalização Silver ainda são etapas ETL, não responsabilidade do conector.

## Próximos passos

1. Confirmar a identidade da FIA ou removê-la do primeiro recorte.
2. Configurar a chave OpenAlex como segredo `OPENALEX_API_KEY` no executor autorizado; nunca incluir o segredo em arquivo, manifesto ou log.
3. Habilitar um job piloto controlado e executar a janela compartilhada com Crossref.
4. Medir volume, custo real da API e cobertura antes de habilitar outras instituições.
5. Normalizar e deduplicar os registros por DOI; registros sem DOI permanecem distintos por OpenAlex ID.
6. Fazer a revisão humana dos 19 casos da Fase 6 antes de promover alterações na taxonomia.

## Referências oficiais

- [OpenAlex — Finding OpenAlex IDs](https://help.openalex.org/how-to/finding-openalex-ids/)
- [OpenAlex — Institutions](https://help.openalex.org/data/institutions/)
- [OpenAlex — Authorship filters](https://help.openalex.org/data/authorships/)
- [OpenAlex — Filter syntax](https://help.openalex.org/api/filtering/)
- [OpenAlex — Authentication and rate limits](https://help.openalex.org/api/authentication/)
- [ROR API v2](https://ror.readme.io/docs/rest-api)
