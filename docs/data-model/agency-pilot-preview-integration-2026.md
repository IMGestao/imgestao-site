# Integração das agências em cobertura piloto

A visão de homologação /observatorio/?dados=mercado&edicao=2026 reúne 921.327 URLs distintas. A base anual anterior tem 921.100 URLs e a integração acrescenta 227 referências tecnicamente aptas, provenientes de 11 novas agências. Os dados dos novos publicadores são identificados como cobertura piloto.

O catálogo da seleção contém 20 agências, com 17 opções que possuem dados. As 14 agências avaliadas aparecem no catálogo. Kyodo e MAP ficam desabilitadas com a indicação de ausência de amostras validadas. PTI fica desabilitada com a indicação de revisão pendente. As seis agências da base anual continuam disponíveis.

| Agência em cobertura piloto | URLs integradas |
|---|---:|
| Xinhua | 8 |
| Yonhap News Agency | 30 |
| Bernama | 2 |
| ANTARA | 30 |
| African Press Agency | 29 |
| News Agency of Nigeria | 20 |
| Ghana News Agency | 2 |
| Australian Associated Press | 29 |
| PINA / PACNEWS | 18 |
| Caribbean Media Corporation | 29 |
| Prensa Latina | 30 |

A origem da integração é o relatório privado gold/market/agency-candidates/validation-v1/runs/51436879276/report.json.gz e seu resumo. A projeção confere o hash de origem do piloto, o status técnico, ausência de pendências técnicas, segurança de título e link, identidade da agência e ausência de URLs repetidas. As 77 amostras para revisão permanecem fora desta integração.

A projeção anterior é conferida por hash de cada arquivo comprimido. As URLs existentes são reconciliadas com as novas referências antes da inclusão. Os agrupamentos por mês, agência e continente são atualizados e o build percorre todas as páginas para verificar a soma das contagens e a unicidade das URLs. Há 916.870 links disponíveis e 4.457 referências sem link exibível, preservadas nas contagens anteriores.

A localização geográfica usa as regras existentes e é comparada com o resultado da validação técnica. O local do fato tem prioridade quando explicitamente identificável. O país do primeiro sujeito explícito resolve casos de múltiplas regiões quando aplicável. Países secundários são preservados e a origem institucional da agência não preenche o local da notícia. A visão final tem 329.978 referências localizadas e 591.349 com localização não determinada.

Para as referências em piloto, a data de publicação é utilizada quando disponível e a data de observação nos demais casos. A lista identifica cada data como Publicada em ou Observada em. A base anual mantém a primeira data de observação no GAL. O período geral vai de 1º de janeiro a 23 de dezembro de 2026. As listas mensais são ordenadas por data após carregar as páginas de metadados.

A estrutura pública mantém compatibilidade com os arquivos anteriores de sete campos e admite um oitavo campo opcional de origem da data para as referências em piloto. O catálogo de agências pode conter de seis a trinta identificadores, preservando a posição das seis agências originais. As máscaras de vínculo e as verificações de contagem usam o tamanho real do catálogo.

A implementação reutiliza as PRs #70 e #75 e o workflow .github/workflows/market-bigquery-wif.yml. O comando MARKET_CANDIDATE_INTEGRATE_V1 no arquivo de controle e na mensagem do commit executa os testes, lê os dados existentes do R2 e estende os metadados da branch de homologação. Nenhuma nova coleta de artigos nem consulta BigQuery é necessária para esta projeção.

A execução https://github.com/IMGestao/imgestao-site/actions/runs/51457181717 passou nos nove testes de integração e regras geográficas, na validação de todos os metadados públicos, no lint e no build. Os testes incluem duplicidade, ampliação das máscaras de agência, impedimento de referências pendentes, opções sem dados e repetição idempotente da integração.

Os relatórios privados de validação mantêm seus estados originais. A integração corresponde à exibição mínima de títulos, links, datas e localização em homologação, autorizada para os registros tecnicamente aptos. A classificação IPTC e a avaliação das condições de uso permanecem pendentes. A identificação de cobertura piloto explicita que os novos publicadores têm uma amostra limitada e não cobertura anual integral.

A validação de navegação do preview cobre as opções habilitadas e indisponíveis, seleção de nova agência, totais após filtros, abertura do continente e de seus links, data de publicação ou observação e comportamento em 390, 820 e 1440 px. O resultado dessas verificações fica registrado no workflow Homologação do Observatório IM da PR #75.
