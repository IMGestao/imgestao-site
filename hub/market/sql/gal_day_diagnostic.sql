-- PoC de 01/11/2026: diagnóstico de presença no GAL, não cobertura editorial.
-- Cole no editor BigQuery, confira o esquema e os bytes estimados ANTES de clicar Executar.
-- Não execute se a estimativa exceder 5 GiB ou a franquia restante do Sandbox.
-- DATE(date) refere-se à data mista de publicação ou detecção do GAL.
WITH requested AS (
  SELECT source FROM UNNEST([
    'reuters.com','restofworld.org','technologyreview.com','arstechnica.com',
    'techcrunch.com','tecnoblog.net','agenciabrasil.ebc.com.br','canaltech.com.br',
    'sifted.eu','theregister.com','asia.nikkei.com','techinasia.com','techcabal.com',
    'disruptafrica.com','itnews.com.au'
  ]) AS source
),
candidates AS (
  SELECT LOWER(RTRIM(domain, '.')) AS host, url,
         NULLIF(TRIM(title), '') AS title, NULLIF(TRIM(lang), '') AS lang
  FROM `gdelt-bq.gdeltv2.gal`
  WHERE DATE(date) = DATE '2026-11-01' AND url IS NOT NULL AND TRIM(url) != ''
)
SELECT source AS domain,
       COUNT(c.url) AS indexed_rows,
       COUNT(DISTINCT c.url) AS distinct_literal_urls,
       COUNT(DISTINCT IF(c.title IS NOT NULL,c.url,NULL)) AS urls_with_title,
       COUNT(DISTINCT IF(c.lang IS NOT NULL,c.url,NULL)) AS urls_with_language
FROM requested
LEFT JOIN candidates c ON c.host = source OR ENDS_WITH(c.host,CONCAT('.',source))
GROUP BY source
ORDER BY source;
