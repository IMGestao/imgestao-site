# Fase 5 | Piloto de carga multifonte

O processo lê dois bancos Bronze da Fase 4 em modo somente leitura e grava uma janela Crossref e uma edição RSS na base Silver do modelo v1. Usa SQLite e a biblioteca padrão do Python. A verificação do contrato usa também o pacote de testes jsonschema.

## Operação

A partir da raiz do repositório, escolher uma pasta privada de estado fora do site e uma pasta privada para a saída. O comando de lote da Fase 4 gera as entradas. Reutilizar essas mesmas entradas para reprocessar offline.

```sh
python -B hub/connectors/batch.py --state-dir "$BRONZE" --max-calls 4
python -B hub/etl/pilot.py --crossref "$BRONZE/crossref-pub003-pilot.sqlite" --rss "$BRONZE/news-governanca.sqlite" --silver "$SILVER"
python -B hub/etl/check_pilot.py "$BRONZE/crossref-pub003-pilot.sqlite" "$BRONZE/news-governanca.sqlite"
```

O importador seleciona a última execução RSS por padrão. Para recuperar outra edição, indicar --rss-run N. Cada coleta nova preserva o XML em rss_snapshots na mesma transação que os IDs e seu hash. O importador verifica o SHA-256 e reconcilia o conjunto de IDs. Para bases legadas com apenas uma coleta, pode usar as linhas SQLite de origem; nesse caso o XML original não está disponível para verificar o hash. Um histórico legado com várias coletas e sem o XML da edição solicitada é recusado. O ensaio de corrupção requer a edição com XML preservado.

## Regras e rastreabilidade

- Crossref exige checkpoint completo, ao menos um registro no piloto, contagem reconciliada e hash válido em cada payload. ID canônico por DOI em minúsculas. Título com espaços normalizados e URL de resolução pelo DOI. Preserva precisão de ano, mês ou dia, periódico, editora, idioma informado, contagem de citações e ordem de autoria. Autores sem ORCID recebem chave local à publicação.
- RSS preserva o identificador gnews da Fase 4 e o endereço recebido do provedor. Título e veículo são normalizados. A data de publicação é convertida em dia UTC, precisão do contrato Silver. O horário original permanece na Bronze. A edição do feed não comprova o idioma individual de uma notícia.
- O modelo mantém a relação publicação → observação → execução → provedor. A observação contém o identificador externo, o instante de coleta, o localizador e o hash do registro Crossref ou do feed RSS. Reaplicar a mesma edição preserva IDs e observações. Uma edição distinta pode acrescentar observações às publicações conhecidas. A atualização de metadados prioriza a coleta mais recente.
- Uma transação inclui as duas cargas. Se uma origem falhar, os dados do lote inteiro são revertidos. O CLI retorna resumo JSON e código 2 em falha. O operador pode corrigir a origem e repetir o processo. Nenhum insumo Bronze ou banco Silver integra o commit.
- Artigos com DOI e notícias com ID RSS são identidades distintas. A eventual correspondência sem identificador comum requer regras e revisão. Afiliações, países, classificação e elegibilidade analítica permanecem fora deste recorte.

## Ensaio de 04/12/2026

Os bancos temporários da execução anterior estavam indisponíveis. Repetiu-se a coleta com o mesmo cadastro, periódico e janela histórica (PUB-003, 29/11 a 05/12/2025) e a mesma busca RSS (governança, edição Brasil). O ensaio Silver usou a edição RSS 2 com XML preservado.

| Verificação | Resultado observado |
|---|---|
| Primeira carga Silver | 2 artigos Crossref e 100 notícias, 102 publicações e 102 observações. |
| Reprocessamento offline | Zero inserções. Os 102 documentos e respectivas observações produziram o mesmo hash agregado. |
| Contrato e integridade | Todos os documentos passaram no JSON Schema v1. IDs distintos, ordem decrescente por data, integrity_check ok e nenhuma FK órfã. |
| Falha controlada | Uma cópia Bronze com hash de RSS alterado foi recusada depois de processar Crossref. Zero publicações, observações e execuções persistiram nesse destino. |
| Recuperação | Nova carga a partir das entradas íntegras reproduziu o hash anterior. |
| Regressão | Os 13 testes existentes dos conectores passaram. |

SHA-256 agregado dos documentos e da proveniência neste ensaio: 847fe40e0cf126f576c306a9c149c6d8f966ea596902b8c9e0ad46a0ddafdde2. O hash inclui instantes reais de coleta; uma nova consulta às fontes constitui outra edição.

F05 permanece em execução. A próxima ampliação é reconciliar a carga Silver com o histórico de 1.923 DOI e testar atualizações entre janelas sobrepostas, incluindo alterações de metadados e datas parciais. A recuperação acima valida a transação local; custódia durável e restauração remota da Bronze continuam pendentes em D03.

## Ampliação ao histórico v0.3.2 em 04/12/2026

A opção --history importa a exportação inventariada com SHA-256 e janela conhecidos. Ela verifica os bytes antes da leitura, mantém os marcadores originais de elegibilidade e situação temporal por observação e grava a posição no arquivo para auditoria. Nomes de autores do histórico são recuperados da lista textual e ficam vinculados à publicação. A política de atualização usa o instante de coleta. Uma versão mais recente pode corrigir título ou reduzir a precisão da data. Um mês permanece AAAA-MM. A trilha guarda a origem de cada versão.

O ensaio combinou os 1.923 DOI de dez periódicos do histórico, uma nova coleta anual dos 104 registros de PUB-003 (três chamadas, mesma janela) e a edição RSS com 100 notícias. Os 104 DOI estavam presentes no histórico. O resultado foi de 2.023 publicações e 2.127 observações. No histórico, 1.095 datas tinham precisão mensal, 828 tinham dia, 1.790 registros eram elegíveis pelos critérios documentais e 58 tinham situação temporal incerta.

Na interseção real, houve 12 diferenças no texto do título após uniformizar espaços, cinco diferenças na contagem de citações e zero diferenças de data. A comparação textual pode refletir formatação ou tratamento da exportação. Atribuir cada diferença a uma correção editorial exigiria revisão da fonte.

O reprocessamento inseriu zero publicações. Inverter a ordem de entrada do histórico e da janela recente produziu o mesmo SHA-256 dos documentos exportados e observações: 6f588a701050d67121dbdd395024ba2a0f1cd5cbe94d15db083d205814d439df. Os documentos passaram no JSON Schema e nas verificações de ordenação, chaves estrangeiras e integridade SQLite. Um ensaio separado com título alterado e data mensal em cópia de teste confirmou que a edição mais recente prevalece mesmo após reaplicar a antiga. A cópia de teste não entra nas contagens acima.

```sh
python -B hub/connectors/crossref.py --source PUB-003 --start 2025-11-29 --end 2026-11-28 --rows 50 --max-calls 5 --database "$JANELA_CROSSREF"
python -B hub/etl/pilot.py --history "$HISTORICO_JSON" --crossref "$JANELA_CROSSREF" --rss "$RSS_BRONZE" --silver "$SILVER"
python -B hub/etl/check_history.py "$HISTORICO_JSON" "$JANELA_CROSSREF" "$RSS_BRONZE"
```

O ensaio cobre deduplicação determinística por identificador e atualização entre janelas. A equivalência entre publicações de provedores distintos sem chave comum e a restauração de cópias remotas seguem pendentes. A base Silver está disponível para o piloto de classificação temática da F06.
