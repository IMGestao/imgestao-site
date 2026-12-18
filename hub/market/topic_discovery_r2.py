"""Read-only R2 Market Topic Discovery from already persisted AFP reference objects.

This is a *subset* of the AFP corpus (strategic matches), not the 102,649 URL universe.
No BigQuery queries, no R2 writes and no publication of individual records.
"""
import argparse
import json
import tempfile
from pathlib import Path
from hub.market.afp_annual_pilot import month_keys,SCOPES
from hub.market.r2_market_cutover import build_store
from hub.market.topic_discovery import run

PREFIX="gold/market/afp/references-v1/"
def collect(store, destination):
    found=[]; missing=[]
    with Path(destination).open("w",encoding="utf-8") as output:
        for month in month_keys():
            key=PREFIX+str(month)[:7]+".json"
            try:
                raw=store.read(key)
            except Exception as exc:
                if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")==404:
                    missing.append(str(month)[:7]);continue
                raise
            items=json.loads(raw)
            if not isinstance(items,list):raise ValueError("invalid references object")
            for item in items:
                if not isinstance(item,dict) or not isinstance(item.get("title"),str) or not isinstance(item.get("url"),str):
                    raise ValueError("invalid reference item")
                channel=item.get("channel")
                if type(channel) is not int or channel not in range(len(SCOPES)):
                    raise ValueError("invalid reference channel")
                if str(item.get("date",""))[:7]!=str(month)[:7]:
                    raise ValueError("month mismatch")
                output.write(json.dumps({k:item.get(k) for k in ("url","title","date","channel","lang")},ensure_ascii=False)+"\n")
            found.append({"month":str(month)[:7],"references":len(items)})
    return found,missing

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/"references.jsonl"
        found,missing=collect(build_store(),source)
        report=run(source)
    report["coverage"]={"type":"strategic_reference_subset","available_months":found,
        "missing_months":missing,"full_afp_universe_classified":False,
        "expected_full_universe_urls":102649,"expected_strategic_matches":499}
    report["status"]="partial_private_references" if missing else "strategic_references_only"
    report["publishable"]=False
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("MARKET_DISCOVERY_R2_MONTHS",len(found),"MISSING",len(missing),"RECORDS",report["total"])
    if not found:raise SystemExit("No existing AFP reference objects found; no BigQuery query attempted")
if __name__=="__main__":main()
