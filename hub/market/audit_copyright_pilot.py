"""Aggregate the existing Reuters copyright pilot from private R2; no BigQuery or HTTP."""
from collections import Counter
import gzip
import json
from urllib.parse import urlsplit
from hub.market.r2_market_cutover import build_store
from hub.market.reuters_copyright_pilot import KEY

def summarize(payload):
    data=json.loads(gzip.decompress(payload))
    records=data["records"]
    statuses=Counter(r.get("fetch_status","unknown") for r in records)
    accessible=[r for r in records if r.get("fetch_status")=="ok"]
    holder_status=Counter(r.get("enrichment",{}).get("copyright_holder_status","missing") for r in accessible)
    holders=Counter(h for r in accessible for h in r.get("enrichment",{}).get("copyright_holder_values",[]))
    metadata={k:sum(bool(r.get("enrichment",{}).get("metadata",{}).get(k)) for r in accessible)
              for k in ("title","author","date","sitename")}
    domains=Counter(urlsplit(r.get("source",{}).get("url","")).hostname or "unknown" for r in records)
    author_reuters=sum("reuters" in str(r.get("source",{}).get("author","")).casefold() for r in records)
    confirmed=sum(bool(r.get("enrichment",{}).get("copyright_holder_normalized")) for r in accessible)
    return {"total":len(records),"accessible":len(accessible),"fetch_status":dict(statuses),
            "copyright_status":dict(holder_status),"copyright_holder_values":dict(holders.most_common(20)),
            "metadata_coverage":metadata,"distinct_domains":len(domains),
            "top_domains":domains.most_common(15),"gdelt_author_reuters":author_reuters,
            "confirmed_reuters_copyright":confirmed,"limitations":"No original HTML retained; other meta tags not inspected"}

def main():
    store=build_store()
    summary=summarize(store.read(KEY))
    print("COPYRIGHT_EXISTING_R2_AUDIT",json.dumps(summary,ensure_ascii=False,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
