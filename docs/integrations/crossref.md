# Fase 4 | Adaptador de coleta Crossref

O comando de lote usa a biblioteca padrão do Python. Executá-lo fora do diretório público do site. O navegador e os componentes React continuam consumindo a camada de distribuição definida na Fase 2. O arquivo SQLite deste adaptador é uma área restrita de coleta (Bronze), independente do schema canônico da Fase 3.

## Contrato de integração

| Elemento | Contrato |
|---|---|
| Cadastro | Uma entrada por periódico em crossref-sources.json com id estável, nome, ISSNs e enabled. Somente a entrada indicada por --source é consultada. Uma instituição de afiliação e um periódico são entidades distintas. |
| Entrada | Fonte, janela inclusiva, modo, tamanho de página de 1 a 1.000, teto de chamadas por invocação e arquivo privado de destino. Histórico filtra por publicação, incremental por indexação, incluindo correções de obras antigas. |
| Transporte | HTTPS no endpoint público /works. Se configurado, CROSSREF_MAILTO identifica contato para o provedor. Não requer chave paga. Uma requisição por vez por execução, intervalo mínimo de 1,1 s e timeout de 30 s. |
| Saída por página | Lista de itens de origem, contagem esperada e cursor opaco. records guarda DOI normalizado, número da página, instante UTC, metadados em JSON canônico e hash SHA-256 desse JSON. O hash identifica a representação armazenada. |
| Checkpoint | progress guarda assinatura da consulta, páginas confirmadas, total esperado, próximo cursor e estado de conclusão. Metadados e avanço do cursor compartilham uma transação SQLite. Um arquivo representa apenas uma fonte, janela, modo e tamanho de página. |
| Conclusão | Exige página final curta e total reconciliado com DOI únicos. Orçamento esgotado retorna status partial e código 2. Falha de validação ou HTTP permanente retorna failed e código 2. Execução completa retorna 0. Reabrir uma execução completa faz zero chamadas. |
| Auditoria | O resumo JSON em stdout identifica fonte, janela, modo, estado e chamadas efetivas, incluindo retentativas. Persistir o resumo com a execução. Consumir somente lotes com finished=1. |
| Normalização | A extração preserva os campos originais, converte DOI para minúsculas e mantém precisão temporal de origem no JSON. Identificação de autores, instituições, classificação e carga na base compartilhada pertencem ao ETL da Fase 5. |

A configuração dos dez periódicos preserva os IDs e ISSNs da exportação histórica. A implementação reaproveita os critérios de paginação, reconciliação e tratamento de falhas do coletor PowerShell v0.3.2. O adaptador Python acrescenta checkpoint transacional e execução com orçamento. A verificação por página mantém a captura separada das heurísticas editoriais e da classificação. Consultar o [modelo de dados](../data-model/README.md) e o [inventário da PoC](../architecture/discovery-im.md).

## Operação em homologação

A partir da raiz do repositório, indicar um caminho privado e persistente em BASE_BRONZE. Manter esses arquivos fora do Git, de public/ e de dist/ porque os metadados de origem podem incluir resumos e dados ainda sujeitos à revisão. O operador deve assegurar permissões privadas também para arquivos e diretórios preexistentes.

```sh
python hub/connectors/crossref.py --source PUB-003 --start 2025-11-29 --end 2026-11-28 --rows 50 --max-calls 1 --database "$BASE_BRONZE"
python hub/connectors/crossref.py --source PUB-003 --start 2025-11-29 --end 2026-11-28 --rows 50 --max-calls 5 --database "$BASE_BRONZE"
python -B -m unittest discover -s hub/connectors -v
```

Repetir a mesma consulta a partir do arquivo preservado retoma a próxima página confirmada. Se o provedor expirar o cursor ou o total variar entre páginas, manter o arquivo parcial para diagnóstico e iniciar a mesma janela em outro arquivo. Para uma rotina incremental, reservar um arquivo por janela de indexação e avançar a marca temporal global somente após validar todos os lotes. Tratar sobreposição de janelas por DOI e observação na carga posterior. Uma falha de um periódico não modifica as bases dos demais. O operador deve limitar também o orçamento agregado ao executar vários periódicos.

Falhas temporárias HTTP 408, 429, 500, 502, 503 e 504 admitem até quatro tentativas dentro do teto de chamadas. Retry-After pode ser segundos ou data HTTP. Esperas acima de 120 s interrompem a execução para reagendamento. O coletor rejeita página cheia sem cursor, item sem DOI válido, DOI repetido ou divergência de contagem antes de concluir. Não ligar uma chamada de coleta a uma visita ao site. [Orientações operacionais da Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/).

## Evidências executadas em 04/12/2026

| Ensaio | Resultado observado |
|---|---|
| API real, PUB-003, 29/11/2025 a 05/12/2025 | Uma chamada, dois registros e conclusão em uma página. |
| API real, PUB-003, janela histórica de 29/11/2025 a 28/11/2026 | A primeira execução atingiu o orçamento de uma chamada após salvar a primeira página. A segunda realizou duas chamadas e concluiu três páginas. Os 104 DOI coincidiram integralmente com os 104 DOI de PUB-003 da exportação histórica. |
| Reabertura da mesma execução concluída | Três páginas confirmadas, zero chamadas adicionais. |
| API real, PUB-003, indexação em 28/11/2026 | Uma chamada, uma página final e 50 registros na janela de indexação. |
| Oito testes automatizados com transporte controlado | Aprovados. Cobrem retomada, repetição de DOI, atomicidade, mudança de total, separação de consultas, Retry-After, HTTP permanente e cursor ausente. |

O ensaio cobre um dos dez periódicos cadastrados. A conferência histórica mede correspondência de DOI naquele período. Produção de indicadores, contrato dos demais provedores e orquestração multifonte permanecem nas próximas entregas.
