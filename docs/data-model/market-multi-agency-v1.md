# Coleta multiagência de mercado (piloto v1)

A extensão reutiliza o vocabulário AFP (19 temas, três eixos) e o workflow autenticado existente. Agências parametrizadas: AFP, Reuters, AP, EFE, Agência Brasil e dpa. Domínio próprio ou crédito de autoria explícito e exato; AP abreviado isolado é ambíguo e fica fora. Os domínios próprios podem incluir páginas institucionais; os créditos não representam cobertura integral.

Uma consulta lê somente um dia, 01/11/2026, e calcula por agência/canal e união consolidada por domínio normalizado (somente www) + URL original. Atribuição múltipla não multiplica a união, enquanto publicações em veículos diferentes permanecem distintas. O primeiro dry-run autenticado estimou 67.999.725 bytes. O piloto real posterior aplica limite independente de 128 MiB, auditoria mensal (900 GiB) e diária (48 GiB), R2 privado confirmado e job idempotente. A consulta anual permanece exclusivamente dry-run; ingestão incremental e publicação aguardam validação.

Geografia do veículo publicador não é geografia da agência, idioma, sufixo de domínio ou local do fato. Somente evidência editorial do catálogo de veículos qualifica país/região; demais ficam desconhecidos. A matriz por agência não autoriza inferência geográfica sobre o denominador global. Referências com títulos ausentes não devem receber chamadas inventadas.

Identidade institucional de AP: https://www.ap.org/About/; EFE: https://efe.com/quienes-somos/; dpa: https://www.dpa.com/en/about-dpa; Agência Brasil: https://agenciabrasil.ebc.com.br/sobre. Domínios são pontos iniciais de coleta, não cobertura editorial integral.

## Validação real de 01/11/2026 (20/12/2026)

- [Dry-run](https://github.com/IMGestao/imgestao-site/actions/runs/50687455545): 67.999.725 bytes estimados, seis agências, nenhum dado consultado.
- [Piloto privado](https://github.com/IMGestao/imgestao-site/actions/runs/50688231778): 67.999.874 bytes estimados, 68.157.440 bytes faturáveis (métrica BigQuery, não comprovante de cobrança monetária), limite 134.217.728; auditoria mensal prévia 91.230.306.304 bytes, diária zero. Por agência: AFP 174; Reuters 240; AP 480; EFE 217; Agência Brasil 58; dpa 330. União 1.499 URLs distintas e 241 domínios observados; 2 correspondências lexicais temáticas (1 Reuters + 1 dpa), ambas com URL, título e metadados válidos, nenhuma quarentena ou truncamento. Sem validação editorial/semântica individual.
- Projeção comprimida privada `gold/market/multi-agency/20261101-v1.json.gz`: 1.038 bytes, SHA-256 `8bce0d3328ac532d61cde9885540cb41e57e3ebf522b72a61bab0b8683b7dd8b`. Contém agregados e apenas duas referências candidatas; a matriz anual do Observatório não foi alterada. Nenhuma nova PR, nenhuma publicação de base privada.
- A estimativa anual usa o período dezembro/2025 a novembro/2026, uma leitura da tabela GAL e limite comparativo de 40 GiB. O modo anual não cria job de dados nem persiste lista de referências.


## Evolução aprovada: Market Topic Discovery com IPTC Media Topics

Escopo: piloto experimental de 180 publicações (30 por agência: AFP, Reuters, AP, EFE, Agência Brasil e dpa), reutilizando a mesma amostra de títulos e descrições. Não iniciar coleta anual nem substituir indicadores AFP. Recuperar manifesto e identificadores originais antes de executar; se indisponíveis, bloquear a comparação em vez de substituir silenciosamente a amostra.

- Taxonomia jornalística: IPTC Media Topics (https://iptc.org/standards/media-topics/), 17 categorias raiz. Fixar versão, identificadores oficiais e hierarquia; rótulos em português são projeção de interface. Uma categoria principal por publicação, ou abstenção explícita; categorias secundárias são incidências não exclusivas. Não usar áreas acadêmicas. Classificação estratégica IM (19 temas, três eixos) independente.
- Benchmark pareado: mDeBERTa e mmBERT, cada um com título e título + descrição. Validar licença, revisão imutável, arquitetura e cabeça NLI/classificação do checkpoint mmBERT antes de inferência; modelo base não é classificador zero-shot. Não enviar textos a serviços remotos. Reutilizar o benchmark offline existente, ampliando o contrato para 180 registros em incremento próprio; preservar testes e comportamento legado. Não confundir confiança com precisão. Usar referência humana independente para precisão, recall, F1, abstenção, mudanças de rótulo, tempo e memória.
- Identidade: publicação por veículo/URL; preservar republicações em veículos diferentes. País do veículo, não da agência nem do evento. Reconciliar 180 IDs distintos e 30 por agência ou reportar divergência; registrar cobertura de descrições e metadados ausentes sem inventar valores.
- Gold privado R2: manifesto com hash da amostra, versão da taxonomia/modelo, parâmetros, contagens por categoria, agência, idioma e referências autorizadas. Soma das categorias principais mais abstenções igual ao total de publicações únicas. Não persistir HTML ou textos integrais; não versionar descrições privadas.
- Interface na PR #75: Market Topic Discovery em Inteligência do Conhecimento > Mercado, recorte isolado do piloto, navegação hierárquica IPTC, filtros e URLs individuais. Exibir modelo, período, denominador e condição experimental; não exibir resultados inexistentes. Preservar visão acadêmica e Temas Estratégicos. Homologação somente; sem merge em main.
- Gates: recuperar amostra, validar checkpoint e taxonomia, executar testes e benchmark, reconciliar Gold e verificar leitura R2, validar build e preview. Sem nova PR. Estado deste registro: especificação aprovada, implementação e execução pendentes.

## Benchmark de modelos abertos na amostra multiagência

O comando `MARKET_OPEN_MODELS_180_V1` reutiliza o workflow `market-bigquery-wif.yml` na branch da PR #70. Para acionar uma nova execução, inclua o comando na mensagem de um commit que altere `.github/market-bigquery-wif-check.txt` e o mantenha como última linha do arquivo. O job recupera o resultado do inventário já existente e verifica o digest da amostra original de 180 notícias antes da inferência.

O mmBERT avalia as categorias jornalísticas e os temas IM como referência comparativa. O GLiClass multilíngue pontua os rótulos em conjunto. O Qwen3 Embedding seleciona três candidatos em cada taxonomia para o Qwen3 Reranker. Os 19 temas IM são avaliados em caráter experimental. A amostra continua exigindo rótulos independentes para medir precisão, recall e F1.

O relatório registra tempo, pico de memória, concordância com o mmBERT e cobertura da seleção dos três candidatos. A rotina grava apenas o agregado em `gold/market/benchmarks/open-models-180-v1/` no R2 privado e verifica a leitura após a gravação. A Gold semanal mantém seu versionamento e o relatório fica fora do painel.

[Primeira execução do GitHub Actions](https://github.com/IMGestao/imgestao-site/actions/runs/50943285124)
