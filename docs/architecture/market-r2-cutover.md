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

## Evidencia da execucao real — 17/12/2026
Apos correcao do formato do Account ID, a segunda tentativa da execucao
[50173770032](https://github.com/IMGestao/imgestao-site/actions/runs/50173770032)
(job 154730077231) concluiu com sucesso. Dez testes automatizados passaram.
A autenticacao Dropbox mercado e a identidade da conta foram verificadas.
Os dois snapshots tiveram tamanho e SHA-256 conferidos antes da gravacao
e novamente apos leitura autenticada no R2. Manifesto gravado e relido.
Resultado: `MARKET_R2_CUTOVER_VERIFIED`, verified_objects=2,
data_bytes=1308132, manifest_verified=true, publishable=false.

| Objeto no bucket im-knowledge-market | Bytes | SHA-256 |
|---|---:|---|
| bronze/market/market-discovery-20261101-07-v2.json.gz | 452635 | 0c648568d9a2aa6065f5737bc3928f49893f488f5700c74555eee90e4186ee93 |
| silver/market/market-catalog-202611-v1.json.gz | 855497 | 853d48f6d19ca0f9686c683543cb8daab2855e195ce505a9050dadce47798781 |
| logs/market-cutover-20261217-v1.json | manifesto | leitura e integridade verificadas |

R2 mercado: destino de persistencia tecnicamente validado para os
snapshots auditados. A privacidade e a franquia foram atestadas pelo
responsavel via variavel, nao auditadas pela API S3. Originais Dropbox
mantidos. Sem alteracao da academia, main ou Pages. O gate de historico
continua exigindo nova verificacao de integridade na execucao futura,
catalogo aprovado e implementacao da coleta; nao equivale a historico
coletado ou catalogo permanente aprovado.
