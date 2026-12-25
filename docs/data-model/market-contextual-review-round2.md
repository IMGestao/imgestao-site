# Segunda rodada de revisão contextual

A PR #70 reutiliza o job contextual-review de market-bigquery-wif.yml e o comando MARKET_SEMANTIC_REVIEW_V1. O módulo contextual_review_round2.py recompõe a fila de 120 registros da primeira rodada e exige igualdade byte a byte com a fila imutável já persistida no R2. São 20 referências por agência semanal. Preserva publicações de veículos distintos; impede repetição de URL e de título normalizado idêntico. Variações do mesmo evento ou com sufixos editoriais podem permanecer, portanto não é um benchmark independente por evento.

A política experimental contextual-title-guards-v1 foi fixada no SHA-256 162bc1e78dc1df6e96ac4a1c24d7e00749b89852d182e2c274f238658cdacee6 antes da revisão dos novos títulos. Os exemplos de testes usam apenas requisitos e situações já identificados na primeira rodada. Não foram utilizados rótulos da segunda rodada para ajustar essa política.

Pacote da segunda rodada: a212bddefa5252338431370c6c9420b12a7de794fb1ce501a6c00c89b8c5396d. Títulos e links são conferidos contra metadados já publicados. A revisão assistida registra assunto IPTC, aderência aos temas, justificativa e trecho literal do título, sem consultar corpo de artigo. Idiomas ausentes não são inferidos a partir da agência. Propostas por caso permanecem separadas do pacote inicial de revisão.

A política utiliza âncoras de assunto e contexto organizacional explícito, exige evidência de IA além de nomes de empresas e mantém candidatos sem suporte explícito em revisão. Pode gerar novas candidaturas por evidência textual; os escores NLI originais são preservados e não equivalem a probabilidades recalibradas. O processamento de regras é determinístico, sem modelo novo, coleta ou BigQuery.

Resultado da revisão dos 120 títulos: 27 com algum tema identificado, 56 sem aderência identificada e 37 inconclusivos. A seleção procura possíveis omissões e não estima acurácia populacional. A comparação da política experimental usa exclusivamente os 120 novos casos. A consolidação da página contém 236 notícias e preserva a primeira rodada, com filtro de rodada e comparação por caso. Nenhum indicador da cobertura geral é alterado.

Resultados e rótulos são imutáveis, endereçados por hash e verificados por leitura no R2. A próxima fila exclui os 236 IDs revisados e seus títulos normalizados idênticos. A adoção nos indicadores segue bloqueada sem referência humana independente e avaliação dos critérios existentes; a revisão assistida não é padrão-ouro humano. A política não deve ser ajustada e novamente apresentada como independente nesta mesma amostra. Nova iteração exige avaliação reservada nova.

A publicação de metadados em homologação usa as PRs #70 e #75. O push do job realiza rebase sobre a branch de preview para preservar mudanças concorrentes sem force-push; conflitos interrompem a execução.

## Execução confirmada

https://github.com/IMGestao/imgestao-site/actions/runs/51697043278 concluiu a reconciliação com 11 testes específicos aprovados. A política experimental percorreu 14.166 referências com metadados públicos elegíveis e produziu 267 candidaturas no processamento em paralelo; essas 267 não foram semanticamente validadas como conjunto e não alteram indicadores.

Na amostra de 120 referências, a classificação anterior não havia sugerido candidatura automática. As regras fixadas sugeriram 12 associações, todas concordantes com a revisão assistida pelos títulos; outras 15 associações identificadas nessa revisão não foram sugeridas. A recuperação na amostra é 12/27, abaixo do alvo de 80%, e não representa recall populacional. Na partição reservada da segunda rodada, seis das 11 associações revisadas foram sugeridas. Acurácia populacional permanece indisponível.

A consolidação passou para 236 notícias: 38 com tema identificado na revisão assistida, 129 sem aderência estratégica identificada e 69 inconclusivas. A próxima fila de 120 registros foi preparada com 20 de cada agência semanal, sem repetir URLs ou títulos normalizados idênticos dos casos já revisados. Variações de manchetes e publicações do mesmo evento continuam possíveis e são preservadas como incidências por veículo.
