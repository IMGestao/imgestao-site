"""Candidate mapping of native academic topic inventory to the shared taxonomy.
No network, no private persistence, no publication-level counts inferred from term counts.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from hub.market.topic_discovery import classify, CATALOG, norm

def map_topics(rows):
    seen=set()
    mappings=[]
    for row in rows:
        if row["kind"] != "topic":
            continue
        native_id=row["term_id"]
        if not native_id or native_id in seen:
            raise ValueError("Missing or duplicate native topic ID")
        seen.add(native_id)
        result=classify(row["label"])
        label=" "+re.sub(r"[^\w ]"," ",norm(row["label"]))+" "
        extra=[n["id"] for n in CATALOG["nodes"] if any(" "+norm(w)+" " in label for w in n.get("academic_terms",[]))]
        result["topics"]=sorted(set(result["topics"]+extra))
        mappings.append({"native_id":native_id,"label":row["label"],
            "general_ids":result["topics"],"taxonomy_version":CATALOG["version"],
            "status":"candidate" if result["topics"] else "unmapped",
            "method":"native_label_lexical_v2"})
    counts=Counter(m["status"] for m in mappings)
    return {"taxonomy_version":CATALOG["version"],"unit":"distinct_native_topics",
        "total":len(mappings),"candidate":counts["candidate"],"unmapped":counts["unmapped"],
        "validated":0,"publication_coverage":None,"semantic_precision":None,"mappings":mappings}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True,help="Private JSON array or existing top100-native-terms JSON")
    parser.add_argument("--output",required=True,help="Private candidate mapping JSON")
    args=parser.parse_args()
    if Path(args.input).suffix == ".parquet":
        import duckdb
        with duckdb.connect() as db:
            cursor=db.execute("SELECT kind,term_id,label FROM read_parquet(?) WHERE kind='topic' ORDER BY term_id",[args.input])
            rows=[dict(zip(("kind","term_id","label"),r)) for r in cursor.fetchall()]
    else:
        data=json.loads(Path(args.input).read_text(encoding="utf-8"))
        rows=data["rankings"]["topic"] if isinstance(data,dict) else data
    Path(args.output).write_text(json.dumps(map_topics(rows),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
