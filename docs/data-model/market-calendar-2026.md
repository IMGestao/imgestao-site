# Coleta multiagência de 2026

A coleta verificada cobre de 1º de janeiro a 22 de dezembro de 2026, por data de observação no índice GDELT GAL. Participam AFP, Reuters, Associated Press, EFE, Agência Brasil e dpa, usando domínio próprio e créditos explícitos conforme a política existente. O total representa cobertura observada nas fontes monitoradas.

A execução https://github.com/IMGestao/imgestao-site/actions/runs/51314745196, commit eee45cf33271070fb51be1db4d0a8bf17fce20e5, concluiu os oito meses pendentes e conferiu os quatro arquivos anteriores. A união passou de 395.073 para 921.100 URLs únicas, com acréscimo de 526.027. Os 921.508 registros mensais incluem URLs observadas em mais de um mês. O manifesto reconcilia essas repetições na união.

| Mês | Registros |
|---|---:|
| 2026-01 | 94.911 |
| 2026-02 | 92.819 |
| 2026-03 | 103.404 |
| 2026-04 | 104.066 |
| 2026-05 | 92.156 |
| 2026-06 | 65.826 |
| 2026-07 | 67.655 |
| 2026-08 | 65.357 |
| 2026-09 | 68.163 |
| 2026-10 | 62.931 |
| 2026-11 | 59.304 |
| 2026-12 | 44.916 |

Janeiro a novembro têm suas janelas mensais concluídas. Dezembro cobre até 22/12, com fim exclusivo em 23/12. Não há meses pendentes dentro desse corte. Os dias seguintes ainda precisam ser incorporados conforme ficarem disponíveis.

Os 12 objetos mensais no R2 privado foram verificados por leitura e SHA-256. Nenhuma URL foi rejeitada pelas regras desta coleta. Os registros contêm URL, host, título, vínculos de agência e primeira data observada no mês. O campo description fica vazio para compatibilidade com a estrutura existente. As descrições das edições anteriores permanecem nos arquivos de origem.

A execução reaproveitou janeiro a abril, sem consultar novamente esses períodos, e consumiu 23469228032 bytes faturados em novas consultas, aproximadamente 21.86 GiB. A auditoria confirmou zero bytes utilizados no início do novo período diário. Foram respeitados os limites existentes de 4 GiB por mês consultado, 40 GiB por execução, 48 GiB por dia e 900 GiB no mês.

Os dados ficam em silver/market/multi-agency/calendar-2026-v1/ no bucket privado existente. O manifesto desta execução é manifest-run-51314745196.json. Os três testes específicos de calendário e os controles de consulta e persistência passaram no job de coleta.

A implementação utiliza a PR #70 e a branch feature/market-bigquery-hf-poc. O workflow existente .github/workflows/market-bigquery-wif.yml é acionado por push do arquivo .github/market-bigquery-wif-check.txt. Para a coleta histórica, a última linha deve ser MARKET_CALENDAR_2026_V1. Os checkpoints são lidos antes de estimar e consultar meses ausentes. Identificadores determinísticos de jobs permitem recuperar consultas executadas antes de uma falha de persistência. Divergência de SQL ou de parâmetros bloqueia a recuperação.

A coleta pública complementar foi executada em https://github.com/IMGestao/imgestao-site/actions/runs/51315047629, commit 9b53acd9c98bb1dd60ad36cd874a8109e7b49417. Foram selecionados 10 metadados RSS da Agência Brasil, com um objeto novo e nove reconhecidos como existentes. Os 16 testes desse job passaram. O lote público GKG retornou zero URLs dos domínios selecionados. AFP, AP, EFE e dpa apresentaram erros de acesso nessa execução e Reuters retornou zero itens pelos caminhos disponíveis. Os relatórios privados mantêm o detalhamento por fonte.

Os metadados da coleta pública não devem ser somados diretamente às URLs históricas. A união entre métodos e edições deve ocorrer por URL, reunindo as revisões existentes. As categorias do publicador não substituem a classificação IPTC. Os dados novos aguardam classificação, validação e integração aos indicadores do Observatório. O total desta coleta ainda não é o total publicado na interface.

A origem dos dados corresponde ao índice GAL e não comprova produção editorial integral de cada agência. A validação de URL não assegura disponibilidade de cada página externa. A coleta histórica anterior está documentada pela execução https://github.com/IMGestao/imgestao-site/actions/runs/51223908342, que persistiu os primeiros quatro meses.
