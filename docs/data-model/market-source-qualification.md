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

## Execução real V2 — 17/12/2026
[Run 50183534198](https://github.com/IMGestao/imgestao-site/actions/runs/50183534198), job 154762389537, **32 testes aprovados**.
Releitura e verificação do snapshot V1, mais evidências de três fontes de
dados (Wikidata, Crosswire e Available World Outlets). A consulta de
subclasses P279+ para notícias e consultoria excedeu 30 segundos no
endpoint oficial, com sucesso na réplica QLever: 9.746 e 67 registros
válidos respectivamente. A réplica não é uma nova família de evidência.

- Crosswire (crosswire.online), [News outlet directory de 2/12/2026](https://crosswire.online/data/archive/outlets-2026-12-02.json), CC BY 4.0: 907 registros; 353 candidatos com correspondência de homepage.
- ahmdjlt, [Available World Outlets, revisão 44bc856f](https://huggingface.co/datasets/ahmdjlt/available_world_outlets/tree/44bc856f231d60dd600cecb8efe4e6d144cde9cc), CC BY 4.0: 832 registros; 276 candidatos com correspondência de homepage.
- Wikidata subclasses: 729 candidatos com correspondência jornalística de homepage.
- Nenhuma afirmação de confiabilidade ou neutralidade a partir desses diretórios;
  sem aproveitar inclinação política ou descrição de conteúdo. País e região
  são pistas a revisar, não metadados editoriais confirmados. Totais de
  correspondências podem se sobrepor.

| Status | Domínios | URLs candidatas | Recorrentes | Ocasionais |
|---|---:|---:|---:|---:|
| blocked_consultancy_signal | 0 | 0 | 0 | 0 |
| conflicting_identity_review | 0 | 0 | 0 | 0 |
| editorial_direct_evidence | 13 | 354 | 12 | 1 |
| editorial_directory_evidence | 1946 | 14945 | 1294 | 652 |
| excluded_verified_consultancy | 1 | 3 | 1 | 0 |
| excluded_verified_nonjournalism | 3 | 93 | 3 | 0 |
| institutional_or_path_signal | 97 | 456 | 43 | 54 |
| noneditorial_directory_signal | 16 | 52 | 7 | 9 |
| unresolved | 4919 | 26067 | 2736 | 2183 |

Incremento: 499 novos sinais editoriais, 1.959 com evidência editorial
preliminar (13 diretos e 1.946 de diretórios; 1.306 recorrentes e
653 ocasionais). 349 combinam pelo menos duas famílias de evidência;
não implica independência das fontes de dados. 449 têm pistas de país;
nenhum país novo foi confirmado automaticamente. 113 têm sinais
institucionais ou acadêmicos; 4 excluídos documentados; 4.919 sem
evidência suficiente. Os 6.995 domínios e 41.970 URLs foram reconciliados.
Não se trata de 41.970 notícias classificadas semanticamente.

Objeto privado `silver/market/market-qualification-202611-v2.json.gz`,
450.631 bytes, SHA-256
`06c2ddf98101dda16e17c38215bd5457eb134d14046a1d563707fd4dc535ea30`,
gravado e relido com hash idêntico. V1 preservado; sem novos jobs
BigQuery, conteúdo jornalístico ou alteração em produção. Nenhuma fonte
aprovada, ativa ou publicável. Próxima rodada: ampliar evidência de
identidade via diretório global Media Cloud, que requer chave API;
revisão editorial e de direitos com evidência documentada, país, aliases
e amostragem semântica. Sem teto de fontes, sem promoção automática.

## Preparacao V3 — Media Cloud Directory

O provedor opera um diretorio de fontes de noticias online, incluindo
portais internacionais, locais, publicacoes especializadas, blogs e
fontes potencialmente nao confiaveis. Correspondencia em seu diretorio
e evidencia de identidade, nao prova de confiabilidade. Consultar
https://www.mediacloud.org/documentation/source-guide. Os termos permitem
usos licitos sujeitos a restricoes, descrevem foco academico/jornalistico
e nao concedem direitos sobre conteudo de terceiros:
https://www.mediacloud.org/legal/media-cloud-terms-of-use.
Somente metadados minimos do diretorio e atribuição; sem artigos, notas
de usuarios, feeds, texto ou consultas de noticias. Verificar que a conta
possui franquia gratuita suficiente; nao contratar plano.

### Credencial institucional

Criar conta/entrar em https://search.mediacloud.org/, obter chave de API
no perfil e cadastrar no repositorio como secret `MEDIACLOUD_API_KEY`.
Nao salvar em codigo, logs ou mensagens. Manter as credenciais R2
existentes. O cliente oficial documenta autorizacao Token e metodo
source_list para `https://search.mediacloud.org/api/sources/sources/`,
plataforma online_news, offset/limit:
https://github.com/mediacloud/api-client/blob/main/mediacloud/api.py.

### Execucao controlada

Workflow Market - Media Cloud qualification V3 em branch
feature/market-bigquery-hf-poc; acionado exclusivamente por push explicito
em .github/market-qualification-v3.txt. Primeira linha `probe`: uma
pagina autenticada (limite solicitado 1000), schema, contagem, estimativa
de paginas e teto de requisicoes, sem escrita R2. Com resultado validado
e franquia confirmada, usar `collect` em novo push explicitamente autorizado
para ler todas as paginas com 31 segundos entre chamadas, teto tecnico
250 chamadas e limite por resposta; nao usar teto como corte do catalogo.
Se contagem mudar, houver erro 429, schema inesperado, duplicidade ou
paginacao incompleta, interromper sem gravar V3; nao repetir cegamente.
A API documenta quota padrao de 4000 chamadas/semana e alguns endpoints
de 2/minuto; quota real da conta precisa ser conferida
(https://www.mediacloud.org/documentation/faqs).
Nenhum candidato ou identificador privado e enviado ao Media Cloud:
exportacao geral filtrada apenas por plataforma, cruzada localmente.

Antes do fetch, verificar hashes da migracao e da V2, e ausencia da chave
V3. As etapas API e R2 recebem apenas suas credenciais respectivas.
Correspondencia por homepage raiz exata (permitindo variante www)
e sinal mais forte; dominios declarados isolados, caminhos e fontes
filhas sao sinais fracos, sem expandir para subdominios. Preservar
exclusoes de consultorias e evidencias conflitantes. Pais ISO alpha-3 e
uma pista documental, nao verificacao. Nenhuma promocao para fonte ativa.
Somente uma versao V3 privada se os 6995 dominios e 41970 incidencias
forem reconciliados: `silver/market/market-qualification-202611-v3.json.gz`,
create-only e hash verificado. V1 e V2 preservadas; sem BigQuery,
coleta historica, academia ou producao.

### Resultado do preflight V3

[Run 50194212630](https://github.com/IMGestao/imgestao-site/actions/runs/50194212630), job 154798953057, 17/12/2026 (hora de Sao Paulo).
46 testes automatizados passaram. Modo probe validado; etapa de API
interrompida antes da primeira chamada por `MEDIACLOUD_CREDENTIAL_MISSING`.
Aguardar cadastro do Repository Secret MEDIACLOUD_API_KEY pelo titular.
Reexecutar o probe e conferir contagem/estimativa e franquia antes de
autorizar o modo collect. Nenhuma escrita R2 nem alteração nos status
V2, academia, main ou Pages.

### Probe autenticado e adequacao do escopo

17/12/2026, SP; titular confirmou franquia de 10.000 hits/semana.
[Run 50194212630](https://github.com/IMGestao/imgestao-site/actions/runs/50194212630),
tentativa 2, job 154800475063: 46 testes e autenticacao OK. O endpoint
global informou 1.053.668 registros, retornou 1.000 na pagina e exigiria
ao menos 1.054 chamadas, acima do teto operacional de 250. Nao iniciar
exportacao integral do diretorio de mais de um milhao de registros.

O backend publico do Media Cloud, `SourcesViewSet` em
https://github.com/mediacloud/web-search/blob/main/mcweb/backend/sources/api.py,
documenta ordenacao por stories_per_week decrescente, nulos ao final.
O Source Guide define o campo como uma media das publicacoes ingeridas
pelo provedor, nao o total editorial. O modo active-probe verifica
ordenacao real e tamanho de pagina (solicitado 5.000). Se aprovado,
active-collect le o prefixo inteiro com stories_per_week > 0 ate a
primeira pagina de fronteira zero/nulo; verifica a ordem dentro e
entre paginas, count estavel, IDs unicos e paginacao, mantendo a
cadencia de 31 segundos. O resultado distingue diretorio completo
global de subconjunto ativo completo. Candidatos sem evidencia nesse
subconjunto nao sao excluidos nem recebem zero de publicacoes.
Nenhum teto de fontes permanentes, nenhuma mudanca do universo
origem de 6.995 candidatos. Se o servidor nao assegurar a ordem
ou o limite de chamadas for atingido, interromper sem escrever V3.

[Active probe 50195099694](https://github.com/IMGestao/imgestao-site/actions/runs/50195099694)
(job 154801965734): 50 testes passaram; retornados 5.000/5.000
registros com stories_per_week > 0, ordenacao decrescente confirmada
na pagina, sem fronteira observada. Contagem global permaneceu
1.053.668. Iniciada execucao controlada
[50195236102](https://github.com/IMGestao/imgestao-site/actions/runs/50195236102)
em modo active-collect, commit dfb81601ef09bc16d0d8f0f4025928d931758e08.
Preflight: integridade R2 V2 e destino V3 ainda ausente verificados.
Resultado final depende da coleta ate a fronteira e readback do novo
snapshot. Sem alteracao dos snapshots de origem.


### Revisao da paginacao e da unidade da quota

As execucoes [50195236102](https://github.com/IMGestao/imgestao-site/actions/runs/50195236102)
e [50195530366](https://github.com/IMGestao/imgestao-site/actions/runs/50195530366)
foram interrompidas na segunda pagina; diagnostico sanitizado confirmado:
`duplicate source id across pages`. A ordenacao global por atividade nao
possui desempate deterministico por ID. Nao houve escrita parcial V3.
Evitar novas tentativas da mesma paginacao.

Correcao da unidade de consumo: o backend publico
[Media Cloud Sources API](https://github.com/mediacloud/web-search/blob/main/mcweb/backend/sources/api.py)
define `DIRECTORY_HITS = 2` para chamadas do diretorio. Portanto a
quota confirmada de 10.000 hits/semana nao significa necessariamente
10.000 chamadas. O teto tecnico de 250 chamadas corresponderia a
500 hits (5% da quota, sem descontar chamadas anteriores ou outros
consumos da conta). Sem contrato pago; saldo atual nao verificado.

Alternativa: usar a lista oficial `geo_collections` e enumerar todas
as colecoes nacionais publicas nao vazias que constem no catalogo
de colecoes online_news, sem selecionar um top-N. Colecoes ausentes
e vazias sao contabilizadas. Buscar cada colecao em pagina unica
com limite de 5.000 registros; conferir total anunciado, IDs unicos
dentro de cada colecao e metadados de identidade consistentes entre
colecoes. IDs comuns entre colecoes sao deduplicados, preservando
as associacoes. Nao confundir cobertura das colecoes nacionais com
cobertura global do diretorio. Se o plano exigir mais de 250 chamadas
ou qualquer colecao exceder a pagina unica, abortar antes da coleta
das fontes, sem corte silencioso. Intervalo de 31 segundos entre
chamadas. Estimativa de consumo e contagens agregadas apenas nos logs.
Cruzamento local dos 6.995 candidatos; nao transmitir os dominios.
Fonte nao encontrada continua pendente, nao rejeitada.

Execucao [50196060787](https://github.com/IMGestao/imgestao-site/actions/runs/50196060787),
job 154805268503, iniciada em 17/12/2026 (SP), modo collection-collect.
Etapa de testes e modo validada. Resultado V3 depende da verificacao
do plano, reconciliacao integral do escopo definido e readback R2.
Nenhum dominio aprovado ou ativado, nem coleta historica lancada.
