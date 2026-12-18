"""Market-only R2 cutover: copy two audited snapshots, verify, never delete."""
import hashlib
import json
import os
import re
from hub.storage.object_store import ExperimentalR2ObjectStore, verify_object
from hub.market.dropbox_market_validate import Client, DropboxError, token, validate, PREFIX

BUCKET="im-knowledge-market"
ARTIFACTS=(
    ("Bronze/Mercado/market-discovery-20261101-07-v2.json.gz",
     "bronze/market/market-discovery-20261101-07-v2.json.gz",452635,
     "0c648568d9a2aa6065f5737bc3928f49893f488f5700c74555eee90e4186ee93"),
    ("Silver/Mercado/market-catalog-202611-v1.json.gz",
     "silver/market/market-catalog-202611-v1.json.gz",855497,
     "853d48f6d19ca0f9686c683543cb8daab2855e195ce505a9050dadce47798781"),
)
MANIFEST_KEY="logs/market-cutover-20261217-v1.json"
class MarketR2ObjectStore(ExperimentalR2ObjectStore):
    prefix=""
    def __init__(self,client,bucket=BUCKET):
        if bucket!=BUCKET:
            raise ValueError("market bucket mismatch")
        super().__init__(client,bucket)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def create_verified(store,key,data):
    # Idempotent resume: a collision is accepted only after exact readback.
    try:
        store.put_new(key,data)
    except Exception as exc:
        if getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")!=412:
            raise
    verify_object(store,key,data)

def manifest_bytes():
    return json.dumps({"schema":1,"bucket":BUCKET,"edition":"market-cutover-20261217-v1",
        "objects":[{"key":key,"bytes":size,"sha256":digest} for _,key,size,digest in ARTIFACTS],
        "source":"verified_dropbox_market","catalog_approved":False,"publishable":False},
        sort_keys=True,separators=(",",":")).encode()

def migrate(source,store):
    validate(source)  # account identity required before any storage access
    print("MARKET_DROPBOX_IDENTITY_VERIFIED", flush=True)
    payloads=[]
    for path,key,size,digest in ARTIFACTS:
        data=source.content("files/download",PREFIX+"/"+path)
        if len(data)!=size or sha(data)!=digest:
            raise RuntimeError("source snapshot integrity mismatch")
        payloads.append((key,data))
    print("MARKET_SOURCE_SNAPSHOTS_VERIFIED", flush=True)
    # All source artifacts verified before any writes.
    for key,data in payloads:
        create_verified(store,key,data)
    print("MARKET_R2_SNAPSHOTS_VERIFIED", flush=True)
    create_verified(store,MANIFEST_KEY,manifest_bytes())
    assert_ready(store)
    return {"verified_objects":len(payloads),"data_bytes":sum(len(d) for _,d in payloads),
            "manifest_verified":True,"publishable":False}

def assert_ready(store):
    """Mandatory precondition for a future live historical collector."""
    verify_object(store,MANIFEST_KEY,manifest_bytes())
    for _,key,size,digest in ARTIFACTS:
        data=store.read(key)
        if len(data)!=size or sha(data)!=digest:
            raise RuntimeError("R2 cutover integrity mismatch")

def build_store():
    if os.environ.get("R2_MARKET_PRIVATE_CONFIRMED")!="yes":
        raise RuntimeError("confirm dedicated private Standard bucket and usage before cutover")
    names=("R2_MARKET_ACCOUNT_ID","R2_MARKET_ACCESS_KEY_ID","R2_MARKET_SECRET_ACCESS_KEY")
    values=[os.environ.get(n,"") for n in names]
    if not all(values):
        raise RuntimeError("market R2 credentials missing")
    account,key,secret=values
    if not re.fullmatch(r"[a-fA-F0-9]{32}",account):
        raise RuntimeError("invalid Cloudflare account identifier")
    import boto3
    from botocore.config import Config
    client=boto3.client("s3",endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
        aws_access_key_id=key,aws_secret_access_key=secret,region_name="auto",
        config=Config(signature_version="s3v4",connect_timeout=10,read_timeout=30,
            retries={"total_max_attempts":1},request_checksum_calculation="when_required",
            response_checksum_validation="when_required"))
    return MarketR2ObjectStore(client)

def main():
    try:
        store=build_store()
        print("MARKET_R2_CONFIG_FORMAT_VERIFIED", flush=True)
        source=Client(token())
        print("MARKET_DROPBOX_TOKEN_EXCHANGE_VERIFIED", flush=True)
        result=migrate(source,store)
        print("MARKET_R2_CUTOVER_VERIFIED",json.dumps(result))
    except Exception as exc:
        # Never log provider response, credential, or private object data.
        print("MARKET_R2_CUTOVER_BLOCKED",type(exc).__name__)
        if isinstance(exc,RuntimeError) and str(exc) in (
                "confirm dedicated private Standard bucket and usage before cutover",
                "market R2 credentials missing",
                "invalid Cloudflare account identifier",
                "Account mismatch: refusing all writes",
                "source snapshot integrity mismatch",
                "Probe content mismatch",
                "R2 cutover integrity mismatch"):
            print(str(exc))
        # Print only typed numeric HTTP status, never raw provider response.
        status = (exc.status if isinstance(exc, DropboxError) else
                  getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode"))
        if type(status) is int and 100 <= status <= 599:
            print("MARKET_PROVIDER_HTTP_STATUS", status)
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
