"""Qualify all observed market candidates; offline joins to public identity evidence."""
import argparse
import collections
import gzip
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from hub.market.r2_market_cutover import ARTIFACTS, assert_ready, build_store, create_verified, sha

EDITION = "market-qualification-202611-v1"
TARGET = "silver/market/" + EDITION + ".json.gz"
MONTH = ARTIFACTS[1]
EXPECTED_COUNT = 6995
EXPECTED_CANDIDATE_URLS = 41970
MAX_RESULT = 20 * 1024 * 1024
MAX_OUTPUT = 8 * 1024 * 1024
ENDPOINTS = ("https://query.wikidata.org/sparql", "https://qlever.dev/api/wikidata")
GROUPS = {
    "news": {"Q11032":"newspaper", "Q1153191":"online_newspaper",
             "Q17232649":"news_website", "Q192283":"news_agency", "Q1684600":"news_magazine"},
    "consulting": {"Q2089936":"consulting_company", "Q122229703":"management_consulting_company"},
    "academic": {"Q3918":"university", "Q737498":"academic_journal"},
}
# Prior editorial audit (issue #57) and market-catalog-assessment v1. A
# documented channel is not approval of rights, quality, ownership or coverage.
DIRECT = {
    "reuters.com":"https://reutersagency.com/content-delivery-platforms/reuters-connect/",
    "restofworld.org":"https://restofworld.org/about/licensing-style-guidelines/",
    "technologyreview.com":"https://www.technologyreview.com/terms-of-service/",
    "arstechnica.com":"https://arstechnica.com/rss-feeds/",
    "techcrunch.com":"https://techcrunch.com/terms-of-service/",
    "tecnoblog.net":"https://tecnoblog.net/sobre/rss/",
    "agenciabrasil.ebc.com.br":"https://agenciabrasil.ebc.com.br/sobre",
    "canaltech.com.br":"https://canaltech.com.br/sobre/",
    "sifted.eu":"https://sifted.eu/terms-of-use",
    "theregister.com":"https://www.theregister.com/Design/page/feeds",
    "asia.nikkei.com":"https://info.asia.nikkei.com/rss",
    "techinasia.com":"https://help.techinasia.com/support/solutions/folders/17000066071",
    "techcabal.com":"https://techcabal.com/terms-use/",
    "disruptafrica.com":"https://disruptafrica.com/2026/11/",
    "itnews.com.au":"https://www.itnews.com.au/page/copyright",
    "siliconangle.com":"https://siliconangle.com/about-us/",
    "economictimes.indiatimes.com":"https://economictimes.indiatimes.com/terms-conditions",
    "rtp.pt":"https://www.rtp.pt/noticias/",
    "ebizlatam.com":"https://ebizlatam.com/",
}
# Explicit corporate domains only; documented by the firms' own official pages.
# Subdomains are review flags, not automatic confirmed exclusions.
CONSULTANCIES = {
    "mckinsey.com":"https://www.mckinsey.com/about-us/overview/history-of-our-firm",
    "bcg.com":"https://www.bcg.com/brazil/client-consulting-work",
    "bain.com":"https://www.bain.com/about/",
    "falconi.com":"https://falconi.com/quem-somos/",
    "deloitte.com":"https://www.deloitte.com/us/en/services.html",
    "accenture.com":"https://www.accenture.com/en/about/company-index",
    "ey.com":"https://www.ey.com/pt_br/services/consulting",
    "kpmg.com":"https://kpmg.com/br/pt/services/advisory.html",
    "pwc.com":"https://www.pwc.com/us/en/services/consulting.html",
    "rolandberger.com":"https://www.rolandberger.com/en/about/overview",
    "oliverwyman.com":"https://www.oliverwyman.com/en/about-us/",
}
STATES = (
    "excluded_verified_consultancy", "excluded_verified_nonjournalism",
    "blocked_consultancy_signal", "conflicting_identity_review",
    "editorial_direct_evidence", "editorial_directory_evidence",
    "noneditorial_directory_signal", "institutional_or_path_signal", "unresolved",
)

def host_key(host):
    if not isinstance(host,str):
        return None
    try:
        host = host.strip().rstrip(".").lower().encode("idna").decode()
    except UnicodeError:
        return None
    if len(host)>253 or "." not in host or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", p)
            for p in host.split(".")):
        return None
    return host.removeprefix("www.")

def website_key(site):
    try:
        u=urlsplit(site)
        if u.scheme not in ("http","https") or u.username or u.password or u.port not in (None,80,443):
            return None,False
        return host_key(u.hostname), u.path in ("","/") and not u.query and not u.fragment
    except (ValueError,TypeError,AttributeError):
        return None,False

def query(classes):
    # Bulk public lookup, no private candidate host names sent to endpoints.
    return ("PREFIX wd: <http://www.wikidata.org/entity/>\n"
            "PREFIX wdt: <http://www.wikidata.org/prop/direct/>\n"
            "SELECT DISTINCT ?item ?type ?site WHERE { VALUES ?type { "
            + " ".join("wd:"+c for c in classes) +
            " } ?item wdt:P31 ?type; wdt:P856 ?site. }")

def fetch_group(group, endpoint):
    q=query(GROUPS[group])
    req=Request(endpoint+"?"+urlencode({"query":q}),headers={
        "Accept":"application/sparql-results+json",
        "User-Agent":"IMKnowledgeHub/1.0 (https://imgestao.com.br; public metadata research)"})
    with urlopen(req, timeout=30) as response:
        raw=response.read(MAX_RESULT+1)
    if len(raw)>MAX_RESULT:
        raise ValueError("directory response limit exceeded")
    records=json.loads(raw)["results"]["bindings"]
    if not isinstance(records,list) or not records:
        raise ValueError("empty or invalid directory")
    out=set()
    for row in records:
        item=row["item"]["value"].rsplit("/",1)[-1]
        typ=row["type"]["value"].rsplit("/",1)[-1]
        site=row["site"]["value"]
        if not re.fullmatch(r"Q[1-9][0-9]*",item) or typ not in GROUPS[group] or not isinstance(site,str):
            raise ValueError("invalid directory record")
        key,root=website_key(site)
        if key:
            out.add((key,item,typ,site,root))
    if not out or (group=="news" and len(out)<100):
        raise ValueError("unexpectedly small directory")
    return {"group":group,"status":"ok","endpoint":endpoint,"query":q,
            "response_sha256":sha(raw),"rows":len(records),
            "records":[list(x) for x in sorted(out)]}

def fetch_directory(path):
    groups=[]
    for group in GROUPS:
        for endpoint in ENDPOINTS:
            try:
                evidence=fetch_group(group,endpoint)
                break
            except Exception as exc:
                print("DIRECTORY_ATTEMPT_BLOCKED",group, type(exc).__name__,flush=True)
        else:
            evidence={"group":group,"status":"unavailable","records":[]}
        groups.append(evidence)
        print("DIRECTORY_GROUP",group,evidence["status"],len(evidence["records"]),flush=True)
    with path.open("x",encoding="utf8") as f:
        json.dump(groups,f,ensure_ascii=False,separators=(",",":"))

def directory_index(groups):
    by=collections.defaultdict(list)
    for g in groups:
        if g["status"]!="ok":
            continue
        for host,item,typ,site,root in g["records"]:
            by[host].append({"group":g["group"],"item":item,"type":typ,
                             "site":site,"root_match":root,"evidence":"https://www.wikidata.org/wiki/"+item})
    return by

def decision(row, evidence):
    key=host_key(row["host"])
    prior=row.get("status")
    direct=DIRECT.get(key)
    corporate=CONSULTANCIES.get(key)
    corporate_parent=next((c for c in CONSULTANCIES if key and key.endswith("."+c)),None)
    positive=any(e["group"]=="news" and e["root_match"] for e in evidence)
    consult=any(e["group"]=="consulting" for e in evidence)
    academic=any(e["group"]=="academic" and e["root_match"] for e in evidence)
    if corporate:
        return STATES[0],corporate
    if prior=="excluded_nonjournalism":
        return STATES[1],row.get("editorial_evidence")
    if corporate_parent or consult:
        return STATES[2],CONSULTANCIES.get(corporate_parent)
    if academic and (positive or direct):
        return STATES[3],direct
    if direct:
        return STATES[4],direct
    if positive:
        return STATES[5],None
    if academic:
        return STATES[6],None
    if row.get("editorial_type")=="institutional_suffix_unverified" or evidence:
        return STATES[7],None
    return STATES[8],None

def qualify(report, groups, count=EXPECTED_COUNT, urls=EXPECTED_CANDIDATE_URLS):
    rows=report["candidates"]
    if report.get("publishable") is not False or report.get("catalog_approved") is not False:
        raise ValueError("expected unpublished candidate snapshot")
    if len(rows)!=count or len({r["host"] for r in rows})!=count or sum(r["candidate_urls"] for r in rows)!=urls:
        raise ValueError("input reconciliation failed")
    if any(r.get("monitoring_enabled") is not False or r["priority"] not in ("recurrent","occasional")
           for r in rows):
        raise ValueError("unexpected input eligibility or priority")
    by=directory_index(groups)
    out=[]; stats={s:{"domains":0,"candidate_urls":0,"recurrent":0,"occasional":0} for s in STATES}
    for row in rows:
        evidence=by.get(host_key(row["host"]),[])
        state,official=decision(row,evidence)
        bucket=stats[state]
        bucket["domains"]+=1; bucket["candidate_urls"]+=row["candidate_urls"]; bucket[row["priority"]]+=1
        # Preserve original observations and identifiers. No alias merger.
        out.append({**row,"qualification_status":state,
                    "official_review_evidence":official,
                    "directory_evidence":evidence,
                    "rights_status":row.get("rights_status","pending"),
                    "editorial_reliability_status":"not_assessed",
                    "country_status":"pending",
                    "monitoring_enabled":False})
    if sum(x["domains"] for x in stats.values())!=count or sum(x["candidate_urls"] for x in stats.values())!=urls:
        raise ValueError("output reconciliation failed")
    out.sort(key=lambda r:(STATES.index(r["qualification_status"]),r["priority"]!="recurrent",
                           -r["score_partial_85"],-r["candidate_urls"],r["host"]))
    return {"edition":EDITION,"source_snapshot_sha256":MONTH[3],"candidate_domains":count,
            "candidate_urls":urls,"attribution":report["attribution"],
            "directory_attribution":"Wikidata structured data (CC0); not a reliability rating",
            "directory_queries":[{k:v for k,v in g.items() if k!="records"} for g in groups],
            "status_counts":stats,"approved_sources":[],"active_sources":0,
            "catalog_approved":False,"publishable":False,"candidates":out}

def persist(path):
    store=build_store()
    assert_ready(store)
    data=store.read(MONTH[1])
    if len(data)!=MONTH[2] or sha(data)!=MONTH[3]:
        raise RuntimeError("monthly snapshot integrity mismatch")
    report=qualify(json.loads(gzip.decompress(data)),json.loads(path.read_text(encoding="utf8")))
    blob=gzip.compress(json.dumps(report,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode(),mtime=0)
    if not 0<len(blob)<=MAX_OUTPUT:
        raise RuntimeError("private output exceeds approved small-object envelope")
    create_verified(store,TARGET,blob)
    # Log only aggregates, no candidate domains, source URLs, or credentials.
    print("MARKET_QUALIFICATION_VERIFIED",json.dumps({k:v for k,v in report.items()
          if k not in ("candidates","directory_queries","approved_sources")},sort_keys=True))
    print("MARKET_QUALIFICATION_OBJECT",len(blob),sha(blob))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("fetch-directory","qualify"))
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    try:
        if args.action=="fetch-directory":
            fetch_directory(args.path)
        else:
            persist(args.path)
    except Exception as exc:
        print("MARKET_QUALIFICATION_BLOCKED",type(exc).__name__)
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
