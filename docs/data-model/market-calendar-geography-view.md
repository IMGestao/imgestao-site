# Visão de notícias de mercado de 2026

A visão de homologação abre em /observatorio/?dados=mercado&edicao=2026. O acesso também aparece nos filtros da edição semanal como Explorar notícias de 2026. A página usa os mesmos componentes visuais do mapa de continentes e do continente isolado do Observatório.

O universo é de 921.100 URLs distintas das seis agências, observadas de 1º de janeiro a 22 de dezembro de 2026. As observações repetidas entre meses são reunidas por URL, com primeira data observada e união dos vínculos com agências. O filtro por mês usa essa primeira observação, de modo que cada URL ocupa apenas um mês na visão anual.

A localização usa o classificador existente subject_geography.classify_primary. Evidência específica revisada da matéria tem prioridade. Referências geográficas nos títulos são usadas como contexto. Para casos com múltiplas regiões, a regra prioriza o local explícito do fato e, quando esse local não é determinado de forma única, o país do primeiro sujeito explícito. Os países secundários ficam disponíveis na lista e não geram outra contagem. Os registros sem evidência suficiente ou com ambiguidade remanescente ficam em Localização não determinada.

Os novos arquivos anuais contêm título e URL, sem resumo. O foco geográfico é estimado somente pelo título disponível. A origem editorial, a sede da agência, o idioma e a URL não preenchem a localização do fato. A regra desta projeção é a mesma da edição semanal, aplicada aos campos efetivamente disponíveis.

| Região | URLs únicas |
|---|---:|
| América do Norte | 99.247 |
| América Central e Caribe | 4.734 |
| América do Sul | 27.283 |
| Europa | 89.034 |
| África | 9.575 |
| Ásia | 94.832 |
| Oceania | 5.133 |
| Antártida | 53 |
| Localização não determinada | 591.209 |

Foram localizadas 329.891 URLs. Das 591.209 restantes, 569.761 não tinham evidência suficiente e 21.448 permaneceram ambíguas. Os dados classificados por contexto somam 304.414, por evidência específica revisada 1, pelo local do fato na resolução de casos ambíguos 2.398, pelo sujeito principal 22.894 e por refinamento de contexto 184.

A página permite filtrar mês e agência. O mapa mantém as regiões visíveis para comparação. Selecionar uma região abre o continente isolado e a lista mensal de notícias. O leitor pode selecionar o mês da lista, pesquisar por título, veículo ou país e navegar por páginas de 50 registros. A busca se aplica ao mês selecionado e o contador da lista é reconciliado com o mesmo recorte de agência, mês e continente.

Os dados públicos são mínimos e não incluem descrições, texto integral, credenciais ou escores privados. Há 916.643 links disponíveis. Outras 4.457 referências entram nas contagens e aparecem sem link, conforme as regras já existentes de validação. Títulos ausentes ou que não passam no filtro de exibição não são inferidos a partir da URL.

Os 256 arquivos comprimidos são carregados somente ao abrir uma lista mensal. O manifesto contém as contagens por mês, conjunto de agências e região, além do SHA-256 de cada arquivo. O navegador confere o hash antes de descomprimir e valida a contagem da lista. A validação de build percorre todas as páginas, verifica hashes e concilia as células agregadas, datas, URLs e referências sem link. Publicações em múltiplas agências não duplicam o total geral.

A origem privada é silver/market/multi-agency/calendar-2026-v1/manifest-run-51314745196.json no R2. A execução https://github.com/IMGestao/imgestao-site/actions/runs/51318453536, commit 5bc4dd657f0fb35735ba7a3f160907b964b3fc1b na PR #70, gerou a projeção com os checkpoints existentes e sem consultas ao BigQuery. A execução https://github.com/IMGestao/imgestao-site/actions/runs/51319755721 validou os dados, lint e build e integrou os metadados à branch feature/observatorio-qualidade-dados da PR #75, em b7900acf84366d89236f4c8d95f66053b3c82c94.

A nova visão permanece em homologação. A classificação IPTC dos novos registros ainda está pendente. A edição semanal classificada pode ser acessada pelo link junto aos filtros. Os metadados da coleta RSS e sitemaps aguardam validação e reconciliação e não entram no total anual desta projeção.

A atribuição geográfica automática é preliminar. A grande quantidade de títulos sem evidência suficiente fica explícita no mapa. O período de dezembro termina em 22/12 e deverá ser complementado quando os dias seguintes estiverem disponíveis.
