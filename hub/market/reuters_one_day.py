"""Bounded Reuters one-day observed-reference pilot; source-first, private-only."""
import datetime as dt
import json
import os
from google.cloud import bigquery
from hub.market.news_ingest import ingest
from hub.market.r2_market_cutover import build_store

DAY=dt.date(2026,11,1)
CAP=5*1024**3
JOB_ID="im_reuters_news_20261101_v1"
SQL="""
SELECT LOWER(RTRIM(TRIM(domain),'.')) AS publisher,
       TRIM(url) AS url,
       title, author, CAST(DATE(date) AS STRING) AS observed_at
FROM `gdelt-bq.gdeltv2.gal`
WHERE date >= TIMESTAMP(@day)
  AND date < TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))
  AND (LOWER(RTRIM(TRIM(domain),'.')) = 'reuters.com'
       OR ENDS_WITH(LOWER(RTRIM(TRIM(domain),'.')),'.reuters.com'))
  AND url IS NOT NULL AND TRIM(url) != ''
"""
class JsonlRows:
    def __init__(self,rows):self.rows=rows
    def __iter__(self):
        for row in self.rows:
            r=dict(row)
            r["source_id"]="gdelt_reuters"
            yield json.dumps(r,ensure_ascii=False)+"\n"

def run(client,store,*,execute=False):
    params=[bigquery.ScalarQueryParameter("day","DATE",DAY)]
    config=bigquery.QueryJobConfig(query_parameters=params,maximum_bytes_billed=CAP,job_timeout_ms=300000)
    estimate=client.query(SQL,location="US",job_config=bigquery.QueryJobConfig(
        dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    print("REUTERS_DAY",DAY,"DRY_RUN_BYTES",estimate,"CAP",CAP,flush=True)
    if not isinstance(estimate,int) or estimate>CAP:
        raise RuntimeError("Reuters dry-run exceeds 5 GiB cap; live query blocked")
    if not execute:
        return {"status":"dry_run","estimated_bytes":estimate}
    from google.api_core.exceptions import NotFound
    try:
        job=client.get_job(JOB_ID,location="US")
        if job.query!=SQL:raise RuntimeError("existing Reuters job SQL mismatch")
    except NotFound:
        job=client.query(SQL,location="US",job_id=JOB_ID,job_config=config,job_retry=None)
    if job.error_result:raise RuntimeError("Reuters BigQuery job failed")
    report=ingest(JsonlRows(job.result(timeout=330,job_retry=None)),store,
                  source="gdelt_reuters",period="2026-11",batch_size=1000)
    print("REUTERS_INGEST_REPORT",json.dumps({
        "day":str(DAY),"job_id":JOB_ID,"billed_bytes":job.total_bytes_billed,
        "counts":report["counts"],"parts":len(report["parts"])}),flush=True)
    return report

def main():
    # Live execution requires an explicit workflow gate and private R2.
    execute=os.environ.get("REUTERS_ONE_DAY_APPROVED")=="yes"
    client=bigquery.Client(project="im-knowledge-hub")
    store=build_store() if execute else None
    run(client,store,execute=execute)

if __name__=="__main__":main()
