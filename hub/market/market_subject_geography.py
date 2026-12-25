"""Build subject geography and public link navigation from the verified weekly cube."""
import json
import os
from pathlib import Path
from collections import Counter, defaultdict
from hub.market import agency_week_cube as cube, publisher_regions as geo
from hub.market.market_region_drilldown import public_link, public_title
from hub.market.subject_geography import classify, classify_primary, normalize
from hub.market.r2_market_cutover import assert_ready, build_store, sha

# This evidence refers to this article, not every story from the same domain.
REVIEWED={
 "https://www.ewn.co.za/2026/11/06/dolly-partons-manager-drops-lawsuit-against-nephew-us-media":{
  "title":"Dolly Parton's manager drops lawsuit against nephew: US media",
  "country":"US",
  "evidence":"Public article tag United States of America (USA); article reports civil proceedings dismissed in Nashville court.",
  "reviewed_on":"2026-12-22"
 }
}
DIR="market-subject-geography"

def compact(value):
    return json.dumps(value,separators=(",",":"),ensure_ascii=False).encode()

def project(store,destination):
    raw=store.read(cube.KEY)
    if sha(raw)!=geo.CUBE_SHA:raise ValueError("cube hash")
    parent=cube.g.unpacked(raw)
    indices={(d,tuple(a),c,s):i for i,(d,a,c,s,n) in enumerate(parent["cells"])}
    sources,_=cube.g.read_week(store)
    groups=defaultdict(list)
    evidence=Counter()
    baseline_evidence=Counter()
    refinement=Counter()
    matrix=[[0]*len(geo.CODES) for _ in parent["cells"]]
    seen_reviews=set()
    def observe(key,url):
        source=sources[url]
        review=REVIEWED.get(url)
        if review:
            if normalize(source.get("title"))!=normalize(review["title"]):raise ValueError("review identity")
            seen_reviews.add(url)
        # Existing Silver has title/description only. No inference from domain or agency.
        baseline=classify(source.get("title"),source.get("description"),reviewed=review["country"] if review else None)
        region,countries,method,secondary=classify_primary(source.get("title"),source.get("description"),reviewed=review["country"] if review else None,baseline=baseline)
        baseline_evidence[baseline[2]]+=1
        if baseline[2]=="ambiguous":refinement[method]+=1
        if baseline[2]!="ambiguous" and (region,countries,method)!=baseline:raise ValueError("nonambiguous baseline changed")
        if set(countries)&set(secondary) or any(c not in geo.REGION for c in secondary):raise ValueError("secondary countries")
        if method in ("event_location","primary_subject") and len(countries)!=1:raise ValueError("principal country")
        if countries and any(geo.REGION[c]!=region for c in countries):raise ValueError("principal region")
        i=indices[key]
        matrix[i][geo.CODES.index(region)]+=1
        evidence[method]+=1
        link=public_link(url)
        groups[region].append([i,link,public_title(source.get("title")) if link else None,countries,method,secondary])
    cells,summary=cube.reconcile_week(store,observe)
    if (summary["total"]!=14203 or len(indices)!=812 or seen_reviews!=set(REVIEWED) or
        [[d,list(a),c,s,cells[d,a,c,s]] for d,a,c,s in sorted(cells)]!=parent["cells"] or
        any(sum(row)!=parent["cells"][i][4] for i,row in enumerate(matrix))):
        raise ValueError("reconciliation")
    signature=sha(compact(matrix))
    totals=dict(zip(geo.CODES,map(sum,zip(*matrix))))
    counts={method:evidence[method] for method in ("reviewed","structured","context","event_location","primary_subject","context_refined","ambiguous","insufficient")}
    if totals["XX"]!=counts["ambiguous"]+counts["insufficient"]:raise ValueError("unknown reconciliation")
    if baseline_evidence["ambiguous"]!=1240 or sum(refinement.values())!=1240:raise ValueError("baseline ambiguous count")
    audit=dict(previousAmbiguous=1240,resolved=1240-counts["ambiguous"],remaining=counts["ambiguous"])
    if audit["resolved"]!=counts["event_location"]+counts["primary_subject"]+counts["context_refined"]:raise ValueError("refinement reconciliation")
    doc=dict(schema=2,basis="subject",method="country_primary_v2",cubeSha256=geo.CUBE_SHA,regionsSha256=signature,
             codes=geo.CODES,rows=matrix,evidence=counts,refinement=audit,source=dict(runId=int(os.environ["GITHUB_RUN_ID"])))
    destination.mkdir(parents=True,exist_ok=True)
    (destination/"subject-origins.json").write_bytes(compact(doc))
    manifest=dict(schema=2,basis="subject",cubeSha256=geo.CUBE_SHA,regionsSha256=signature,total=summary["total"],period=parent["period"],regions={})
    links=set()
    for code in geo.CODES:
        records=sorted(groups[code],key=lambda r:(r[0],r[1] or "",r[2] or ""))
        for row in records:
            if row[1]:
                if row[1] in links:raise ValueError("duplicate link")
                links.add(row[1])
        data=dict(schema=2,region=code,basis="subject",cubeSha256=geo.CUBE_SHA,regionsSha256=signature,records=records)
        payload=compact(data)
        (destination/(code+".json")).write_bytes(payload)
        manifest["regions"][code]=dict(count=len(records),links=sum(r[1] is not None for r in records),titles=sum(r[2] is not None for r in records),sha256=sha(payload))
    (destination/"manifest.json").write_bytes(compact(manifest))
    if len(links)!=14166 or sum(totals.values())!=14203:raise ValueError("coverage changed")
    print("SUBJECT_GEOGRAPHY_RECONCILED",json.dumps(dict(totals=totals,evidence=counts,signature=signature,links=len(links),refinement=audit),sort_keys=True))
    return doc

if __name__=="__main__":
    try:
        store=build_store()
        assert_ready(store)
        project(store,Path(os.environ["RUNNER_TEMP"])/DIR)
    except Exception as exc:
        print("SUBJECT_GEOGRAPHY_BLOCKED",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
