"""Market qualification V3 using a complete, rate-limited Media Cloud Directory export.

Only public directory metadata travels from Media Cloud; candidate names never do.
No news story endpoint, publisher crawl, activation, or BigQuery query.
"""
import argparse
import collections
import gzip
import json
import math
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs,urlencode,urlsplit
from urllib.request import HTTPRedirectHandler,Request,build_opener
from hub.market import market_qualification as v1
from hub.market import market_qualification_v2 as v2
from hub.market.r2_market_cutover import assert_ready,build_store,create_verified,sha

ENDPOINT="https://search.mediacloud.org/api/sources/sources/"
COLLECTIONS_ENDPOINT="https://search.mediacloud.org/api/sources/collections/"
DIRECTORY_HITS_PER_REQUEST=2
PLATFORM="online_news"
PAGE_LIMIT=1000
ACTIVE_PAGE_LIMIT=5000
MAX_CALLS=250
MAX_PAGE=8*1024*1024
MAX_DIRECTORY=64*1024*1024
MIN_INTERVAL=31  # conservative default: no more than 2 requests/minute
EDITION="market-qualification-202611-v3"
TARGET="silver/market/"+EDITION+".json.gz"
V2_BYTES=450631
V2_SHA="06c2ddf98101dda16e17c38215bd5457eb134d14046a1d563707fd4dc535ea30"
ATTRIBUTION="Media Cloud Directory (https://www.mediacloud.org/media-cloud-directory); source metadata only, not an editorial reliability rating."

class DirectoryError(RuntimeError):
    def __init__(self,status):
        self.status=status
        super().__init__("Media Cloud HTTP failure")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # Do not send Authorization to a redirected endpoint.
        raise DirectoryError(code)

def credential():
    token=os.environ.get("MEDIACLOUD_API_KEY","").strip()
    if not token:
        raise RuntimeError("MEDIACLOUD_CREDENTIAL_MISSING")
    if "\r" in token or "\n" in token:
        raise RuntimeError("MEDIACLOUD_CREDENTIAL_FORMAT_INVALID")
    return token

def fetch_page(token,offset,limit):
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=ACTIVE_PAGE_LIMIT:
        raise ValueError("invalid pagination")
    return fetch_metadata(token,ENDPOINT,{"platform":PLATFORM,"limit":limit,"offset":offset})

def fetch_metadata(token,endpoint,params=None):
    if endpoint not in (ENDPOINT,COLLECTIONS_ENDPOINT,COLLECTIONS_ENDPOINT+"geo_collections/"):
        raise ValueError("unexpected directory endpoint")
    url=endpoint+("?" + urlencode(params) if params else "")
    req=Request(url,headers={"Authorization":"Token "+token,"Accept":"application/json",
        "User-Agent":"IMKnowledgeHub/1.0 (https://imgestao.com.br; directory research)"})
    try:
        with build_opener(NoRedirect()).open(req,timeout=45) as response:
            raw=response.read(MAX_PAGE+1)
    except HTTPError as err:
        raise DirectoryError(err.code) from None
    if not 0<len(raw)<=MAX_PAGE: raise ValueError("invalid page bytes")
    return json.loads(raw),sha(raw)

def next_offset(value,offset,count):
    if value is None:
        return None
    if not isinstance(value,str): raise ValueError("invalid next link")
    u=urlsplit(value)
    if ((u.scheme and u.scheme!="https") or
            (u.netloc and u.netloc!="search.mediacloud.org") or
            u.path not in ("","/api/sources/sources/")):
        raise ValueError("untrusted next link")
    q=parse_qs(u.query)
    if q.get("platform",[PLATFORM])!=[PLATFORM]:
        raise ValueError("platform changed in next link")
    vals=q.get("offset",[])
    if len(vals)!=1 or not vals[0].isdigit(): raise ValueError("next offset missing")
    nxt=int(vals[0])
    if nxt!=offset+count: raise ValueError("incomplete or overlapping page")
    return nxt

def checked_page(page,offset,expected_total=None):
    count=page["count"]; rows=page["results"]
    if (type(count) is not int or count<=0 or not isinstance(rows,list) or
            not 1<=len(rows)<=ACTIVE_PAGE_LIMIT or offset+len(rows)>count):
        raise ValueError("invalid directory count/page")
    if expected_total is not None and count!=expected_total:
        raise ValueError("directory changed during collection")
    nxt=next_offset(page["next"],offset,len(rows))
    if (nxt is None)!=(offset+len(rows)==count):
        raise ValueError("pagination count inconsistent")
    return count,rows,nxt

def compact_record(row):
    srcid=row.get("id"); platform=row.get("platform")
    if type(srcid) is not int or srcid<=0 or platform!=PLATFORM:
        raise ValueError("unexpected directory source id or platform")
    # No notes, feed content, story URLs, or other fields.
    record={"id":srcid,"platform":platform}
    for k in ("name","domain","homepage","label","media_type","pub_country","pub_state",
              "primary_language","url_search_string"):
        value=row.get(k)
        if isinstance(value,str) and len(value)<=2048:
            record[k]=value
    if type(row.get("stories_per_week")) is int and row["stories_per_week"]>=0:
        record["stories_per_week"]=row["stories_per_week"]
    return record

def probe(fetch,token):
    page,digest=fetch(token,0,PAGE_LIMIT)
    count,rows,nxt=checked_page(page,0)
    compact=[compact_record(r) for r in rows]
    if len({r["id"] for r in compact})!=len(compact):
        raise ValueError("duplicate id")
    estimate=math.ceil(count/len(rows))
    return {"available_sources":count,"first_page_results":len(rows),"estimated_requests":estimate,
            "within_request_cap":estimate<=MAX_CALLS,"request_cap":MAX_CALLS,
            "page_sha256":digest,"minimum_interval_seconds":MIN_INTERVAL,
            "first_page_root_homepages":sum(v1.website_key(r.get("homepage"))[1] for r in compact)}

def collect(fetch,token,sleep=time.sleep):
    records=[]; seen=set(); hashes=[]; offset=0; total=None; page_calls=0
    while True:
        if page_calls>=MAX_CALLS:
            raise RuntimeError("MEDIACLOUD_REQUEST_CAP_REACHED")
        if page_calls: sleep(MIN_INTERVAL)
        page,digest=fetch(token,offset,PAGE_LIMIT)
        page_calls+=1; hashes.append(digest)
        total,rows,nxt=checked_page(page,offset,total)
        if page_calls==1 and math.ceil(total/len(rows))>MAX_CALLS:
            raise RuntimeError("MEDIACLOUD_PLAN_EXCEEDS_REQUEST_CAP")
        for row in rows:
            compact=compact_record(row)
            if compact["id"] in seen: raise ValueError("duplicate source id across pages")
            seen.add(compact["id"]); records.append(compact)
        if page_calls==1 or page_calls%10==0 or nxt is None:
            print("MEDIACLOUD_PROGRESS",page_calls,len(records),total,flush=True)
        if nxt is None: break
        offset=nxt
    if len(records)!=total or len(seen)!=total:
        raise ValueError("directory reconciliation failed")
    return {"source":"mediacloud_directory","attribution":ATTRIBUTION,
        "endpoint":ENDPOINT,"platform":PLATFORM,"complete":True,"directory_count":total,
        "api_requests":page_calls,"response_page_hashes":hashes,
        "records":sorted(records,key=lambda r:r["id"])}

def weekly_rank(row):
    if "stories_per_week" not in row:
        raise ValueError("weekly observation metric missing")
    value=row["stories_per_week"]
    if value is None: return -1  # documented backend ordering: nulls last
    if type(value) is not int or value<0: raise ValueError("invalid weekly observation metric")
    return value

def check_ordered(rows,previous=None):
    ranks=[weekly_rank(r) for r in rows]
    if any(a<b for a,b in zip(ranks,ranks[1:])) or (previous is not None and previous<ranks[0]):
        raise ValueError("Media Cloud weekly ordering not confirmed")
    return ranks

def active_probe(fetch,token):
    page,digest=fetch(token,0,ACTIVE_PAGE_LIMIT)
    count,rows,nxt=checked_page(page,0)
    ranks=check_ordered(rows)
    records=[compact_record(r) for r in rows]
    if len({r["id"] for r in records})!=len(records):
        raise ValueError("duplicate id in active probe")
    return {"global_directory_count":count,"page_requested":ACTIVE_PAGE_LIMIT,
            "page_received":len(rows),"positive_weekly_rows":sum(r>0 for r in ranks),
            "first_page_boundary_seen":any(r<=0 for r in ranks),
            "ordering_verified_first_page":True,"page_sha256":digest,
            "request_cap":MAX_CALLS,"minimum_interval_seconds":MIN_INTERVAL}

def collect_active(fetch,token,sleep=time.sleep):
    """Read the complete provider-ordered prefix of sources with >0 indexed stories/week.

    This is a defined active subset, not a complete global directory export.
    Public source list backend orders stories_per_week DESC NULLS LAST.
    Verify order and reconcile each page; never infer nonmatches are not publishers.
    """
    records=[]; seen=set(); hashes=[]; offset=0; total=None; previous=None; page_calls=0; boundary=False
    while True:
        if page_calls>=MAX_CALLS:
            raise RuntimeError("MEDIACLOUD_REQUEST_CAP_REACHED")
        if page_calls: sleep(MIN_INTERVAL)
        page,digest=fetch(token,offset,ACTIVE_PAGE_LIMIT)
        page_calls+=1; hashes.append(digest)
        total,rows,nxt=checked_page(page,offset,total)
        ranks=check_ordered(rows,previous)
        for row,rank in zip(rows,ranks):
            compact=compact_record(row)
            if compact["id"] in seen: raise ValueError("duplicate source id across pages")
            seen.add(compact["id"])
            if rank>0:
                records.append(compact)
            else:
                boundary=True
        previous=ranks[-1]
        if page_calls==1 or page_calls%5==0 or boundary or nxt is None:
            print("MEDIACLOUD_ACTIVE_PROGRESS",page_calls,len(records),len(seen),total,flush=True)
        if boundary or nxt is None: break
        offset=nxt
    if not records or (not boundary and len(seen)!=total):
        raise ValueError("active directory boundary not established")
    return {"source":"mediacloud_directory","attribution":ATTRIBUTION,
        "endpoint":ENDPOINT,"platform":PLATFORM,"complete":True,
        "scope":"positive_stories_per_week_ordered_prefix",
        "global_directory_complete":len(seen)==total,
        "global_directory_count":total,"active_scope_boundary_seen":boundary,
        "directory_count":len(records),"rows_examined":len(seen),"api_requests":page_calls,
        "response_page_hashes":hashes,"records":sorted(records,key=lambda r:r["id"])}


def national_plan(request,token,sleep=time.sleep):
    # Source list ordering is not stable across equal weekly observations.
    # Never page through it; request geographically scoped, complete single pages.
    geo,geo_hash=request(token,COLLECTIONS_ENDPOINT+"geo_collections/",None)
    sleep(MIN_INTERVAL)
    listing,list_hash=request(token,COLLECTIONS_ENDPOINT,{"platform":PLATFORM,"offset":0,"limit":ACTIVE_PAGE_LIMIT})
    countries=geo["countries"]
    if not isinstance(countries,list) or not countries:
        raise ValueError("invalid geography catalogue")
    ids=[x["country"]["national_tags_id"] for x in countries]
    if any(type(x) is not int or x<=0 for x in ids) or len(set(ids))!=len(ids):
        raise ValueError("invalid geography catalogue")
    rows=listing["results"]
    if (type(listing["count"]) is not int or listing["count"]!=len(rows) or
            len(rows)>ACTIVE_PAGE_LIMIT or listing["next"] is not None):
        raise ValueError("collection catalogue exceeds single-page envelope")
    by={}
    for r in rows:
        cid=r["id"]; count=r["source_count"]
        if (type(cid) is not int or cid<=0 or cid in by or type(count) is not int or count<0
                or r["platform"]!=PLATFORM or type(r["public"]) is not bool):
            raise ValueError("invalid collection catalogue")
        if r["public"]: by[cid]=count
    selected=[{"id":i,"catalogue_source_count":by[i]} for i in sorted(ids) if i in by and by[i]>0]
    absent=sum(i not in by for i in ids); empty=sum(i in by and by[i]==0 for i in ids)
    if not selected:
        raise ValueError("no matching public national collections")
    oversize=sum(r["catalogue_source_count"]>ACTIVE_PAGE_LIMIT for r in selected)
    calls=2+len(selected)
    return {"scope":"all_nonempty_public_national_geography_collections",
        "national_geographies":len(ids),"public_nonempty_collections":len(selected),
        "unavailable_national_collections":absent,"empty_national_collections":empty,
        "catalogue_collections":len(rows),"catalogue_source_memberships":sum(r["catalogue_source_count"] for r in selected),
        "maximum_collection_size":max(r["catalogue_source_count"] for r in selected),
        "oversize_collections":oversize,"estimated_requests":calls,
        "estimated_quota_hits":calls*DIRECTORY_HITS_PER_REQUEST,"request_cap":MAX_CALLS,
        "within_envelope":calls<=MAX_CALLS and oversize==0,
        "response_page_hashes":[geo_hash,list_hash],"collections":selected}

def collect_national(request,token,sleep=time.sleep):
    plan=national_plan(request,token,sleep)
    summary={k:v for k,v in plan.items() if k not in ("collections","response_page_hashes")}
    print("MEDIACLOUD_COLLECTION_PLAN",json.dumps(summary,sort_keys=True),flush=True)
    if not plan["within_envelope"]:
        raise RuntimeError("MEDIACLOUD_COLLECTION_PLAN_EXCEEDS_ENVELOPE")
    by={}; memberships=collections.defaultdict(list); hashes=plan["response_page_hashes"][:]
    collected=[]; total=0
    for c in plan["collections"]:
        sleep(MIN_INTERVAL)
        # A single page per collection avoids offset ordering ties and overlapping pages.
        cid=c["id"]
        page,digest=request(token,ENDPOINT,{"platform":PLATFORM,"collection_id":cid,"offset":0,"limit":ACTIVE_PAGE_LIMIT})
        count=page["count"]; rows=page["results"]
        if (type(count) is not int or count<0 or not isinstance(rows,list) or count!=len(rows)
                or count>ACTIVE_PAGE_LIMIT or page["next"] is not None):
            raise ValueError("collection source page incomplete")
        if count!=c["catalogue_source_count"]:
            raise ValueError("collection count changed since plan")
        seen=set()
        for row in rows:
            r=compact_record(row); ident=r["id"]
            if ident in seen: raise ValueError("duplicate source id within collection")
            if ident in by:
                # Weekly observation values may change between collection requests, not identity.
                a={k:v for k,v in by[ident].items() if k!="stories_per_week"}
                b={k:v for k,v in r.items() if k!="stories_per_week"}
                if a!=b: raise ValueError("directory source metadata conflict")
            else: by[ident]=r
            seen.add(ident); memberships[ident].append(cid)
        collected.append({"collection_id":cid,"count":count,"sha256":digest})
        hashes.append(digest); total+=count
        if len(collected)==1 or len(collected)%10==0 or len(collected)==len(plan["collections"]):
            print("MEDIACLOUD_COLLECTION_PROGRESS",len(collected),len(plan["collections"]),len(by),total,flush=True)
    if (len(collected)!=len(plan["collections"]) or total!=plan["catalogue_source_memberships"]
            or sum(len(x) for x in memberships.values())!=total or not by):
        raise ValueError("collection reconciliation failed")
    records=[{**by[i],"collection_ids":memberships[i]} for i in sorted(by)]
    return {"source":"mediacloud_directory","attribution":ATTRIBUTION,"endpoint":ENDPOINT,
        "platform":PLATFORM,"complete":True,"scope":plan["scope"],"global_directory_complete":False,
        "global_directory_count":None,"directory_count":len(by),"rows_examined":total,
        "api_requests":len(hashes),"estimated_quota_hits":len(hashes)*DIRECTORY_HITS_PER_REQUEST,
        "national_plan":summary,"collected_collections":collected,
        "response_page_hashes":hashes,"records":records}

def directory_index(directory):
    if directory.get("complete") is not True or directory.get("source")!="mediacloud_directory":
        raise ValueError("expected complete Media Cloud export")
    records=directory["records"]
    if len(records)!=directory["directory_count"] or len({r["id"] for r in records})!=len(records):
        raise ValueError("directory count mismatch")
    by=collections.defaultdict(list)
    for r in records:
        site=r.get("homepage")
        h,root=v1.website_key(site)
        name=v1.host_key(r.get("domain") or r.get("name"))
        # Homepage exact root is a stronger identity signal, not a reliability claim.
        for key in set(x for x in (h,name) if x):
            root_match=bool(key==h and root and not r.get("url_search_string"))
            by[key].append({**r,"match_basis":"root_homepage" if root_match else
                            ("homepage_path_or_child" if key==h else "directory_domain"),
                            "root_match":root_match,
                            "evidence":ENDPOINT+str(r["id"])+"/"})
    for key in by: by[key].sort(key=lambda r:r["id"])
    return by

def enrich(report,directory,count=v1.EXPECTED_COUNT,urls=v1.EXPECTED_CANDIDATE_URLS):
    rows=report["candidates"]
    if (report.get("edition")!=v2.EDITION or report.get("publishable") is not False or
            report.get("catalog_approved") is not False or report.get("active_sources")!=0 or
            len(rows)!=count or len({r["host"] for r in rows})!=count or
            sum(r["candidate_urls"] for r in rows)!=urls):
        raise ValueError("V2 reconciliation failed")
    by=directory_index(directory)
    stats={s:{"domains":0,"candidate_urls":0,"recurrent":0,"occasional":0} for s in v1.STATES}
    transitions=collections.Counter()
    root_matches=weak_matches=new_positive=multiple_ids=country_hints=corroborated=0
    out=[]
    for r in rows:
        if r.get("monitoring_enabled") is not False: raise ValueError("unexpected activation")
        prior=r["qualification_status"]; state=prior
        ev=by.get(v1.host_key(r["host"]),[])
        strong=any(e["root_match"] for e in ev)
        root_matches+=int(strong); weak_matches+=int(bool(ev) and not strong)
        multiple_ids+=int(len(ev)>1)
        alpha3=sorted({e["pub_country"] for e in ev if e["root_match"] and
                       re.fullmatch(r"[A-Z]{3}",e.get("pub_country",""))})
        country_hints+=int(bool(alpha3))
        positive=prior in ("editorial_direct_evidence","editorial_directory_evidence")
        # Existing exclusions and blocked consultancy evidence remain hard gates.
        if prior.startswith("excluded_") or prior=="blocked_consultancy_signal":
            pass
        elif strong and prior in ("noneditorial_directory_signal","conflicting_identity_review"):
            state="conflicting_identity_review"
        elif strong and not positive:
            state="editorial_directory_evidence"; new_positive+=1
        elif ev and prior=="unresolved":
            state="institutional_or_path_signal"
        if strong and positive and state in ("editorial_direct_evidence","editorial_directory_evidence"):
            corroborated+=1
        b=stats[state]; b["domains"]+=1; b["candidate_urls"]+=r["candidate_urls"]; b[r["priority"]]+=1
        transitions[prior+" -> "+state]+=1
        out.append({**r,"qualification_v2_status":prior,"qualification_status":state,
            "mediacloud_directory_evidence":ev,"mediacloud_country_hints_alpha3":alpha3,
            "country_status":"pending","editorial_reliability_status":"not_assessed",
            "monitoring_enabled":False})
    if sum(x["domains"] for x in stats.values())!=count or sum(x["candidate_urls"] for x in stats.values())!=urls:
        raise ValueError("V3 reconciliation failed")
    out.sort(key=lambda r:(v1.STATES.index(r["qualification_status"]),r["priority"]!="recurrent",
                           -r["score_partial_85"],-r["candidate_urls"],r["host"]))
    return {**report,"edition":EDITION,"previous_qualification_v2_sha256":V2_SHA,
        "mediacloud_directory":{k:v for k,v in directory.items() if k!="records"},
        "mediacloud_root_matches":root_matches,"mediacloud_weak_matches":weak_matches,
        "new_editorial_signals_v3":new_positive,"prior_editorial_matches_mediacloud":corroborated,
        "mediacloud_multiple_source_ids":multiple_ids,"mediacloud_country_hints":country_hints,
        "status_counts":stats,"status_transitions_v3":dict(transitions),"candidates":out}

def persist(path):
    store=build_store(); assert_ready(store)
    data=store.read(v2.TARGET)
    if len(data)!=V2_BYTES or sha(data)!=V2_SHA: raise RuntimeError("qualification V2 integrity failure")
    raw=path.read_bytes()
    if not 0<len(raw)<=MAX_DIRECTORY: raise ValueError("directory size exceeds envelope")
    directory=json.loads(raw)
    report=enrich(json.loads(gzip.decompress(data)),directory)
    report["mediacloud_export_sha256"]=sha(raw)
    blob=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    if not 0<len(blob)<=v1.MAX_OUTPUT: raise RuntimeError("private object exceeds size envelope")
    create_verified(store,TARGET,blob)
    summary={k:report[k] for k in ("edition","candidate_domains","candidate_urls","status_counts",
        "status_transitions_v3","mediacloud_root_matches","mediacloud_weak_matches",
        "new_editorial_signals_v3","prior_editorial_matches_mediacloud","mediacloud_multiple_source_ids",
        "mediacloud_country_hints","active_sources","catalog_approved","publishable")}
    summary.update(directory_count=directory["directory_count"],api_requests=directory["api_requests"],
                   directory_scope=directory.get("scope","full_directory"),
                   global_directory_count=directory.get("global_directory_count",directory["directory_count"]),
                   global_directory_complete=directory.get("global_directory_complete",True),
                   rows_examined=directory.get("rows_examined",directory["directory_count"]))
    print("MARKET_QUALIFICATION_V3_VERIFIED",json.dumps(summary,sort_keys=True),flush=True)
    print("MARKET_QUALIFICATION_V3_OBJECT",len(blob),sha(blob),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("probe","active-probe","collection-probe","fetch","active-fetch","collection-fetch","persist"))
    parser.add_argument("path",type=Path,nargs="?")
    args=parser.parse_args()
    try:
        if args.action=="probe":
            print("MEDIACLOUD_PROBE",json.dumps(probe(fetch_page,credential()),sort_keys=True))
        elif args.action=="active-probe":
            print("MEDIACLOUD_ACTIVE_PROBE",json.dumps(active_probe(fetch_page,credential()),sort_keys=True))
        elif args.action=="collection-probe":
            p=national_plan(fetch_metadata,credential())
            print("MEDIACLOUD_COLLECTION_PLAN",json.dumps({k:v for k,v in p.items() if k not in ("collections","response_page_hashes")},sort_keys=True))
        elif args.action in ("fetch","active-fetch","collection-fetch"):
            result=(collect_national(fetch_metadata,credential()) if args.action=="collection-fetch" else
                (collect_active if args.action=="active-fetch" else collect)(fetch_page,credential()))
            raw=json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
            if len(raw)>MAX_DIRECTORY: raise RuntimeError("directory export exceeds envelope")
            with args.path.open("xb") as f: f.write(raw)
            print("MEDIACLOUD_DIRECTORY_COMPLETE",result["directory_count"],result["api_requests"],sha(raw))
        else:
            persist(args.path)
    except Exception as exc:
        print("MEDIACLOUD_V3_BLOCKED",type(exc).__name__)
        if isinstance(exc,DirectoryError): print("MEDIACLOUD_HTTP_STATUS",exc.status)
        # Fixed diagnostic allowlist; never print returned rows, URL contents or provider messages.
        if type(exc) is ValueError and str(exc) in (
            "invalid pagination","invalid page bytes","invalid next link","untrusted next link",
            "platform changed in next link","next offset missing","incomplete or overlapping page",
            "invalid directory count/page","directory changed during collection","pagination count inconsistent",
            "unexpected directory source id or platform","duplicate source id across pages",
            "weekly observation metric missing","invalid weekly observation metric",
            "Media Cloud weekly ordering not confirmed","active directory boundary not established",
            "V3 reconciliation failed","V2 reconciliation failed",
            "invalid geography catalogue","collection catalogue exceeds single-page envelope",
            "invalid collection catalogue","no matching public national collections",
            "collection source page incomplete","collection count changed since plan",
            "duplicate source id within collection","directory source metadata conflict","collection reconciliation failed"):
            print("MEDIACLOUD_SAFE_DIAGNOSTIC",str(exc))
        if isinstance(exc,RuntimeError) and str(exc) in (
            "MEDIACLOUD_CREDENTIAL_MISSING","MEDIACLOUD_CREDENTIAL_FORMAT_INVALID",
            "MEDIACLOUD_REQUEST_CAP_REACHED","MEDIACLOUD_PLAN_EXCEEDS_REQUEST_CAP",
            "MEDIACLOUD_COLLECTION_PLAN_EXCEEDS_ENVELOPE"):
            print(str(exc))
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
