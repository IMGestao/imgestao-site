"""Derive auditable general classification candidates from the verified private annual edition."""
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from hub.storage.academic_migration import PREFIX, REV, GOLD_FILES, SOURCE_SIZE
from hub.storage.academic_native_taxonomy import verified_json
from hub.storage.academic_r2 import persist_file

NATIVE_KEY = "academic/taxonomy/native/9649ffcbdeb4bb9bcc090dd27a4033ba6b9f9398acca1727ebcb9a17ad55c832.json"
# Candidate crosswalk only: preserve native labels separately, never imply semantic approval.
DOMAIN_TO_AREA = {"social sciences": "humanas", "physical sciences": "exatas",
                  "life sciences": "biologicas", "health sciences": "biologicas"}


def macro_rows(snapshot):
    h = snapshot["hierarchy"]
    labels = {str(key): value.strip().casefold() for key, value in h["domains"].items()}
    if set(labels.values()) != set(DOMAIN_TO_AREA):
        raise ValueError("Unexpected native domain catalog")
    return [("openalex:" + tid, DOMAIN_TO_AREA[labels[str(topic["domain_id"])]])
            for tid, topic in sorted(h["topics"].items())]


def fetch_silver(client, bucket, manifest, dest):
    expected = next(x for x in manifest["objects"] if x["key"].endswith("/silver/openalex-annual-calendar.zip"))
    if expected["bytes"] != SOURCE_SIZE:
        raise RuntimeError("Unexpected Silver size")
    obj = client.get_object(Bucket=bucket, Key=expected["key"])
    digest = hashlib.sha256()
    size = 0
    with obj["Body"] as src, Path(dest).open("wb") as out:
        while block := src.read(8 * 1024 * 1024):
            digest.update(block)
            size += len(block)
            if size > SOURCE_SIZE:
                raise RuntimeError("Silver size exceeded")
            out.write(block)
    if size != SOURCE_SIZE or digest.hexdigest() != expected["sha256"]:
        raise RuntimeError("Silver readback integrity mismatch")


def unpack_tables(path, folder):
    with zipfile.ZipFile(path) as z:
        def locate(name):
            matches = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == name]
            if len(matches) != 1:
                raise RuntimeError("Unexpected Silver archive layout")
            return matches[0]
        manifest = json.loads(z.read(locate("table-manifest.json")))
        counts = {}
        for name in ("publications", "publication_terms", "terms"):
            i, meta = next((i, m) for i, m in enumerate(manifest["tables"]) if m["table"] == name)
            with z.open(locate(f"{i:03d}.parquet")) as src, (folder / (name + ".parquet")).open("wb") as out:
                shutil.copyfileobj(src, out, 4 * 1024 * 1024)
            counts[name] = meta["rows"]
    return counts


def classify(folder, native, candidates, manifest, source_counts):
    import duckdb
    with duckdb.connect(str(folder / "general.duckdb")) as con:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        for name, count in source_counts.items():
            con.read_parquet(str(folder / (name + ".parquet"))).create_view(name)
            if con.execute(f"SELECT count(*) FROM {name}").fetchone()[0] != count:
                raise RuntimeError("Silver table count mismatch")
        con.execute("CREATE TABLE population AS SELECT publication_id, substr(publication_date,1,7) AS month FROM publications WHERE publication_date BETWEEN '2025-12-01' AND '2026-11-30'")
        if con.execute("SELECT count(*), count(DISTINCT publication_id) FROM population").fetchone() != (592803,592803):
            raise RuntimeError("Annual population mismatch")
        if dict(con.execute("SELECT month,count(*) FROM population GROUP BY month").fetchall()) != manifest["audit"]["monthly"]:
            raise RuntimeError("Monthly population mismatch")
        con.execute("CREATE TABLE native_macro(term_id VARCHAR PRIMARY KEY, area VARCHAR NOT NULL)")
        con.executemany("INSERT INTO native_macro VALUES (?,?)", macro_rows(native))
        con.execute("CREATE TABLE links AS SELECT DISTINCT p.publication_id,p.month,t.term_id FROM population p JOIN publication_terms t USING(publication_id) JOIN terms s ON t.term_id=s.id WHERE s.kind='topic'")
        native_total, covered = con.execute("SELECT count(DISTINCT l.term_id),count(DISTINCT n.term_id) FROM links l LEFT JOIN native_macro n USING(term_id)").fetchone()
        if native_total != 4389 or covered != native_total:
            raise RuntimeError("Native topic reconciliation mismatch")
        con.execute("CREATE TABLE macro AS SELECT DISTINCT l.publication_id,l.month,n.area FROM links l JOIN native_macro n USING(term_id)")
        con.execute("CREATE TABLE im_catalog(term_id VARCHAR, general_id VARCHAR, PRIMARY KEY(term_id,general_id))")
        mapping = [(row["native_id"], gid) for row in candidates["mappings"] for gid in row["general_ids"]]
        if mapping:
            con.executemany("INSERT INTO im_catalog VALUES (?,?)", mapping)
        con.execute("CREATE TABLE general AS SELECT DISTINCT l.publication_id,l.month,c.general_id FROM links l JOIN im_catalog c USING(term_id)")
        con.execute("""CREATE TABLE per_work AS
            SELECT p.publication_id,p.month,coalesce(a.areas,0) AS area_count,
                CASE WHEN a.areas=1 THEN a.single_area WHEN a.areas>1 THEN 'multidisciplinar'
                    ELSE 'sem_topico_nativo' END AS macro_status,
                coalesce(g.categories,0) AS general_candidate_count
            FROM population p
            LEFT JOIN (SELECT publication_id,count(*) AS areas,min(area) AS single_area FROM macro GROUP BY publication_id) a USING(publication_id)
            LEFT JOIN (SELECT publication_id,count(*) AS categories FROM general GROUP BY publication_id) g USING(publication_id)
        """)
        if con.execute("SELECT count(*),count(DISTINCT publication_id) FROM per_work").fetchone() != (592803,592803):
            raise RuntimeError("Per-work candidate reconciliation mismatch")
        def records(sql):
            cur=con.execute(sql)
            names=[d[0] for d in cur.description]
            return [dict(zip(names,row)) for row in cur.fetchall()]
        totals = {r["macro_status"]:r["works"] for r in records("SELECT macro_status,count(*) AS works FROM per_work GROUP BY macro_status ORDER BY macro_status")}
        macro_monthly=records("SELECT month,macro_status,count(*) AS works FROM per_work GROUP BY ALL ORDER BY month,macro_status")
        incidence=records("SELECT area,count(*) AS works FROM macro GROUP BY area ORDER BY area")
        lexical=con.execute("SELECT count(*) FILTER(WHERE general_candidate_count>0), coalesce(sum(general_candidate_count),0) FROM per_work").fetchone()
        monthly=records("SELECT month, count(*) AS works, count(*) FILTER(WHERE general_candidate_count>0) AS lexical_candidate_works FROM per_work GROUP BY month ORDER BY month")
        if sum(totals.values()) != 592803 or sum(x["works"] for x in macro_monthly) != 592803 or sum(x["lexical_candidate_works"] for x in monthly) != lexical[0]:
            raise RuntimeError("Candidate totals mismatch")
        out = folder / "output"
        out.mkdir()
        for table, keys in [("per_work","publication_id"),("macro","publication_id,area"),("general","publication_id,general_id")]:
            path=out/(table+".parquet")
            con.execute(f"COPY (SELECT * FROM {table} ORDER BY {keys}) TO '{str(path)}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            if con.execute("SELECT count(*) FROM read_parquet(?)",[str(path)]).fetchone() != con.execute(f"SELECT count(*) FROM {table}").fetchone():
                raise RuntimeError("Candidate Parquet row count mismatch")
        summary={"schema":1,"source_revision":REV,"source_native_key":NATIVE_KEY,
                 "general_taxonomy_version":candidates["taxonomy_version"],
                 "unique_works":592803,"native_topics_matched":covered,
                 "macro_status":totals,"macro_monthly":macro_monthly,"macro_incidences":incidence,
                 "lexical_candidate_works":lexical[0],"lexical_candidate_incidences":int(lexical[1]),
                 "monthly":monthly,"validated_classifications":0,"semantic_precision":None,
                 "publication_approved":False,
                 "definition":"Candidate macro areas from all native topic domains, multi-area separated; lexical IM category candidates independent. No inference of primary topic."}
        (out/"summary.json").write_text(json.dumps(summary,sort_keys=True,ensure_ascii=False)+"\n")
    return out, summary


def main():
    import boto3
    bucket=os.environ["R2_BUCKET"]
    if bucket!="im-academic-data" or os.environ["R2_PRIVATE_CONFIRMED"]!="yes":
        raise RuntimeError("Dedicated academic destination not confirmed")
    client=boto3.client("s3",endpoint_url="https://"+os.environ["R2_ACCOUNT_ID"]+".r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],region_name="auto")
    manifest=verified_json(client,bucket,PREFIX+"migration-manifest.json")
    native=verified_json(client,bucket,NATIVE_KEY)
    candidates=verified_json(client,bucket,PREFIX+"gold/"+GOLD_FILES[-1])
    if (manifest["source_revision"]!=REV or native["source_revision"]!=REV or native["counts"]["topics"]!=4516
            or candidates["total"]!=4389 or candidates["validated"]!=0):
        raise RuntimeError("Unexpected verified source editions")
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        path=folder/"silver.zip"
        fetch_silver(client,bucket,manifest,path)
        counts=unpack_tables(path,folder)
        path.unlink()
        out,summary=classify(folder,native,candidates,manifest,counts)
        prefix=PREFIX+"gold/general-candidates-v1/"+NATIVE_KEY.rsplit("/",1)[-1].removesuffix(".json")+"/"
        receipts=[]
        for file in sorted(out.iterdir()):
            result=persist_file(client,bucket,file,prefix+file.name)
            receipts.append({k:result[k] for k in ("key","sha256","bytes")})
        receipt_path=folder/"manifest.json"
        receipt_path.write_text(json.dumps({"source_revision":REV,"objects":receipts,
                                            "publication_approved":False},sort_keys=True))
        persist_file(client,bucket,receipt_path,prefix+"manifest.json")
        print("GENERAL_GOLD_CANDIDATES_VERIFIED",json.dumps({k:summary[k] for k in ("unique_works","native_topics_matched",
            "macro_status","macro_incidences","lexical_candidate_works","lexical_candidate_incidences","validated_classifications","publication_approved")}),flush=True)


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("GENERAL_GOLD_BLOCKED",type(exc).__name__,flush=True)
        if isinstance(exc,RuntimeError):
            print(str(exc),flush=True)
        status=getattr(exc,"code",None) or getattr(exc,"response",{}).get("ResponseMetadata",{}).get("HTTPStatusCode")
        if type(status) is int:
            print("PROVIDER_HTTP_STATUS",status,flush=True)
        raise SystemExit(1) from None
