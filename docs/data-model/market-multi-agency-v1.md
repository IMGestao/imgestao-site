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
