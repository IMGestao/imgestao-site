"""Reuters one-day GDELT domain/byline diagnostic; aggregate only, no URLs exposed."""
import datetime as dt
import json
from google.cloud import bigquery
DAY=dt.date(2026,11,1)
CAP=128*1024**2
SQL="""
SELECT LOWER(RTRIM(TRIM(domain),'.')) AS host,
       COUNT(*) AS indexed_rows,
       COUNT(DISTINCT url) AS distinct_urls,
       COUNTIF(LOWER(COALESCE(author,'')) LIKE '%reuters%') AS reuters_byline_rows
FROM `gdelt-bq.gdeltv2.gal`
WHERE date >= TIMESTAMP(@day) AND date < TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))
  AND (REGEXP_CONTAINS(LOWER(COALESCE(domain,'')),r'reuters')
       OR REGEXP_CONTAINS(LOWER(COALESCE(author,'')),r'reuters'))
GROUP BY host ORDER BY indexed_rows DESC LIMIT 30
"""
def main():
    client=bigquery.Client(project="im-knowledge-hub")
    params=[bigquery.ScalarQueryParameter("day","DATE",DAY)]
    dry=client.query(SQL,location="US",job_config=bigquery.QueryJobConfig(
        dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    print("REUTERS_DIAGNOSTIC_DRY_BYTES",dry,"CAP",CAP,flush=True)
    if dry>CAP:raise RuntimeError("diagnostic exceeds cap")
    from google.api_core.exceptions import NotFound
    job_id="im_reuters_domain_diag_20261101_v1"
    try:
        job=client.get_job(job_id,location="US")
        if job.query!=SQL:raise RuntimeError("diagnostic job SQL mismatch")
    except NotFound:
        job=client.query(SQL,location="US",job_id=job_id,job_retry=None,
            job_config=bigquery.QueryJobConfig(query_parameters=params,
                maximum_bytes_billed=CAP,job_timeout_ms=180000))
    rows=[dict(r) for r in job.result(timeout=210,job_retry=None)]
    print("REUTERS_DIAGNOSTIC",json.dumps({"rows":rows,"billed_bytes":job.total_bytes_billed}),flush=True)
if __name__=="__main__":main()
