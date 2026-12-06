# Resolução de identidades institucionais OpenAlex / ROR

**Auditoria:** 2026-12-06  
**Escopo:** 12 instituições candidatas do catálogo do IM Knowledge Hub  
**Estado:** ROR confirmado para 11; correspondência da FIA pendente; IDs OpenAlex pendentes de consulta autenticada.

## Resultado

Os identificadores ROR abaixo foram conferidos na API oficial do Research Organization Registry (ROR), com resultados identificando organização no Brasil e nome oficial ou alias correspondente. Os valores foram acrescentados ao catálogo; nenhuma instituição foi habilitada para coleta.

| Código | Instituição no catálogo | ROR confirmado | Situação OpenAlex |
|---|---|---|---|
| INST-001 | Fundação Getulio Vargas | `01evzkn27` | Pendente |
| INST-002 | Universidade de São Paulo | `036rp1748` | Pendente |
| INST-003 | Insper | `02nmavx05` | Pendente |
| INST-004 | Fundação Dom Cabral | `04mz9da58` | Pendente |
| INST-005 | Instituto de Pesquisa Econômica Aplicada | `02d3hy418` | Pendente |
| INST-006 | Universidade Estadual de Campinas | `04wffgt70` | Pendente |
| INST-007 | Universidade Federal do Rio de Janeiro | `03490as77` | Pendente |
| INST-008 | Universidade Federal de Minas Gerais | `0176yjw32` | Pendente |
| INST-009 | Universidade Federal do Rio Grande do Sul | `041yk2d64` | Pendente |
| INST-010 | Pontifícia Universidade Católica do Rio de Janeiro | `01dg47b60` | Pendente |
| INST-011 | Fundação Instituto de Administração | Não confirmado | Pendente |
| INST-012 | Instituto de Pesquisas Tecnológicas | `041mvdf76` | Pendente |

## Evidência e limites

- Consulta realizada pela API ROR v2, buscando nome da instituição e verificando nome/alias, país e tipo retornados.
- Os registros consultados podem ser revistos em [ROR Search](https://ror.org/search).
- A consulta sem chave ao endpoint de instituições OpenAlex retornou HTTP 429 neste ambiente. O orçamento anônimo é compartilhado por IP e pode ser esgotado por outros consumidores. A documentação atual da OpenAlex descreve limites e recomenda o endpoint `/rate-limit`; o endpoint retornou HTTP 401 sem chave nesta execução.
- Uma pesquisa de texto na web encontrou uma instituição filha da FGV (EAESP), mas isso não valida qual registro representa a FGV como instituição agregadora. Por isso, nenhum OpenAlex ID foi inferido.
- A Fundação Instituto de Administração não teve correspondência ROR exata confirmada na pesquisa feita. Não associar por semelhança com FGV EBAPE ou outra unidade.

## Próximo passo operacional

1. Confirmar a correspondência da FIA com ROR ou decidir mantê-la fora do piloto.
2. Consultar OpenAlex com uma chave gratuita autorizada pela titular da conta, via segredo do ambiente. A chave não deve ser enviada ao GitHub.
3. Resolver cada ROR com o endpoint singleton `/institutions/ror:<ROR>`, registrar o OpenAlex ID retornado e conferir nome, país, hierarquia e tipos.
4. Manter `enabled: false` até concluir a validação e aprovar o recorte institucional.
5. Rodar a coleta piloto na mesma janela temporal da edição Crossref, deduplicar por DOI e registrar múltiplas origens.

## Referências oficiais

- [ROR API](https://ror.readme.io/docs/rest-api)
- [ROR Registry](https://ror.org/)
- [OpenAlex — Finding OpenAlex IDs](https://help.openalex.org/how-to/finding-openalex-ids/)
- [OpenAlex — Authentication and rate limits](https://help.openalex.org/api/authentication/)
- [OpenAlex — Institutions](https://help.openalex.org/data/institutions/)
