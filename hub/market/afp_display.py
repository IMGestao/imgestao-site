"""Project the verified annual AFP aggregates to the Observatory's display fields."""
import datetime as dt
import gzip
import json
from hub.market.afp_annual_pilot import KEY, SCOPES, NAMES, summarize
from hub.market.r2_market_cutover import build_store, create_verified, sha

TARGET="gold/market/afp/202512-202611-v1.json"
DIGEST="55303b0792e67e02698b99c654dcfb0aa5f44637a5d41f44e3eb5c67ace476c0"

def project(data):
    if sha(data)!=DIGEST:
        raise ValueError("unexpected source")
    source=json.loads(gzip.decompress(data))
    for row in source["monthly"]:
        row["month"]=dt.date.fromisoformat(row["month"])
    result=summarize([r for r in source["monthly"] if r["distinct_urls"]])
    if result["totals"]!=source["totals"] or len(source["monthly"])!=24:
        raise ValueError("invalid reconciliation")
    rows=[]
    for r in result["monthly"]:
        rows.append([str(r["month"])[:7],SCOPES.index(r["scope"]),r["distinct_urls"],r["any_topic"],
                     *[r["axis_"+str(i)] for i in range(1,4)],*[r[k] for k in NAMES]])
    if [sum(r[i] for r in rows) for i in (2,3)]!=[102649,499]:
        raise ValueError("unexpected edition")
    return json.dumps({"version":1,"rows":rows},separators=(",",":")).encode()

if __name__=="__main__":
    try:
        s=build_store()
        payload=project(s.read(KEY))
        create_verified(s,TARGET,payload)
        print("AFP_GOLD_VERIFIED",len(payload),sha(payload))
        # Only the public chart matrix, no raw records or internal audit fields.
        print("AFP_CHARTS",payload.decode())
    except Exception as exc:
        print("AFP_PROJECTION_STOPPED",type(exc).__name__)
        raise SystemExit(1) from None
