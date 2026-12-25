"""Private seven-day discovery snapshot. One bounded query, no automatic catalog approval."""
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path
from hub.market import bigquery_source_discovery as daily
from hub.market.source_discovery_vocabulary import terms, VERSION, LANGUAGES

START=dt.date(2026,11,1)
END=dt.date(2026,11,8)
CAP=1024**3

def query_spec():
    sql,_=daily.query_spec()
    vocabulary=terms()
    groups={f"t{i:02}":vocabulary[key] for i,key in enumerate(daily.IDS,1)}
    groups.update({axis:sorted({w for key in keys for w in vocabulary[key]}) for axis,keys in daily.AXES.items()})
    groups["any_topic"]=sorted({w for words in vocabulary.values() for w in words})
    patterns={name:daily.pattern(words) for name,words in groups.items()}
    sql=sql.replace("url, NORMALIZE_AND_CASEFOLD", "DATE(date) AS index_day, url, NORMALIZE_AND_CASEFOLD")
    sql=sql.replace("TIMESTAMP(DATE_ADD(@day, INTERVAL 1 DAY))","TIMESTAMP(@end)")
    sql=sql.replace("SELECT host, COUNT(*) AS indexed_rows,","SELECT host, COUNT(*) AS indexed_rows,\n       COUNT(DISTINCT index_day) AS observed_days,\n       COUNT(DISTINCT IF(REGEXP_CONTAINS(normalized_title, @any_topic), index_day, NULL)) AS candidate_days,")
    return sql,patterns

def summarize(rows):
    rows=[dict(row) for row in rows]
    report=daily.summarize(rows)
    days={r["host"]:(r["observed_days"],r["candidate_days"]) for r in rows}
    for r in rows:
        observed,candidate=days[r["host"]]
        if not (type(observed) is int and type(candidate) is int and 0<=candidate<=observed<=7
                and candidate<=r["any_topic"]*7 and bool(candidate)==bool(r["any_topic"])):
            raise ValueError("invalid observed day counts")
    for r in report["candidates"]:
        r["observed_days"],r["candidate_days"]=days[r["host"]]
    # Include every observed host, even those with zero candidate matches.
    report["all_hosts"]=rows
    report["method"]=VERSION
    report["candidate_hosts_by_active_days"]={str(i):sum(r["candidate_days"]==i for r in report["candidates"]) for i in range(1,8)}
    return report

def audit(client):
    now=dt.datetime.now(dt.timezone.utc)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=1)
    used=count=0
    for job in client.list_jobs(all_users=True,min_creation_time=start,max_results=10001):
        count+=1
        if count>10000:
            raise RuntimeError("incomplete job audit")
        if job.job_type!="query":
            continue
        if job.state!="DONE":
            raise RuntimeError("concurrent query job")
        billed=job.total_bytes_billed
        if billed is None:
            if job.error_result:
                continue
            raise RuntimeError("missing billing metadata")
        used+=billed
    if used+CAP>900*1024**3:
        raise RuntimeError("project budget exceeded")
    return used

def run(client,bigquery):
    used=audit(client)
    sql,patterns=query_spec()
    params=[bigquery.ScalarQueryParameter("day","DATE",START),bigquery.ScalarQueryParameter("end","DATE",END)]
    params.extend(bigquery.ScalarQueryParameter(name,"STRING",value) for name,value in patterns.items())
    dry=client.query(sql,job_config=bigquery.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params))
    estimate=dry.total_bytes_processed
    if type(estimate) is not int or not 0<=estimate<=CAP:
        raise RuntimeError("estimate exceeds cap")
    job=client.query(sql,job_id="im_source_discovery_20261101_07_v2",location="US",
        job_config=bigquery.QueryJobConfig(query_parameters=params,maximum_bytes_billed=CAP,
            job_timeout_ms=180000,use_query_cache=True),job_retry=None)
    try:
        report=summarize(job.result(timeout=210,job_retry=None))
    except Exception:
        job.cancel()
        raise
    report.update(start_utc=str(START),end_exclusive_utc=str(END),date_basis="GAL mixed publication/detection",
        language_scope=list(LANGUAGES),vocabulary_sha256=hashlib.sha256(json.dumps(terms(),sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        vocabulary_terms=sum(len(v) for v in terms().values()),project_audited_bytes=used,
        estimated_bytes=estimate,processed_bytes=job.total_bytes_processed,billed_bytes=job.total_bytes_billed,
        job_id=job.job_id,location=job.location,cache_hit=job.cache_hit,status="executed")
    return report

def main():
    from google.cloud import bigquery
    report=run(bigquery.Client(project=daily.PROJECT),bigquery)
    path=Path(os.environ["RUNNER_TEMP"])/"market-discovery-20261101-07-v2.json.gz"
    data=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    with path.open("xb") as file:
        file.write(data)
    # Log only overall counts, no domain ranking or titles/URLs.
    print("WEEKLY_DISCOVERY_TOTALS",json.dumps({k:v for k,v in report.items() if k not in ("all_hosts","candidates")},ensure_ascii=True))
    print("WEEKLY_DISCOVERY_FILE",len(data),hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    main()
