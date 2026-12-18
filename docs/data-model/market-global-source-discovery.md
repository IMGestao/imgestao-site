# Global Market Source Discovery — piloto temático

Escopo de 17/12/2026: descoberta sem lista prévia de domínios, usando GAL.
A execução global anterior (run 49974635166) confirmou autenticação e 11.805
domínios, 291.012 pares domínio/URL literal distintos em 01/11/2026 UTC,
64 MiB faturáveis. Não equivale a censo editorial.

O módulo bigquery_source_discovery lê os termos PT existentes e complementos
exploratórios EN/ES, preserva os 19 IDs oficiais e os 3 eixos, e calcula
uniões distintas por domínio/URL para cada tema, eixo e qualquer tema.
Uma URL pode incidir em vários temas; não somar temas como publicações.
Não filtra os 15 veículos anteriores e não confunde domínio com veículo.
Não normaliza aliases nem parâmetros de URL nesta fase diagnóstica.
Termos genéricos geram falsos positivos e idiomas não contemplados são
subdetectados. Zero candidatos não prova ausência temática. GKG e
classificação semântica ficam para validação posterior.

Com ADC no projeto im-knowledge-hub e diretório privado, execute primeiro:

    python -m hub.market.bigquery_source_discovery --output /caminho/privado/gal-theme-dry.json

Dry run obrigatório; teto individual 5 GiB. Após conferir a franquia restante
e aprovar o orçamento em bytes (no máximo 5368709120), acrescente
--execute --approved-remaining-bytes LIMITE e use novo nome de arquivo.
Não habilitar faturamento, não repetir jobs ambíguos nem contornar o
ledger de orçamento vigente. Cada dia usa ID de job determinístico.
O relatório completo contém candidatos agregados, não títulos ou URLs.
Não publicar relatório nem enviar para Gold, Dropbox ou R2.
O ranking inicial ordena pelo volume candidato e, em empate, aderência;
não é score definitivo. Aderência = URLs candidatas / URLs distintas.

Próximos gates: validar consulta real e distribuição dos resultados, auditar
amostra por tema/idioma, agrupar aliases por veículo, observar dias amostrais
em janelas de 7 e 30 dias e histórico por fonte, revisar termos de uso,
natureza editorial e país. Só após aprovação integrar catálogo versionado.
Coleta semanal incremental e descoberta mensal são propostas.
Preservar publicações de diferentes veículos sobre o mesmo evento.
