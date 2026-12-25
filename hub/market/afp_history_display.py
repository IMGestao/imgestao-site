"""Read-only Silver -> validated public display fields for PR 75. Never log rows."""
import gzip
import json
from collections import Counter
from pathlib import Path
from hub.market.afp_references_r2 import MONTHS, check_url
from hub.market.r2_market_cutover import build_store, sha

ROOT="silver/market/news/v1/afp/"
DIGEST="3428d34b59c49b7602818c2a0184ff803500c0cf59ec77cb21e9f46c6f08df6a"
OUT=Path("public/observatorio/market/history-v1")
SRC=Path("src/features/observatorio")

def verified(store,key,digest):
    data=store.read(key)
    if sha(data)!=digest: raise ValueError("digest")
    return data

def project(store):
    root=json.loads(verified(store,ROOT+"202512-202611-manifest-v1.json",DIGEST))
    if [m["month"] for m in root["months"]]!=MONTHS: raise ValueError("months")
    matrix=json.loads((SRC/"afp-display.json").read_bytes())["rows"]
    expected={(m,c):n-h for m,c,n,h,*_ in matrix}
    matched={r["url"] for r in json.loads((SRC/"afp-references.json").read_bytes())["references"]}
    seen=set()
    counts=Counter()
    issues=Counter()
    batches={}
    for meta in root["months"]:
        month=meta["month"]
        prefix=ROOT+month+"/"
        manifest=json.loads(verified(store,prefix+"manifest.json",meta["sha256"]))
        out=[]
        for part in manifest["parts"]:
            if not part["key"].startswith(prefix): raise ValueError("path")
            lines=gzip.decompress(verified(store,part["key"],part["sha256"])).splitlines()
            if len(lines)!=part["records"]: raise ValueError("size")
            for line in lines:
                r=json.loads(line)
                url=r["url"]; host=r["publisher"]; date=r["observed_at"]
                if r["source_id"]!="afp" or date[:7]!=month or r["validation_status"]!="verified": raise ValueError("source")
                if url in seen: issues["duplicate"]+=1
                seen.add(url)
                if r["strategic_topics"]:
                    if url not in matched: raise ValueError("candidate")
                    continue
                if url in matched: raise ValueError("overlap")
                channel=int(not(host=="afp.com" or host.endswith(".afp.com")))
                counts[month,channel]+=1
                problem=check_url(url,host)
                if problem: issues[problem]+=1
                title=" ".join(r["title"].split())
                if not title: issues["title"]+=1
                if len(title.encode("utf-16-le"))>2400:
                    title=title.encode("utf-16-le")[:2398].decode("utf-16-le","ignore").rstrip()+"…"
                out.append([date,channel,title,url])
        batches[month]=sorted(out,reverse=True)
    print("DISPLAY_AUDIT",len(seen),len(matched),sum(counts.values()),dict(issues),flush=True)
    if issues or len(matched)!=499 or len(seen)!=102649 or sum(counts.values())!=102150 or any(counts[k]!=v for k,v in expected.items()):
        raise ValueError("reconciliation")
    OUT.mkdir(parents=True,exist_ok=True)
    for month,rows in batches.items():
        payload=json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
        (OUT/(month+".json")).write_bytes(payload)
        print("DISPLAY_MONTH",month,len(rows),len(payload),sha(payload))

if __name__=="__main__":
    try: project(build_store())
    except Exception as exc:
        import traceback
        print("DISPLAY_STOP",type(exc).__name__,[f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith("afp_history_display.py")])
        raise SystemExit(1) from None
