"""One-time, restartable migration of the audited academic edition. No public artifacts."""
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from hub.storage.academic_r2 import persist_file

REV = "0166254701111240000000350a9cca1"
SOURCE = "/IM Estratégia e Gestão/Dados/Silver/Acadêmico/openalex-annual-calendar.zip"
GOLD = "/IM Estratégia e Gestão/Dados/Gold/Acadêmico/2025-12_2026-11/" + REV
PREFIX = "academic/editions/2025-12_2026-11/" + REV + "/"
SOURCE_ID = "id:69YxGOdAZ98AAAAAAAAAFw"
SOURCE_SIZE = 1459306041
SOURCE_HASH = "737691911c4c4d8c05ed44554cffd1c1e47d0cb3bb6e0952f10f76122a460122"
BLOCK = 4 * 1024 * 1024
GOLD_FILES = (
    "academic-coverage.json", "academic-topics-experimental.json",
    "topic-discovery-v1/discovery-summary.json",
    "topic-discovery-v1/top100-native-terms.json",
    "topic-discovery-v1/term-inventory.parquet",
    "topic-discovery-v1/term-monthly.parquet",
    "topic-discovery-v1/im-topic-crosswalk-experimental.json",
    "topic-discovery-v1/taxonomy-candidates-0.2.0-8bb812d28850b0e22988be9b1490c298f3dbc162.json",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def copy_hash(stream, dest, expected_size):
    """Dropbox block hash and conventional SHA-256, streaming bounded memory."""
    sha, dropbox = hashlib.sha256(), hashlib.sha256()
    size = 0
    with Path(dest).open("wb") as out:
        while True:
            block = stream.read(BLOCK)
            if not block:
                break
            while len(block) < BLOCK:
                more = stream.read(BLOCK - len(block))
                if not more:
                    break
                block += more
            size += len(block)
            require(size <= expected_size, "source size exceeded")
            sha.update(block)
            dropbox.update(hashlib.sha256(block).digest())
            out.write(block)
    require(size == expected_size, "source size mismatch")
    return sha.hexdigest(), dropbox.hexdigest()


class Dropbox:
    def __init__(self):
        data = urlencode(dict(grant_type="refresh_token",
                              refresh_token=os.environ["DROPBOX_REFRESH_TOKEN"],
                              client_id=os.environ["DROPBOX_APP_KEY"],
                              client_secret=os.environ["DROPBOX_APP_SECRET"])).encode()
        with urlopen(Request("https://api.dropboxapi.com/oauth2/token", data=data), timeout=120) as r:
            self.token = json.load(r)["access_token"]
        print("::add-mask::" + self.token, flush=True)

    def api(self, endpoint, arg=None):
        with urlopen(Request("https://api.dropboxapi.com/2/" + endpoint,
                             data=json.dumps(arg).encode(),
                             headers={"Authorization": "Bearer " + self.token,
                                      "Content-Type": "application/json"}), timeout=120) as r:
            return json.load(r)

    def metadata(self, path):
        meta = self.api("files/get_metadata", {"path": path})
        require(meta.get(".tag") == "file", "source is not a file")
        return meta

    def download(self, meta, dest):
        # A pinned revision rather than the current mutable path.
        arg = json.dumps({"path": "rev:" + meta["rev"]}, ensure_ascii=True)
        with urlopen(Request("https://content.dropboxapi.com/2/files/download", data=b"",
                             headers={"Authorization": "Bearer " + self.token,
                                      "Dropbox-API-Arg": arg}), timeout=180) as r:
            actual = json.loads(r.headers["Dropbox-API-Result"])
            require(all(actual[k] == meta[k] for k in ("id", "rev", "size", "content_hash")),
                    "source revision changed")
            return copy_hash(r, dest, meta["size"])


def recover_or_copy(dbx, client, bucket, meta, key, dest, validate=None):
    """On retry, verify the actual existing R2 bytes against the pinned source."""
    try:
        obj = client.get_object(Bucket=bucket, Key=key)
    except client.exceptions.ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in ("404", "NoSuchKey", "NotFound"):
            raise
        sha, bh = dbx.download(meta, dest)
        status = "new"
    else:
        with obj["Body"] as stream:
            sha, bh = copy_hash(stream, dest, meta["size"])
        require(obj.get("Metadata", {}).get("sha256") == sha, "R2 SHA256 metadata mismatch")
        status = "reused"
    require(bh == meta["content_hash"], "Dropbox content hash mismatch")
    result = validate(dest) if validate else None
    if status == "new":
        receipt = persist_file(client, bucket, dest, key)
        require(receipt["sha256"] == sha, "persistence checksum mismatch")
        status = receipt["status"]
    print("ACADEMIC_OBJECT_VERIFIED", json.dumps({"key": key, "bytes": meta["size"],
                                                  "status": status}), flush=True)
    return {"key": key, "source_revision": meta["rev"], "bytes": meta["size"],
            "dropbox_hash": bh, "sha256": sha}, result


def audit_silver(path):
    """Verify audited population without expanding the entire 21-table archive."""
    import duckdb
    with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(path) as z:
        def locate(name):
            matches = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == name]
            require(len(matches) == 1, "unexpected archive layout")
            return matches[0]
        audit = json.loads(z.read(locate("audit-report.json")))
        manifest = json.loads(z.read(locate("table-manifest.json")))
        require(audit["status"] == "audited" and audit["uniqueWorks"] == 592803
                and audit["completeInstitutions"] == 48
                and audit["start"] == "2025-12-01" and audit["end"] == "2026-11-30",
                "unexpected source audit")
        require(manifest["recovery_verified"] and len(manifest["tables"]) == 21,
                "unexpected table manifest")
        i = next(i for i, t in enumerate(manifest["tables"]) if t["table"] == "publications")
        pq = Path(d) / "publications.parquet"
        with z.open(locate(f"{i:03d}.parquet")) as src, pq.open("wb") as out:
            shutil.copyfileobj(src, out, BLOCK)
        with duckdb.connect() as con:
            con.execute("SET memory_limit='2GB'")
            con.execute("SET threads=2")
            con.read_parquet(str(pq)).create_view("publications")
            require(con.execute("SELECT count(*) FROM publications").fetchone()[0] ==
                    manifest["tables"][i]["rows"], "publication table count mismatch")
            con.execute("CREATE VIEW annual AS SELECT publication_id, substr(publication_date,1,7) AS month FROM publications WHERE publication_date BETWEEN '2025-12-01' AND '2026-11-30'")
            require(con.execute("SELECT count(*), count(DISTINCT publication_id) FROM annual").fetchone()
                    == (592803, 592803), "audited population mismatch")
            require(dict(con.execute("SELECT month,count(*) FROM annual GROUP BY month").fetchall())
                    == audit["monthly"], "monthly reconciliation mismatch")
        return {"unique_works": 592803, "institutions": 48, "tables": 21,
                "start": audit["start"], "end": audit["end"], "monthly": audit["monthly"]}


def validate_gold(name, path):
    if name.endswith("academic-coverage.json"):
        a = json.loads(path.read_text())
        require(a["sourceRevision"] == REV and a["status"] == "audited"
                and a["uniqueWorks"] == 592803 and a["institutionCount"] == 48
                and sum(x["works"] for x in a["monthly"]) == 592803, "Gold coverage mismatch")
    elif name.endswith("academic-topics-experimental.json"):
        a = json.loads(path.read_text())
        require(a["sourceRevision"] == REV and a["status"] == "experimental_not_for_publication"
                and a["acceptedClassifications"] == 0, "Gold candidate status mismatch")
    elif "/taxonomy-candidates-" in name:
        a = json.loads(path.read_text())
        require(a["total"] == 4389 and a["candidate"] + a["unmapped"] == 4389
                and a["validated"] == 0, "taxonomy candidate mismatch")


def main():
    import boto3
    bucket = os.environ["R2_BUCKET"]
    require(bucket == "im-academic-data" and os.environ["R2_PRIVATE_CONFIRMED"] == "yes",
            "dedicated academic destination not confirmed")
    dbx = Dropbox()
    require(dbx.api("users/get_current_account")["root_info"]["root_namespace_id"] == "14238776305",
            "source namespace mismatch")
    meta = dbx.metadata(SOURCE)
    require((meta["id"], meta["rev"], meta["size"], meta["content_hash"]) ==
            (SOURCE_ID, REV, SOURCE_SIZE, SOURCE_HASH), "unexpected audited Silver source")
    gold = [(name, dbx.metadata(GOLD + "/" + name)) for name in GOLD_FILES]
    require(all(0 < m["size"] <= 150_000_000 for _, m in gold)
            and sum(m["size"] for _, m in gold) <= 300_000_000, "Gold size budget exceeded")
    client = boto3.client("s3", endpoint_url="https://" + os.environ["R2_ACCOUNT_ID"] +
                          ".r2.cloudflarestorage.com", region_name="auto",
                          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
    with tempfile.TemporaryDirectory() as d:
        file = Path(d) / "object"
        print("ACADEMIC_CUTOVER_START", flush=True)
        silver, audit = recover_or_copy(dbx, client, bucket, meta,
            PREFIX + "silver/openalex-annual-calendar.zip", file, audit_silver)
        file.unlink()
        receipts = [silver]
        for name, source in gold:
            receipt, _ = recover_or_copy(dbx, client, bucket, source,
                PREFIX + "gold/" + name, file, lambda p: validate_gold(name, p))
            receipts.append(receipt)
            file.unlink()
        manifest = {"schema": 1, "source_revision": REV, "audit": audit,
                    "objects": receipts, "publication_approved": False}
        file.write_text(json.dumps(manifest, sort_keys=True, ensure_ascii=False) + "\n")
        persist_file(client, bucket, file, PREFIX + "migration-manifest.json")
        print("ACADEMIC_CUTOVER_VERIFIED", json.dumps({"unique_works": audit["unique_works"],
            "institutions": audit["institutions"], "tables": audit["tables"],
            "objects": len(receipts), "bytes": sum(x["bytes"] for x in receipts),
            "manifest": PREFIX + "migration-manifest.json", "publication_approved": False}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Provider errors may contain credentials or private URLs; never log request bodies.
        print("ACADEMIC_CUTOVER_BLOCKED", type(exc).__name__, flush=True)
        if isinstance(exc, RuntimeError):
            print(str(exc), flush=True)
        status = getattr(exc, "code", None) or getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
        if type(status) is int:
            print("PROVIDER_HTTP_STATUS", status, flush=True)
        raise SystemExit(1) from None
