"""Persist discovery snapshots only in the previously validated market App Folder."""
import hashlib
import json
import os
from pathlib import Path
from hub.market.dropbox_market_validate import Client, token, validate, PREFIX, DropboxError

NAME="market-discovery-20261101-07-v2.json.gz"
TARGET=PREFIX+"/Bronze/Mercado/"+NAME
MAX_SIZE=50*1024**2

def verified_client():
    client=Client(token())
    result=validate(client)
    if result["free_bytes"] is None or result["free_bytes"]<MAX_SIZE:
        raise RuntimeError("market storage capacity not verified")
    folder=client.rpc("files/get_metadata",{"path":PREFIX+"/Bronze/Mercado"})
    if folder.get(".tag")!="folder":
        raise RuntimeError("market folder not verified")
    return client

def preflight():
    client=verified_client()
    try:
        client.rpc("files/get_metadata",{"path":TARGET})
    except DropboxError as exc:
        if (exc.status,exc.tag,exc.path_tag)==(409,"path","not_found"):
            return
        raise
    raise RuntimeError("snapshot already exists; refusing repeat query")

def persist(data):
    if not data or len(data)>MAX_SIZE:
        raise ValueError("invalid snapshot size")
    client=verified_client()
    # add-only, no overwrite, no sharing links or deletion.
    metadata=json.loads(client.content("files/upload",TARGET,data))
    if metadata.get("size")!=len(data):
        raise RuntimeError("upload size mismatch")
    downloaded=client.content("files/download",metadata["id"])
    if hashlib.sha256(downloaded).digest()!=hashlib.sha256(data).digest():
        raise RuntimeError("snapshot readback mismatch")
    print("PRIVATE_SNAPSHOT_VERIFIED",len(data),hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--preflight"]:
        preflight()
        print("PRIVATE_STORAGE_PREFLIGHT_OK")
    elif sys.argv[1:]==["--persist"]:
        persist((Path(os.environ["RUNNER_TEMP"])/NAME).read_bytes())
    else:
        raise SystemExit("invalid action")
