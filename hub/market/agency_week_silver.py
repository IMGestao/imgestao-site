"""Bounded seven-day private metadata collection; daily immutable checkpoints."""
import datetime as dt
import gzip, json
from collections import Counter
from urllib.parse import urlsplit, parse_qsl
from zoneinfo import ZoneInfo
from google.cloud import bigquery as bq
from google.api_core.exceptions import NotFound
from hub.market.agency_query import AGENCIES, daily
from hub.market.afp_annual_pilot import audit, PROJECT_CAP
from hub.market.agency_live_pilot import DAY_CAP
from hub.market.r2_market_cutover import build_store, assert_ready, create_verified, sha

CAP=256*1024**2
START=dt.date(2026,11,1)
SPECS=", ".join("STRUCT("+json.dumps(a)+" AS agency,"+json.dumps(d)+" AS domains,"+json.dumps(c)+" AS aliases)" for a,_,d,c in AGENCIES)
SQL=f"""
SELECT TRIM(g.url) url, LOWER(RTRIM(g.domain,'.')) host,
 ARRAY_AGG(STRUCT(g.title AS title,g.desc AS description) ORDER BY
 IFNULL(LENGTH(g.title),0)+IFNULL(LENGTH(g.desc),0) DESC,g.title,g.desc LIMIT 1)[OFFSET(0)] metadata,
 ARRAY_AGG(DISTINCT a.agency ORDER BY a.agency) agencies
FROM `gdelt-bq.gdeltv2.gal` g CROSS JOIN UNNEST([{SPECS}]) a
WHERE g.date>=TIMESTAMP(@day) AND g.date<TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))
AND REGEXP_CONTAINS(TRIM(g.url),r'^https?://[^/]+/.+')
AND (EXISTS(SELECT 1 FROM UNNEST(a.domains) d WHERE LOWER(RTRIM(g.domain,'.'))=d OR ENDS_WITH(LOWER(RTRIM(g.domain,'.')),CONCAT('.',d)))
OR NORMALIZE_AND_CASEFOLD(TRIM(g.author),NFKC) IN UNNEST(a.aliases))
GROUP BY url,host
"""
def main():
    client=bq.Client(project=daily.PROJECT)
    store=build_store()
    assert_ready(store)
    all_urls=set()
    for i in range(7):
        day=START+dt.timedelta(days=i)
        key=f"silver/market/multi-agency/{day:%Y%m%d}-v1.json.gz"
        try: data=store.read(key)
        except Exception as exc:
            if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
            params=[bq.ScalarQueryParameter("day","DATE",day)]
            estimate=client.query(SQL,location="US",job_config=bq.QueryJobConfig(query_parameters=params,dry_run=True,use_query_cache=False)).total_bytes_processed
            midnight=dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0,minute=0,second=0,microsecond=0)
            used=sum(j.total_bytes_billed or 0 for j in client.list_jobs(all_users=True,min_creation_time=midnight) if j.job_type=="query")
            if not 0<=estimate<=CAP or audit(client)+CAP>PROJECT_CAP or used+CAP>DAY_CAP: raise RuntimeError("budget gate")
            job_id=f"im_market_week_silver_{day:%Y%m%d}_v1"
            try: job=client.get_job(job_id,location="US")
            except NotFound: job=client.query(SQL,location="US",job_id=job_id,job_retry=None,job_config=bq.QueryJobConfig(query_parameters=params,maximum_bytes_billed=CAP,job_timeout_ms=240000))
            if job.query!=SQL: raise RuntimeError("job mismatch")
            rows={}
            rejected=0
            for r in job.result(timeout=270,job_retry=None):
                p=urlsplit(r.url)
                if not p.hostname or p.username or p.password or any(c.isspace() for c in r.url) or any(any(s in k.casefold() for s in ("token","secret","password","session","signature","api_key","authorization")) for k,_ in parse_qsl(p.query)):
                    rejected+=1; continue
                item=dict(url=r.url,host=p.hostname.lower(),agencies=list(r.agencies),title=(r.metadata['title'] or "")[:1200],description=(r.metadata['description'] or "")[:4000])
                if r.url in rows:
                    old=rows[r.url]; item["agencies"]=sorted(set(old["agencies"]+item["agencies"]))
                    if len(old["title"])+len(old["description"])>len(item["title"])+len(item["description"]): item.update(title=old["title"],description=old["description"])
                rows[r.url]=item
            report=dict(schema=1,day=str(day),date_basis="gal_index_date",rows=sorted(rows.values(),key=lambda x:x["url"]),rejected=rejected,billed_bytes=job.total_bytes_billed)
            data=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True).encode(),mtime=0)
            create_verified(store,key,data)
        report=json.loads(gzip.decompress(data))
        assert report["day"]==str(day) and report["schema"]==1
        rows=report["rows"]
        all_urls.update(r["url"] for r in rows)
        print("WEEK_SILVER_VERIFIED",json.dumps(dict(day=str(day),total=len(rows),agencies=Counter(a for r in rows for a in r["agencies"]),titles=sum(bool(r["title"]) for r in rows),descriptions=sum(bool(r["description"]) for r in rows),rejected=report["rejected"],sha256=sha(data))),flush=True)
    print("WEEK_SILVER_COMPLETE",len(all_urls),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as exc:
        import traceback
        print("WEEK_SILVER_BLOCKED",type(exc).__name__,[(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("agency_week_silver.py")],flush=True)
        raise SystemExit(1) from None
