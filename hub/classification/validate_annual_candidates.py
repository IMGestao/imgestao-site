"""Read-only reconciliation of experimental classification; never accepts labels."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
import tempfile
from openalex_annual import generate, validate_scope
from pilot import rank, safe_text

def validate(silver, manifest, original, output):
    catalog = json.loads((Path(__file__).resolve().parents[2]/"hub/catalog/institutions.json").read_text())
    state = json.loads(manifest.read_text())
    output.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect(silver.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        validate_scope(db,state,catalog)
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp)
            report = generate(db,fresh,quarantined=sum(x.get("quarantined",0) for x in state["sources"].values()))
            old = json.loads((original/"monthly-candidates.json").read_text())
            if old != report:
                raise ValueError("Classification summary differs from independent replay")
            from itertools import zip_longest
            groups = defaultdict(list)
            evidence = Counter()
            weak = Counter()
            count = 0
            candidates = 0
            with (original/"candidatos.jsonl").open() as a,(fresh/"candidatos.jsonl").open() as b:
                for left,right in zip_longest(a,b):
                    if left is None or right is None or json.loads(left)!=json.loads(right):
                        raise ValueError("Classification record differs from replay")
                    row = json.loads(left)
                    count += 1
                    pid = row["id"]
                    status = row["estado"]
                    candidates += status=="candidato"
                    if status=="candidato":
                        for topic, fields in row["evidencias"].items():
                            evidence[topic]+=1
                            weak[topic]+=int("titulo" not in fields)
                            groups[topic].append(pid)
                    else:
                        groups[status].append(pid)
            if count!=report["uniqueWorks"] or candidates!=report["candidates"]:
                raise ValueError("Record counts differ")
        selected=set()
        for group,ids in groups.items():
            n=100 if group.startswith("TOP-") else 200
            selected.update(sorted(ids,key=lambda pid:rank("blind:"+group+":"+pid))[:n])
        with (output/"blind-review.csv").open("w",encoding="utf-8-sig",newline="") as out:
            writer=csv.writer(out,delimiter=";")
            writer.writerow(["publication_id","titulo","link","tipo","temas_revisados","observacao"])
            for pid in sorted(selected,key=lambda p:rank("blind-order:"+p)):
                row=db.execute("SELECT title,canonical_url,publication_type FROM publications WHERE publication_id=?",(pid,)).fetchone()
                if row is None:
                    raise ValueError("Publication not found in Silver")
                writer.writerow([pid,*[safe_text(x or "") for x in row],"",""])
        result=dict(status="technical_replay_verified_semantic_review_pending",publications=count,candidates=candidates,
                    topic_assignments=dict(evidence),assignments_without_title_evidence=dict(weak),
                    sample_unique=len(selected),sample_design="up to 100 per predicted topic, 200 per noncandidate status",
                    semantic_acceptance=False)
        (output/"validation-report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("silver","manifest","original","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    validate(a.silver,a.manifest,a.original,a.output)
