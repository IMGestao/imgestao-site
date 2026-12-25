# Geografia editorial das referências de mercado — edição AFP

O catálogo em `src/features/observatorio/publisher-geography.json` verifica 50 dos 53 domínios observados, abrangendo 496 de 499 referências (29 países ou territórios). Três URLs ficam sem país confirmado: não há atribuição automática por TLD, idioma, assunto, agência ou sede do controlador societário. WAPA é atribuído a Porto Rico pela origem editorial do veículo, não aos EUA pela sede de seu grupo. Regiões são agrupamentos geográficos do país/território verificado; México está na América do Norte e Porto Rico no Caribe.

Evidência por domínio: expediente, contato editorial, publicação institucional, registro governamental ou entidade reconhecida. Normalização só de www; demais subdomínios exigem validação individual. Não se replica a localização em cada referência: a interface junta o catálogo aos links, mantendo a projeção compacta. País e região dos 102.649 URLs observados não foram medidos; os filtros de origem e busca operam apenas sobre as referências individuais e não modificam os indicadores agregados. O catálogo não prova que a atribuição AFP ou a classificação semântica de cada notícia esteja validada.

Títulos são apresentados como hiperlinks para a URL original; sem título confirmado mostra-se "Abrir matéria (título não recuperado)". Nenhuma chamada é gerada a partir do caminho da URL. O enriquecimento usa somente metadados JSON-LD/Open Graph de páginas de artigo com identidade compatível, respeitando HTTPS, robots.txt, limites e acesso público. Sem conteúdo de artigo armazenado; sem nova consulta BigQuery. URLs originais, data, canal e temas permanecem inalterados. A edição anterior é preservada no R2.

## Evidências de homologação (20/12/2026)

- [Execução v3](https://github.com/IMGestao/imgestao-site/actions/runs/50687190686): 180 títulos adicionais (158 JSON-LD, 22 Open Graph), 225/499 com título.
- [Execução v4](https://github.com/IMGestao/imgestao-site/actions/runs/50687625889): 111 títulos adicionais mediante transporte HTTPS verificado, sem alteração das URLs HTTP originais. Total 336/499 com título; 163 ainda indisponíveis ou não confirmados. Os 45 títulos originais e as 499 referências foram preservados.
- R2 privado: `gold/market/afp/display-references-v4.json`, 144.004 bytes, SHA-256 `507d057d275251f545df969df2c2c0ed4fceca300bceeec1d30456b3caf462e1`; artefato de exibição validado por hash, identidade e reconciliação antes de atualização do site. Nenhum novo SQL BigQuery.
- Catálogo geográfico: 496/499 (99,40%), 29 países/territórios; três sem evidência suficiente, explicitamente desconhecidos. Os títulos disponíveis são 336/499 (67,33%).
