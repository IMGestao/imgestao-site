"""Retrieve only AFP references for the verified display edition."""
import datetime as dt
import json, os, re, html, hashlib
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from hub.market import afp_annual_pilot as pilot
from hub.market.afp_display import TARGET
from hub.market.r2_market_cutover import build_store,create_verified,sha

def query():
    src,patterns=pilot.query_spec()
    sql=src.split("SELECT scope,DATE_TRUNC")[0]
    sql=sql.replace("TRIM(url) AS url,", "TRIM(url) AS url, TRIM(title) AS headline,")
    sql=sql.replace("COUNT(*) AS index_rows,", """ARRAY_AGG(headline IGNORE NULLS ORDER BY
        REGEXP_CONTAINS(title,@any_topic) DESC,index_day,headline LIMIT 1)[SAFE_OFFSET(0)] AS headline,""")
    return sql+"SELECT * FROM urls WHERE any_topic ORDER BY first_day DESC,host,url",patterns

def item(r):
    u=r["url"]
    parts=urlsplit(u)
    if (parts.scheme not in ("http","https") or parts.username is not None or parts.port not in (None,80,443)
        or not parts.hostname or parts.hostname.rstrip(".").lower()!=r["host"] or "\\" in u
        or re.search(r"[\x00-\x1f\x7f]",u) or len(u)>4096):
        raise ValueError("url")
    title=" ".join(html.unescape(r["headline"]).split())
    if not title or len(title)>1200: raise ValueError("headline")
    return dict(date=str(r["first_day"]),channel=pilot.SCOPES.index(r["scope"]),host=r["host"],
        title=title,url=u,topics=[i for i,k in enumerate(pilot.NAMES) if r[k]])


def partition_rows(rows):
    """Keep good references; quarantine bad metadata without stopping the batch."""
    valid, quarantine = [], []
    for original in rows:
        row = dict(original.items()) if hasattr(original, "items") else original
        try:
            valid.append(item(row))
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            reason = str(exc) if str(exc) in ("url", "headline") else "metadata"
            # Preserve reconciliation dimensions, but never expose rejected URLs in logs.
            raw_url = str(row.get("url", ""))
            quarantine.append({
                "id": hashlib.sha256(raw_url.encode("utf-8")).hexdigest(),
                "reason": reason,
                "date": str(row.get("first_day", "")),
                "scope": str(row.get("scope", "")),
                "host": str(row.get("host", "")),
                "url": raw_url,
                "topics": [i for i, key in enumerate(pilot.NAMES) if row.get(key)],
            })
    return valid, quarantine

def reconcile_with_quarantine(valid, quarantine, expected):
    """Reconcile the entire classified universe, including rejected links."""
    shadow = []
    for row in quarantine:
        if row["scope"] not in pilot.SCOPES:
            raise ValueError("quarantine_scope")
        shadow.append({
            "host": row["host"], "url": row["url"], "date": row["date"],
            "channel": pilot.SCOPES.index(row["scope"]), "topics": row["topics"],
        })
    validate(valid + shadow, expected)
    return {"verified": len(valid), "quarantined": len(quarantine),
            "expected": sum(r[3] for r in expected), "complete": not quarantine}

def validate(records,expected):
    if len(set((r["host"],r["url"]) for r in records))!=len(records): raise ValueError("duplicates")
    if len(records)!=sum(e[3] for e in expected): raise ValueError("total")
    for e in expected:
        matches=[r for r in records if r["date"][:7]==e[0] and r["channel"]==e[1]]
        if len(matches)!=e[3] or [sum(i in r["topics"] for r in matches) for i in range(19)]!=e[7:]:
            raise ValueError("monthly")
        if [sum(any(i in group for i in r["topics"]) for r in matches) for group in (range(6),range(6,12),range(12,19))]!=e[4:7]:
            raise ValueError("axes")

def run():
    from google.cloud import bigquery as bq
    from google.api_core.exceptions import NotFound
    s=build_store()
    gold=s.read(TARGET)
    if sha(gold)!="ef66a1530970a327412ba48e51412e58c0ae36f40b1820bad20690320ea4956f": raise ValueError("edition")
    expected=json.loads(gold)["rows"]
    client=bq.Client(project=pilot.daily.PROJECT)
    sql,patterns=query()
    months=pilot.month_keys()+[pilot.END]
    used=pilot.audit(client)
    midnight=dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0,minute=0,second=0,microsecond=0)
    today=sum(j.total_bytes_billed or 0 for j in client.list_jobs(all_users=True,min_creation_time=midnight) if j.job_type=="query")
    budget=min(40*1024**3,pilot.PROJECT_CAP-used,48*1024**3-today)
    print("AFP_BUDGET",today,budget,flush=True)
    records=[]; quarantine=[]; end=12
    def key(i): return "gold/market/afp/references-v1/"+str(months[i])[:7]+".json"
    while end:
        try: data=s.read(key(end-1))
        except Exception as exc:
            if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=404: raise
            break
        records.extend(json.loads(data))
        end-=1
    if end:
        for start in range(end):
            params=[bq.ScalarQueryParameter("start","DATE",months[start]),bq.ScalarQueryParameter("end","DATE",months[end])]
            params.extend(bq.ScalarQueryParameter(k,"STRING",v) for k,v in patterns.items())
            estimate=client.query(sql,location="US",job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=params)).total_bytes_processed
            if estimate and estimate<=budget-32*1024**2: break
        else: raise RuntimeError("budget")
        print("AFP_RANGE",months[start],months[end],estimate,flush=True)
        ident=f"im_afp_links_{months[start]:%Y%m}_{months[end]:%Y%m}_v1"
        try:
            job=client.get_job(ident,location="US")
            if job.query!=sql: raise ValueError("sql")
        except NotFound:
            job=client.query(sql,location="US",job_id=ident,job_retry=None,job_config=bq.QueryJobConfig(
                maximum_bytes_billed=estimate+32*1024**2,query_parameters=params,job_timeout_ms=360000))
        rows=list(job.result(timeout=400,job_retry=None))
        print("AFP_MATCHES",len(rows),job.total_bytes_billed,flush=True)
        accepted, rejected = partition_rows(rows)
        records.extend(accepted)
        quarantine.extend(rejected)
        print("AFP_QUARANTINED",len(rejected),flush=True)
    else: start=0
    records.sort(key=lambda r:(r["date"],r["host"],r["url"]),reverse=True)
    report=reconcile_with_quarantine(records,quarantine,[r for r in expected if r[0]>=str(months[start])[:7]])
    print("AFP_RECONCILIATION",json.dumps(report,sort_keys=True),flush=True)
    if quarantine:
        # Immutable, private, auditable quarantine; never silently mark the Gold edition complete.
        quarantine_key="silver/market/afp/quarantine-v1/"+str(months[start])[:7]+"-"+str(months[end])[:7]+".json"
        create_verified(s,quarantine_key,json.dumps(quarantine,ensure_ascii=False,separators=(",",":")).encode())
    for i in range(start,end):
        batch=[r for r in records if r["date"][:7]==str(months[i])[:7]]
        if quarantine:
            partial_key="silver/market/afp/references-partial-v1/"+str(months[i])[:7]+".json"
            create_verified(s,partial_key,json.dumps(batch,ensure_ascii=False,separators=(",",":")).encode())
        else:
            create_verified(s,key(i),json.dumps(batch,ensure_ascii=False,separators=(",",":")).encode())
    payload=json.dumps({"from":str(months[start])[:7],"complete":not quarantine,"reconciliation":report,"items":records},ensure_ascii=False,separators=(",",":")).encode()
    Path(os.environ["RUNNER_TEMP"],"afp-links.json").write_bytes(payload)
    print("AFP_LINKS_VERIFIED",len(records),"QUARANTINED",len(quarantine),len(payload),sha(payload))

if __name__=="__main__":
    try: run()
    except Exception as e:
        print("AFP_LINKS_BLOCKED",type(e).__name__,str(e) if type(e) in (RuntimeError,ValueError) and str(e) in
              ("sql","budget","url","headline","total","duplicates","monthly","axes","edition") else "",
              [x.get("reason") for x in getattr(e,"errors",[]) if isinstance(x,dict)])
        raise SystemExit(1) from None
