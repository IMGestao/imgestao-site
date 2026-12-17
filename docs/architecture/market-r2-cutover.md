# R2 mercado — cutover antes da carga historica

Diretriz de 17/12/2026: migrar a frente de mercado antes da coleta
historica de noticias. Nao migrar academia, excluir Dropbox ou publicar.
O bucket experimental da #61 e credencial de 24h nao sao destino definitivo.

## Configuracao necessaria
No painel Cloudflare R2, criar (ou verificar) bucket Standard
im-knowledge-market, sem r2.dev ou dominio publico, conferir consumo
e franquia da conta. Criar token S3 Object Read & Write limitado a esse bucket.
No GitHub Actions, cadastrar secrets R2_MARKET_ACCOUNT_ID,
R2_MARKET_ACCESS_KEY_ID, R2_MARKET_SECRET_ACCESS_KEY. Nunca versionar
credenciais. Cadastrar variavel R2_MARKET_PRIVATE_CONFIRMED=yes apenas
apos verificar bucket privado e saldo. A variavel e uma atestacao do
responsavel, nao uma auditoria automatica da configuracao publica.

## Migracao de snapshots
Usar workflow Market - R2 cutover com push explicito no arquivo
.github/market-r2-cutover.txt da branch feature/market-bigquery-hf-poc.
Valida conta Dropbox mercado, tamanho e SHA-256 dos dois arquivos
auditados, copia com IfNoneMatch, aceita colisao somente com hash igual,
confere leitura e grava manifesto logs/market-cutover-20261217-v1.json.
Originais mantidos. Em erro ambiguo, rever execucao; novo push apenas
apos reconciliar estado. Nenhuma criacao de bucket ou delete pelo codigo.

## Gate para historico
Futuro coletor deve chamar assert_ready(build_store()) antes de consulta
historica real e persistir lotes no bucket R2, com chaves imutaveis e
manifestos. Nao usar Dropbox como fallback automatico. A implementacao
do coletor historico ainda e pendente; nao existe agendamento novo.
A aprovacao das fontes e do modelo semantico continua obrigatoria.
Os arquivos existentes sao agregados preliminares, nao noticias completas.
Nao habilitar faturamento extra nem alterar main, Pages ou academia.
