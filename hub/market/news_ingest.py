"""Persist initial market-news references before any downstream aggregation.

Consumes an existing JSONL export, avoiding another BigQuery scan.
Immutable, partitioned R2 objects; private-only; never publishes public JSON.
"""
import argparse
import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from hub.market.news_contract import normalize
from hub.market.r2_market_cutover import build_store, create_verified

def encode(rows):
    return gzip.compress(("".join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for r in rows)).encode(),mtime=0)

def ingest(stream, store, *, source, period, batch_size=1000):
    if not re.fullmatch(r"[a-z0-9_-]{2,64}",source):
        raise ValueError("invalid source")
    if not re.fullmatch(r"\d{4}-\d{2}",period):
        raise ValueError("invalid period")
    if not 1<=batch_size<=10000:
        raise ValueError("invalid batch size")
    prefix=f"silver/market/news/v1/{source}/{period}"
    counts=Counter()
    hashes=[]
    batch=[]
    seen=set()
    def flush():
        if not batch:return
        index=len(hashes)
        data=encode(batch)
        key=f"{prefix}/part-{index:06d}.jsonl.gz"
        create_verified(store,key,data)
        hashes.append({"key":key,"sha256":hashlib.sha256(data).hexdigest(),"records":len(batch)})
        batch.clear()
    for line in stream:
        if not line.strip():continue
        counts["input"]+=1
        try:
            raw=json.loads(line)
            if not isinstance(raw,dict):raise ValueError("not an object")
            if raw.get("source_id") not in (None,source):
                raise ValueError("source mismatch")
            raw["source_id"]=source
            record=normalize(raw)
            if record["observed_at"][:7]!=period:
                raise ValueError("period mismatch")
        except (ValueError,TypeError,AttributeError) as exc:
            # Malformed input is a hard failure: never silently lose untraceable records.
            raise ValueError(f"invalid input at record {counts['input']}") from None
        if record["record_id"] in seen:
            counts["technical_duplicates"]+=1
            continue
        seen.add(record["record_id"])
        counts[record["validation_status"]]+=1
        batch.append(record)
        if len(batch)>=batch_size:flush()
    flush()
    assert counts["input"]==counts["verified"]+counts["quarantine"]+counts["technical_duplicates"]
    manifest={"schema_version":1,"source":source,"period":period,"counts":dict(counts),"parts":hashes,
              "publishable":False,"classification_status":"not_validated"}
    manifest_data=json.dumps(manifest,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    create_verified(store,f"{prefix}/manifest.json",manifest_data)
    return manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--source",required=True)
    parser.add_argument("--period",required=True)
    parser.add_argument("--batch-size",type=int,default=1000)
    args=parser.parse_args()
    with args.input.open(encoding="utf-8") as stream:
        result=ingest(stream,build_store(),source=args.source,period=args.period,batch_size=args.batch_size)
    print("MARKET_NEWS_INGEST",json.dumps({"source":result["source"],"period":result["period"],
                                           "counts":result["counts"],"parts":len(result["parts"])}))

if __name__=="__main__":
    main()
