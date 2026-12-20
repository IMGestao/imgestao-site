# Coleta multiagência de mercado (piloto v1)

A extensão reutiliza o vocabulário AFP (19 temas, três eixos) e o workflow autenticado existente. Agências parametrizadas: AFP, Reuters, AP, EFE, Agência Brasil e dpa. Domínio próprio ou crédito de autoria explícito e exato; AP abreviado isolado é ambíguo e fica fora. Os domínios próprios podem incluir páginas institucionais; os créditos não representam cobertura integral.

Uma consulta lê somente um dia, 01/11/2026, e calcula por agência/canal e união consolidada por domínio normalizado (somente www) + URL original. Atribuição múltipla não multiplica a união, enquanto publicações em veículos diferentes permanecem distintas. O código oferece exclusivamente dry-run autenticado com limite de 5 GiB; não executa consulta de dados nem publica resultados. Consulta anual e ingestão incremental aguardam avaliação do custo e aceite técnico.

Geografia do veículo publicador não é geografia da agência, idioma, sufixo de domínio ou local do fato. Somente evidência editorial do catálogo de veículos qualifica país/região; demais ficam desconhecidos. A matriz por agência não autoriza inferência geográfica sobre o denominador global. Referências com títulos ausentes não devem receber chamadas inventadas.

Identidade institucional de AP: https://www.ap.org/About/; EFE: https://efe.com/quienes-somos/; dpa: https://www.dpa.com/en/about-dpa; Agência Brasil: https://agenciabrasil.ebc.com.br/sobre. Domínios são pontos iniciais de coleta, não cobertura editorial integral.
