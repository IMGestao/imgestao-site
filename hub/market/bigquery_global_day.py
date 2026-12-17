"""One-day global GAL index diagnostic: aggregate metadata only, not a corpus."""
import json
import time
from google.cloud import bigquery

PROJECT = "im-knowledge-hub"
CAP = 5 * 1024**3
SQL = """
SELECT NULLIF(LOWER(RTRIM(TRIM(domain), '.')), '') AS host,
       COUNT(*) AS indexed_rows,
       COUNTIF(url IS NOT NULL AND TRIM(url) != '') AS valid_url_rows,
       COUNT(DISTINCT IF(url IS NOT NULL AND TRIM(url) != '', url, NULL)) AS distinct_urls,
       COUNT(DISTINCT IF(url IS NOT NULL AND TRIM(url) != ''
                         AND NULLIF(TRIM(title), '') IS NOT NULL, url, NULL)) AS with_title,
       COUNT(DISTINCT IF(url IS NOT NULL AND TRIM(url) != ''
                         AND NULLIF(TRIM(lang), '') IS NOT NULL, url, NULL)) AS with_language
FROM `gdelt-bq.gdeltv2.gal`
WHERE date >= TIMESTAMP('2026-11-01 00:00:00+00')
  AND date < TIMESTAMP('2026-11-02 00:00:00+00')
GROUP BY host
"""
def main():
    client = bigquery.Client(project=PROJECT)
    dry = client.query(SQL, job_config=bigquery.QueryJobConfig(dry_run=True,use_query_cache=False))
    estimate = dry.total_bytes_processed
    print("GLOBAL_GAL_ESTIMATE", estimate, flush=True)
    if type(estimate) is not int or not 0 <= estimate <= CAP:
        raise SystemExit("Blocked: invalid estimate or exceeds 5 GiB")
    # One real query, no automatic retry of failed jobs. A deterministic ID
    # also prevents accidental duplicate submissions of this pilot.
    start = time.monotonic()
    job = client.query(SQL, job_id="im_gal_global_20261101_poc_v1",
        job_config=bigquery.QueryJobConfig(maximum_bytes_billed=CAP,
            job_timeout_ms=120000,use_query_cache=True),job_retry=None)
    print("GLOBAL_GAL_JOB", job.job_id, job.location, flush=True)
    try:
        rows = [dict(r) for r in job.result(timeout=150,job_retry=None)]
    except Exception:
        job.cancel()
        raise
    elapsed = time.monotonic()-start
    metrics = ("indexed_rows","valid_url_rows","distinct_urls","with_title","with_language")
    for r in rows:
        if not all(type(r[k]) is int and r[k]>=0 for k in metrics) or not (
            r["indexed_rows"] >= r["valid_url_rows"] >= r["distinct_urls"] >= max(r["with_title"],r["with_language"])):
            raise ValueError("inconsistent counts")
    named = [r for r in rows if r["host"] is not None]
    unnamed = [r for r in rows if r["host"] is None]
    def totals(data):
        return {k:sum(r[k] for r in data) for k in metrics}
    report = {
        "day_utc":"2026-11-01","date_basis":"GAL mixed publication/detection",
        "domains":len(named),"domains_with_valid_url":sum(r["distinct_urls"]>0 for r in named),
        "all_rows":totals(rows),"named_domain_totals":totals(named),
        "missing_domain_totals":totals(unnamed),
        "top_domains":sorted(named,key=lambda r:(-r["distinct_urls"],r["host"]))[:15],
        "estimated_bytes":estimate,"processed_bytes":job.total_bytes_processed,
        "billed_bytes":job.total_bytes_billed,"cache_hit":job.cache_hit,
        "elapsed_seconds":round(elapsed,3),
        "server_seconds":(job.ended-job.started).total_seconds() if job.ended and job.started else None,
        "job_id":job.job_id,"location":job.location,"publishable":False}
    print("GLOBAL_GAL_RESULT",json.dumps(report,ensure_ascii=True),flush=True)

if __name__=="__main__":
    main()
