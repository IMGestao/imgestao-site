# Piloto de aquisição e classificação de mercado (Issue #69)

Fluxo candidato: GAL/GEMG em BigQuery → validação editorial → corpus canônico (#67) → classificador IM e benchmark Hugging Face → Gold → R2 privado (#63) → painel (#65). Nenhuma troca de armazenamento ou publicação nesta etapa.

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
2. Confirmar evidência de datas em GEMG/metadados dos editores, cobertura editorial, licenças e deduplicação canônica. Usar RSS/sitemaps autorizados para lacunas. Separar data de detecção e data publicada.
3. Validar classificador e taxonomia em amostra estratificada; sem aprovar por teste sintético.
4. Após aceite, ampliar ao mês, depois a 12 meses. Publicar apenas recortes aprovados; não representar lacunas como zero.
5. Automatizar com Actions usando Workload Identity Federation limitada ao repositório/branch e identidade mínima; nenhum token de longa duração. A autenticação e o agendamento real ainda não foram configurados. Usar limites de execução, cache e checkpoints. Não criar workflows autenticados antes de configurar o projeto e as permissões.
6. Reusar #63 para gravação Gold aprovada em R2 privado somente após autorização de migração. Preservar Dropbox e produção.

CI atual: testes sintéticos, nenhum download do modelo, nenhuma consulta externa e nenhum uso de credenciais.
