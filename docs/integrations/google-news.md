# Google News RSS no Knowledge Hub

O conector de lote adapta a busca em App.tsx do IMGestao/im-search (commit 0ec3ac04b9039fb55b91cbc2e5af7d2a56e6cd5a). O catálogo seleciona termo, edição PT/BR ou EN/US e habilitação por ID. Cada chamada lê o snapshot corrente, sem cursor, garantia de cobertura histórica ou chamada por visitante.

Execute duas vezes sobre a mesma base privada, fora de public/ e dist/:

```sh
python -B hub/connectors/google_news.py --source NEWS-BR-GOV --database "$BASE_BRONZE"
```

O código encerra com 0 após confirmar o lote ou 2 em falha. O resumo JSON registra chamadas, novos, repetidos, descartados e itens sem data. O orçamento padrão é de duas tentativas com timeout de 20 segundos e tratamento de Retry-After. Cada transação grava o hash do feed, consulta, instante de coleta e associação entre execução e notícia. O cadastro consolidado guarda os metadados mais recentes. O link preservado pode ser um redirecionamento do Google.

A chave combina o prefixo gnews com SHA-256 do GUID. Na ausência do GUID, usa o token do caminho Google /rss/articles/ ou o link recebido. Mudanças de identificador no provedor e equivalências entre veículos exigem reconciliação posterior. A vista rss_latest ordena por data e hora de publicação UTC decrescente, ID para desempate e datas ausentes ao fim. O instante de coleta é independente. A tabela rss_seen permite recuperar os IDs novos de cada execução pelo campo is_new.

## Evidência de 04/12/2026

Duas consultas reais consecutivas para “governança”, na edição brasileira, retornaram 100 notícias cada, uma chamada por execução. A primeira inseriu 100, a segunda repetiu os mesmos 100 IDs. Nenhum descarte ou data ausente. A lista consolidada apresentou zero inversões cronológicas. O teste controlado adicional inclui novos registros em ordem embaralhada, reaparição dos anteriores, repetição interna e data inválida. O ensaio real demonstra estabilidade entre snapshots consecutivos, sem medir cobertura histórica.
