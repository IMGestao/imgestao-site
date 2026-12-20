"""Recover the versioned native OpenAlex taxonomy, reconciled by ID to the preserved edition."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from hub.storage.academic_migration import PREFIX, REV, GOLD_FILES
from hub.storage.academic_r2 import persist_file

MAX_PAGES = 60


def validate_hierarchy(rows):
    topics, domains, fields, subfields = {}, {}, {}, {}
    def item(raw, numeric):
        value = str(raw["id"]).rstrip("/").rsplit("/", 1)[-1]
        if not re.fullmatch(r"\d+" if numeric else r"T\d+", value):
            raise ValueError("Unexpected native identifier")
        label = raw["display_name"]
        if not isinstance(label, str) or not label.strip():
            raise ValueError("Missing native label")
        return value, label
    def add(index, key, value):
        if key in index and index[key] != value:
            raise ValueError("Inconsistent native hierarchy")
        index[key] = value
    for row in rows:
        tid, label = item(row, False)
        if tid in topics:
            raise ValueError("Duplicate native topic")
        did, dl = item(row["domain"], True)
        fid, fl = item(row["field"], True)
        sid, sl = item(row["subfield"], True)
        add(domains, did, dl)
        add(fields, fid, (fl, did))
        add(subfields, sid, (sl, fid))
        topics[tid] = {"id": tid, "label": label, "domain_id": did, "field_id": fid,
                       "subfield_id": sid}
    return {"topics": topics, "domains": domains, "fields": fields, "subfields": subfields}


def reconcile(hierarchy, mappings):
    observed = {}
    for row in mappings:
        tid = row["native_id"].rsplit(":", 1)[-1]
        if tid in observed:
            raise ValueError("Duplicate observed native identifier")
        observed[tid] = row["label"]
    native = hierarchy["topics"]
    common = set(observed) & set(native)
    return {"observed_ids": len(observed), "matched_ids": len(common),
            "unmatched_ids": sorted(set(observed) - set(native)),
            "renamed_ids": sorted(k for k in common if observed[k] != native[k]["label"])}


def retrieve(api_key):
    headers = {"Authorization": "Bearer " + api_key, "User-Agent": "IMKnowledgeHub/0.2",
               "Accept": "application/json"}
    def get(url):
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            return json.load(response)
    quota = get("https://api.openalex.org/rate-limit")["rate_limit"]["credits_remaining"]
    if quota < MAX_PAGES + 760:
        raise RuntimeError("Insufficient quota reserve")
    rows, expected = [], None
    for page in range(1, MAX_PAGES + 1):
        args = urlencode({"page": page, "per-page": 100, "sort": "id:asc",
                          "select": "id,display_name,domain,field,subfield"})
        data = get("https://api.openalex.org/topics?" + args)
        count = data["meta"]["count"]
        if expected is None:
            expected = count
        if type(count) is not int or count != expected or not 0 < count <= MAX_PAGES * 100:
            raise RuntimeError("Topic catalog count changed or exceeded budget")
        rows.extend(data["results"])
        if len(rows) == expected:
            return rows, page
        if not data["results"] or len(rows) > expected:
            raise RuntimeError("Topic catalog pagination mismatch")
    raise RuntimeError("Topic catalog budget exhausted")


def verified_json(client, bucket, key):
    result = client.get_object(Bucket=bucket, Key=key)
    with result["Body"] as body:
        raw = body.read(10_000_001)
    if len(raw) > 10_000_000 or hashlib.sha256(raw).hexdigest() != result.get("Metadata", {}).get("sha256"):
        raise RuntimeError("Private JSON checksum mismatch")
    return json.loads(raw)


def main():
    import boto3
    bucket = os.environ["R2_BUCKET"]
    if bucket != "im-academic-data" or os.environ["R2_PRIVATE_CONFIRMED"] != "yes":
        raise RuntimeError("Dedicated academic destination not confirmed")
    client = boto3.client("s3", endpoint_url="https://" + os.environ["R2_ACCOUNT_ID"] +
                          ".r2.cloudflarestorage.com", region_name="auto",
                          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
    manifest = verified_json(client, bucket, PREFIX + "migration-manifest.json")
    if manifest["source_revision"] != REV or manifest["audit"]["unique_works"] != 592803:
        raise RuntimeError("Audited migration not confirmed")
    observed = verified_json(client, bucket, PREFIX + "gold/" + GOLD_FILES[-1])
    if observed["total"] != 4389 or observed["validated"] != 0:
        raise RuntimeError("Unexpected candidate edition")
    rows, calls = retrieve(os.environ["OPENALEX_API_KEY"])
    hierarchy = validate_hierarchy(rows)
    report = reconcile(hierarchy, observed["mappings"])
    counts = {name: len(values) for name, values in hierarchy.items()}
    snapshot = {"schema": 1, "source": "OpenAlex topics API", "source_revision": REV,
                "hierarchy": hierarchy, "reconciliation": report,
                "semantic_approval": False, "counts": counts}
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True).encode()
    key = "academic/taxonomy/native/" + hashlib.sha256(payload).hexdigest() + ".json"
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "hierarchy.json"
        path.write_bytes(payload)
        persist_file(client, bucket, path, key)
    print("NATIVE_HIERARCHY_VERIFIED", json.dumps({"counts": counts, "observed_ids": report["observed_ids"],
          "matched_ids": report["matched_ids"], "unmatched_ids": len(report["unmatched_ids"]),
          "labels_changed": len(report["renamed_ids"]), "calls": calls, "key": key,
          "semantic_approval": False}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("NATIVE_HIERARCHY_BLOCKED", type(exc).__name__, flush=True)
        if isinstance(exc, RuntimeError):
            print(str(exc), flush=True)
        status = getattr(exc, "code", None) or getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
        if type(status) is int:
            print("PROVIDER_HTTP_STATUS", status, flush=True)
        raise SystemExit(1) from None
