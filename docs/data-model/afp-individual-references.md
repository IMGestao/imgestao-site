# AFP: referências individuais da edição dez/2025–nov/2026

Data: 20/12/2026. PR #75; homologação, sem aprovação de produção.

## Proveniência e alcance
- GDELT GAL, primeira observação no período, com correspondências lexicais candidatas nos 19 temas. Os 499 registros com correspondência são um subconjunto das 102.649 URLs observadas; não representam cobertura editorial integral.
- A extração original [50350234994](https://github.com/IMGestao/imgestao-site/actions/runs/50350234994) reconciliou 499 registros, 45 aceitos, 454 rejeitados pela regra estrita de igualdade de host. Foram gravados 12 objetos Silver parciais e a quarentena privada.
- A recuperação [50684145357](https://github.com/IMGestao/imgestao-site/actions/runs/50684145357) leu os objetos existentes e comprovou igualdade de 24 grupos mensais/canal, três eixos e 19 temas. Validação de URL sem alterar o endereço: a convenção www é aceita quando os demais componentes de host coincidem; esquema, autoridade, porta, caracteres de controle, duplicidade e parâmetros de credenciais são controlados. 499/499 recuperadas, nenhuma consulta BigQuery, 454 sem título porque a quarentena original não o preservava. Sem inventar títulos; exibir URL no lugar de título ausente.
- Projeção compacta imutável R2 privado: `gold/market/afp/display-references-v2.json`; 124.220 bytes; SHA-256 `88bc1cdd307050aa8dde915ffd994e806d5be3f420b048bc9b052f494d17636b`. Leitura de verificação. A exportação contém exclusivamente URL pública de destino, ID, mês/data indexada, canal, título quando disponível e temas; sem base bruta, conteúdo de artigo, quarentena, identidade de conta ou credenciais. O snapshot estático de exibição (mesma projeção e hash) serve às duas páginas no preview, preservando R2 como origem. Nenhuma alteração ou exclusão dos objetos originais.
- Validação semântica dos temas e acessibilidade HTTP dos sites externos não foram executadas. Não confundir URL íntegra e conciliada com página editorial disponível.

## Contrato e regressão
- `afp-references.json` separado da matriz, com status ready/partial e complete explícitos. A validação rejeita duplicidade, URLs inseguras, datas fora do recorte, temas/eixos inválidos e qualquer excesso; no estado completo exige igualdade por mês, canal, eixo e tema.
- `AfpReferences.jsx` compartilhado pelo painel de mercado (período, canal, eixo e tema) e Temas Estratégicos (período e tema). Links externos com noreferrer e noopener; paginação progressiva; nenhuma lista artificial. Indicadores permanecem inalterados.
- Testes: `scripts/test-afp-references.mjs`, `scripts/test-observatorio-data-quality.mjs`; workflow qualidade já existente. Recuperação controlada por marcador, não executada em todo push. A implantação em main exige autorização separada.
