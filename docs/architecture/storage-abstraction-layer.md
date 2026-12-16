# Camada de armazenamento do Observatório IM

A primeira entrega define o contrato de objetos pequenos e imutáveis para os jobs Python do Knowledge Hub. `put_new(chave, bytes)` cria um objeto e retorna um identificador opaco do provedor. Uma chave ocupada causa erro do provedor e a chamada nunca é repetida como escrita incondicional. `read(chave)` devolve os bytes completos. A conferência compara o SHA-256 dos bytes enviados e recebidos. As chaves relativas usam segmentos em ASCII minúsculo e caminhos separados por barra. Os identificadores dos provedores servem para rastrear a operação e a validação de integridade usa o conteúdo.

| Adaptador | Uso nesta etapa |
| --- | --- |
| Dropbox | O teste opcional da conta de mercado passa pelo adaptador depois da verificação de identidade e quota. Mantém o cliente, o caminho relativo do App Folder, o upload sem sobrescrita e a limpeza do próprio arquivo temporário pelo ID devolvido no upload. |
| Cloudflare R2 | Adaptador S3 com cliente e bucket explícitos e prefixo fixo `experiments/observatorio-im/`. `IfNoneMatch="*"` protege escritas concorrentes. Os testes usam respostas simuladas para escrita, colisão, leitura e conteúdo incorreto. |

A persistência acadêmica de pacotes grandes permanece no fluxo existente. A prova de conceito usa dados sintéticos. O contrato atual cobre criação e leitura em memória. Multipart, reconciliação após resposta ambígua, inventário, descarte e promoção de versões exigem desenho e testes próprios antes do uso com bases reais.

Para executar as verificações sem credenciais ou chamadas externas:

```shell
python -B -m unittest discover -s hub/storage -v
python -B hub/market/dropbox_market_validate.py --self-test
```

A etapa autenticada depende de R2 já autorizado e de um bucket privado de teste confirmado no painel oficial. Fornecer o cliente compatível com S3 por injeção com acesso limitado a esse bucket, executar apenas com objetos sintéticos e conferir hashes e consumo no ambiente de homologação. O adaptador experimental não cria clientes, buckets ou vínculos com Pages/Workers. O D1 fica postergado.

A integração deste PR deve considerar o workflow autenticado da PR #59, que executa o teste com provisionamento quando `hub/market/dropbox_market_validate.py` recebe um push em `feature/market-dropbox-isolation`. Os testes de regressão dessa entrega devem rodar na branch isolada.

Referência do provedor: [Escritas condicionais do Cloudflare R2](https://developers.cloudflare.com/r2/api/s3/conditional-operations/).
