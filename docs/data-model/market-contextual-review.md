# Revisão contextual de notícias

Execução na PR #70 e visualização na PR #75. O comando MARKET_SEMANTIC_REVIEW_V1 do controle existente aciona o job contextual-review em market-bigquery-wif.yml. Não consulta BigQuery, não coleta artigos e não executa inferência.

Reutiliza os sete Silver e Gold reconciliados de 1 a 7/11/2026, fixa hashes e verifica os títulos contra a projeção já pública. Inclui todos os candidatos elegíveis, estratos de agência, assunto e evidência, sondas das maiores pontuações fora dos candidatos e até dois registros por nova agência validada. Limite total de 140 casos. Exclusões são contabilizadas. A amostra é intencional, não representativa da população. Idioma ausente permanece ausente.

Congela desenvolvimento e holdout por hash de identidade antes de revisar. O primeiro pacote público mostra apenas títulos e links já autorizados no Observatório. Escores, descrições, identidades de origem e seleção detalhada ficam no R2 privado. Nenhum corpo de matéria é armazenado.

A revisão é assistida por IA, com decisão de aderência, assunto IPTC, temas, justificativa e trecho literal do título. Não equivale a padrão-ouro humano. Evidência ausente exige abstenção. Métricas são concordância na amostra escolhida, com falsos negativos e abstenções explícitos, separadas por desenvolvimento e holdout. Não são acurácia populacional.

Os indicadores existentes permanecem preservados. A adoção automática é bloqueada sem referência humana independente e sem validar os critérios existentes (precisão 90%, recall 80%, precisão das rejeições 90%). As decisões ficam versionadas, vinculadas ao SHA do pacote e persistidas de forma imutável com leitura de verificação no R2. Próxima política deve ser ajustada apenas no desenvolvimento; usar holdout novo se o anterior tiver sido usado para ajustar regras.

## Primeira revisão assistida, 24/12/2026

Pacote congelado: SHA-256 7b4ae161246193650a9308928c8df331098ea437d655b48ac55b1ad4d220f84c. 116 notícias, sendo 94 da semana e 22 de 11 novas agências. Os 18 candidatos semanais estão incluídos. Foram excluídos da elegibilidade pública 36 não candidatos e um caso em revisão, preservados na base privada e na contagem de cobertura.

A revisão pelos títulos foi registrada antes da leitura das propostas por caso. Resultado assistido: 11 com algum tema identificado, 73 sem aderência estratégica identificada e 32 inconclusivos. Entre os 18 candidatos anteriores, quatro têm algum tema na revisão, nove não têm aderência identificada e cinco são inconclusivos. Apenas dois preservam exatamente os temas sugeridos. Esses resultados não representam validação humana nem estimativa de acurácia da base.

Exemplos de divergência: roteiros de conferência climática não demonstram planejamento estratégico empresarial; trajetória de jogador não demonstra produtividade; mudanças de nome de empresa não demonstram IA. Regras devem exigir contexto substantivo, sem associação automática por palavras, setor ou nome de empresa.

A separação reservada é por URL. O mesmo evento ou título pode ocorrer em ambas as partições, pois publicações em veículos distintos são preservadas. Essa limitação impede tratar a comparação como validação semântica independente. Os erros por tema e agência ajudam a priorizar a próxima revisão, não autorizam aprovação automática. Métricas separam abstenção da revisão, adiamento pelo modelo e rejeição explícita.

A camada privada de rótulos registra validação assistida preliminar e impede uso como classificação humana validada. A próxima fila seleciona até 120 registros fora da amostra inicial, equilibra agências e exclui títulos normalizados já revisados. Referência humana independente, recalibração, nova avaliação e aceitação permanecem etapas distintas. Nenhuma notícia é removida da cobertura geral por rejeição estratégica.

Execução reconciliada: https://github.com/IMGestao/imgestao-site/actions/runs/51685747381. Seis testes específicos aprovados. Próxima fila de 120 registros preparada e persistida no R2, sem rótulos atribuídos. Camada de decisões assistidas preservada com hash, sem aprovação para indicadores validados.
