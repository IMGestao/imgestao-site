"""Immutable academic object persistence in private R2; no public ACLs."""
import hashlib
import json
import os
from pathlib import Path


def validated_key(key):
    if not key.startswith("academic/") or ".." in key.split("/") or key.endswith("/"):
        raise ValueError("Academic object key must be under academic/ without traversal")
    return key


def persist_file(client, bucket, source, key):
    """Upload only missing objects and verify SHA256 by streaming R2 readback."""
    key = validated_key(key)
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(source)
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as stream:
        while chunk := stream.read(8 * 1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    sha = digest.hexdigest()
    try:
        head = client.head_object(Bucket=bucket, Key=key)
    except client.exceptions.ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in ("404", "NoSuchKey", "NotFound"):
            raise
    else:
        if int(head["ContentLength"]) != size or head.get("Metadata", {}).get("sha256") != sha:
            raise RuntimeError("Immutable destination exists with different content")
        return {"key": key, "bytes": size, "sha256": sha, "status": "reused"}
    # No overwrite: fail if another run has already committed this key.
    with source.open("rb") as stream:
        client.put_object(Bucket=bucket, Key=key, Body=stream,
                          ContentLength=size, Metadata={"sha256": sha},
                          IfNoneMatch="*")
    result = client.get_object(Bucket=bucket, Key=key)
    actual = hashlib.sha256()
    received = 0
    with result["Body"] as body:
        while chunk := body.read(8 * 1024 * 1024):
            actual.update(chunk)
            received += len(chunk)
    if received != size or actual.hexdigest() != sha:
        raise RuntimeError("R2 readback checksum mismatch")
    return {"key": key, "bytes": size, "sha256": sha, "status": "uploaded"}


def main():
    import argparse
    import boto3
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    p.add_argument("--key", required=True)
    args = p.parse_args()
    required = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise SystemExit("Missing R2 configuration: " + ", ".join(missing))
    client = boto3.client(
        "s3", endpoint_url="https://" + os.environ["R2_ACCOUNT_ID"] + ".r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    print(json.dumps(persist_file(client, os.environ["R2_BUCKET"], args.file, args.key)))


if __name__ == "__main__":
    main()
