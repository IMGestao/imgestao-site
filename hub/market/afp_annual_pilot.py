"""One-year AFP observed-coverage pilot; private aggregates only."""
import datetime as dt
import gzip
import hashlib
import json
from hub.market import bigquery_source_discovery as daily
from hub.market.source_discovery_vocabulary import terms, VERSION, LANGUAGES

START=dt.date(2025,12,1)
END=dt.date(2026,12,1)
CAP=40*1024**3
PROJECT_CAP=900*1024**3
KEY="bronze/market/pilots/afp/2025-12-to-2026-11-v1.json.gz"
SCOPES=("afp_domain","explicit_afp_author_other_domain")
NAMES=tuple(f"t{i:02}" for i in range(1,20))
METRICS=("with_title","any_topic",*daily.AXES,*NAMES)

def query_spec():
    vocabulary=terms()
    groups={name:vocabulary[k] for name,k in zip(NAMES,daily.IDS)}
    groups.update({axis:sorted({w for key in keys for w in vocabulary[key]}) for axis,keys in daily.AXES.items()})
    groups["any_topic"]=sorted({w for words in vocabulary.values() for w in words})
    patterns={k:daily.pattern(v) for k,v in groups.items()}
    flags=",\n".join(f"LOGICAL_OR(REGEXP_CONTAINS(title,@{k})) AS {k}" for k in groups)
    counts=",\n".join(f"COUNTIF({k}) AS {k}" for k in groups)
    sql=f"""
WITH base AS (
 SELECT DATE(date) AS index_day,
        LOWER(RTRIM(TRIM(domain),'.')) AS host,
        TRIM(url) AS url,
        NORMALIZE_AND_CASEFOLD(COALESCE(title,''),NFKC) AS title,
        NORMALIZE_AND_CASEFOLD(TRIM(COALESCE(author,'')),NFKC) AS author
 FROM `gdelt-bq.gdeltv2.gal`
 WHERE date >= TIMESTAMP(@start) AND date < TIMESTAMP(@end)
   AND url IS NOT NULL AND TRIM(url) != '' AND domain IS NOT NULL
), scoped AS (
 SELECT *, CASE WHEN host='afp.com' OR ENDS_WITH(host,'.afp.com') THEN 'afp_domain'
   WHEN author IN ('afp','agence france-presse','agence france presse') THEN 'explicit_afp_author_other_domain'
   END AS scope
 FROM base WHERE host!=''
), urls AS (
 SELECT scope,host,url,MIN(index_day) AS first_day,COUNT(*) AS index_rows,
        LOGICAL_OR(TRIM(title)!='') AS with_title,
        {flags}
 FROM scoped WHERE scope IS NOT NULL
 GROUP BY scope,host,url
)
SELECT scope,DATE_TRUNC(first_day,MONTH) AS month,COUNT(*) AS distinct_urls,
       SUM(index_rows) AS indexed_rows,COUNT(DISTINCT host) AS observed_hosts,
       COUNTIF(with_title) AS with_title,
       {counts}
FROM urls GROUP BY scope,month ORDER BY scope,month
"""
    return sql,patterns

def month_keys():
    return [dt.date(2025,12,1)]+[dt.date(2026,m,1) for m in range(1,12)]

def summarize(rows):
    observed={}
    for row in rows:
        r=dict(row); key=(r["scope"],r["month"])
        if key in observed or key[0] not in SCOPES or key[1] not in month_keys():
            raise ValueError("unexpected or duplicate group")
        for metric in ("distinct_urls","indexed_rows","observed_hosts",*METRICS):
            if type(r[metric]) is not int or r[metric]<0:
                raise ValueError("invalid counts")
        if not r["indexed_rows"]>=r["distinct_urls"]>=r["with_title"]>=r["any_topic"]:
            raise ValueError("invalid denominator")
        if not 1<=r["observed_hosts"]<=r["distinct_urls"]:
            raise ValueError("invalid host count")
        if any(r[k]>r["any_topic"] for k in (*daily.AXES,*NAMES)):
            raise ValueError("invalid theme counts")
        for axis,keys in daily.AXES.items():
            counts=[r[NAMES[daily.IDS.index(k)]] for k in keys]
            if not max(counts)<=r[axis]<=sum(counts): raise ValueError("invalid axis count")
        if r["any_topic"]>sum(r[k] for k in daily.AXES): raise ValueError("invalid union")
        observed[key]=r
    groups=[]
    for scope in SCOPES:
        for month in month_keys():
            r=observed.get((scope,month),{})
            groups.append({"scope":scope,"month":str(month),
                **{k:r.get(k,0) for k in ("distinct_urls","indexed_rows","observed_hosts",*METRICS)}})
    additive=("distinct_urls","indexed_rows",*METRICS)
    totals={scope:{k:sum(r[k] for r in groups if r["scope"]==scope) for k in additive} for scope in SCOPES}
    return {"monthly":groups,"totals":totals}

def audit(client):
    now=dt.datetime.now(dt.timezone.utc)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    used=0
    for n,job in enumerate(client.list_jobs(all_users=True,min_creation_time=start,max_results=10001),1):
        if n>10000: raise RuntimeError("incomplete project audit")
        if job.job_type!="query": continue
        if job.state!="DONE": raise RuntimeError("concurrent BigQuery job")
        if job.total_bytes_billed is None:
            if job.error_result: continue
            raise RuntimeError("missing billing metadata")
        used+=job.total_bytes_billed
    return used

def run(client,bq,store):
    from hub.market.r2_market_cutover import assert_ready,create_verified,sha
    assert_ready(store)
    try:
        store.client.head_object(Bucket=store.bucket,Key=KEY)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
    else: raise RuntimeError("pilot already persisted; no repeat query")
    sql,patterns=query_spec()
    params=[bq.ScalarQueryParameter("start","DATE",START),bq.ScalarQueryParameter("end","DATE",END)]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    estimate=client.query(sql,location="US",job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    print("AFP_DRY_RUN_BYTES",estimate,"CAP",CAP,flush=True)
    if type(estimate) is not int or not 0<=estimate<=CAP: raise RuntimeError("estimate exceeds pilot cap")
    print("AFP_PROJECT_AUDIT_STARTED",flush=True)
    used=audit(client)
    print("AFP_PROJECT_AUDIT_BYTES",used,flush=True)
    if used+CAP>PROJECT_CAP: raise RuntimeError("project audit budget exceeded")
    print("AFP_BOUNDED_QUERY_STARTED",flush=True)
    from google.api_core.exceptions import NotFound
    job_id="im_afp_annual_observed_202512_202611_v2"
    try:
        job=client.get_job(job_id,location="US")
        print("AFP_EXISTING_JOB",job.state,"billed",job.total_bytes_billed,flush=True)
        if job.query != sql:
            raise RuntimeError("existing job SQL mismatch")
    except NotFound:
        job=client.query(sql,location="US",job_id=job_id,
            job_config=bq.QueryJobConfig(query_parameters=params,maximum_bytes_billed=CAP,
                job_timeout_ms=480000,use_query_cache=True),job_retry=None)
    try:
        print("AFP_QUERY_JOB_ACCEPTED",flush=True)
        result=summarize(job.result(timeout=510,job_retry=None))
    except Exception:
        job.cancel()
        raise
    result.update(start_utc=str(START),end_exclusive_utc=str(END),source="gdelt-bq.gdeltv2.gal",
        attribution="Data from the GDELT Project",date_basis="first qualifying indexed date within period; mixed publication/detection",
        duplicate_policy="exact host+trimmed URL within scope; different publishers retained; multiple title variants unioned",
        author_scope="exact normalized AFP byline only, not all syndicated AFP stories; direct scope may contain noneditorial pages",
        method=VERSION,language_scope=list(LANGUAGES),vocabulary_sha256=hashlib.sha256(json.dumps(terms(),sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        themes=dict(zip(NAMES,daily.IDS)),axes=daily.AXES,estimated_bytes=estimate,project_prior_billed_bytes=used,
        processed_bytes=job.total_bytes_processed,billed_bytes=job.total_bytes_billed,job_id=job.job_id,
        publishable=False,classification_status="exploratory lexical title matches; not validated")
    data=gzip.compress(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode(),mtime=0)
    print("AFP_QUERY_COMPLETED",flush=True)
    create_verified(store,KEY,data)
    print("AFP_PRIVATE_PILOT_VERIFIED",len(data),sha(data),flush=True)
    print("AFP_TOTALS",json.dumps({s:{k:result["totals"][s][k] for k in ("distinct_urls","indexed_rows","with_title","any_topic")} for s in SCOPES}),flush=True)
    print("AFP_MONTHS_WITH_URLS",[sum(r["distinct_urls"]>0 for r in result["monthly"] if r["scope"]==s) for s in SCOPES],flush=True)
    print("AFP_JOB_BYTES",job.total_bytes_processed,job.total_bytes_billed,flush=True)

def main():
    from google.cloud import bigquery
    from hub.market.r2_market_cutover import build_store
    try:
        run(bigquery.Client(project=daily.PROJECT),bigquery,build_store())
    except Exception as exc:
        print("AFP_PILOT_BLOCKED",type(exc).__name__,flush=True)
        reasons={e.get("reason") for e in (getattr(exc,"errors",None) or []) if isinstance(e,dict)}
        allowed={"accessDenied","quotaExceeded","rateLimitExceeded","billingNotEnabled","jobRateLimitExceeded","resourcesExceeded","invalidQuery","notFound","backendError","jobInternalError"}
        print("AFP_PROVIDER_REASON",sorted(reasons & allowed),flush=True)
        message=str(exc).casefold()
        signals=("quota","billing","permission","access denied","maximum bytes billed","custom quota","sandbox","resources exceeded","daily","limit")
        print("AFP_PROVIDER_SIGNALS",[s for s in signals if s in message],flush=True)
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
