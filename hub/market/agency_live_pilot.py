"""Authorized one-day multiagency pilot: one query, bounded private reference projection."""
import datetime as dt
import gzip
import json
import os
from collections import Counter
from urllib.parse import urlsplit, parse_qsl
from zoneinfo import ZoneInfo
from hub.market import agency_query as agency
from hub.market.afp_annual_pilot import audit, PROJECT_CAP
from hub.market.r2_market_cutover import assert_ready, create_verified, build_store, sha
from hub.market.news_contract import normalize

CAP=128*1024**2
DAY_CAP=48*1024**3
KEY="gold/market/multi-agency/20261101-v1.json.gz"
JOB_ID="im_market_multi_agency_20261101_v1"
LINK_CAP=2000

def valid_reference(link):
    try:
        row=dict(link.items()) if hasattr(link,"items") else dict(link)
        row["source_id"]="gdelt_multi_agency"
        n=normalize(row)
        url=n["url"]; p=urlsplit(url)
        if (n["validation_status"]!="verified" or not p.hostname or
            p.hostname.lower().rstrip(".").removeprefix("www.")!=n["publisher"] or
            any(c.isspace() for c in url) or any(any(s in k.casefold() for s in ("token","secret","password","session","signature","api_key","authorization")) for k,_ in parse_qsl(p.query,keep_blank_values=True))):
            return None
        title=n["title"] if 0<len(n["title"])<=1200 else None
        topics=row["topics"]
        if (not isinstance(topics,list) or not topics or len(set(topics))!=len(topics) or
            any(t not in {f"TOP-{i:03d}" for i in range(1,20)} for t in topics) or n["observed_at"]!=str(agency.DAY)):
            return None
        return {"id":n["record_id"],"publisher":n["publisher"],"url":url,"observed_at":n["observed_at"],
                "title":title,"topics":sorted(topics)}
    except (ValueError,TypeError,KeyError):
        return None

def reconcile(rows):
    groups=[]; refs={}; rejected=0; memberships=0; expected=0; truncated=0; seen_groups=set()
    allowed={a[0] for a in agency.AGENCIES}
    for raw in rows:
        r=dict(raw.items())
        ag,scope=r["agency"],r["scope"]
        if (ag,scope) in seen_groups or (ag=="all" and scope!="all") or (ag!="all" and (ag not in allowed or scope not in ("direct_domain","explicit_credit"))):
            raise ValueError("group")
        seen_groups.add((ag,scope))
        if not 0<=r["any_topic"]<=r["with_title"]<=r["distinct_urls"] or not 0<r["observed_hosts"]<=r["distinct_urls"]:
            raise ValueError("counts")
        if any(not 0<=r[k]<=r["any_topic"] for k in agency.NAMES):
            raise ValueError("themes")
        links=r.pop("links") or []
        if ag=="all":
            if links:raise ValueError("unexpected union links")
        else:
            expected+=r["any_topic"]
            if len(links)!=min(LINK_CAP,r["any_topic"]):raise ValueError("candidate link reconciliation")
            truncated+=r["any_topic"]-len(links)
            keys=set()
            for link in links:
                record=valid_reference(link)
                if record is None:
                    rejected+=1
                    continue
                ident=record["id"]
                if ident in keys:raise ValueError("duplicate group link")
                keys.add(ident)
                topics=record.pop("topics")
                if ident not in refs:
                    refs[ident]=dict(record,memberships=[])
                elif not refs[ident]["title"] and record["title"]:
                    refs[ident]["title"]=record["title"]
                refs[ident]["memberships"].append({"agency":ag,"scope":scope,"topics":topics})
                memberships+=1
        r["month"]=str(r["month"])
        groups.append(r)
    consolidated=[g for g in groups if g["agency"]=="all"]
    if len(consolidated)!=1 or consolidated[0]["distinct_urls"]>sum(g["distinct_urls"] for g in groups if g["agency"]!="all"):
        raise ValueError("union")
    if memberships+rejected+truncated!=expected or len(refs)>consolidated[0]["any_topic"]:
        raise ValueError("reference union")
    return {"schema":1,"day":str(agency.DAY),"groups":groups,"references":list(refs.values()),
            "reference_audit":{"candidate_memberships":expected,"valid_memberships":memberships,
                               "unique_valid_references":len(refs),"rejected_metadata":rejected,"truncated":truncated,
                               "without_title":sum(r["title"] is None for r in refs.values())},
            "country_basis":"publisher editorial origin only; pending verified catalog join",
            "classification_status":"exploratory lexical candidate","publishable":False}

def run(client,bq,store):
    assert_ready(store)
    try:
        existing=store.read(KEY)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404:raise
    else:
        record=json.loads(gzip.decompress(existing))
        print("MULTI_AGENCY_EXISTING_PRIVATE",len(existing),sha(existing),json.dumps(record["reference_audit"]),flush=True)
        return record
    sql,patterns=agency.query_spec(include_links=True)
    params=[bq.ScalarQueryParameter("start","DATE",agency.DAY),bq.ScalarQueryParameter("end","DATE",agency.DAY+dt.timedelta(days=1))]
    params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
    dry=client.query(sql,location="US",job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
    if type(dry) is not int or not 0<=dry<=CAP:raise RuntimeError("dry-run cap")
    used=audit(client)
    midnight=dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0,minute=0,second=0,microsecond=0)
    today=sum(j.total_bytes_billed or 0 for j in client.list_jobs(all_users=True,min_creation_time=midnight) if j.job_type=="query")
    if used+CAP>PROJECT_CAP or today+CAP>DAY_CAP:raise RuntimeError("budget")
    print("MULTI_AGENCY_LIVE_GATE",json.dumps({"estimated_bytes":dry,"maximum_bytes_billed":CAP,"month_prior_bytes":used,"day_prior_bytes":today}),flush=True)
    from google.api_core.exceptions import NotFound
    try:
        job=client.get_job(JOB_ID,location="US")
        if job.query!=sql:raise RuntimeError("existing job mismatch")
    except NotFound:
        job=client.query(sql,location="US",job_id=JOB_ID,job_retry=None,job_config=bq.QueryJobConfig(query_parameters=params,
            maximum_bytes_billed=CAP,job_timeout_ms=180000))
    report=reconcile(job.result(timeout=200,job_retry=None))
    report["billed_bytes"]=job.total_bytes_billed
    data=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    create_verified(store,KEY,data)
    summary={"groups":[{k:r[k] for k in ("agency","scope","distinct_urls","any_topic","observed_hosts")} for r in report["groups"]],
             "reference_audit":report["reference_audit"],"billed_bytes":job.total_bytes_billed,"bytes":len(data),"sha256":sha(data)}
    print("MULTI_AGENCY_PRIVATE_PILOT_VERIFIED",json.dumps(summary,sort_keys=True),flush=True)
    return report

if __name__=="__main__":
    if os.environ.get("MULTI_AGENCY_ONE_DAY_APPROVED")!="yes":
        raise SystemExit("pilot not approved")
    from google.cloud import bigquery
    try:run(bigquery.Client(project=agency.daily.PROJECT),bigquery,build_store())
    except Exception as exc:
        print("MULTI_AGENCY_PILOT_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
