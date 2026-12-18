"""Private monthly candidate catalog. Verify previous evidence; never overwrite."""
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path
from hub.market import source_discovery_private as private
from hub.market.bigquery_market_catalog import NAME
from hub.market.dropbox_market_validate import PREFIX,DropboxError

TARGET=PREFIX+"/Silver/Mercado/"+NAME
WEEK_HASH="0c648568d9a2aa6065f5737bc3928f49893f488f5700c74555eee90e4186ee93"

def client_verified():
    c=private.verified_client()
    meta=c.rpc("files/get_metadata",{"path":PREFIX+"/Silver/Mercado"})
    if meta.get(".tag")!="folder":
        raise RuntimeError("silver folder not verified")
    return c

def preflight():
    c=client_verified()
    data=c.content("files/download",private.TARGET)
    if hashlib.sha256(data).hexdigest()!=WEEK_HASH:
        raise RuntimeError("weekly evidence mismatch")
    w=json.loads(gzip.decompress(data))
    if w.get("hosts_with_candidates")!=3803 or w.get("publishable") is not False:
        raise RuntimeError("unexpected weekly snapshot")
    try: c.rpc("files/get_metadata",{"path":TARGET})
    except DropboxError as e:
        if (e.status,e.tag,e.path_tag)==(409,"path","not_found"):
            # Store only host IDs in temporary private file for reconciliation.
            path=Path(os.environ["RUNNER_TEMP"])/"weekly-hosts.json"
            with path.open("x") as f: json.dump(sorted(r["host"] for r in w["candidates"]),f)
            print("WEEKLY_EVIDENCE_VERIFIED",len(w["candidates"]))
            return
        raise
    raise RuntimeError("catalog already exists; refusing repeat")

def persist():
    path=Path(os.environ["RUNNER_TEMP"])/NAME
    data=path.read_bytes()
    if not data or len(data)>private.MAX_SIZE: raise RuntimeError("invalid catalog size")
    report=json.loads(gzip.decompress(data))
    previous=set(json.loads((path.parent/"weekly-hosts.json").read_text()))
    current={r["host"] for r in report["candidates"]}
    report["weekly_reconciliation"]={"previous":len(previous),"retained":len(previous&current),
        "new":len(current-previous),"not_reobserved":len(previous-current),"previous_sha256":WEEK_HASH}
    data=gzip.compress(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),mtime=0)
    if len(data)>private.MAX_SIZE: raise RuntimeError("catalog size exceeded")
    c=client_verified()
    metadata=json.loads(c.content("files/upload",TARGET,data))
    if metadata.get("size")!=len(data): raise RuntimeError("upload size mismatch")
    if hashlib.sha256(c.content("files/download",metadata["id"])).digest()!=hashlib.sha256(data).digest():
        raise RuntimeError("catalog readback mismatch")
    print("CATALOG_RECONCILIATION",json.dumps(report["weekly_reconciliation"]))
    print("PRIVATE_CATALOG_VERIFIED",len(data),hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    if sys.argv[1:]==["--preflight"]: preflight()
    elif sys.argv[1:]==["--persist"]: persist()
    else: raise SystemExit("invalid action")
