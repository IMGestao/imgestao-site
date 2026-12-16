# Corpus jornalístico do Observatório IM

O piloto de novembro de 2026 usa uma notícia por grupo canônico dentro da edição. O motor em `hub/market/news_corpus.py` processa metadados autorizados em memória. A entrada usa o catálogo completo dos 15 veículos do piloto definido em #57, #58 e #64. Cada domínio e alias deve constar na lista verificada do respectivo veículo.

## Entrada de uma edição

| Dado | Verificação |
| --- | --- |
| Cobertura | Uma evidência de cobertura representativa e completa da janela para cada veículo e mês, com evidência de permissão de uso dos metadados. |
| Proveniência | Identificador do registro e fonte editorial. Estado editorial confirmado. Conteúdo patrocinado e fontes fora do catálogo ficam fora da edição. |
| Data de publicação | Data editorial confirmada em metadados do editor ou de um arquivo licenciado, com evidência registrada. A detecção no GDELT fica em campo próprio. |
| Classificação | Título quando permitido e etiquetas editoriais autorizadas. Taxonomias externas, como GKG, exigem mapeamento e validação antes do uso. |
| Equivalência | URL canônica declarada pelo editor e documentada, igualdade de conteúdo comprovada por material autorizado ou sindicação confirmada. A evidência pode ser uma referência privada ou um identificador verificável. |

Uma fonte-mês ainda sem cobertura ou direitos verificados bloqueia a montagem da edição, inclusive quando os demais veículos passaram. Uma edição vazia exige evidência de cobertura para todos os veículos. Os artefatos diagnósticos atuais da DOC API e do GKG registram observação de índice e arquivos, sem preencher os requisitos de publicação e direitos desta entrada.

## Regras da versão im-news-metadata-v1

- A URL usa esquema e domínio normalizados, porta padrão omitida e remoção de parâmetros de campanha conhecidos. Caminho, ordem dos parâmetros, valores, repetições, parâmetros desconhecidos e rotas de artigo no fragmento ficam preservados. Alias e URL canônica fornecida exigem evidência. [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986) · [Parâmetros de campanha](https://support.google.com/analytics/answer/10917952).
- O agrupamento une URLs canônicas iguais e equivalências documentadas. Reportagens independentes sobre o mesmo evento, mesmo com título parecido ou igual, continuam separadas. A saída conserva todas as observações, datas e a união dos veículos por ID canônico.
- O vocabulário reconhece sinais de inteligência artificial, cibersegurança e automação ou robótica em títulos e etiquetas editoriais. Uma correspondência no título pode sustentar um tema principal. Etiquetas isoladas e empate entre temas pedem revisão editorial. A confiança é uma categoria da regra e a validação da sua precisão depende de amostra real rotulada. Os temas secundários preservam outras correspondências sem multiplicar o total de notícias.
- O total de uma seleção de veículos corresponde à união dos IDs canônicos elegíveis. No detalhe por veículo, um ID pode ocorrer em mais de um veículo por sindicação. O número global vem da união dos IDs e a publicação de uma tabela de contagens por fonte requer preservar a união nos filtros do #65.
- A equipe deve validar a classificação com uma amostra rotulada manualmente de metadados de uso autorizado. A avaliação registra a amostra, os acertos e erros por tema, as divergências de classificação multilíngue e as abstenções. Os 15 testes deste motor exercitam dados sintéticos, incluindo nove títulos rotulados escritos para o teste. A validação de qualidade e a cobertura de novembro continuam em aberto.

A execução local usa `python -B -m unittest hub.market.test_news_corpus -v` e a mesma suíte roda na Action de regressão do Knowledge Hub.
