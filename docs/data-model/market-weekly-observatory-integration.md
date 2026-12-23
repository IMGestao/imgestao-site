# Integração do universo de mercado e homologação

Data: 22/12/2026. PR #75, branch feature/observatorio-qualidade-dados. Base: aec275e2dbb38c44584a1fa659beccb4f661cc6c. Somente homologação.

## Evidências reutilizadas
- [Gold semanal](https://github.com/IMGestao/imgestao-site/actions/runs/50837814017): 14.203 registros, 7 partições, distribuição por 6 agências, 17 assuntos de primeiro nível IPTC e 19 incidências estratégicas candidatas. O total semanal é a soma das partições; não se afirma cobertura editorial integral nem unicidade entre edições.
- [Reconciliação residual](https://github.com/IMGestao/imgestao-site/actions/runs/50916322310): 18 notícias candidatas, 13.733 sem candidato, 452 em revisão e 0 com metadado insuficiente segundo esse contrato; 14.185 referências residuais reconciliadas, status publishable=false. Nenhum link desse objeto privado é exportado.
- Histórico de dez/2025–nov/2026 já versionado: 102.649 URLs observadas com crédito/domínio da AFP e 499 referências lexicais recuperadas. É cobertura parcial de uma agência, não uma segunda base definitiva. Sobreposição com a semana não reconciliada: não somar nem inferir total da união. Mantêm-se apenas os dados já publicados na branch e os filtros existentes.

## Critérios de aceite desta entrega
1. Universo semanal em primeiro lugar; as quatro distribuições marginais reconciliam 14.203. Seleção de uma dimensão por vez; nenhum cruzamento fabricado.
2. Drill-down agregado de agência, assunto, dia e situação estratégica, preservando o denominador. Outros registros ficam fora dos 19 temas e têm status e indisponibilidade de links explícitos.
3. Exibir cobertura histórica e referências já recuperadas no mesmo painel, com filtros de período, canal e tema, preservando o artigo editorial manual do Estadão fora do denominador.
4. Na página de temas, apresentar incidências acadêmicas e de mercado em colunas separadas; sem somar recortes temporais incompatíveis, sem ranking ou percentual combinado. Ordenação independente e detalhe por origem.
5. Validar contratos, regressão, lint, build e navegador em 390, 820 e 1440 px no preview do SHA correto. Não modificar main, credenciais, workflows ou comandos de coleta.

## Próximas etapas (não executadas por esta alteração)
- Reconciliar os identificadores das edições históricas e semanais em uma projeção canônica única, com cobertura por agência e período, antes de divulgar total global. Verificar primeiro os objetos disponíveis no R2; não ampliar consulta sem limite autorizado.
- Produzir uma projeção mínima aprovada de referências semanais (links/atribuição/data permitidos), com validação de direitos, segurança de URL, deduplicação e reconciliação por filtros; não exportar dados privados enquanto publishable=false.
- Evoluir classificação do assunto para níveis internos IPTC e validar a aderência aos 19 temas com amostra independente, mantendo indicadores candidatos explícitos.
- Homologar com o responsável; somente depois considerar integração e autorização explícita de produção.

## Segundo incremento — cruzamentos reais
A execução [50981061252](https://github.com/IMGestao/imgestao-site/actions/runs/50981061252) na PR #70 reconciliou 812 células sobre 14.203 URLs distintas, por dia, pertença a agência, assunto IPTC e situação de aderência. Arquivo agregado privado verificado SHA-256 cfbbee2dc58e7cc13192bfdf3046c6d32021be01a1c2f56372ac895f5bd14c93 (4.146 bytes compactados); 0 consultas BigQuery, 0 inferências. A projeção pública contém somente essas dimensões e contagens, não contém título, URL, identificador ou texto individual. Filtros conjuntos e tabelas agora refletem a interseção real; AP + Política = 1.562, AP + Política + 04/11/2026 + sem candidato = 499. O auditor do objeto anual confirmou os 102.649 registros e o grão mensal por escopo, sem chaves individuais para união. A publicação de referências semanais permanece não aprovada. Primeira versão (cd031216): CI e navegador aprovados; [homologação](https://github.com/IMGestao/imgestao-site/actions/runs/50980626972).

## Ajuste visual da aba Informações de mercado

Na PR #75, a partir de `48640f89`, os quatro filtros e a opção de limpar o recorte passam a anteceder diretamente o mapa e as barras. Saem o cabeçalho semanal, os três cartões de resumo, o total destacado da seleção, o parágrafo de instruções e a tabela por agência. O seletor continua oferecendo as seis agências. A mensagem de combinação vazia só aparece quando não há resultados.

O teste de navegador verifica a ordem dos blocos, a soma das sete linhas diárias após cada combinação de filtros e a correspondência dos 17 assuntos entre mapa e barras. O histórico anual e a visão acadêmica mantêm seus próprios indicadores.

## Filtros de exploração na visão de mercado

A partir da revisão `8d466efa` da PR #75, o painel de mercado adota a mesma grade e os mesmos controles de abertura e limpeza da visão acadêmica. O painel inicia aberto. Acima de 1.050 px, fica à esquerda dos gráficos. Em telas menores, aparece acima do mapa, com dois campos por linha em tablets e um por linha até 700 px. Recolher o painel preserva os quatro filtros. A ação “Limpar filtros” restaura a semana completa sem alterar a seleção histórica.

O teste de navegador verifica a posição em relação aos gráficos em 390, 820 e 1.440 px, o fechamento por clique e a reabertura por teclado com agência e assunto selecionados.

No seletor de agência, a opção “dpa (*Deutsche Presse-Agentur*)” mantém a chave `dpa` e as 3.634 notícias da edição semanal. O nome por extenso aparece em itálico nos navegadores com suporte a seletores personalizáveis. O teste seleciona a agência pelo nome completo e confere o mapa e a soma diária.

O filtro mantém “Todas” no início e ordena as agências pelo nome em português do Brasil, sem diferenciar acentos ou maiúsculas. A ordenação usa uma cópia da lista da edição. O teste de navegador verifica a sequência completa e a seleção inicial.

## Origem das publicações por continente

Na PR #75, a partir de 913a74a1, a visão semanal apresenta filtros laterais, mapa geográfico com legenda, assuntos IPTC e evolução diária. O mapa substitui as barras por assunto. A arte é a fornecida para o projeto, em JPEG para web. Os totais são controles HTML sobre a imagem. A legenda permite navegar por teclado e também selecionar as notícias sem localização. A região filtra os assuntos e as séries semanais. As contagens geográficas acompanham os quatro filtros laterais e mantêm as alternativas de região disponíveis. Ao escolher um assunto, seu cartão fica marcado e os demais assuntos permanecem disponíveis.

A [execução da PR #70](https://github.com/IMGestao/imgestao-site/actions/runs/51137268311) em f47e9acc reconciliou as 812 células com o cubo semanal e gravou a projeção privada V3 com SHA-256 `533f2eb1e83a6b318728f462e790e0dce6ef228cd3b2e3711ab900d432f5fae9`. A versão para exibição inclui apenas vetores de contagens e proveniência agregada, sem domínios individuais. A validação do build confere o vínculo com o cubo original, a quantidade de notícias por célula e por filtro, bem como a rejeição de dados incompletos. O teste de navegador verifica posição, seleção, limpeza e recortes combinados.

De 1 a 7 de novembro de 2026, 2.658 notícias usam o catálogo editorial verificado, 9.803 têm origem estimada pelos diretórios e 1.742 permanecem sem região. O domínio da URL, normalizado apenas para variações técnicas e www, identifica o veículo. Uma indicação regional única no diretório é provisória. Em caso de conflito entre diretórios ou de ausência de evidência, o grupo é XX. A geografia não usa a agência creditada, idioma, país do servidor, sufixo de domínio ou evento narrado. México está no Norte, Caribe na América Central, Indonésia na Ásia e Papua-Nova Guiné na Oceania. Para países transcontinentais a atribuição é nacional, com Rússia na Europa e Turquia na Ásia. A ilustração é esquemática. Os zeros representam ausência de atribuições no recorte.

Fontes de identificação dos domínios além do catálogo IM e dos expedientes listados em `hub/market/publisher_regions.json` na PR #70
- Wikidata (CC0) via QLever, sites oficiais P856 com país P17, país de origem P495 ou país da sede P159/P17. Foram utilizados dois grupos públicos de veículos e emissoras, sem transmissão de domínios privados.
- [Media Cloud Directory](https://www.mediacloud.org/media-cloud-directory), catálogo privado V3 de novembro de 2026.
- [Crosswire](https://crosswire.online/data/archive/outlets-2026-12-02.json), News outlet directory de 02/12/2026 e [ahmdjlt, Available World Outlets](https://huggingface.co/datasets/ahmdjlt/available_world_outlets/tree/44bc856f231d60dd600cecb8efe4e6d144cde9cc), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Indicadores de país agregados em regiões a partir das correspondências do catálogo.

## Consulta interativa por região (22/12/2026)

O pedido de exploração das notícias por continente inclui a exibição dos hiperlinks públicos no preview. A projeção mínima foi gerada na [execução 51205081050](https://github.com/IMGestao/imgestao-site/actions/runs/51205081050) reutilizando os sete objetos Silver, os resultados Gold, o cubo de 812 células e a mesma matriz de origem editorial. Não altera os objetos privados nem seu sinalizador de publicação; os títulos existentes e URLs públicas são os únicos metadados textuais divulgados nesta projeção de homologação. A categoria, agências, data e situação reutilizam o índice da célula publicada. Não há corpo, descrição, score, identidade privada ou credencial. URL com parâmetro desconhecido ou potencialmente sensível, endereço interno ou outra condição de segurança fica indisponível; o registro continua contabilizado.

Os nove arquivos por região, sob `public/observatorio/market/weekly-202611/`, contêm 14.203 referências, das quais 14.166 têm URL e título disponíveis. Os 37 restantes permanecem sem link. O manifesto contém a quantidade e SHA-256 de cada arquivo. A validação de build reconcilia todas as células, margens, unicidade dos links e os cruzamentos de filtro. Nenhuma consulta BigQuery, coleta jornalística ou inferência nova.

O quantificador no mapa e a legenda abrem um diálogo com o recorte da ilustração original, o total filtrado, lista ordenada por assunto IPTC, consulta por texto/categoria e páginas de até 60 itens com rolagem. Os hiperlinks abrem em nova aba e os filtros laterais valem para a lista. Ao fechar, a região permanece selecionada, podendo ser limpa no mapa. A lista de origem desconhecida é consultável sem inventar localização. Os totais e a classificação inicial continuam preliminares. O teste Playwright valida o diálogo, a conciliação, a abertura por quantificador, a paginação, busca, filtros, fechamento e dimensões em 390, 820 e 1440 px.

## Duas dimensões geográficas da notícia (22/12/2026)

Na edição semanal, o domínio `ewn.co.za` corresponde a um veículo sul-africano. A matéria AFP [sobre Dolly Parton](https://www.ewn.co.za/2026/11/06/dolly-partons-manager-drops-lawsuit-against-nephew-us-media) tem a etiqueta pública "United States of America (USA)" e descreve as ações em um tribunal de Nashville. A sede editorial é África do Sul. O foco geográfico da notícia é Estados Unidos.

O mapa padrão passa a indicar o foco geográfico. A origem editorial permanece como opção separada, preservando seu catálogo e indicadores. A rotina `hub/market/subject_geography.py` usa um vocabulário de países baseado no ISO 3166, traduções e aliases geográficos, inclusive alguns lugares relevantes. Atribuições são preliminares, obtidas pelo contexto do título/resumo existentes; não há uso de país do domínio, idioma ou sede da agência como substituto. Menções de atribuição à imprensa são desconsideradas. Múltiplas regiões e falta de evidência são explicitamente indeterminadas. Evidência confirmada por matéria tem precedência e o caso verificado da EWN é mantido para regressão e rastreabilidade. A rotina aceita localização estruturada de artigo validada, mas os objetos Silver desta semana contêm apenas título e resumo. Não foi feita coleta integral das páginas, nem extraído corpo de artigo ou solicitado BigQuery adicional.

A projeção `weekly-202611-subject` usa os mesmos 14.203 registros e células da edição, sem alterar os objetos Gold/Silver. São publicados os mesmos 14.166 links seguros, categorias e datas, os códigos de país quando identificados e o método de localização; os 37 links não seguros continuam indisponíveis e contabilizados. Não se somam as duas dimensões. Testes reconciliam os nove grupos e a posição da notícia de exemplo nos dois modos. A localização é foco provável, não uma coordenada nem uma validação factual universal.

### Refinamento linguístico

A amostragem da primeira projeção revelou homônimos ("gana" como verbo em espanhol, "reunión" como encontro, "Granada" como clube/cidade) e sufixos de SEO contendo o país do veículo. A revisão da automação exclui esses termos ambíguos, reconhece localidades adicionais como Liverpool e Tenerife, incorpora nomes indonésios e remove sufixos editoriais. O novo resultado foi reconciliado na [execução 51213915376](https://github.com/IMGestao/imgestao-site/actions/runs/51213915376): 6.567 notícias localizadas por contexto ou revisão, 1.240 com regiões divergentes e 6.396 com evidência insuficiente. Todas as 14.203 permanecem no universo. Os resultados contextuais continuam preliminares e não foram individualmente verificados.


### País principal em notícias com múltiplas regiões (23/12/2026)

A [execução 51241645901](https://github.com/IMGestao/imgestao-site/actions/runs/51241645901) reprocessou os registros existentes. A versão 2 da projeção de foco geográfico preserva as 12.963 atribuições anteriores fora do conjunto ambíguo e revisa as 1.240 publicações com múltiplas regiões. A precedência é evidência verificada, metadados estruturados validados, local explícito do fato, país do sujeito principal identificado no início da manchete (ou resumo corroborado) e refinamento contextual quando os sinais convergem. A notícia conta uma única vez. Países secundários aparecem como menções, sem contribuir à contagem de outros continentes. O método é heurístico multilíngue e não substitui análise semântica individual; indeterminações permanecem explícitas.

Dos 1.240 registros antes ambíguos, 635 receberam região (584 pelo sujeito principal, 35 pelo local do fato e 16 pelo contexto refinado); 605 continuam indeterminados. Com 6.396 sem evidência suficiente, a edição tem 7.202 localizações e 7.001 sem região atribuída. O universo de 14.203 registros, os 14.166 links autorizados e as 37 referências sem link permanecem reconciliados. A dimensão editorial permanece integralmente separada.

Testes de integração cobrem a importadora da Índia negociando GNL com EUA e Catar (Índia/Ásia, outros dois países como menções) e o apoio australiano ao combate a incêndios na Indonésia (Indonésia/Ásia, Austrália como menção). O caso Dolly Parton permanece nos Estados Unidos por evidência da publicação. Nenhuma nova coleta, consulta ao BigQuery ou alteração dos dados privados foi necessária.
