# Revisão contextual de notícias

Execução na PR #70 e visualização na PR #75. O comando MARKET_SEMANTIC_REVIEW_V1 do controle existente aciona o job contextual-review em market-bigquery-wif.yml. Não consulta BigQuery, não coleta artigos e não executa inferência.

Reutiliza os sete Silver e Gold reconciliados de 1 a 7/11/2026, fixa hashes e verifica os títulos contra a projeção já pública. Inclui todos os candidatos elegíveis, estratos de agência, assunto e evidência, sondas das maiores pontuações fora dos candidatos e até dois registros por nova agência validada. Limite total de 140 casos. Exclusões são contabilizadas. A amostra é intencional, não representativa da população. Idioma ausente permanece ausente.

Congela desenvolvimento e holdout por hash de identidade antes de revisar. O primeiro pacote público mostra apenas títulos e links já autorizados no Observatório. Escores, descrições, identidades de origem e seleção detalhada ficam no R2 privado. Nenhum corpo de matéria é armazenado.

A revisão é assistida por IA, com decisão de aderência, assunto IPTC, temas, justificativa e trecho literal do título. Não equivale a padrão-ouro humano. Evidência ausente exige abstenção. Métricas são concordância na amostra escolhida, com falsos negativos e abstenções explícitos, separadas por desenvolvimento e holdout. Não são acurácia populacional.

Os indicadores existentes permanecem preservados. A adoção automática é bloqueada sem referência humana independente e sem validar os critérios existentes (precisão 90%, recall 80%, precisão das rejeições 90%). As decisões ficam versionadas, vinculadas ao SHA do pacote e persistidas de forma imutável com leitura de verificação no R2. Próxima política deve ser ajustada apenas no desenvolvimento; usar holdout novo se o anterior tiver sido usado para ajustar regras.
