"""Monthly global discovery and provisional market catalog, no automatic activation."""
import datetime as dt
import gzip
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path
from hub.market import bigquery_source_week as week
from hub.market import bigquery_source_discovery as daily
from hub.market.source_discovery_vocabulary import terms, VERSION, LANGUAGES

START=dt.date(2026,11,1)
END=dt.date(2026,12,1)
CAP=5*1024**3
NAME="market-catalog-202611-v1.json.gz"
# Evidence reviewed 2026-12-17; only explicit exact hosts, no guesses from TLD.
REVIEWS={
 "suffolkcountyny.gov":("excluded_nonjournalism","government","https://www.suffolkcountyny.gov/Home"),
 "link.springer.com":("excluded_nonjournalism","academic","https://link.springer.com/"),
 "presseportal.de":("excluded_nonjournalism","press_release_platform","https://www.presseportal.de/en/r/"),
 "siliconangle.com":("editorial_review_pending","technology_media_mixed","https://siliconangle.com/about-us/"),
 "economictimes.indiatimes.com":("editorial_review_pending","business_media","https://economictimes.indiatimes.com/terms-conditions"),
 "rtp.pt":("editorial_review_pending","public_service_media_mixed","https://www.rtp.pt/noticias/"),
 "ebizlatam.com":("editorial_review_pending","technology_business_media_mixed","https://ebizlatam.com/"),
}

def query_spec():
    sql,patterns=week.query_spec()
    sql=sql.replace("COUNT(DISTINCT index_day) AS observed_days,",
        "COUNT(DISTINCT index_day) AS observed_days,\n       COUNT(DISTINCT DATE_TRUNC(index_day,WEEK(MONDAY))) AS observed_weeks,\n       COUNT(DISTINCT IF(REGEXP_CONTAINS(normalized_title, @any_topic),DATE_TRUNC(index_day,WEEK(MONDAY)),NULL)) AS candidate_weeks,")
    return sql,patterns

def assess(rows):
    rows=[dict(r) for r in rows]
    report=daily.summarize(rows)
    by_host={r["host"]:r for r in rows}
    for r in rows:
        od,cd,ow,cw=(r[k] for k in ("observed_days","candidate_days","observed_weeks","candidate_weeks"))
        if not (all(type(n) is int for n in (od,cd,ow,cw)) and 1<=ow<=min(6,od)
                and 1<=od<=30 and 0<=cd<=od and 0<=cw<=min(ow,cd)
                and bool(cw)==bool(cd)==bool(r["any_topic"])):
            raise ValueError("invalid coverage")
    volumes=sorted(r["candidate_urls"] for r in report["candidates"])
    p90=volumes[max(0,math.ceil(len(volumes)*.9)-1)] if volumes else 1
    for r in report["candidates"]:
        raw=by_host[r["host"]]
        r.update({k:raw[k] for k in ("observed_days","candidate_days","observed_weeks","candidate_weeks")})
        # Quantitative prioritization only, no eligibility decision by score.
        components={"relevance":35*r["candidate_share"],
            "volume":20*min(1,math.log1p(r["candidate_urls"])/math.log1p(p90)),
            "regularity":20*r["candidate_weeks"]/6,
            "metadata":10*r["with_title"]/r["distinct_urls"]}
        status,kind,evidence=REVIEWS.get(r["host"],("editorial_review_pending","unknown",None))
        # Suffix signals are flags for review, not evidence or exclusion.
        if kind=="unknown" and (r["host"].endswith((".gov",".edu",".gov.br",".edu.br"))):
            kind="institutional_suffix_unverified"
        r.update(score_partial_85=round(sum(components.values()),4),score_components=components,
            historical_score_15=None,editorial_type=kind,editorial_evidence=evidence,
            rights_status="pending",country=None,source_id=None,
            status=status,monitoring_enabled=False,
            priority="recurrent" if r["candidate_weeks"]>=2 else "occasional",
            discovery_basis="gdelt_gal_title_lexical")
    report["candidates"].sort(key=lambda r:(-r["score_partial_85"],-r["candidate_urls"],r["host"]))
    report.update(method="im-market-catalog-assessment-v1",source_method=VERSION,
        all_hosts=rows,score_basis="partial_85_of_100; 15 historical points pending; no cutoff",
        volume_p90=p90,attribution="Data from the GDELT Project (https://www.gdeltproject.org/)",
        status_counts=dict(Counter(r["status"] for r in report["candidates"])),
        priority_counts=dict(Counter(r["priority"] for r in report["candidates"])),
        candidate_hosts_by_active_weeks={str(i):sum(r["candidate_weeks"]==i for r in report["candidates"]) for i in range(1,7)},
        reviewed_sample=[{"host":r["host"],"status":r["status"],"candidate_urls":r["candidate_urls"],
          "candidate_weeks":r["candidate_weeks"],"editorial_type":r["editorial_type"]} for r in report["candidates"] if r["host"] in REVIEWS],
        approved_sources=[])
    return report

def audit(client):
    now=dt.datetime.now(dt.timezone.utc)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=1)
    used=0
    for n,job in enumerate(client.list_jobs(all_users=True,min_creation_time=start,max_results=10001),1):
        if n>10000: raise RuntimeError("incomplete job audit")
        if job.job_type!="query": continue
        if job.state!="DONE": raise RuntimeError("concurrent query")
        if job.total_bytes_billed is None:
            if job.error_result: continue
            raise RuntimeError("missing billing metadata")
        used+=job.total_bytes_billed
    if used+CAP>900*1024**3: raise RuntimeError("project budget exceeded")
    return used

def run(client,bq):
    used=audit(client)
    sql,patterns=query_spec()
    params=[bq.ScalarQueryParameter("day","DATE",START),bq.ScalarQueryParameter("end","DATE",END)]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    dry=client.query(sql,job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params))
    estimate=dry.total_bytes_processed
    if type(estimate) is not int or not 0<=estimate<=CAP: raise RuntimeError("estimate exceeds cap")
    job=client.query(sql,job_id="im_source_catalog_202611_v1",location="US",
        job_config=bq.QueryJobConfig(query_parameters=params,maximum_bytes_billed=CAP,
            job_timeout_ms=240000,use_query_cache=True),job_retry=None)
    try: report=assess(job.result(timeout=270,job_retry=None))
    except Exception:
        job.cancel()
        raise
    report.update(start_utc=str(START),end_exclusive_utc=str(END),date_basis="GAL mixed publication/detection",
        vocabulary_sha256=hashlib.sha256(json.dumps(terms(),sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        language_scope=list(LANGUAGES),estimated_bytes=estimate,processed_bytes=job.total_bytes_processed,
        billed_bytes=job.total_bytes_billed,project_audited_bytes=used,job_id=job.job_id,
        location=job.location,cache_hit=job.cache_hit,publication_approved=False)
    return report

def main():
    from google.cloud import bigquery
    report=run(bigquery.Client(project=daily.PROJECT),bigquery)
    path=Path(os.environ["RUNNER_TEMP"])/NAME
    data=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    with path.open("xb") as f: f.write(data)
    print("MONTH_CATALOG_TOTALS",json.dumps({k:v for k,v in report.items() if k not in ("all_hosts","candidates","approved_sources")},ensure_ascii=True))
    print("MONTH_CATALOG_FILE",len(data),hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    main()
