"""Reusable observed coverage by agency, using the existing AFP thematic vocabulary.

One partition-bounded GAL query for all configured agencies; dry-run only.
Direct domains and explicit exact credits are disjoint per agency, not full coverage.
"""
import datetime as dt
import json
from hub.market import bigquery_source_discovery as daily
from hub.market.afp_annual_pilot import NAMES, query_spec as afp_spec

AGENCIES = (
    ("afp", "Agence France-Presse", ("afp.com",), ("afp","agence france-presse","agence france presse")),
    ("reuters", "Reuters", ("reuters.com",), ("reuters","thomson reuters")),
    ("ap", "Associated Press", ("apnews.com",), ("associated press","the associated press")),
    ("efe", "Agencia EFE", ("efe.com",), ("efe","agencia efe")),
    ("agencia_brasil", "Agência Brasil", ("agenciabrasil.ebc.com.br",), ("agência brasil","agencia brasil")),
    ("dpa", "Deutsche Presse-Agentur", ("dpa.com",), ("dpa","deutsche presse-agentur","deutsche presse agentur","german press agency")),
)
DAY = dt.date(2026,11,1)
CAP = 5 * 1024**3

def agency_scope(host, author, agency):
    """Reference policy for tests; no inference from agency to publishing geography."""
    host = (host or "").strip().lower().rstrip(".").removeprefix("www.")
    import unicodedata
    author = unicodedata.normalize("NFKC",author or "").strip().casefold()
    _,_,domains,aliases = agency
    if any(host == d or host.endswith("."+d) for d in domains):
        return "direct_domain"
    if host and author in aliases:
        return "explicit_credit"
    return None

def query_spec(include_links=False):
    _, patterns = afp_spec()  # same 19 strategic themes and 3 axes; no drift
    # Values are versioned constants, not query strings supplied by external callers.
    # BigQuery JSON-compatible quoted string literals are sufficient for these values.
    agencies = ",\n".join(
        "STRUCT("+json.dumps(a)+" AS agency, "+json.dumps(list(domains),ensure_ascii=False)+" AS domains, "+
        json.dumps(list(aliases),ensure_ascii=False)+" AS aliases)"
        for a,_,domains,aliases in AGENCIES)
    flags = ",\n".join(f"LOGICAL_OR(REGEXP_CONTAINS(title,@{k})) AS {k}" for k in patterns)
    union_flags = ",\n".join(f"LOGICAL_OR({k}) AS {k}" for k in patterns)
    counts = ",\n".join(f"COUNTIF({k}) AS {k}" for k in patterns)
    sql = f"""
WITH base AS (
 SELECT DATE(date) AS index_day,
        REGEXP_REPLACE(LOWER(RTRIM(TRIM(domain),'.')),r'^www[.]','') AS host,
        TRIM(url) AS url,
        NORMALIZE_AND_CASEFOLD(COALESCE(title,''),NFKC) AS title,
        NORMALIZE_AND_CASEFOLD(TRIM(COALESCE(author,'')),NFKC) AS author
 FROM `gdelt-bq.gdeltv2.gal`
 WHERE date >= TIMESTAMP(@start) AND date < TIMESTAMP(@end)
   AND url IS NOT NULL AND TRIM(url) != '' AND domain IS NOT NULL
), agencies AS (
 SELECT * FROM UNNEST([{agencies}])
), matched AS (
 SELECT base.*, agency,
        IF(EXISTS(SELECT 1 FROM UNNEST(domains) d WHERE host=d OR ENDS_WITH(host, CONCAT('.',d))),
           'direct_domain','explicit_credit') AS scope
 FROM base CROSS JOIN agencies
 WHERE host != ''
   AND (EXISTS(SELECT 1 FROM UNNEST(domains) d WHERE host=d OR ENDS_WITH(host, CONCAT('.',d)))
        OR author IN UNNEST(aliases))
), urls AS (
 SELECT agency, host, url, IF(LOGICAL_OR(scope='direct_domain'),'direct_domain','explicit_credit') AS scope,
        MIN(index_day) AS first_day, LOGICAL_OR(TRIM(title)!='') AS with_title,
        {flags}
 FROM matched GROUP BY agency,host,url
), unique_all AS (
 SELECT 'all' AS agency,'all' AS scope, host,url,MIN(first_day) AS first_day,
        LOGICAL_OR(with_title) AS with_title, {union_flags}
 FROM urls GROUP BY host,url
), combined AS (
 SELECT agency,scope,host,url,first_day,with_title,{",".join(patterns)} FROM urls
 UNION ALL
 SELECT agency,scope,host,url,first_day,with_title,{",".join(patterns)} FROM unique_all
)
SELECT agency,scope,DATE_TRUNC(first_day,MONTH) AS month,COUNT(*) AS distinct_urls,
       COUNT(DISTINCT host) AS observed_hosts,COUNTIF(with_title) AS with_title,{counts}
FROM combined GROUP BY agency,scope,month ORDER BY agency,scope,month
"""
    if include_links:
        sql=sql.replace('TRIM(url) AS url,','TRIM(url) AS url, TRIM(COALESCE(title,\'\')) AS raw_title,')
        sql=sql.replace('MIN(index_day) AS first_day, LOGICAL_OR(TRIM(title)', 'MIN(index_day) AS first_day, ARRAY_AGG(NULLIF(raw_title,\'\') IGNORE NULLS ORDER BY REGEXP_CONTAINS(title,@any_topic) DESC,index_day,raw_title LIMIT 1)[SAFE_OFFSET(0)] AS headline, LOGICAL_OR(TRIM(title)')
        sql=sql.replace('MIN(first_day) AS first_day,','MIN(first_day) AS first_day, CAST(NULL AS STRING) AS headline,')
        sql=sql.replace('host,url,first_day,with_title,','host,url,first_day,headline,with_title,')
        topic_values=','.join(f"IF({k},'TOP-{i:03d}',NULL)" for i,k in enumerate(NAMES,1))
        links=f"ARRAY_AGG(IF(any_topic AND agency!='all',STRUCT(host AS publisher,url,CAST(first_day AS STRING) AS observed_at,headline AS title,ARRAY(SELECT v FROM UNNEST([{topic_values}]) v WHERE v IS NOT NULL) AS topics),NULL) IGNORE NULLS ORDER BY host,url LIMIT 2000) AS links"
        sql=sql.replace('FROM combined GROUP BY',', '+links+'\nFROM combined GROUP BY')
    return sql, patterns

def dry_run(client, bq, start=DAY, end=DAY+dt.timedelta(days=1)):
    if type(start) != dt.date or type(end) != dt.date or end-start != dt.timedelta(days=1):
        raise ValueError("only exactly one day is permitted in this pilot")
    sql,patterns=query_spec()
    params=[bq.ScalarQueryParameter("start","DATE",start),bq.ScalarQueryParameter("end","DATE",end)]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    estimate=client.query(sql,location="US",job_config=bq.QueryJobConfig(
        dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    if type(estimate) is not int or not 0<=estimate<=CAP:
        raise RuntimeError("one-day estimate exceeds pilot cap")
    return {"status":"dry_run_only","date":str(start),"agencies":[a[0] for a in AGENCIES],
            "estimated_bytes":estimate,"cap_bytes":CAP,"live_queries":0,
            "geography":"publisher_editorial_origin_verified_only", "consolidated_dedup":"host+url"}

def annual_dry_run(client,bq):
    # Same edition as AFP; estimate only, not a live query.
    start,end=dt.date(2025,12,1),dt.date(2026,12,1)
    sql,patterns=query_spec(include_links=True)
    params=[bq.ScalarQueryParameter("start","DATE",start),bq.ScalarQueryParameter("end","DATE",end)]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    estimate=client.query(sql,location="US",job_config=bq.QueryJobConfig(
        dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    limit=40*1024**3
    if type(estimate) is not int or estimate<0:raise RuntimeError("invalid estimate")
    return {"status":"dry_run_only","start":str(start),"end_exclusive":str(end),
            "estimated_bytes":estimate,"cap_bytes":limit,"within_cap":estimate<=limit,
            "live_queries":0}

def quarterly_dry_run(client, bq):
    """Estimate each independent calendar quarter using the six-agency scope."""
    sql, patterns = query_spec()
    dates = [dt.date(year, month, 1) for year in range(2024, 2027)
             for month in (1, 4, 7, 10)]
    boundaries = dates + [dt.date(2026, 12, 22)]
    results = []
    for start, end in zip(boundaries, boundaries[1:]):
        params = [bq.ScalarQueryParameter("start", "DATE", start),
                  bq.ScalarQueryParameter("end", "DATE", end)]
        params.extend(bq.ScalarQueryParameter(key, "STRING", value)
                      for key, value in patterns.items())
        job = client.query(sql, location="US", job_config=bq.QueryJobConfig(
            dry_run=True, use_query_cache=False, query_parameters=params))
        estimate = job.total_bytes_processed
        if type(estimate) is not int or estimate < 0:
            raise RuntimeError("invalid quarterly estimate")
        results.append({"quarter": f"{start.year}-Q{(start.month - 1) // 3 + 1}",
                        "start": str(start), "end_exclusive": str(end),
                        "estimated_bytes": estimate})
    return {"agencies": [agency[0] for agency in AGENCIES], "quarters": results,
            "estimated_bytes": sum(row["estimated_bytes"] for row in results),
            "live_queries": 0}

def main():
    from google.cloud import bigquery
    try:
        import sys
        client=bigquery.Client(project=daily.PROJECT)
        if sys.argv[1:]==["--annual-estimate"]:
            print("MULTI_AGENCY_ANNUAL_ESTIMATE",json.dumps(annual_dry_run(client,bigquery)),flush=True)
        elif sys.argv[1:] == ["--quarterly-estimate"]:
            print("MULTI_AGENCY_QUARTER_ESTIMATE", json.dumps(quarterly_dry_run(client, bigquery)), flush=True)
        elif not sys.argv[1:]:
            print("MULTI_AGENCY_DRY_RUN",json.dumps(dry_run(client,bigquery)),flush=True)
        else:raise ValueError("unknown mode")
    except Exception as exc:
        print("MULTI_AGENCY_DRY_RUN_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
if __name__ == "__main__":
    main()
