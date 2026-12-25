"""Immutable private AFP archive. Scalar audit logs only, no exported data."""
import datetime as dt
import gzip
import json
import traceback
from collections import Counter, defaultdict
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo
from hub.market import afp_annual_pilot as p, afp_links, news_ingest
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

ROOT="silver/market/news/v1/afp/"
FINAL=ROOT+"202512-202611-manifest-v1.json"
MONTHS=[str(m)[:7] for m in p.month_keys()]
JOB="im_afp_archive_202512_202611_v1"
ORIGINAL="im_afp_annual_observed_202512_202611_v2"
def pack(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()

def optional(s,key):
    try: return s.read(key)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
        return None

def query():
    sql,patterns=afp_links.query()
    sql=sql.replace("SELECT * FROM urls WHERE any_topic", "SELECT * FROM urls")
    sql=sql.replace("AS first_day,", "AS first_day,COUNT(*) AS raw_count,")
    sql=sql.replace("TRIM(title) AS headline","NULLIF(TRIM(title),'') AS headline")
    if "WHERE any_topic" in sql or "AS raw_count" not in sql: raise ValueError("sql")
    return sql,patterns

def retrieve():
    from google.cloud import bigquery as bq
    from google.api_core.exceptions import NotFound,BadRequest
    c=bq.Client(project=p.daily.PROJECT)
    old=c.get_job(ORIGINAL,location="US")
    if old.error_result or old.query!=p.query_spec()[0]: raise ValueError("original")
    sql,patterns=query()
    stamp=old.started.astimezone(dt.timezone.utc).isoformat()
    historic=sql.replace("FROM `gdelt-bq.gdeltv2.gal`","FROM `gdelt-bq.gdeltv2.gal` FOR SYSTEM_TIME AS OF TIMESTAMP('"+stamp+"')")
    params=[bq.ScalarQueryParameter("start","DATE",p.START),bq.ScalarQueryParameter("end","DATE",p.END)]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    try:
        job=c.get_job(JOB,location="US")
        print("ARCHIVE_REUSE_EXISTING_JOB",flush=True)
        if job.query not in (historic,sql): raise ValueError("job mismatch")
    except NotFound:
        if __import__("os").environ.get("AFP_READ_EXISTING_ONLY")=="yes": raise
        def estimate(q):
            return c.query(q,location="US",job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
        chosen=historic
        try: size=estimate(chosen)
        except (BadRequest,NotFound):
            chosen=sql
            size=estimate(chosen)
        used=p.audit(c)
        midnight=dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0,minute=0,second=0,microsecond=0)
        today=sum(j.total_bytes_billed or 0 for j in c.list_jobs(all_users=True,min_creation_time=midnight) if j.job_type=="query")
        print("ARCHIVE_BUDGET",size,today,used,"historic",chosen==historic,flush=True)
        if not 0<size<=p.CAP-32*1024**2: raise ValueError("estimate")
        cap=size+32*1024**2
        if used+cap>p.PROJECT_CAP or today+cap>48*1024**3: raise ValueError("budget")
        job=c.query(chosen,location="US",job_id=JOB,job_retry=None,job_config=bq.QueryJobConfig(
            query_parameters=params,maximum_bytes_billed=cap,job_timeout_ms=480000))
    rows=job.result(timeout=530,job_retry=None,page_size=5000)
    print("ARCHIVE_QUERY",rows.total_rows,job.total_bytes_billed,"historic",job.query==historic,flush=True)
    return rows,dict(job=JOB,original=ORIGINAL,historic=job.query==historic,original_start=stamp,billed=job.total_bytes_billed)

def clean_url(url):
    try:
        u=urlsplit(url)
        sensitive=any(any(x in k.lower() for x in ("token","secret","password","session","signature","api_key","authorization")) for k,_ in parse_qsl(u.query))
        if u.username is None and not sensitive: return url
    except ValueError: pass
    return "redacted:"+sha(url.encode())

def partition(rows,baseline,refs):
    batches=defaultdict(list)
    totals=defaultdict(Counter)
    hosts=defaultdict(set)
    seen=set()
    linked=set()
    for row in rows:
        r=dict(row.items())
        scope=r["scope"]; month=str(r["first_day"])[:7]; key=(scope,month)
        if (r["host"],r["url"]) in seen or month not in MONTHS: raise ValueError("identity")
        seen.add((r["host"],r["url"]))
        hosts[key].add(r["host"])
        counts=totals[key]
        counts.update(indexed_rows=r["raw_count"],distinct_urls=1)
        counts.update({name:int(r[name]) for name in p.METRICS})
        topics=[p.daily.IDS[i] for i,k in enumerate(p.NAMES) if r[k]]
        if topics: linked.add((r["url"],str(r["first_day"]),p.SCOPES.index(scope),tuple(sorted(topics))))
        batches[month].append(json.dumps(dict(publisher=r["host"],url=clean_url(r["url"]),title=r["headline"],
            observed_at=str(r["first_day"]),strategic_topics=topics,classification_version=baseline["method"]),ensure_ascii=False))
    print("ARCHIVE_INPUT",len(seen),len(linked),sum(c["indexed_rows"] for c in totals.values()),flush=True)
    for r in baseline["monthly"]:
        k=(r["scope"],r["month"][:7])
        if len(hosts[k])!=r["observed_hosts"] or any(totals[k][n]!=r[n] for n in ("indexed_rows","distinct_urls",*p.METRICS)):
            print("ARCHIVE_DIFF",k,[n for n in ("indexed_rows","distinct_urls",*p.METRICS) if totals[k][n]!=r[n]])
            raise ValueError("baseline")
    if len(seen)!=102649 or len(linked)!=499 or linked!=refs: raise ValueError("references")
    return batches

def verify(s,parts,refs):
    ids=set(); urls=set(); links=set(); counts=Counter()
    for entry in parts:
        raw=s.read(ROOT+entry["month"]+"/manifest.json")
        if sha(raw)!=entry["sha256"]: raise ValueError("manifest")
        manifest=json.loads(raw)
        for part in manifest["parts"]:
            data=s.read(part["key"])
            if sha(data)!=part["sha256"]: raise ValueError("checksum")
            lines=gzip.decompress(data).splitlines()
            if len(lines)!=part["records"]: raise ValueError("size")
            counts["bytes"]+=len(data)
            for line in lines:
                r=json.loads(line)
                if r["source_id"]!="afp" or r["observed_at"][:7]!=entry["month"]: raise ValueError("source")
                ids.add(r["record_id"]);urls.add((r["publisher"],r["url"]))
                counts[r["validation_status"]]+=1
                counts["records"]+=1
                counts["titles"]+=int(bool(r["title"]))
                counts["redacted"]+=int(r["url"].startswith("redacted:"))
                if r["strategic_topics"]:
                    counts["matched"]+=1
                    links.add((r["url"],r["observed_at"],1,tuple(sorted(r["strategic_topics"]))))
    if [v["month"] for v in parts]!=MONTHS or not len(ids)==len(urls)==counts["records"]==102649 or links!=refs or counts["matched"]!=499:
        raise ValueError("readback")
    counts["unmatched"]=counts["records"]-counts["matched"]
    return dict(counts)

def main():
    s=build_store()
    assert_ready(s)
    original=s.read(p.KEY)
    if sha(original)!="55303b0792e67e02698b99c654dcfb0aa5f44637a5d41f44e3eb5c67ace476c0": raise ValueError("digest")
    baseline=json.loads(gzip.decompress(original))
    if sha(json.dumps(p.terms(),sort_keys=True,ensure_ascii=False).encode())!=baseline["vocabulary_sha256"]: raise ValueError("vocabulary")
    data=s.read("gold/market/afp/display-references-v2.json")
    if sha(data)!="88bc1cdd307050aa8dde915ffd994e806d5be3f420b048bc9b052f494d17636b": raise ValueError("gold")
    refs={(r["url"],r["date"],r["channel"],tuple(sorted(r["topics"]))) for r in json.loads(data)["references"]}
    previous=optional(s,FINAL)
    if previous is not None:
        obj=json.loads(previous)
        if verify(s,obj["months"],refs)!=obj["counts"]: raise ValueError("prior")
        print("ARCHIVE_REVERIFIED",obj["counts"])
        return
    print("ARCHIVE_PREFLIGHT",len(refs),flush=True)
    rows,meta=retrieve()
    batches=partition(rows,baseline,refs)
    parts=[]
    for m in MONTHS:
        result=news_ingest.ingest(batches[m],s,source="afp",period=m,batch_size=5000)
        if result["counts"].get("technical_duplicates",0): raise ValueError("duplicate")
        parts.append(dict(month=m,sha256=sha(pack(result))))
        print("ARCHIVE_MONTH",m,len(batches[m]),flush=True)
    counts=verify(s,parts,refs)
    document=pack(dict(source="afp",basis="GAL first observation within annual edition",months=parts,counts=counts,
        publishable=False,original_sha256=sha(original),references_sha256=sha(data),**meta))
    create_verified(s,FINAL,document)
    print("ARCHIVE_VERIFIED",json.dumps(counts),sha(document),flush=True)

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ARCHIVE_STOP",type(e).__name__,[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename.endswith("afp_archive.py")],
            [x.get("reason") for x in getattr(e,"errors",[]) if isinstance(x,dict)])
        raise SystemExit(1) from None
