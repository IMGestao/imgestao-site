"""Re-enrich the existing Reuters candidate sample; never query BigQuery.

Reads existing private R2 snapshot, fetches only previously accessible URLs,
writes a new immutable compact report and does not retain HTML.
"""
from collections import Counter
import gzip
import json
import os
from hub.market.r2_market_cutover import build_store, create_verified
from hub.market.reuters_copyright_pilot import KEY, fetch
from hub.market.copyright_enrichment import enrich

OUTPUT_KEY="silver/market/copyright-pilot/v2/reuters-2026-11-01-roles.json.gz"
MAX_FETCHES=86

def analyze(original, fetcher=fetch, extractor=enrich):
    records=original["records"]
    selected=[r for r in records if r.get("fetch_status")=="ok"]
    if len(records)>100 or len(selected)>MAX_FETCHES:
        raise RuntimeError("sample exceeds pilot bounds")
    counts=Counter()
    role_counts=Counter()
    evidence_counts=Counter()
    outcomes=[]
    for item in selected:
        url=item["source"]["url"]
        markup,status=fetcher(url)
        result={"url":url,"fetch_status":status}
        counts[status]+=1
        if markup is not None:
            claims=extractor(url,markup)["role_claims"]
            result["claims"]=claims
            role_counts.update({c["role"] for c in claims})
            evidence_counts.update({c["evidence"] for c in claims})
        outcomes.append(result)
    return {"schema":2,"source_key":KEY,"date":original.get("date"),
            "attempted":len(selected),"fetch_status":dict(counts),
            "roles_per_page":dict(role_counts),"evidence_per_page":dict(evidence_counts),
            "records":outcomes,"publishable":False,"complete":False}

def main():
    if os.environ.get("REUTERS_ROLES_APPROVED")!="yes":
        raise SystemExit("pilot not authorized")
    store=build_store()
    original=json.loads(gzip.decompress(store.read(KEY)))
    import trafilatura
    def extract(url,markup):
        return enrich(url,markup,trafilatura_module=trafilatura)
    report=analyze(original,extractor=extract)
    payload=gzip.compress(json.dumps(report,sort_keys=True,ensure_ascii=False).encode(),mtime=0)
    create_verified(store,OUTPUT_KEY,payload)
    print("REUTERS_ROLES_REPORT",json.dumps({
        "attempted":report["attempted"],"fetch_status":report["fetch_status"],
        "roles_per_page":report["roles_per_page"],"evidence_per_page":report["evidence_per_page"],
        "stored_bytes":len(payload),"private_key":OUTPUT_KEY,
        "bigquery_queries":0,"publishable":False},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
