# Validação automática das agências candidatas

A automação verifica as 304 amostras do piloto de 14 agências antes de sua integração à visualização. A implementação está na PR #70, branch feature/market-bigquery-hf-poc, em hub/market/candidate_validation.py. O workflow existente .github/workflows/market-bigquery-wif.yml executa testes, confere a origem privada do piloto, valida as agências com no máximo duas execuções simultâneas e consolida o relatório.

A execução validada é https://github.com/IMGestao/imgestao-site/actions/runs/51436879276, commit 936442b9f0118037d2d5da0da5785e27f217ebf8. Os 16 testes passaram. Todos os jobs de agência e o job de consolidação concluíram com sucesso. O conjunto de origem foi verificado pelo SHA-256 0edbf15a6b23a7fe5b82264ace909c673dcb888b132f8f6102b0b8de852974b6, referente à execução 51247112389.

O resultado final contém 227 URLs tecnicamente aptas e 77 para revisão. As 304 associações correspondem a 304 URLs distintas. Nenhuma das 227 URLs aptas já estava na união anual das 921.100 URLs existentes. Os motivos de revisão podem se acumular na mesma amostra.

| Agência | Amostras | Tecnicamente aptas | Para revisão |
|---|---:|---:|---:|
| Xinhua | 30 | 8 | 22 |
| Kyodo News | 0 | 0 | 0 |
| Press Trust of India | 30 | 0 | 30 |
| Yonhap News Agency | 30 | 30 | 0 |
| Bernama | 2 | 2 | 0 |
| ANTARA | 30 | 30 | 0 |
| African Press Agency | 30 | 29 | 1 |
| News Agency of Nigeria | 30 | 20 | 10 |
| Ghana News Agency | 2 | 2 | 0 |
| Maghreb Arab Press | 0 | 0 | 0 |
| Australian Associated Press | 30 | 29 | 1 |
| PINA / PACNEWS | 30 | 18 | 12 |
| Caribbean Media Corporation | 30 | 29 | 1 |
| Prensa Latina | 30 | 30 | 0 |

Kyodo e MAP não tinham amostras na origem. PTI teve 30 amostras, com títulos não confirmados ou links que exigem revisão. Entre as demais pendências estão 30 datas fora de 2026, divergências de data, identidade de URL canônica, indisponibilidade de acesso e links inadequados para exibição. Esses resultados se referem à amostra coletada e não à qualidade geral de cada agência.

A validação automática confere URL segura, correspondência entre domínio e publicador, atribuição à agência por domínio ou crédito explícito e presença de título adequado à exibição. Padrões de endereço destinados a páginas de listagem são aplicados às listagens. Itens RSS e GAL com caminhos diferentes seguem a conferência do destino, título e demais metadados.

A consulta pública lê somente um prefixo de até 128 KiB por página. O título é comparado com metadados Open Graph, Twitter ou o título HTML. O método aceita equivalência normalizada, título contido na versão com sufixo do publicador ou similaridade de caracteres de pelo menos 0,85. Redirecionamentos e URLs canônicas divergentes ficam para revisão. Títulos modificados legitimamente e páginas dependentes de JavaScript podem precisar de revisão quando o prefixo disponível não comprovar a correspondência.

As datas de publicação e observação permanecem distintas. A data de publicação, quando existente e válida, determina a verificação do período de 2026. A observação é utilizada quando não há publicação explícita. Datas de publicação diferentes entre a amostra e a página de destino são sinalizadas.

A atribuição geográfica reutiliza subject_geography.classify_primary, usando o título da notícia. O local explícito do fato tem prioridade na resolução de múltiplas regiões e o país do primeiro sujeito explícito é utilizado quando aplicável. Os países secundários são preservados. A origem institucional da agência não preenche a localização da notícia. Das 227 URLs aptas, 87 tiveram região identificada e 140 ficaram em Localização não determinada. Localização indeterminada e classificação IPTC pendente não impedem o resultado técnico.

A automação respeita robots.txt, a taxa e o intervalo de coleta declarados. Fontes com intervalo superior ao orçamento ficam sinalizadas. Respostas HTTP de bloqueio interrompem novas tentativas ao mesmo domínio no lote. Destinos privados, URLs com credenciais e redirecionamentos fora do domínio permitido são rejeitados. São permitidas até 36 requisições e 5 MiB por agência. Não há autenticação nem consultas ao BigQuery.

As verificações por URL usam checkpoints privados diários, associados à origem, versão do validador, agência e registro. Uma repetição com o mesmo job já concluído reutiliza seu relatório. A execução final reutilizou os resultados não afetados pela correção da regra de caminhos RSS, com 16 novas requisições e 1.438.386 bytes públicos lidos. A versão final é 4953acf7b1e317de. Alterações futuras de critérios devem revisar a compatibilidade de LEGACY_VERSION, cuja reutilização está limitada ao lote imutável e aos resultados não afetados pela correção documentada.

Os relatórios individuais, as evidências e a seleção tecnicamente apta ficam no R2 privado em gold/market/agency-candidates/validation-v1/runs/51436879276/. O relatório completo é report.json.gz e o resumo é summary.json. Os arquivos passam por criação condicional e conferência de leitura. Somente o resumo agregado, sem títulos e URLs individuais, é publicado como artefato agency-candidate-validation-summary no GitHub Actions.

O acionamento usa o arquivo de controle .github/market-bigquery-wif-check.txt na mesma branch. A última linha e a mensagem do commit devem conter MARKET_CANDIDATE_VALIDATION_V1. Os jobs usam os nomes candidate-validation-preflight, candidate-validation e candidate-validation-report.

A classificação IPTC e a avaliação das condições de uso permanecem pendentes. A automação registra evidências de licença encontradas nos metadados, preserva source_activation=false e publishable=false do piloto e não concede aprovação de uso. A inclusão dos registros tecnicamente aptos na página constitui a etapa seguinte da integração, com identificação da cobertura piloto e datas efetivamente verificadas.
