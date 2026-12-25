# Cobertura de editorias na edição AFP

Edição dez/2025–nov/2026. Auditoria das 499 referências em 20/12/2026. [Execução no GitHub Actions](https://github.com/IMGestao/imgestao-site/actions/runs/50711334562) e [implementação](https://github.com/IMGestao/imgestao-site/blob/a9d2bd4828109d76def6175d4d9e01d59a5216d4/hub/market/afp_section_audit.py).

A unidade é a URL da publicação. A cobertura observada é o número de referências com editoria explícita dividido pelo total do grupo. A detecção considera articleSection em JSON-LD de artigo e article:section em Open Graph vinculados à identidade da página. Os valores dos dois campos são preservados separadamente no R2 privado. O denominador inclui páginas indisponíveis. Domínios são agrupados pelo host, retirando apenas www. e a porta. Um domínio representa o site de publicação.

Sem campo observado significa página identificada como artigo, com final do cabeçalho HTML encontrado e sem campo reconhecido no trecho lido. Não verificada reúne impedimentos de acesso, identidade e leitura. O limite por página é 512 KiB. RSS, navegação visível, APIs, palavras-chave e inferências pelo endereço estão fora deste levantamento. Uma editoria observada não valida automaticamente aderência estratégica.

| Grupo | URLs | Editoria declarada | Sem campo observado | Não verificadas | Cobertura |
|---|---:|---:|---:|---:|---:|
| Total | 499 | 172 | 128 | 199 | 34,5% |
| Com título | 336 | 170 | 126 | 40 | 50,6% |
| Sem título | 163 | 2 | 2 | 159 | 1,2% |

## Por domínio publicador

| Domínio | URLs | Editoria declarada | Sem campo observado | Não verificadas | Cobertura |
|---|---:|---:|---:|---:|---:|
| em.com.br | 111 | 0 | 111 | 0 | 0,0% |
| digitaljournal.com | 51 | 0 | 0 | 51 | 0,0% |
| freemalaysiatoday.com | 50 | 50 | 0 | 0 | 100,0% |
| thehindu.com | 34 | 34 | 0 | 0 | 100,0% |
| journaldemontreal.com | 25 | 0 | 0 | 25 | 0,0% |
| notretemps.com | 25 | 0 | 0 | 25 | 0,0% |
| crhoy.com | 22 | 8 | 0 | 14 | 36,4% |
| manilatimes.net | 19 | 0 | 0 | 19 | 0,0% |
| deccanchronicle.com | 13 | 13 | 0 | 0 | 100,0% |
| japantoday.com | 12 | 0 | 0 | 12 | 0,0% |
| tvanouvelles.ca | 11 | 0 | 0 | 11 | 0,0% |
| lesaffaires.com | 9 | 0 | 0 | 9 | 0,0% |
| arabnews.com | 8 | 0 | 0 | 8 | 0,0% |
| arynews.tv | 8 | 8 | 0 | 0 | 100,0% |
| journaldequebec.com | 8 | 0 | 0 | 8 | 0,0% |
| eltiempo.com | 6 | 6 | 0 | 0 | 100,0% |
| ewn.co.za | 6 | 0 | 6 | 0 | 0,0% |
| jn.pt | 5 | 0 | 0 | 5 | 0,0% |
| ledevoir.com | 5 | 5 | 0 | 0 | 100,0% |
| newindianexpress.com | 5 | 5 | 0 | 0 | 100,0% |
| standardmedia.co.ke | 5 | 5 | 0 | 0 | 100,0% |
| thejournal.ie | 5 | 0 | 5 | 0 | 0,0% |
| abc.es | 4 | 4 | 0 | 0 | 100,0% |
| koreatimes.co.kr | 4 | 4 | 0 | 0 | 100,0% |
| theguardian.com | 4 | 4 | 0 | 0 | 100,0% |
| correiobraziliense.com.br | 3 | 3 | 0 | 0 | 100,0% |
| gulfnews.com | 3 | 3 | 0 | 0 | 100,0% |
| winnipegsun.com | 3 | 0 | 0 | 3 | 0,0% |
| breitbart.com | 2 | 2 | 0 | 0 | 100,0% |
| excelsior.com.mx | 2 | 2 | 0 | 0 | 100,0% |
| expansion.mx | 2 | 2 | 0 | 0 | 100,0% |
| jordantimes.com | 2 | 0 | 0 | 2 | 0,0% |
| koreaherald.com | 2 | 2 | 0 | 0 | 100,0% |
| kyivpost.com | 2 | 2 | 0 | 0 | 100,0% |
| launion.com.mx | 2 | 0 | 2 | 0 | 0,0% |
| odia.ig.com.br | 2 | 2 | 0 | 0 | 100,0% |
| timesofmalta.com | 2 | 2 | 0 | 0 | 100,0% |
| wapa.tv | 2 | 0 | 1 | 1 | 0,0% |
| bitlysdowssl-aws.com | 1 | 0 | 0 | 1 | 0,0% |
| challenges.fr | 1 | 0 | 0 | 1 | 0,0% |
| diariodepernambuco.com.br | 1 | 1 | 0 | 0 | 100,0% |
| gauchazh.clicrbs.com.br | 1 | 0 | 0 | 1 | 0,0% |
| geo.tv | 1 | 0 | 1 | 0 | 0,0% |
| koran-jakarta.com | 1 | 0 | 1 | 0 | 0,0% |
| la-croix.com | 1 | 1 | 0 | 0 | 100,0% |
| lavenir.net | 1 | 1 | 0 | 0 | 100,0% |
| lequotidien.lu | 1 | 1 | 0 | 0 | 100,0% |
| milenio.com | 1 | 0 | 0 | 1 | 0,0% |
| neoskosmos.com | 1 | 0 | 0 | 1 | 0,0% |
| opovo.com.br | 1 | 1 | 0 | 0 | 100,0% |
| sciencesetavenir.fr | 1 | 1 | 0 | 0 | 100,0% |
| the42.ie | 1 | 0 | 1 | 0 | 0,0% |
| thejakartapost.com | 1 | 0 | 0 | 1 | 0,0% |

## Evidências e impedimentos

| Motivo registrado | URLs |
|---|---:|
| `no_field_observed` | 128 |
| `both` | 118 |
| `robots_unavailable` | 104 |
| `http_403` | 58 |
| `opengraph` | 30 |
| `jsonld` | 24 |
| `crawl_delay_exceeds_budget` | 19 |
| `page_unverified_or_incomplete` | 12 |
| `http_301` | 2 |
| `http_429` | 2 |
| `identity_mismatch` | 2 |

A rotina reutiliza o verificador de URLs e as regras de robots do enriquecimento de títulos, preserva IDs e resultados categóricos em Silver, verifica a edição de entrada e reconcilia a cobertura das 499 referências. A análise não consulta BigQuery. Os indicadores públicos permanecem na versão anterior.
