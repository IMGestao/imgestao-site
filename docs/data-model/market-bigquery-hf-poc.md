# Piloto de aquisição e classificação de mercado (Issue #69)

Fluxo aprovado em 16/12/2026: GAL em BigQuery → normalização técnica de URLs por veículo → classificação → agregação por publicação/tema → Gold → R2 privado (#63) → painel (#65). O motor anterior #67 é legado de investigação editorial; o novo caminho usa `hub/market/observed_corpus.py`. GEMG é enriquecimento opcional, não gate de cobertura integral. Nenhuma troca de armazenamento ou publicação nesta etapa.

## BigQuery: primeiro teste (um dia)

- Crie ou selecione um projeto Google Cloud próprio sem faturamento habilitado (Sandbox), confirme a região da tabela pública e autorize acesso ao BigQuery. Não use credenciais de terceiros.
- Consulte o esquema documentado em https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/ e a tabela gdelt-bq.gdeltv2.gal. O campo date pode representar detecção, não publicação. O piloto não aceita esta data como evidência editorial.
- Em ambiente Python isolado, instale a biblioteca google-cloud-bigquery e autentique-se localmente usando gcloud auth application-default login. Não versione credenciais.
- Na raiz da branch, execute `python -m hub.market.bigquery_discovery --project ID_DO_PROJETO --output /tmp/gal-dry.json`. A consulta apenas estima os bytes. O teto inicial é 5 GiB.
- Somente após conferir a franquia restante do projeto e aprovar a estimativa: execute o mesmo comando com `--execute --output /tmp/gal-live.json` (substitua o argumento de saída). A execução real reaplica o teto e exporta apenas agregados diagnósticos. O resultado de zero URLs significa ausência no índice consultado, não ausência de publicações.
- Se o esquema ou teto impedir a execução, não repetir indefinidamente. Avaliar particionamento e ajustar consulta por revisão explícita. Não ampliar a janela antes do gate.

Docs: https://docs.cloud.google.com/bigquery/docs/sandbox e https://docs.cloud.google.com/bigquery/docs/best-practices-costs.

## Classificação: benchmark local

Candidato: MoritzLaurer/mDeBERTa-v3-base-mnli-xnli, revisão e81df37a43831f49262ce562447d2dc4ca6cd54a, licença MIT conforme model card; validar adequação e licenças de dependências. https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli

O modelo IPTC classla é candidato secundário: recomenda textos de pelo menos 75 palavras e rótulos gerais; não substituir a taxonomia IM de títulos.

Instale transformers, torch, sentencepiece e huggingface_hub em ambiente isolado; faça o download do snapshot fixo (somente pesos/modelo; nenhum conteúdo editorial enviado). O benchmark só funciona com o modelo já em cache, em modo offline. Prepare arquivo JSON local com uma lista de registros independentes, cada um com title, language, label (um dos três IDs da taxonomia #67 ou null para fora do escopo) e metadata_authorized: true somente quando autorizado. Use exemplos representativos, rótulos independentes e no máximo 150 registros por piloto. Não envie o arquivo ao GitHub. Execute `python -m hub.market.hf_benchmark --input /caminho/amostra.json --output /tmp/hf-benchmark.json --authorized-local-input`. Somente métricas agregadas são exportadas. Limiar 0,80 e margem 0,15 são hipóteses experimentais, não critérios calibrados de aceite. Compare com as regras #67 na mesma amostra, com precisão e recall por tema, idiomas e abstenções; títulos curtos e idiomas insuficientemente avaliados exigem cautela.

## Gates operacionais

1. Dia piloto, presença dos 15 veículos e custo comprovados.
2. Registrar por veículo as datas efetivamente consultadas, a proveniência, direitos aplicáveis e falhas. Usar data GAL explicitamente como data registrada no índice, não como publicação confirmada. Remover apenas repetição técnica de URL por veículo; preservar republicações em veículos diferentes. Não exigir censo editorial.
3. Validar classificador e taxonomia em amostra estratificada; sem aprovar por teste sintético.
4. Após aceite, ampliar ao mês, depois a 12 meses. Publicar recortes observados autorizados com cobertura e denominadores explícitos; zero observado não significa ausência de publicação, e falhas ficam nulas.
5. Automatizar com Actions usando Workload Identity Federation limitada ao repositório/branch e identidade mínima; nenhum token de longa duração. A autenticação e o agendamento real ainda não foram configurados. Usar limites de execução, cache e checkpoints. Não criar workflows autenticados antes de configurar o projeto e as permissões.
6. Reusar #63 para gravação Gold aprovada em R2 privado somente após autorização de migração. Preservar Dropbox e produção.

CI atual: testes sintéticos, nenhum download do modelo, nenhuma consulta externa e nenhum uso de credenciais.

## Evidência manual inicial (16/12/2026)

Projeto `im-knowledge-hub`, GAL particionado por `date` TIMESTAMP, consulta 01/11/2026 UTC: 99 registros, 94 pares veículo/URL literal, 5 redundâncias, 94 títulos e idiomas preenchidos; 7/15 domínios encontrados. Fonte: captura do console apresentada pelo proprietário. Não há métricas de bytes, duração ou cache do job. Não se trata de classificação real nem de cobertura do mês. Não publicar como edição mensal.


## Automação local da consulta (incremento F09)

Reutiliza exatamente a consulta diagnóstica da PoC e o catálogo de 15 veículos.
O lote pode planejar todos os dias de novembro/2026; o padrão continua sendo
somente 01/11. A data é a data do índice GAL, e não necessariamente publicação.
A soma dos totais diários não representa URLs únicas mensais: o mesmo par
veículo/URL pode reaparecer em dias diferentes. Não alimentar Gold/painel
com estes agregados.

No projeto im-knowledge-hub, com autenticação local ADC já configurada:

    python -m hub.market.bigquery_batch --project im-knowledge-hub --start 2026-11-01 --end 2026-11-30 --output /tmp/gal-plan.json

O comando faz apenas dry runs, sem execução de leitura faturável. Revise o
relatório, a franquia restante e o dia piloto antes de executar. Para repetir
somente o dia inicial sob limite cumulativo de 5 GiB:

    python -m hub.market.bigquery_batch --project im-knowledge-hub --execute --budget-gib 5 --ledger /tmp/gal-pilot.sqlite --output /tmp/gal-day1.json

Use diretório local persistente e privado em operação real (não /tmp volátil);
não versionar nem copiar o ledger ou relatórios para a pasta pública.
O ledger SQLite reserva o teto antes de cada consulta, registra bytes
faturados e reaproveita resultados concluídos. O limite cumulativo vale
para aquele ledger, não substitui a quota global do Google Cloud. Não criar
outro ledger para contornar o orçamento. Uma falha ambígua bloqueia novas
consultas até revisão manual do histórico de jobs; não apagar a reserva
sem reconciliar os bytes. Cada execução exige arquivo de relatório novo.
Zero observado não significa ausência de cobertura editorial.

Para um lote real de mais de um dia é necessário --month-pilot-approved
e orçamento explícito, somente após o aceite do teste diário e revisão
da franquia disponível. A opção não constitui autorização editorial.
O teto individual continua 5 GiB e o teto técnico do lote 150 GiB
(não é uma autorização de consumo). Não há agendamento nem execução
autenticada em CI: primeiro configurar IAM/WIF com identidade restrita,
validar a região, a quota e autorizar o job piloto. Não criar chaves
de serviço de longa duração nem habilitar faturamento.
