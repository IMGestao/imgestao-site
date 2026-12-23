# Expansão da coleta multiagência de 2026

A rotina coleta a cobertura observada no GDELT GAL para AFP, Reuters, Associated Press, EFE, Agência Brasil e dpa. O período começa em 1 de janeiro de 2026 e termina no último dia UTC concluído, limitado a 31 de dezembro de 2026.

## Execução verificada

- PR #70, branch feature/market-bigquery-hf-poc.
- Implementação e execução em fd1a0351ee8ba9d20b8420494971cf3d7e538f3d.
- GitHub Actions https://github.com/IMGestao/imgestao-site/actions/runs/51223908342.
- Três testes específicos passaram, incluindo limites de datas, consulta particionada e integridade dos checkpoints.
- O R2 privado recebeu quatro arquivos mensais e o manifesto da execução, com verificação de leitura e hash.
- Janeiro teve 94.911 registros, fevereiro 92.819, março 103.404 e abril 104.066.
- A união dos quatro meses contém 395.073 URLs únicas, em 395.200 ocorrências mensais. URLs observadas em mais de um mês permanecem rastreáveis e são contadas uma vez na união.
- Nenhuma URL foi rejeitada pelas regras desta coleta.
- Maio a dezembro permanecem pendentes. A cobertura de dezembro, quando coletada, será parcial enquanto o ano estiver em curso.
- Os dados coletados aguardam classificação IPTC e integração aos indicadores do Observatório.

## Custos e persistência

A estimativa dos 12 meses até 22 de dezembro foi 36.649.844.571 bytes com título, URL, data e vínculo de agência. A descrição foi excluída desta expansão para reduzir a leitura, mantendo as descrições já existentes nas outras edições.

A execução consultou 13.188.988.928 bytes faturados. Havia 13.666.091.008 bytes disponíveis dentro do limite diário operacional de 48 GiB. O saldo restante não comporta outro mês inteiro. Os limites existentes de 40 GiB por execução, 48 GiB por dia e 900 GiB por mês permanecem aplicados.

Os arquivos ficam em silver/market/multi-agency/calendar-2026-v1/ no bucket privado existente. O manifesto desta execução é manifest-run-51223908342.json. Os registros contêm título, URL, host, data de primeira observação no mês e vínculos de agência. O campo description está vazio para compatibilidade com a estrutura existente.

## Retomada

A automação existente .github/workflows/market-bigquery-wif.yml é acionada por push do arquivo .github/market-bigquery-wif-check.txt na branch da PR #70. A última linha deve ser MARKET_CALENDAR_2026_V1. Um novo comentário no arquivo permite novo acionamento sem alterar o comando.

A rotina lê os checkpoints existentes antes de consultar o BigQuery. Identificadores determinísticos de jobs permitem recuperar consultas já executadas em caso de falha antes da persistência. Uma divergência de SQL ou de datas bloqueia a recuperação. Cada mês é gravado com criação condicional e leitura de conferência.

A próxima execução deve ocorrer após a renovação da cota diária do BigQuery em America/Los_Angeles. A rotina calcula novamente o saldo e só consulta meses que caibam nele. Nenhum agendamento adicional foi criado nesta entrega.

A classificação, consolidação e visualização deverão consumir a união por URL das edições existentes e dos novos arquivos mensais. Os 395.073 registros não devem ser somados diretamente aos totais semanais ou ao histórico AFP, pois há sobreposição.

## Limitações

O período se refere à observação no índice GAL. Os vínculos de agência seguem domínio próprio e créditos explícitos da política existente. A cobertura observada pode omitir republicações sem esses créditos. Regras de segurança de URL não asseguram disponibilidade de cada artigo externo.
