# Consolidacao do catalogo de mercado — novembro/2026

Escopo: descobrir todos os dominios observados no GAL, sem allowlist ou
limite de fontes, com os 398 pares termo/tema da versao 2 (seis idiomas).
Uma consulta de 01/11 a 30/11 UTC, deduplicacao literal por dominio/URL no
periodo inteiro. Nao somar as contagens semanais. Contar dias e semanas
de observacao; novembro cruza seis semanas de calendario (segunda-feira),
incluindo duas semanas parciais. Reindexacao pode inflar regularidade.
Os totais nao representam cobertura editorial integral.

Pontuacao parcial de 0 a 85: 35 aderencia lexical, 20 volume candidato
(logaritmo normalizado no percentil 90 do corpus), 20 regularidade
(semanas com candidatos / 6), 10 preenchimento de titulo. Os 15 pontos
historicos dependem de observacao longitudinal. Nao usar score como
criterio de exclusao ou comparar com outro mes sem calibracao.
Recorrente = pelo menos duas semanas com incidencias observadas;
ocasionais permanecem no catalogo. Nao presumir relevancia semantica.

O catalogo inclui todos os candidatos, status editorial, evidencias
pontuais, pendencias de direitos, pais, aliases, identificador de
veiculo e ativacao desabilitada. Sufixos institucionais sao apenas
sinais para revisao. Exclusoes explicitas sao restritas a hosts
verificados como nao jornalisticos; nao confundir imprensa publica
com portal governamental. A revisao inicial e limitada a sete hosts
observados no piloto diario. A lista permanente requer validacao
editorial, direitos de uso pertinentes, identidade do veiculo,
amostragem semantica e avaliacao de cobertura historica. Nao ativar
nenhuma fonte nem publicar numeros sem aceite.

O GDELT permite uso de seus datasets com atribuicao, ver
https://gdeltproject.org/about.html; isso nao autoriza automaticamente
republicacao de conteudo de terceiros. Somente agregados por host.
Atribuicao obrigatoria: Data from the GDELT Project (https://www.gdeltproject.org/).

Persistencia: validar conta exclusiva de mercado, verificar SHA-256
do snapshot semanal, reconciliar candidatos e salvar em Silver/Mercado
um snapshot compactado novo com todos os agregados mensais e candidatos.
Sem overwrite, compartilhamento ou gravacao na base academica.
Dry run, auditoria de jobs do projeto, teto de 5 GiB; auditoria
nao comprova saldo global da conta de faturamento. Nao habilitar billing.
Nenhuma alteracao em main, producao ou R2.
