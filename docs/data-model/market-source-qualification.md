# Qualificação dos candidatos de mercado (novembro/2026)

Objetivo: processar integralmente os 6.995 domínios e 41.970 pares
domínio/URL candidatos do snapshot mensal GAL, sem limite ou corte por
volume. A descoberta lexical não comprova pertinência semântica da notícia.
A qualificação de evidências não aprova fontes para o catálogo permanente.

## Procedimento

1. Verificar o manifesto e hashes do cutover privado do R2, recompor o total
   mensal, preservar todos os registros e separar recorrentes (>=2 semanas)
   de ocasionais. Não somar incidências multitemáticas como notícias únicas.
2. Consultar dados estruturados Wikidata (CC0) em grupos de tipos P31 com
   website oficial P856: jornal, jornal digital, site de notícias, agência,
   revista de notícias; empresas de consultoria e gestão; universidade e
   revista acadêmica. A consulta não inclui os domínios privados do catálogo.
   O QLever pode servir de réplica do mesmo Wikidata, não de segunda fonte
   independente. Registrar consulta, endpoint, quantidade e hash da resposta.
   Se um grupo falhar, declarar indisponível e não inferir ausência.
3. Cruzar nomes de host exatos, aceitando somente www como variante de
   comparação. Não consolidar domínios ou presumir país pelo TLD. P856 com
   caminho não comprova que todo o domínio é jornalístico. Registrar todos os
   QIDs correspondentes e a evidência, sem inferir identidade singular.
4. Priorizar bloqueio de consultorias de domínio exato com documentação
   institucional; preservar exclusões não jornalísticas anteriores.
   Subdomínios e sinais Wikidata de consultoria ficam bloqueados para
   revisão, sem alegar confirmação. Se fontes têm evidências conflitantes,
   manter em revisão.
5. Separar evidência documental direta das 15 fontes inicialmente auditadas
   e amostra do catálogo, evidência de diretório, sinais institucionais e
   sem evidência. Presença em diretório não equivale a independência ou
   confiabilidade editorial. A falta de correspondência não reprova um
   veículo. Frequência, aderência lexical e score são somente critérios
   de priorização; fontes ocasionais não são descartadas.
6. Reconciliar contagem de domínios e URLs em todas as categorias. Gravar
   exclusivamente no bucket privado im-knowledge-market, chave
   silver/market/market-qualification-202611-v1.json.gz, máximo 8 MiB
   compactados, create-only com leitura de confirmação SHA-256.
   Sem consultas BigQuery, coleta de artigos, publicação ou gravação na
   academia/Dropbox. Logs contêm somente números e marcadores técnicos.

## Gates posteriores

- Confirmar natureza editorial, proprietário e país com evidência documental.
- Verificar independência, política editorial e exclusão de conteúdo pago,
  páginas institucionais e consultorias concorrentes. A classificação de
  Wikidata não constitui rating de credibilidade.
- Validar aliases e evitar duplicação técnica dentro da mesma fonte, sem
  fundir publicações por evento entre veículos.
- Verificar direitos de uso dos metadados e exposição de agregados; direitos
  sobre artigos e conteúdo de terceiros não são presumidos por uso do índice.
- Avaliar amostra semântica dos 3 eixos/19 temas e histórico observado,
  explicitando lacunas e idiomas subdetectados. Ainda não há fonte aprovada
  ou ativa; resultado não é publicável.

Referências: dados GDELT https://www.gdeltproject.org/;
Wikidata https://www.wikidata.org/wiki/Wikidata:Licensing e
https://www.wikidata.org/wiki/Help:Data_access;
QLever https://www.wikidata.org/wiki/Wikidata:QLever.
Histórico de auditoria e diretrizes do responsável: #57, #70.

## Execução real V1 — 17/12/2026
[Run 50182963117](https://github.com/IMGestao/imgestao-site/actions/runs/50182963117), job 154760382535. 22 testes aprovados.
Diretório: 15.495 registros válidos de notícias, 683 consultorias e
49.146 acadêmicos, nos três grupos consultados. Não representam
quantidade de veículos únicos nem cobertura exaustiva do diretório.
Leitura autenticada do R2, 6.995 candidatos e 41.970 URLs reconciliados.

| Status | Domínios | URLs candidatas | Recorrentes |
|---|---:|---:|---:|
| blocked_consultancy_signal | 0 | 0 | 0 |
| conflicting_identity_review | 0 | 0 | 0 |
| editorial_direct_evidence | 13 | 354 | 12 |
| editorial_directory_evidence | 1447 | 9993 | 940 |
| excluded_verified_consultancy | 1 | 3 | 1 |
| excluded_verified_nonjournalism | 3 | 93 | 3 |
| institutional_or_path_signal | 110 | 465 | 50 |
| noneditorial_directory_signal | 16 | 52 | 7 |
| unresolved | 5405 | 31010 | 3083 |

Resultado privado verificado: 393.853 bytes, SHA-256
`e7f23cd24f7b53e955a1ec364e906d460446210a69da29c157ecd822cf461341`.
Sem fontes aprovadas ou ativadas. A base v1 permanece imutável.
