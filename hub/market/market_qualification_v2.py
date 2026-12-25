"""Corroborate the private qualification v1 with broader public directories."""
import argparse
import collections
import csv
import gzip
import io
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from hub.market import market_qualification as v1
from hub.market.r2_market_cutover import assert_ready, build_store, create_verified, sha

EDITION="market-qualification-202611-v2"
TARGET="silver/market/"+EDITION+".json.gz"
V1_SHA="e7f23cd24f7b53e955a1ec364e906d460446210a69da29c157ecd822cf461341"
V1_BYTES=393853
CROSSWIRE="https://crosswire.online/data/archive/outlets-2026-12-02.json"
HF="https://huggingface.co/datasets/ahmdjlt/available_world_outlets/resolve/44bc856f231d60dd600cecb8efe4e6d144cde9cc/outlets.csv"
SOURCE_INFO={
    "crosswire":{"url":CROSSWIRE,"attribution":"Crosswire (crosswire.online), News outlet directory, 2 December 2026 edition, CC BY 4.0; extracted homepage/name/type/country, no leaning or description."},
    "hf_outlets":{"url":HF,"attribution":"ahmdjlt, Available World Outlets, revision 44bc856f231d60dd600cecb8efe4e6d144cde9cc, CC BY 4.0; extracted homepage/name/country, no reliability rating."},
    "news_subtypes":{"attribution":"Wikidata structured data CC0, P31 and P279+ subclasses, P856."},
    "consulting_subtypes":{"attribution":"Wikidata structured data CC0, P31 and P279+ subclasses, P856."},
}
def read_url(url):
    req=Request(url,headers={"Accept":"application/sparql-results+json, application/json, text/csv, */*",
        "User-Agent":"IMKnowledgeHub/1.0 (https://imgestao.com.br; public metadata research)"})
    with urlopen(req,timeout=30) as response:
        raw=response.read(v1.MAX_RESULT+1)
    if not 0<len(raw)<=v1.MAX_RESULT:
        raise ValueError("directory size invalid")
    return raw

def evidence(site,source,**kw):
    key,root=v1.website_key(site)
    if key:
        return {"host":key,"site":site,"source":source,"root_match":root,**kw}
    return None

def static_directory(source,raw):
    out=[]
    if source=="crosswire":
        obj=json.loads(raw)
        if obj.get("license")!="https://creativecommons.org/licenses/by/4.0/" or obj["counts"]["outlets"]!=907:
            raise ValueError("unexpected Crosswire edition or license")
        count=0
        for country in obj["countries"]:
            for r in country["outlets"]:
                count+=1
                e=evidence(r["homepage"],source,name=r["name"],outlet_type=r["type"],
                           country_hint=country["name"],country_code_hint=country["code"],
                           evidence=r["crosswireUrl"])
                if e: out.append(e)
        if count!=907: raise ValueError("Crosswire input count mismatch")
    elif source=="hf_outlets":
        rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        count=len(rows)
        if count!=832: raise ValueError("HF pinned input count mismatch")
        for r in rows:
            e=evidence(r["URL"],source,name=r["Outlet"],country_hint=r["Country"],
                       region_hint=r["Region"],evidence=HF)
            if e: out.append(e)
    else: raise ValueError("unknown source")
    return out,count

def subtype_query(roots):
    return ("PREFIX wd: <http://www.wikidata.org/entity/>\n"
            "PREFIX wdt: <http://www.wikidata.org/prop/direct/>\n"
            "SELECT DISTINCT ?item ?type ?root ?site WHERE { VALUES ?root { "+
            " ".join("wd:"+c for c in roots)+
            " } ?type wdt:P279+ ?root. ?item wdt:P31 ?type; wdt:P856 ?site. }")

def get_subtypes(source,endpoint):
    roots=v1.GROUPS["news" if source=="news_subtypes" else "consulting"]
    query=subtype_query(roots)
    raw=read_url(endpoint+"?"+urlencode({"query":query}))
    records=json.loads(raw)["results"]["bindings"]
    if not records: raise ValueError("empty subtype directory")
    out=[]
    for row in records:
        item,typ,root=(row[k]["value"].rsplit("/",1)[-1] for k in ("item","type","root"))
        if root not in roots or any(not re.fullmatch(r"Q[1-9][0-9]*",q) for q in (item,typ)):
            raise ValueError("invalid subtype evidence")
        e=evidence(row["site"]["value"],source,item=item,type=typ,root=root,
                   evidence="https://www.wikidata.org/wiki/"+item)
        if e: out.append(e)
    if not out: raise ValueError("no valid subtype hosts")
    return {"source":source,"status":"ok","endpoint":endpoint,"query":query,
            "response_sha256":sha(raw),"rows":len(records),"records":out,**SOURCE_INFO[source]}

def fetch(path):
    result=[]
    for source,url in (("crosswire",CROSSWIRE),("hf_outlets",HF)):
        try:
            raw=read_url(url); records,count=static_directory(source,raw)
            obj={"source":source,"status":"ok","response_sha256":sha(raw),
                 "rows":count,"records":records,**SOURCE_INFO[source]}
        except Exception as exc:
            print("ADDITIONAL_DIRECTORY_BLOCKED",source,type(exc).__name__,flush=True)
            obj={"source":source,"status":"unavailable","records":[],**SOURCE_INFO[source]}
        result.append(obj)
        print("ADDITIONAL_DIRECTORY",source,obj["status"],len(obj["records"]),flush=True)
    for source in ("news_subtypes","consulting_subtypes"):
        for endpoint in v1.ENDPOINTS:
            try:
                obj=get_subtypes(source,endpoint)
                break
            except Exception as exc:
                print("ADDITIONAL_DIRECTORY_BLOCKED",source,type(exc).__name__,flush=True)
        else:
            obj={"source":source,"status":"unavailable","records":[],**SOURCE_INFO[source]}
        result.append(obj)
        print("ADDITIONAL_DIRECTORY",source,obj["status"],len(obj["records"]),flush=True)
    with path.open("x",encoding="utf8") as f:
        json.dump(result,f,ensure_ascii=False,separators=(",",":"))

def enrich(report,sources,count=v1.EXPECTED_COUNT,urls=v1.EXPECTED_CANDIDATE_URLS):
    rows=report["candidates"]
    if (report.get("edition")!=v1.EDITION or report.get("publishable") is not False or
            report.get("catalog_approved") is not False or len(rows)!=count or
            len({r["host"] for r in rows})!=count or sum(r["candidate_urls"] for r in rows)!=urls):
        raise ValueError("v1 reconciliation failed")
    by=collections.defaultdict(list)
    for d in sources:
        if d["status"]=="ok":
            for e in d["records"]:
                by[e["host"]].append({k:v for k,v in e.items() if k!="host"})
    stats={s:{"domains":0,"candidate_urls":0,"recurrent":0,"occasional":0} for s in v1.STATES}
    matches=collections.Counter(); previous=collections.Counter(); corroborated=0; new_positive=0; country_hints=0
    out=[]
    for r in rows:
        if r.get("monitoring_enabled") is not False: raise ValueError("unexpected activation")
        prior=r["qualification_status"]
        old=r["directory_evidence"]
        ev=by.get(v1.host_key(r["host"]),[])
        root={e["source"] for e in ev if e["root_match"]}
        for s in root: matches[s]+=1
        positive=bool(root & {"crosswire","hf_outlets","news_subtypes"})
        blocked=any(e["source"]=="consulting_subtypes" for e in ev)
        academic=any(e["group"]=="academic" and e["root_match"] for e in old)
        old_positive=prior in ("editorial_direct_evidence","editorial_directory_evidence")
        if prior.startswith("excluded_") or prior=="blocked_consultancy_signal":
            state=prior
        elif blocked:
            state="blocked_consultancy_signal"
        elif positive and (academic or prior=="conflicting_identity_review"):
            state="conflicting_identity_review"
        elif old_positive:
            state=prior
        elif positive:
            state="editorial_directory_evidence"
            new_positive+=1
        elif prior=="unresolved" and ev:
            state="institutional_or_path_signal"
        else:
            state=prior
        if state in ("editorial_direct_evidence","editorial_directory_evidence"):
            families=set(root & {"crosswire","hf_outlets"})
            if any(e["group"]=="news" and e["root_match"] for e in old) or "news_subtypes" in root:
                families.add("wikidata")
            if r.get("official_review_evidence"): families.add("direct")
            if len(families)>=2: corroborated+=1
        hints=sorted({e["country_hint"] for e in ev if e.get("root_match") and e.get("country_hint")})
        if hints: country_hints+=1
        b=stats[state]; b["domains"]+=1; b["candidate_urls"]+=r["candidate_urls"]; b[r["priority"]]+=1
        previous[prior+" -> "+state]+=1
        out.append({**r,"qualification_v1_status":prior,"qualification_status":state,
                    "additional_directory_evidence":ev,"directory_country_hints":hints,
                    "country_status":"pending","monitoring_enabled":False})
    if sum(v["domains"] for v in stats.values())!=count or sum(v["candidate_urls"] for v in stats.values())!=urls:
        raise ValueError("v2 reconciliation failed")
    out.sort(key=lambda r:(v1.STATES.index(r["qualification_status"]),r["priority"]!="recurrent",
                           -r["score_partial_85"],-r["candidate_urls"],r["host"]))
    return {**report,"edition":EDITION,"previous_qualification_sha256":V1_SHA,
            "additional_directories":[{k:v for k,v in s.items() if k!="records"} for s in sources],
            "additional_root_matches":dict(matches),"status_counts":stats,
            "status_transitions":dict(previous),"new_editorial_signals":new_positive,
            "editorial_matches_multiple_evidence_families":corroborated,
            "domains_with_country_hints":country_hints,"candidates":out}

def persist(path):
    store=build_store(); assert_ready(store)
    data=store.read(v1.TARGET)
    if len(data)!=V1_BYTES or sha(data)!=V1_SHA: raise RuntimeError("qualification v1 integrity failure")
    report=enrich(json.loads(gzip.decompress(data)),json.loads(path.read_text(encoding="utf8")))
    blob=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    if not 0<len(blob)<=v1.MAX_OUTPUT: raise RuntimeError("private object exceeds size envelope")
    create_verified(store,TARGET,blob)
    print("MARKET_QUALIFICATION_V2_VERIFIED",json.dumps({k:v for k,v in report.items()
        if k not in ("candidates","directory_queries","additional_directories","approved_sources")},sort_keys=True))
    print("MARKET_QUALIFICATION_V2_OBJECT",len(blob),sha(blob))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("fetch","persist"))
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    try:
        if args.action=="fetch": fetch(args.path)
        else: persist(args.path)
    except Exception as exc:
        print("MARKET_QUALIFICATION_V2_BLOCKED",type(exc).__name__)
        raise SystemExit(1) from None

if __name__=="__main__": main()
