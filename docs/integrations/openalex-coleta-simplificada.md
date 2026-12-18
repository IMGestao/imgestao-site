# Coleta OpenAlex simplificada por instituição

## Para que serve

Executa uma coleta OpenAlex para uma instituição do catálogo, em uma janela móvel de seis meses, com limites configuráveis. A coleta produz arquivos Bronze e Silver e um relatório resumido para conferência.

## Como executar

1. Abra **Actions** no repositório.
2. Selecione **Coleta controlada OpenAlex** e clique em **Run workflow**.
3. Escolha a branch `feature/observatorio-im-beta-01`.
4. Em **Tipo de execução**, escolha `single_institution`.
5. Informe o código da instituição, por exemplo `INST-001` para a FGV.
6. Selecione o tamanho da página e o máximo de chamadas. Para reproduzir a coleta da FGV, use 100 registros por página e 8 chamadas.
7. Inicie a execução e consulte o resumo do job.
8. Baixe o artefato `openalex-institutions-six-months-<run_id>`.

## O que é entregue

- Banco Bronze da instituição, com os registros recuperados e checkpoint.
- Banco Silver temporário, com os registros normalizados conforme o esquema do Hub.
- Relatório JSON da coleta, com instituição, período, chamadas, páginas, quantidade e status.
- Relatório JSON do processamento Silver, quando a coleta termina com status `complete`.

Cada página tem no máximo 100 registros. Se a consulta exceder o limite de chamadas configurado, o job informa coleta parcial e não apresenta os registros como uma base completa. A chave gratuita da OpenAlex é necessária para continuar a paginação após a primeira página.

## Limites desta versão

Os arquivos são disponibilizados como artefato temporário do GitHub Actions, com retenção de 14 dias. Esta execução não grava automaticamente os dados em um banco permanente nem atualiza o Observatório ou o IM Search. Para preservar os arquivos, baixe o artefato antes do vencimento. A coleta em lote das instituições habilitadas continua disponível no modo `collection`.

A janela é calculada automaticamente como seis meses até a data da execução. Os dados retornados são dados reais da OpenAlex; a coleta não cria resultados simulados.

## Segurança e ambiente

O workflow só executa na branch `feature/observatorio-im-beta-01`, usa o segredo `OPENALEX_API_KEY` do ambiente `openalex-collection` e envia os artefatos sem credenciais. A execução não publica nem altera o site em produção.

## Rastreamento

O identificador OpenAlex é a chave estável usada para reconhecer cada publicação. O relatório de cada execução deve ser preservado junto do artefato para relacionar a base ao período e aos parâmetros usados.
