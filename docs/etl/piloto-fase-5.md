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
