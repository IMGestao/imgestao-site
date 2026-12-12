"""Build public institution-level aggregates from the immutable audited Silver edition.

Institution membership follows the original audited collection runs, not authorship
affiliations. No private identifiers or raw Silver data are exported.
"""
import collections
import json
import pathlib
import re

import duckdb
import pyarrow as pa

ROOT = pathlib.Path("source")
OUT = pathlib.Path("public/observatorio/beta04")
SRC = pathlib.Path("src/features/observatorio")


def locate(name):
    files = list(ROOT.rglob(name))
    assert len(files) == 1, (name, len(files))
    return files[0]


def load(name):
    return json.loads(locate(name).read_text(encoding="utf-8"))


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    assert path.stat().st_size < 24 * 1024 * 1024, (path, path.stat().st_size)


def main():
    audit = load("audit-report.json")
    table_manifest = load("table-manifest.json")
    manifest = load("annual-manifest.json")
    volumes = load("institutional-volumes.json")
    edition = json.loads((SRC / "openalex-annual.json").read_text())
    hierarchy = json.loads((OUT / "hierarchy.json").read_text())
    assert audit["status"] == "audited" and audit["uniqueWorks"] == hierarchy["works"] == 592803
    assert table_manifest["recovery_verified"]
    assert hierarchy["sourceRevision"] == "0166254701111240000000350a9cca1"
    assert hierarchy["taxonomySha256"] == "9d98f950bb26b0b6c4ae3458b83536db049668ee32492bcb9c8dbed1a1972c3c"
    # Compare the audited analytical scope and each institution by stable ID.
    # The source citation and JSON ordering are presentation metadata.
    for key in ("start", "end", "uniqueWorks"):
        assert volumes[key] == edition[key], (key, volumes[key], edition[key])
    institutions = {x["id"]: x for x in edition["institutions"]}
    audited_institutions = {x["id"]: x for x in volumes["institutions"]}
    assert len(volumes["institutions"]) == len(audited_institutions) == 48
    assert len(edition["institutions"]) == len(institutions) == 48
    assert set(audited_institutions) == set(institutions)
    for key, row in institutions.items():
        assert audited_institutions[key]["works"] == row["works"], (key, audited_institutions[key]["works"], row["works"])
    print("INSTITUTION_VOLUMES_RECONCILED", len(institutions), sum(x["works"] for x in institutions.values()), flush=True)
    assert len(institutions) == 48 and sum(x["works"] for x in institutions.values()) == audit["institutionalLinks"] == 725045
    assert set(manifest["sources"]) == set(institutions)
    assert all(re.fullmatch(r"INST-\d+", key) for key in institutions)
    runs = [(key, item["silver"]["run_id"]) for key, item in manifest["sources"].items()]
    baseline = [(row["source"], row["run_id"]) for row in audit["bronze"] if row.get("baseline") is True]
    assert len(baseline) == 11, baseline
    runs += baseline
    assert len(runs) == len({run for _, run in runs}) == 59
    assert all(key in institutions for key, _ in runs)

    db = duckdb.connect("institution-filter.duckdb")
    db.execute("SET memory_limit='3GB'")
    db.execute("SET threads=2")
    for name in ["publications", "terms", "publication_terms", "observations", "collection_runs"]:
        i, entry = next((i,t) for i,t in enumerate(table_manifest["tables"]) if t["table"] == name)
        db.read_parquet(str(locate(f"{i:03d}.parquet"))).create_view(name)
        assert db.execute(f"SELECT count(*) FROM {name}").fetchone()[0] == entry["rows"]
    db.register("run_map", pa.Table.from_pylist([dict(institution_id=k, run_id=v) for k,v in runs]))
    assert db.execute("SELECT count(*) FROM run_map JOIN collection_runs ON run_id=id WHERE status='complete' AND source_id='openalex'").fetchone()[0] == len(runs)
    db.execute("CREATE TABLE annual AS SELECT publication_id,substr(publication_date,1,7) AS month,title,publication_date,doi,openalex_id,canonical_url FROM publications WHERE publication_date BETWEEN ? AND ?", [audit["start"], audit["end"]])
    assert dict(db.execute("SELECT month,count(*) FROM annual GROUP BY month").fetchall()) == audit["monthly"]
    db.execute("CREATE TABLE membership AS SELECT DISTINCT r.institution_id,a.publication_id,a.month FROM run_map r JOIN observations o USING(run_id) JOIN annual a USING(publication_id)")
    assert dict(db.execute("SELECT institution_id,count(*) FROM membership GROUP BY institution_id").fetchall()) == {k:x["works"] for k,x in institutions.items()}
    assert db.execute("SELECT count(*),count(DISTINCT publication_id) FROM membership").fetchone() == (725045,592803)

    nodes = {n["id"]:n for n in hierarchy["nodes"]}
    mapping=[]
    for term, in db.execute("SELECT DISTINCT t.id FROM annual a JOIN publication_terms p USING(publication_id) JOIN terms t ON t.id=p.term_id WHERE t.kind='topic'").fetchall():
        topic = re.search(r"T[0-9]+$", term, re.I).group().upper()
        sub = nodes[topic]["parent"]
        field = nodes[sub]["parent"]
        area = nodes[field]["parent"]
        mapping.append(dict(term_id=term,topic=topic,subfield=sub,field=field,area=area))
    assert len(mapping) == len({x["topic"] for x in mapping}) == hierarchy["topics"] == 4389
    db.register("topic_map", pa.Table.from_pylist(mapping))
    db.execute("CREATE TABLE links AS SELECT a.publication_id,a.month,m.area,m.field,m.subfield,m.topic FROM annual a JOIN publication_terms p USING(publication_id) JOIN topic_map m USING(term_id)")
    assert db.execute("SELECT count(*),count(DISTINCT publication_id) FROM links").fetchone() == (1758616,586204)
    db.execute("CREATE TABLE votes AS SELECT publication_id,area,count(*) AS n FROM links GROUP BY ALL")
    db.execute("CREATE TABLE chosen AS SELECT publication_id,CASE WHEN max(n)*2>sum(n) THEN arg_max(area,n) ELSE 'conflict' END AS area FROM votes GROUP BY publication_id")
    months = hierarchy["months"]
    month_index = {m:i for i,m in enumerate(months)}
    area_keys = ["exact","human","bio","conflict","unknown"]
    results = {}
    for key, meta in institutions.items():
        results[key] = dict(version="0.4",status="audited_institution",sourceRevision=hierarchy["sourceRevision"],taxonomySha256=hierarchy["taxonomySha256"],institutionId=key,institutionName=meta["name"],institutions=1,months=months,monthly=[0]*12,exclusive={k:[0]*12 for k in area_keys},works=meta["works"],withTopics=0,keywords=0,topics=0,nodes=[])
    for key,month,n in db.execute("SELECT institution_id,month,count(*) FROM membership GROUP BY ALL").fetchall():
        results[key]["monthly"][month_index[month]]=n
    for key,area,month,n in db.execute("SELECT institution_id,coalesce(c.area,'unknown'),m.month,count(*) FROM membership m LEFT JOIN chosen c USING(publication_id) GROUP BY ALL").fetchall():
        results[key]["exclusive"][area][month_index[month]]=n
    for key,n in db.execute("SELECT institution_id,count(DISTINCT t.id) FROM membership m JOIN publication_terms p USING(publication_id) JOIN terms t ON t.id=p.term_id WHERE t.kind='keyword' GROUP BY institution_id").fetchall():
        results[key]["keywords"]=n
    db.execute("CREATE TABLE scoped_links AS SELECT m.institution_id,l.* FROM membership m JOIN links l USING(publication_id,month)")
    per_node = collections.defaultdict(dict)
    for col in ["area","field","subfield","topic"]:
        for key,node_id,month,n in db.execute(f"SELECT institution_id,{col},month,count(DISTINCT publication_id) FROM scoped_links GROUP BY ALL").fetchall():
            entry=per_node[key].setdefault(node_id,dict(id=node_id,parent=nodes[node_id]["parent"],label=nodes[node_id]["label"],level=nodes[node_id]["level"],monthly=[0]*12,topics=0))
            entry["monthly"][month_index[month]]=n
    for key, result in results.items():
        scoped = per_node[key]
        for node in scoped.values():
            node["works"]=sum(node["monthly"])
            if node["level"]==4:
                result["topics"]+=1
                current=node["id"]
                while current:
                    scoped[current]["topics"]+=1
                    current=scoped[current]["parent"]
        result["withTopics"]=result["works"]-sum(result["exclusive"]["unknown"])
        assert sum(result["monthly"])==result["works"]
        assert all(sum(v[i] for v in result["exclusive"].values())==n for i,n in enumerate(result["monthly"]))
        assert result["topics"]<=hierarchy["topics"] and result["keywords"]<=hierarchy["keywords"]
        for node in scoped.values():
            upper=scoped[node["parent"]]["monthly"] if node["parent"] else result["monthly"]
            assert all(x<=y for x,y in zip(node["monthly"],upper))
            assert node["works"]<=nodes[node["id"]]["works"]
        result["nodes"]=sorted(scoped.values(),key=lambda n:(n["level"],n["id"]))
        save(OUT/"institutions"/(key+".json"),result)

    # One bounded reference per institution/topic/month. Split by discipline so
    # navigation never needs to download a corpus or thousands of tiny files.
    cursor=db.execute("""SELECT institution_id,field,topic,month,title,publication_date,doi,openalex_id,canonical_url
    FROM (SELECT l.institution_id,l.field,l.topic,l.month,a.title,a.publication_date,a.doi,a.openalex_id,a.canonical_url,
    row_number() OVER(PARTITION BY l.institution_id,l.topic,l.month ORDER BY a.publication_date DESC,a.publication_id) AS rn
    FROM scoped_links l JOIN annual a USING(publication_id,month)) WHERE rn=1
    ORDER BY institution_id,field,topic,month DESC""")
    current=None
    grouped={}
    references=0
    files=0
    seen=set()
    while batch:=cursor.fetchmany(10000):
        for key,field,topic,month,title,date,doi,oid,url in batch:
            group=(key,field)
            if group!=current:
                if current:
                    save(OUT/"institution-references"/current[0]/(current[1]+".json"),grouped)
                    files+=1
                current=group
                grouped={}
            assert topic in per_node[key] and per_node[key][topic]["monthly"][month_index[month]]>0
            if doi and doi.startswith("10."):
                link="https://doi.org/"+doi
            elif oid and re.search(r"W[0-9]+$",oid,re.I):
                link="https://openalex.org/"+re.search(r"W[0-9]+$",oid,re.I).group().upper()
            elif url and url.startswith("https://"):
                link=url
            else:
                link=None
            grouped.setdefault(topic,[]).append(dict(month=month,title=title,date=date,url=link))
            references+=1
            seen.add((key,topic))
    if current:
        save(OUT/"institution-references"/current[0]/(current[1]+".json"),grouped)
        files+=1
    assert len(seen)==sum(v["topics"] for v in results.values())
    expected_references=sum(sum(n>0 for n in node["monthly"]) for scoped in per_node.values() for node in scoped.values() if node["level"]==4)
    assert references==expected_references
    index=dict(status="ready",sourceRevision=hierarchy["sourceRevision"],institutions=[dict(id=k,works=v["works"],topics=v["topics"],keywords=v["keywords"]) for k,v in sorted(results.items())],references=references,referenceFiles=files)
    save(SRC/"institution-filter-index.json",index)
    print("INSTITUTION_FILTER_APPROVED",len(results),references,files,flush=True)


if __name__=="__main__":
    main()
