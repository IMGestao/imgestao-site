"""Profile all GAL/GEMG fields without publishing page contents or URLs."""
import csv
import datetime as dt
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
from google.api_core.exceptions import NotFound
from google.cloud import bigquery as bq
from hub.market.agency_query import AGENCIES, CAP, DAY, daily
from hub.market.afp_annual_pilot import audit, PROJECT_CAP
from hub.market.agency_live_pilot import DAY_CAP

JOB = "im_gdelt_metadata_sample_20261101_30_v1"
CODES = [x[0] for x in AGENCIES]
def sql():
    specs = ", ".join("STRUCT("+json.dumps(code)+" AS agency,"+
        json.dumps(domains)+" AS domains,"+json.dumps(aliases)+" AS aliases)"
        for code, _, domains, aliases in AGENCIES)
    return f"""
    WITH eligible AS (
      SELECT a.agency, TRIM(g.url) url, TO_JSON_STRING(g) gal,
        EXISTS(SELECT 1 FROM UNNEST(a.domains) d
               WHERE LOWER(RTRIM(g.domain,'.'))=d OR ENDS_WITH(LOWER(RTRIM(g.domain,'.')),CONCAT('.',d))) direct
      FROM `gdelt-bq.gdeltv2.gal` g CROSS JOIN UNNEST([{specs}]) a
      WHERE g.date>=TIMESTAMP(@day) AND g.date<TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))
      AND REGEXP_CONTAINS(TRIM(g.url),r'^https?://[^/]+/.+')
      AND (EXISTS(SELECT 1 FROM UNNEST(a.domains) d WHERE LOWER(RTRIM(g.domain,'.'))=d
           OR ENDS_WITH(LOWER(RTRIM(g.domain,'.')),CONCAT('.',d)))
           OR NORMALIZE_AND_CASEFOLD(TRIM(g.author),NFKC) IN UNNEST(a.aliases))
    ), urls AS (SELECT agency,url,LOGICAL_OR(direct) direct,ARRAY_AGG(DISTINCT gal) gal FROM eligible GROUP BY agency,url),
    sample AS (SELECT * FROM urls QUALIFY ROW_NUMBER() OVER(PARTITION BY agency ORDER BY FARM_FINGERPRINT(url),url)<=30)
    SELECT s.*, TO_JSON_STRING(m) gemg
    FROM sample s LEFT JOIN `gdelt-bq.gdeltv2.gemg` m ON s.url=m.url
      AND m.date>=TIMESTAMP(@day) AND m.date<TIMESTAMP(DATE_ADD(@day,INTERVAL 1 DAY))
    """

def present(v):
    return v is not None and (bool(v.strip()) if isinstance(v,str) else any(present(i) for i in v.values()) if isinstance(v,dict) else any(present(i) for i in v) if isinstance(v,list) else True)

def field(s):
    # Publish only bounded technical names; ignore dynamic identifiers.
    return isinstance(s,str) and re.fullmatch(r"[@A-Za-z_][@A-Za-z0-9_.:\-]{0,95}",s)

def traverse(obj, acc, prefix="ld", depth=0):
    if depth>64: return
    if isinstance(obj,list):
        for v in obj: traverse(v,acc,prefix,depth+1)
    if isinstance(obj,dict):
        for k,v in obj.items():
            if field(k) and present(v):
                name=prefix+"."+k
                acc.add(name)
                traverse(v,acc,name,depth+1)

def read_rows(rows):
    by_url=defaultdict(set)
    scopes={}
    for row in rows:
        pair=(row.agency,row.url)
        scopes[pair]="direct" if row.direct else "credit"
        seen=by_url[pair]
        for item in row.gal:
            seen.update("gal."+k for k,v in json.loads(item).items() if present(v) and field(k))
        m=json.loads(row.gemg or "null")
        if not m or not m.get("url"):continue
        seen.add("matched.GEMG")
        seen.update("gemg."+k for k,v in m.items() if present(v) and field(k))
        for t in (m.get("metatags") or []):
            k=t.get("key")
            if field(k) and present(t.get("value")):
                seen.add("meta."+k.lower())
        for block in m.get("jsonld") or []:
            try: obj=json.loads(block)
            except (ValueError,TypeError):
                seen.add("parse.invalid_jsonld");continue
            traverse(obj,seen)
        if "meta.article:section" in seen or any(k.startswith("ld.") and k.endswith(".articleSection") for k in seen):
            seen.add("signal.section")
    return by_url,scopes

def main():
    client=bq.Client(project=daily.PROJECT)
    schemas={tbl:[f.to_api_repr() for f in client.get_table("gdelt-bq.gdeltv2."+tbl).schema] for tbl in ("gal","gemg")}
    query=sql()
    params=[bq.ScalarQueryParameter("day","DATE",DAY)]
    dry=client.query(query,location="US",job_config=bq.QueryJobConfig(query_parameters=params,dry_run=True,use_query_cache=False)).total_bytes_processed
    print("INVENTORY_ESTIMATE",dry,"cap",CAP,flush=True)
    reserve=max(10*1024**2,((dry+1024**2-1)//1024**2+20)*1024**2)
    midnight=dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0,minute=0,second=0,microsecond=0)
    today=sum(j.total_bytes_billed or 0 for j in client.list_jobs(all_users=True,min_creation_time=midnight) if j.job_type=="query")
    if reserve>CAP or audit(client)+reserve>PROJECT_CAP or today+reserve>DAY_CAP:
        raise RuntimeError("project or scan budget")
    try: job=client.get_job(JOB,location="US")
    except NotFound:
        job=client.query(query,location="US",job_id=JOB,job_retry=None,job_config=bq.QueryJobConfig(
            query_parameters=params,maximum_bytes_billed=reserve,job_timeout_ms=240000))
    if job.query!=query:raise ValueError("job mismatch")
    fields,scopes=read_rows(job.result(timeout=270,job_retry=None))
    samples=Counter(a for a,u in fields)
    if samples!={a:30 for a in CODES}:raise ValueError("incomplete sample "+str(samples))
    counts=defaultdict(Counter)
    for (a,u),names in fields.items():
        for name in names:counts[name][a]+=1
    dest=Path(os.environ["RUNNER_TEMP"])/"gdelt-inventario"
    dest.mkdir(exist_ok=True)
    names=set(counts)|{tbl+"."+f["name"] for tbl,s in schemas.items() for f in s}
    with (dest/"inventario.csv").open("w",encoding="utf-8-sig",newline="") as out:
        writer=csv.writer(out);writer.writerow(["campo","total",*CODES])
        for name in sorted(names):
            c=counts[name];writer.writerow([name,sum(c.values()),*[c[a] for a in CODES]])
    summary={"sample":samples,"unique_urls":len({u for a,u in fields}),"direct":{a:sum(scopes[k]=="direct" for k in fields if k[0]==a) for a in CODES},
        "estimate":dry,"billed":job.total_bytes_billed,"fields_observed":sum(bool(c) for c in counts.values()),
        "groups":dict(Counter(k.partition(".")[0] for k,c in counts.items() if c)),"day":str(DAY)}
    (dest/"contexto.json").write_text(json.dumps(dict(summary,schemas=schemas),ensure_ascii=False))
    print("INVENTORY_VERIFIED",json.dumps(summary))
    for k in sorted(names):
        c=counts[k]
        print("FIELD_COUNT",k,sum(c.values()),",".join(str(c[a]) for a in CODES))

if __name__=="__main__": main()
