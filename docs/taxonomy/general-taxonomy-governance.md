# Taxonomia geral — catálogo candidato 0.1.0

Fonte computacional: [hub/general-taxonomy.json](../../hub/general-taxonomy.json). Integra a frente de governança da PR #76 e qualidade da PR #75. IDs de área e assunto preservam os caminhos existentes do Market Topic Discovery. Três raízes e dez filhos; não representa todo o conhecimento. Versão candidata, sem aprovação semântica.

O classificador jornalístico consome o catálogo diretamente e mantém método lexical_v1, estados multidisciplinar e nao_classificado, contagem exclusiva e incidências sobrepostas. Taxa de classificação = registros únicos aceitos com ao menos uma área / registros únicos aceitos; zero denominador retorna null. Precisão semântica permanece null até avaliação independente. URLs inválidas são excluídas do denominador e reportadas separadamente. Não alterar identidade técnica nesta entrega.

Acadêmico: preservar IDs OpenAlex, tópicos e palavras-chave originais. Recuperar inventário e hierarquia da edição privada já existente; mapear por ID nativo e versão, com estados candidato, validado e não mapeado. Não inferir equivalência de coocorrência estratégica. Nenhum mapeamento acadêmico foi validado nesta versão. Não forçar cinco níveis onde faltam evidências.

Estratégico: preservar TOP-001 a TOP-019 e três eixos; classificação independente, não inferida automaticamente pela área geral. Não alterar dashboards nem publicar resultados candidatos.

Aceite v1.0.0: inventário acadêmico reconciliado, catálogo ampliado, mapeamentos validados por amostra independente, testes de integridade e compatibilidade, métricas por origem, documentação de versões e aprovação técnica. Novas categorias entram via PR com justificativa, impacto e histórico. Reprocessamento histórico somente quando necessário e autorizado. Sem nova coleta, consultas pagas ou persistência privada nesta entrega.

## Evolução 0.2.0
Nove categorias candidatas adicionais com vocabulário exclusivamente acadêmico. Diagnóstico lexical exploratório sobre os 100 temas nativos mais frequentes: 20 correspondências na versão 0.1.0 e 55 na 0.2.0, calculadas por reprodução da regra lexical; não é precisão nem cobertura de publicações. Inventário completo Parquet permanece privado e ainda não processado. Nenhuma alteração na classificação estratégica ou no vocabulário jornalístico. CI anterior: execução 50383125599; novos testes pendentes de confirmação.

## F10 — evidência de 20/12/2026
- Hierarquia nativa recuperada em [50676462148](https://github.com/IMGestao/imgestao-site/actions/runs/50676462148): 4 domínios, 26 fields, 250 subfields, 4.516 tópicos, 4.389/4.389 IDs observados reconciliados, 26 nomes alterados. Snapshot privado R2; manter rótulos históricos e atuais separados.
- Gold geral candidato anual: [50677269362](https://github.com/IMGestao/imgestao-site/actions/runs/50677269362), 592.803 obras únicas. Macroáreas exclusivas: 181.857 Biológicas, 161.737 Exatas, 90.489 Humanas; 152.121 multidisciplinares; 6.599 sem tópico nativo. Incidências sobrepostas: 293.205 Biológicas, 261.947 Exatas, 188.897 Humanas. Não somar incidências para obter obras únicas. Correspondência lexical à Taxonomia IM 0.2.0: 343.332 obras com ao menos uma categoria candidata, 519.347 incidências candidatas.
- Critério de macroárea: agregação candidata dos domínios nativos de todos os tópicos vinculados. Life Sciences e Health Sciences -> Biológicas; Social Sciences -> Humanas; Physical Sciences -> Exatas. A combinação não recupera a ordem/primary_topic da edição Silver preservada, não é equivalência semântica aprovada e não altera os 19 temas estratégicos. Zero classificações validadas, precisão semântica indeterminada. Gold privado contém Parquet por obra, associação macro e associação lexical, resumo reconciliado e manifesto SHA-256. 
