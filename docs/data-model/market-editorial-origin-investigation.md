# Investigação de origem editorial da edição semanal

A rotina `hub/market/publisher_origin_investigation.py` reutiliza os sete objetos Silver de 01 a 07/11/2026 no R2 privado, sem consultas ao BigQuery. O processamento foi incorporado ao workflow `market-bigquery-wif.yml` da PR #70 e acionado pelo arquivo de controle existente.

## Evidências da execução

- [Execução final](https://github.com/IMGestao/imgestao-site/actions/runs/51192480166) concluída com 10 testes aprovados.
- Base reconciliada de 14.203 notícias, sendo 2.658 com origem verificada, 9.803 estimadas por diretórios e 1.742 sem origem.
- As 1.742 notícias correspondem a 76 domínios. Nenhuma nova atribuição geográfica foi sustentada pela investigação automática.
- 1.715 notícias ficaram com origem desconhecida e 27 com acesso indisponível no resultado consolidado. Motivos por domínio podem se sobrepor.
- Foram observadas respostas 404, 403, 429, 503 e falhas de validação. A presença de uma resposta de erro não prova ausência de informação no veículo.
- Checkpoints e relatório são gravados no R2 privado sob `silver/market/editorial-origin/`, com verificação de leitura e SHA-256. Não há exportação de URLs individuais nos logs.

## Regras

A rotina reconstrói a localização anterior pelo catálogo verificado e pelos diretórios públicos existentes. Para domínios desconhecidos, examina páginas institucionais e de contato, dados estruturados de organizações jornalísticas e links institucionais descobertos na página inicial. O índice público de Wikidata é carregado antes de acessar credenciais privadas. Sufixo e idioma são indícios auxiliares, sem atribuição automática de país. Conflitos e evidências insuficientes permanecem sem localização.

O processamento respeita robots.txt e restringe destinos HTTPS, caminhos e redirecionamentos. Resultados institucionais novos são candidatos para revisão. A rotina preserva a edição original e não altera automaticamente os totais publicados.

## Operação

O comando de controle atual é `MARKET_EDITORIAL_ORIGIN_202611_V3`. Ele aciona o job existente na branch de mercado. A versão 3 reaproveita os checkpoints da versão 2. O comando é específico desta edição. A aplicação a novas semanas exige adaptar o contrato de entrada, a referência da edição e os limites de acesso. A publicação exige reconciliação e validação das evidências.
