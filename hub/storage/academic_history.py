"""Private academic checkpoint recovery and bounded historical collection."""
import calendar
import gzip
import shutil
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

from hub.storage.academic_r2 import persist_file, validated_key


def latest_version(client, bucket, prefix, suffix_pattern):
    """Find the latest immutable version by numeric run and attempt."""
    validated_key(prefix + "checkpoint")
    found = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not key.startswith(prefix):
                raise RuntimeError("Unexpected checkpoint prefix")
            match = re.fullmatch(r"(\d+)(?:-(\d+))?" + suffix_pattern, key[len(prefix):])
            if match:
                found.append((int(match[1]), int(match[2] or 1), key))
    return max(found)[2] if found else None


def latest_checkpoint(client, bucket, prefix):
    return latest_version(client, bucket, prefix, r"\.sqlite(?:\.gz)?")


def completed_window(client, bucket, start, end, catalog):
    from hub.storage.academic_native_taxonomy import verified_json
    prefix = f"academic/history-v1/{start}_{end}/manifests/"
    key = latest_version(client, bucket, prefix, r"\.json")
    if not key:
        return False
    manifest = verified_json(client, bucket, key)
    if (manifest["start"], manifest["end"]) != (start, end):
        raise RuntimeError("Historical window manifest mismatch")
    details = manifest["details"]
    ids = [x["institution"] for x in details]
    expected = {x["id"] for x in catalog}
    if len(ids) != len(set(ids)) or not set(ids) <= expected:
        raise RuntimeError("Invalid historical manifest institutions")
    return set(ids) == expected and all(x["finished"] and not x["error"] and x["checkpoint"] for x in details)


def restore_checkpoint(client, bucket, key, path):
    obj = client.get_object(Bucket=bucket, Key=validated_key(key))
    digest = hashlib.sha256()
    size = 0
    path = Path(path)
    download = path.with_suffix(".download.gz") if key.endswith(".gz") else path
    with obj["Body"] as src, download.open("wb") as out:
        while block := src.read(4 * 1024 * 1024):
            digest.update(block)
            size += len(block)
            out.write(block)
    if size != obj["ContentLength"] or digest.hexdigest() != obj.get("Metadata", {}).get("sha256"):
        raise RuntimeError("Checkpoint checksum mismatch")
    if key.endswith(".gz"):
        with gzip.open(download, "rb") as src, path.open("wb") as out:
            shutil.copyfileobj(src, out, 4 * 1024 * 1024)
        download.unlink()
    with closing(sqlite3.connect(path)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise RuntimeError("Checkpoint SQLite integrity failure")


def checkpoint_summary(db):
    row = db.execute("SELECT expected,finished,pages FROM openalex_progress WHERE id=1").fetchone()
    if not row:
        raise RuntimeError("Checkpoint progress missing")
    count = db.execute("SELECT count(*) FROM openalex_records").fetchone()[0]
    reasons = dict(db.execute("SELECT reason,count(*) FROM openalex_quarantine GROUP BY reason"))
    return {"expected": row[0], "finished": bool(row[1]), "pages": row[2],
            "records": count, "quarantined": sum(reasons.values()), "quarantine_reasons": reasons,
            "reconciled": bool(row[1]) and count == row[0] and not reasons}


def months(now):
    """Missing calendar months, excluding the audited December 2025–November 2026 edition."""
    cursor = date(2024, 1, 1)
    while cursor <= now:
        end = date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1])
        if not date(2025, 12, 1) <= cursor <= date(2026, 11, 1):
            yield cursor.isoformat(), min(now, end).isoformat()
        cursor = end + timedelta(days=1)


def audit_pilot(client, bucket, catalog):
    prefix = "academic/fresh-demo-v2/2026-11/checkpoints/"
    results = []
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "checkpoint.sqlite"
        for inst in catalog:
            sid = inst["id"]
            key = latest_checkpoint(client, bucket, prefix + sid + "/")
            if not key:
                raise RuntimeError("Pilot checkpoint missing")
            restore_checkpoint(client, bucket, key, path)
            with closing(sqlite3.connect(path)) as db:
                report = checkpoint_summary(db)
            results.append(dict(institution=sid, **report))
            if not report["reconciled"]:
                print("PILOT_QUARANTINE", json.dumps(results[-1]), flush=True)
            path.unlink()
    print("PILOT_CHECKPOINT_AUDIT", json.dumps({"institutions": len(results),
          "reconciled": sum(x["reconciled"] for x in results), "incidences": sum(x["records"] for x in results),
          "quarantined": sum(x["quarantined"] for x in results)}), flush=True)


def stored_bytes(client, bucket):
    total = 0
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        total += sum(obj["Size"] for obj in page.get("Contents", []))
    return total


def run_window(client, bucket, catalog, api_key, start, end, budget, run_id):
    # Reuse the established connector and its signature and quarantine semantics.
    from openalex import OpenAlexClient, build_query, run, CollectionError
    api = OpenAlexClient(budget, api_key)
    prefix = f"academic/history-v1/{start}_{end}/"
    results = []
    storage_before = stored_bytes(client, bucket)
    # Conservative bucket-local guard, not an account-level billing guarantee.
    storage_limit = 8_000_000_000
    if storage_before > storage_limit - 500_000_000:
        raise RuntimeError("Academic storage headroom below 500 MB")
    added_bytes = 0
    print("ACADEMIC_STORAGE_BEFORE", storage_before, flush=True)
    with tempfile.TemporaryDirectory() as d:
        for inst in catalog:
            if not api.remaining:
                break
            sid = inst["id"]
            query = build_query(inst, start, end, 200)
            key_prefix = prefix + "checkpoints/" + sid + "/"
            latest = latest_checkpoint(client, bucket, key_prefix)
            path = Path(d) / "checkpoint.sqlite"
            if latest:
                restore_checkpoint(client, bucket, latest, path)
            sig = json.dumps(["openalex-v1", sid, inst["openalex_id"], start, end, query], sort_keys=True)
            calls_before = api.calls
            error = None
            with closing(sqlite3.connect(path)) as db:
                if latest:
                    saved = db.execute("SELECT signature FROM openalex_progress WHERE id=1").fetchone()
                    if saved != (sig,):
                        raise RuntimeError("Checkpoint query signature mismatch")
                try:
                    run(db, query, api, sid, inst["openalex_id"], start, end)
                except CollectionError as exc:
                    error = type(exc).__name__
                db.commit()
                if error and not db.execute("SELECT 1 FROM openalex_progress WHERE id=1").fetchone():
                    summary = {"expected": None, "finished": False, "pages": 0,
                               "records": 0, "quarantined": 0, "quarantine_reasons": {},
                               "reconciled": False}
                else:
                    summary = checkpoint_summary(db)
            if summary["pages"] and (api.calls != calls_before or not latest):
                compressed = path.with_suffix(".sqlite.gz")
                with path.open("rb") as src, compressed.open("wb") as raw:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as out:
                        shutil.copyfileobj(src, out, 4 * 1024 * 1024)
                if storage_before + added_bytes + compressed.stat().st_size > storage_limit:
                    raise RuntimeError("Academic storage safety cap reached")
                receipt = persist_file(client, bucket, compressed, key_prefix + run_id + ".sqlite.gz")
                if receipt["status"] == "uploaded":
                    added_bytes += receipt["bytes"]
                compressed.unlink()
                latest = receipt["key"]
            results.append(dict(institution=sid, checkpoint=latest, error=error, **summary))
            path.unlink()
            if error:
                break
        summary = {"institutions": len(results), "reconciled": sum(x["reconciled"] for x in results),
                   "calls": api.calls, "finished": sum(x["finished"] for x in results),
                   "incidences": sum(x["records"] for x in results),
                   "quarantined": sum(x["quarantined"] for x in results),
                   "start": start, "end": end, "publishable": False,
                   "storage_before": storage_before, "checkpoint_bytes_added": added_bytes,
                   "storage_cap_bytes": storage_limit}
        manifest = Path(d) / "manifest.json"
        manifest.write_text(json.dumps(dict(summary, details=results), sort_keys=True))
        persist_file(client, bucket, manifest, prefix + "manifests/" + run_id + ".json")
        print("ACADEMIC_HISTORY_WINDOW", json.dumps(summary), flush=True)
        if any(x["error"] for x in results):
            raise RuntimeError("OpenAlex collection interrupted; committed checkpoint retained")
    return summary


def main():
    import boto3
    bucket = os.environ["R2_BUCKET"]
    if bucket != "im-academic-data" or os.environ["R2_PRIVATE_CONFIRMED"] != "yes":
        raise RuntimeError("Dedicated academic destination not confirmed")
    client = boto3.client("s3", endpoint_url="https://" + os.environ["R2_ACCOUNT_ID"] +
                          ".r2.cloudflarestorage.com", region_name="auto",
                          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
    catalog = [x for x in json.loads(Path("hub/catalog/institutions.json").read_text()) if x.get("enabled") is True]
    if len(catalog) != 48:
        raise RuntimeError("Unexpected institution catalog")
    mode = os.environ.get("ACADEMIC_MODE", "audit")
    if mode == "audit":
        audit_pilot(client, bucket, catalog)
        return
    if mode not in ("history", "history-batch"):
        raise RuntimeError("Unsupported academic mode")
    from hub.storage.academic_migration import PREFIX, REV
    obj = client.get_object(Bucket=bucket, Key=PREFIX + "migration-manifest.json")
    with obj["Body"] as body:
        raw = body.read(1_000_001)
    if len(raw) > 1_000_000 or hashlib.sha256(raw).hexdigest() != obj.get("Metadata", {}).get("sha256"):
        raise RuntimeError("Migration manifest checksum mismatch")
    manifest = json.loads(raw)
    if manifest["source_revision"] != REV or manifest["audit"]["unique_works"] != 592803 or len(manifest["objects"]) != 9:
        raise RuntimeError("Migration manifest is not the verified audited edition")
    cutoff = date.fromisoformat(os.environ.get("ACADEMIC_CUTOFF", date.today().isoformat()))
    if cutoff > date.today() or cutoff < date(2026, 12, 1):
        raise RuntimeError("Invalid historical cutoff")
    windows = list(months(cutoff))
    budget = int(os.environ.get("ACADEMIC_CALL_BUDGET", "240"))
    max_budget = 240 if mode == "history" else 1000
    if not 1 <= budget <= max_budget:
        raise RuntimeError("Call budget exceeds controlled batch")
    if mode == "history":
        start, end = os.environ["ACADEMIC_START"], os.environ["ACADEMIC_END"]
        if (start, end) not in windows:
            raise RuntimeError("Window is not an approved missing calendar interval")
        windows = [(start, end)]
    api_key = os.environ["OPENALEX_API_KEY"]
    with urlopen(Request("https://api.openalex.org/rate-limit",
                        headers={"Authorization": "Bearer " + api_key}), timeout=20) as response:
        remaining = json.load(response)["rate_limit"]["credits_remaining"]
    if remaining < budget + 760:
        raise RuntimeError("Insufficient quota reserve")
    run_id = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    remaining_budget = budget
    skipped, attempted = 0, 0
    for start, end in windows:
        if not remaining_budget:
            break
        if completed_window(client, bucket, start, end, catalog):
            skipped += 1
            continue
        result = run_window(client, bucket, catalog, api_key, start, end, remaining_budget, run_id)
        remaining_budget -= result["calls"]
        attempted += 1
        if result["institutions"] != len(catalog) or result["finished"] != len(catalog):
            # Resume the same window in the next bounded batch.
            break
    print("ACADEMIC_HISTORY_BATCH", json.dumps({"calls": budget - remaining_budget,
        "completed_windows_skipped": skipped, "windows_attempted": attempted, "cutoff": cutoff.isoformat(),
        "publishable": False}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ACADEMIC_HISTORY_BLOCKED", type(exc).__name__, flush=True)
        if isinstance(exc, RuntimeError):
            print(str(exc), flush=True)
        status = getattr(exc, "code", None) or getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
        if type(status) is int:
            print("PROVIDER_HTTP_STATUS", status, flush=True)
        raise SystemExit(1) from None
