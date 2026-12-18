"""Bounded, aggregate-only GAL pilot. No editorial coverage or publication approval."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from hub.market.discovery_poc import SOURCES

TABLE = "gdelt-bq.gdeltv2.gal"
DOMAINS = tuple(domain for _, domain, _ in SOURCES)
MAX_BYTES = 5 * 1024**3
SQL = """
WITH requested AS (SELECT source FROM UNNEST(@domains) AS source),
candidates AS (
  SELECT LOWER(RTRIM(domain, '.')) AS host, url,
         NULLIF(TRIM(title), '') AS title, NULLIF(TRIM(lang), '') AS lang
  FROM `gdelt-bq.gdeltv2.gal`
  WHERE DATE(date) = @day AND url IS NOT NULL AND TRIM(url) != ''
)
SELECT source AS domain,
       COUNT(c.url) AS indexed_rows,
       COUNT(DISTINCT c.url) AS distinct_literal_urls,
       COUNT(DISTINCT IF(c.title IS NOT NULL, c.url, NULL)) AS urls_with_title,
       COUNT(DISTINCT IF(c.lang IS NOT NULL, c.url, NULL)) AS urls_with_language
FROM requested
LEFT JOIN candidates c
  ON c.host = source OR ENDS_WITH(c.host, CONCAT('.', source))
GROUP BY source
ORDER BY source
"""

def discover(client, bq, day, execute=False, cap=MAX_BYTES):
    if not isinstance(day, dt.date) or day.year != 2026 or day.month != 11:
        raise ValueError("pilot restricted to one November 2026 day")
    if type(cap) is not int or not 0 < cap <= MAX_BYTES:
        raise ValueError("cap outside pilot policy")
    table = client.get_table(TABLE)
    fields = {f.name.lower(): f.field_type.upper() for f in table.schema}
    if fields.get("date") not in {"DATE", "TIMESTAMP", "DATETIME"} or any(
        fields.get(k) != "STRING" for k in ("domain", "url", "title", "lang")
    ):
        raise ValueError("GAL schema mismatch; review before querying")
    params = [bq.ArrayQueryParameter("domains", "STRING", list(DOMAINS)),
              bq.ScalarQueryParameter("day", "DATE", day)]
    # A fresh dry run is mandatory, even for an authorized live execution.
    dry = client.query(SQL, job_config=bq.QueryJobConfig(
        dry_run=True, use_query_cache=False, query_parameters=params))
    estimate = dry.total_bytes_processed
    if type(estimate) is not int or estimate < 0:
        raise ValueError("invalid dry-run estimate")
    result = {"dataset": TABLE, "gal_date": day.isoformat(),
              "date_semantics": "mixed_publication_or_detection",
              "max_bytes": cap, "estimated_bytes": estimate,
              "editorial_coverage_approved": False, "publishable": False,
              "status": "dry_run_only", "sources": None}
    if estimate > cap:
        result["status"] = "blocked_cost_cap"
        return result
    if not execute:
        return result
    job = client.query(SQL, job_config=bq.QueryJobConfig(
        use_query_cache=False, maximum_bytes_billed=cap,
        job_timeout_ms=120000, query_parameters=params))
    try:
        rows = list(job.result(timeout=150))
    except Exception:
        job.cancel()
        raise
    sources = [dict(row) for row in rows]
    if len(sources) != len(DOMAINS) or {r["domain"] for r in sources} != set(DOMAINS):
        raise ValueError("incomplete or duplicate domain output")
    for row in sources:
        counts = [row[k] for k in ("indexed_rows", "distinct_literal_urls",
                                   "urls_with_title", "urls_with_language")]
        if any(type(n) is not int or n < 0 for n in counts):
            raise ValueError("invalid diagnostic counts")
        if counts[1] > counts[0] or max(counts[2:]) > counts[1]:
            raise ValueError("inconsistent diagnostic counts")
    result.update(status="index_diagnostic_only", sources=sources,
                  processed_bytes=job.total_bytes_processed,
                  billed_bytes=job.total_bytes_billed)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Explicit authorized Google Cloud project")
    parser.add_argument("--day", default="2026-11-01", type=dt.date.fromisoformat)
    parser.add_argument("--execute", action="store_true", help="Explicitly authorize the bounded query")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", args.project):
        parser.error("invalid Google Cloud project ID")
    from google.cloud import bigquery
    result = discover(bigquery.Client(project=args.project), bigquery, args.day, args.execute)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # No article URL, title, text, credentials or personal metadata are exported.
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, ensure_ascii=False)
    print(result["status"], result["estimated_bytes"])

if __name__ == "__main__":
    main()
