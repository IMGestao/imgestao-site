"""Bounded Reuters copyrightHolder pilot. Private metadata only, no article text."""
import datetime as dt
import gzip
import ipaddress
import json
import os
import socket
import urllib.request
from urllib.parse import urlsplit
from google.cloud import bigquery
from hub.market.copyright_enrichment import enrich
from hub.market.r2_market_cutover import build_store, create_verified

DAY=dt.date(2026,11,1)
MAX_ROWS=100
MAX_QUERY_BYTES=128*1024**2
MAX_HTML_BYTES=512*1024
KEY="silver/market/copyright-pilot/v1/reuters-2026-11-01.json.gz"
JOB_ID="im_reuters_copyright_candidates_20261101_v1"
SQL="""
SELECT url, domain, title, author, CAST(DATE(date) AS STRING) AS observed_at
FROM `gdelt-bq.gdeltv2.gal`
WHERE date >= TIMESTAMP(@day) AND date < TIMESTAMP(DATE_ADD(@day, INTERVAL 1 DAY))
  AND REGEXP_CONTAINS(LOWER(COALESCE(author,'')),r'(^|[^a-z])reuters([^a-z]|$)')
  AND url IS NOT NULL AND TRIM(url) != ''
QUALIFY ROW_NUMBER() OVER (PARTITION BY url ORDER BY date DESC)=1
ORDER BY FARM_FINGERPRINT(url)
LIMIT 100
"""
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def public_host(url):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
        return False
    try:
        addresses=socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)
        return bool(addresses) and all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)
    except (OSError,ValueError):
        return False

def fetch(url):
    if not public_host(url):
        return None,"unsafe_or_unresolvable"
    opener=urllib.request.build_opener(NoRedirect,urllib.request.ProxyHandler({}))
    request=urllib.request.Request(url,headers={"User-Agent":"IMObservatorioMetadataPilot/1.0","Accept":"text/html"})
    try:
        with opener.open(request,timeout=7) as response:
            content_type=response.headers.get("Content-Type","").lower()
            if "text/html" not in content_type:
                return None,"not_html"
            raw=response.read(MAX_HTML_BYTES+1)
            if len(raw)>MAX_HTML_BYTES:
                return None,"oversize"
            charset=response.headers.get_content_charset() or "utf-8"
            return raw.decode(charset,errors="replace"),"ok"
    except (OSError,ValueError,UnicodeError):
        return None,"inaccessible"

def run():
    client=bigquery.Client(project="im-knowledge-hub")
    params=[bigquery.ScalarQueryParameter("day","DATE",DAY)]
    dry=client.query(SQL,location="US",job_config=bigquery.QueryJobConfig(
        dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    print("COPYRIGHT_PILOT_DRY_BYTES",dry,"CAP",MAX_QUERY_BYTES,flush=True)
    if dry>MAX_QUERY_BYTES:
        raise RuntimeError("BigQuery pilot cap exceeded")
    from google.api_core.exceptions import NotFound
    try:
        job=client.get_job(JOB_ID,location="US")
        if job.query!=SQL:
            raise RuntimeError("existing job SQL mismatch")
    except NotFound:
        job=client.query(SQL,location="US",job_id=JOB_ID,job_retry=None,
            job_config=bigquery.QueryJobConfig(query_parameters=params,
                maximum_bytes_billed=MAX_QUERY_BYTES,job_timeout_ms=120000))
    import trafilatura
    results=[]
    for row in job.result(timeout=150,job_retry=None):
        source=dict(row)
        url=source["url"]
        markup,status=fetch(url)
        record={"source":source,"fetch_status":status}
        if markup is not None:
            record["enrichment"]=enrich(url,markup,trafilatura_module=trafilatura)
        results.append(record)
    report={"schema":1,"date":str(DAY),"candidate_rule":"GDELT author contains Reuters",
        "identity_rule":"exact JSON-LD copyrightHolder Reuters or Thomson Reuters",
        "records":results,"publishable":False,"complete":False}
    payload=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True).encode(),mtime=0)
    create_verified(build_store(),KEY,payload)
    confirmed=sum(bool(r.get("enrichment",{}).get("copyright_holder_normalized")) for r in results)
    print("COPYRIGHT_PILOT_REPORT",json.dumps({"candidates":len(results),"confirmed":confirmed,
        "inaccessible":sum(r["fetch_status"]!="ok" for r in results),
        "stored_bytes":len(payload),"billed_bytes":job.total_bytes_billed,
        "private_key":KEY,"publishable":False}),flush=True)

if __name__=="__main__":
    if os.environ.get("COPYRIGHT_PILOT_APPROVED")!="yes":
        raise SystemExit("Pilot not authorized")
    run()
