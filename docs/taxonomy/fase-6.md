# Piloto de classificação temática

Versão im-f06-v1, ensaio local sobre a Silver da F05 em 04/12/2026. O classificador verifica os 19 IDs, nomes e eixos da base, reaproveita as expressões inglesas e o filtro documental da PoC 04 e acrescenta termos em português. As correspondências são literais ou expressões regulares delimitadas. A normalização trata marcação HTML, Unicode, espaços e travessões. Cada sugestão registra ID, termo encontrado e campo de origem. Uma publicação admite vários temas. A evidência em título, resumo ou palavra-chave fica explícita; ainda não há probabilidade de acerto calibrada.

O primeiro critério documental é a elegibilidade mais recente informada em observação. Elegibilidade desconhecida permite examinar o texto. A revisão documental integral do título tem precedência sobre as sugestões. Uma abstenção pode significar vocabulário insuficiente. A presença de correspondência também pode refletir mera menção. Para avaliar impacto no indicador, revisar o assunto central.

## Execução restrita

```sh
python -B hub/classification/pilot.py --silver "$SILVER" --crossref-bronze "$JANELA_CROSSREF" --output "$PASTA_NOVA"
python -B -m unittest discover -s hub/classification
python -B hub/classification/evaluate.py "$PASTA_NOVA" "$REVISAO_PREENCHIDA"
```

A saída inclui resumo.json, candidatos.jsonl com evidências por registro e revisao.csv para revisão cega. Manter a edição original e preencher uma cópia do CSV. O programa lê Silver e Bronze em modo somente leitura. Resumos e assuntos entram apenas quando a observação Silver aponta ao mesmo payload Crossref, no mesmo instante da versão atual, e o SHA-256 confere. O piloto usa uma única janela Bronze como suplemento. Campos de fontes futuras, inclusive OpenAlex Topics, exigem mapeamento e verificação antes da inclusão.

## Evidências

| Fonte | Base | Candidatos | Sem correspondência | Revisão documental | Inelegíveis |
|---|---:|---:|---:|---:|---:|
| Crossref | 1.923 | 385 | 1.384 | 21 | 133 |
| Google News RSS | 100 | 25 | 75 | 0 | 0 |

410 de 2.023 publicações receberam ao menos uma sugestão (20,3% da base total). Houve 53 candidatas multitemáticas, 90 resumos disponíveis, 39 candidatas identificadas somente no resumo e nenhum registro com palavras-chave no suplemento. Os três temas com mais sugestões foram Inteligência Artificial (135), Inovação (124) e Estratégia Empresarial (117). Os totais por tema podem incluir a mesma publicação. Quatro temas tiveram zero sugestões. O corpus e as regras condicionam esses resultados.

Dois processamentos geraram arquivos idênticos. Passaram três testes do classificador e os 13 testes dos conectores. O avaliador recusou revisão em branco e recuperou métricas unitárias em ensaio sintético com referência igual às predições. A precisão e a revocação reais dependem da revisão humana.

## Revisão pela IM

A amostra contém até oito itens por combinação de fonte e estado automático, selecionados por ordenação de hash com semente fixa, com seis grupos presentes e 48 itens. Os grupos de sugestão e as previsões ficam ocultos na planilha. Para cada linha, usar o título e o link da fonte para decidir os temas centrais. Registrar os IDs separados por vírgula ou SEM_TEMA quando a publicação estiver fora do escopo, inclusive itens meramente editoriais. Em caso de informação insuficiente, descrever a dúvida em observacao e deixar o campo pendente até revisão. O avaliador exige uma decisão por item e pondera cada estrato pelo tamanho que possui na base. Com uma amostra pequena, tratar as estimativas globais como exploratórias e ampliar a revisão dirigida antes de estabelecer metas por tema.

| ID | Tema | Eixo |
|---|---|---|
| TOP-001 | Estratégia Empresarial | Estratégia e execução |
| TOP-002 | Planejamento Estratégico | Estratégia e execução |
| TOP-003 | Eficiência Operacional | Estratégia e execução |
| TOP-004 | Produtividade | Estratégia e execução |
| TOP-005 | Execução Estratégica | Estratégia e execução |
| TOP-006 | Gestão de Portfólio | Estratégia e execução |
| TOP-007 | Governança Corporativa | Governança e gestão |
| TOP-008 | Governança de Dados | Governança e gestão |
| TOP-009 | Gestão de Riscos | Governança e gestão |
| TOP-010 | Liderança | Governança e gestão |
| TOP-011 | Gestão de Processos | Governança e gestão |
| TOP-012 | Compliance | Governança e gestão |
| TOP-013 | Inteligência Artificial | Transformação organizacional e digital |
| TOP-014 | Transformação Digital | Transformação organizacional e digital |
| TOP-015 | Agentic AI | Transformação organizacional e digital |
| TOP-016 | Automação | Transformação organizacional e digital |
| TOP-017 | Inovação | Transformação organizacional e digital |
| TOP-018 | Gestão da Mudança | Transformação organizacional e digital |
| TOP-019 | Process Mining | Transformação organizacional e digital |

## Comparação de vocabulário antes da revisão humana

Em 04/12/2026, os 48 campos de revisão da amostra original estavam em branco. Foi realizado um experimento offline sobre as mesmas 2.023 publicações. A opção --experimental, adicionada ao comando acima com nova pasta de saída, acrescenta expressões para governança corporativa, portfólio de iniciativas e a sigla IA em maiúsculas. A correspondência distingue a sigla do verbo “ia”. O vocabulário de portfólio delimita o contexto de projetos e desenvolvimento de produtos. O perfil padrão reproduziu os três arquivos originais byte a byte.

| Verificação | v1 | v2 experimental |
|---|---:|---:|
| Publicações com sugestão | 410 | 418 |
| Crossref com sugestão | 385 | 385 |
| RSS com sugestão | 25 | 33 |
| Publicações multitemáticas | 53 | 54 |
| Temas com pelo menos uma sugestão | 15 | 16 |

Dez publicações tiveram mudança no conjunto de temas. Oito receberam a primeira sugestão. Os acréscimos foram seis associações a Inteligência Artificial, três a Governança Corporativa e uma a Gestão de Portfólio. Os ensaios cobriram também o verbo “ia”, portfólios financeiros e a ocorrência genérica de “governança”. Os seis testes do classificador e os 13 dos conectores passaram.

**Limite de interpretação.** Quatro dos dez registros alterados pertencem à amostra inicial, cujos títulos orientaram a investigação. A revisão original ainda pode estimar a qualidade da v1. Para decidir sobre a v2, usar também uma amostra independente dos casos usados para ajustar o vocabulário. Ganhos de cobertura não medem precisão. Os 58 registros históricos de limite temporal incerto merecem revisão separada de elegibilidade para indicadores e de pertinência temática. Os critérios de inclusão temporal não determinam o assunto de uma publicação.

## Ensaio pareado com lote separado, 04/12/2026

As duas versões da revisão e980373 foram aplicadas sem ajustes a uma coleta distinta. Crossref PUB-003 retornou 57 artigos na janela inclusiva de 01/07/2025 a 28/11/2025, imediatamente anterior à janela de desenvolvimento. A edição brasileira do Google News RSS retornou 100 itens para a consulta “gestão empresarial”. Cada provedor usou uma chamada. A escolha de outro termo e de um único periódico limita a generalização dos resultados.

O ensaio excluiu seis registros que coincidiam por ID ou título normalizado com a base anterior e uma repetição de título no lote novo. O critério de título usa Unicode NFKC, caixa e pontuação normalizadas; é uma proteção conservadora da amostragem e não altera o cadastro de publicações. Restaram 150 registros (51 artigos e 99 notícias). As v1 e v2 sugeriram temas para 53 e 56 publicações respectivamente. Os três conjuntos de temas divergentes vieram do RSS. Precisão e revocação dependem dos rótulos humanos.

Foram selecionados até quatro itens por estrato (fonte e concordância). Nos dois provedores o ensaio inclui concordância com sugestão e concordância sem sugestão. Todos os três casos de divergência foram incluídos. A planilha de 19 casos omite o estrato, as sugestões e os pesos. Para comparar as versões, uma única revisão alimenta ambas. O avaliador pondera pela proporção do estrato na população deduplicada deste ensaio. As métricas micro são exploratórias e não medem precisão de cada tema. A v1 mantém a avaliação separada com os 48 itens da edição anterior.

Após coletar as fontes, preparar a Silver via pilot.py e gerar as duas edições de classificação conforme as instruções acima. Preparar a amostra cega e, depois da revisão humana, avaliar:

```sh
python -B hub/classification/paired.py prepare --previous "$SILVER_DESENVOLVIMENTO" --silver "$SILVER_NOVA" --v1 "$EDICAO_V1" --v2 "$EDICAO_V2" --output "$PASTA_PAREADA"
python -B hub/classification/paired.py score "$PASTA_PAREADA/manifest.json" "$CSV_REVISADO"
```

O manifesto privado guarda as duas previsões por ID e os pesos. Apenas revisao.csv é entregue ao avaliador humano. Duas preparações produziram arquivos idênticos. Os testes controlados cobrem ponderação pareada, rótulos em branco e normalização de títulos. O próximo passo é completar a revisão cega antes de promover um vocabulário.
