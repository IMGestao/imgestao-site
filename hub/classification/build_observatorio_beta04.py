import collections, hashlib, json, pathlib, re, urllib.request
import duckdb
import pyarrow as pa

root=pathlib.Path("source")
def locate(name):
    matches=list(root.rglob(name))
    assert len(matches)==1,(name,len(matches))
    return matches[0]
audit=json.loads(locate("audit-report.json").read_text())
manifest=json.loads(locate("table-manifest.json").read_text())
assert audit["status"]=="audited" and audit["uniqueWorks"]==592803 and manifest["recovery_verified"]
raw=urllib.request.urlopen("https://raw.githubusercontent.com/ourresearch/openalex-topic-classification/main/v2/data/topics/topics.json",timeout=90).read()
digest=hashlib.sha256(raw).hexdigest()
assert digest=="9d98f950bb26b0b6c4ae3458b83536db049668ee32492bcb9c8dbed1a1972c3c",digest
taxonomy={t["id"]:t for t in json.loads(raw)}
assert len(taxonomy)==4516
db=duckdb.connect("beta04.duckdb")
db.execute("SET memory_limit='3GB'")
db.execute("SET threads=2")
for name in ["publications","terms","publication_terms"]:
    i,entry=next((i,t) for i,t in enumerate(manifest["tables"]) if t["table"]==name)
    db.read_parquet(str(locate(f"{i:03d}.parquet"))).create_view(name)
    assert db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]==entry["rows"]
db.execute("CREATE TABLE annual AS SELECT publication_id,substr(publication_date,1,7) AS month,title,publication_date,doi,openalex_id,canonical_url FROM publications WHERE publication_date BETWEEN ? AND ?",[audit["start"],audit["end"]])
assert dict(db.execute("SELECT month,count(*) FROM annual GROUP BY month").fetchall())==audit["monthly"]
assert db.execute("SELECT count(*),count(DISTINCT publication_id) FROM annual").fetchone()==(592803,592803)
areas={"Physical Sciences":("exact","Exatas"),"Social Sciences":("human","Humanas"),"Life Sciences":("bio","Biológicas e Saúde"),"Health Sciences":("bio","Biológicas e Saúde")}
nodes={}
def node(key,parent,label,level):
    value=dict(id=key,parent=parent,label=label,level=level)
    assert key not in nodes or nodes[key]==value
    nodes[key]=value
rows=[]
for term,label in db.execute("SELECT DISTINCT t.id,t.label FROM annual a JOIN publication_terms p USING(publication_id) JOIN terms t ON t.id=p.term_id WHERE t.kind='topic'").fetchall():
    key=re.search(r"T[0-9]+$",term,re.I).group().upper()
    item=taxonomy[key];area,area_label=areas[item["domain"]["display_name"]]
    field="f"+item["field"]["id"];sub="s"+item["subfield"]["id"]
    node(area,None,area_label,1)
    node(field,area,item["field"]["display_name"],2)
    node(sub,field,item["subfield"]["display_name"],3)
    node(key,sub,label,4)
    rows.append(dict(term_id=term,area=area,field=field,subfield=sub,topic=key))
assert len(rows)==4389 and len({r["topic"] for r in rows})==4389
# The pinned official taxonomy is the canonical hierarchy for this dashboard.
# Previously reconciled macroareas used observed Bronze domains first; differences
# are reported explicitly, never silently forced to match the prior edition.
topic_counts=collections.Counter(r["area"] for r in rows)
previous_topics={"exact":1472,"human":1495,"bio":1422}
assert set(topic_counts)==set(previous_topics) and sum(topic_counts.values())==4389
print("BETA04_TAXONOMY_COMPARISON",json.dumps(dict(current=topic_counts,previous=previous_topics)),flush=True)
db.register("map_input",pa.Table.from_pylist(rows))
db.execute("CREATE TABLE topic_map AS SELECT * FROM map_input")
db.execute("CREATE TABLE links AS SELECT a.publication_id,a.month,m.area,m.field,m.subfield,m.topic FROM annual a JOIN publication_terms p USING(publication_id) JOIN topic_map m USING(term_id)")
assert db.execute("SELECT count(*),count(DISTINCT publication_id) FROM links").fetchone()==(1758616,586204)
months=sorted(audit["monthly"])
for n in nodes.values():n["monthly"]=[0]*len(months);n["topics"]=0
for col in ["area","field","subfield","topic"]:
    for key,month,count in db.execute(f"SELECT {col},month,count(DISTINCT publication_id) FROM links GROUP BY ALL").fetchall():
        nodes[key]["monthly"][months.index(month)]=count
for r in rows:
    for col in ["area","field","subfield","topic"]:nodes[r[col]]["topics"]+=1
for n in nodes.values():n["works"]=sum(n["monthly"])
# Exclusive macroarea totals separately from overlapping topic incidence.
db.execute("CREATE TABLE votes AS SELECT publication_id,area,count(*) AS n FROM links GROUP BY ALL")
db.execute("CREATE TABLE chosen AS SELECT publication_id,CASE WHEN max(n)*2>sum(n) THEN arg_max(area,n) ELSE 'conflict' END AS area FROM votes GROUP BY publication_id")
exclusive={a:[0]*len(months) for a in ["exact","human","bio","conflict","unknown"]}
for area,month,n in db.execute("SELECT coalesce(c.area,'unknown'),a.month,count(*) FROM annual a LEFT JOIN chosen c USING(publication_id) GROUP BY ALL").fetchall():
    exclusive[area][months.index(month)]=n
exclusive_totals={k:sum(v) for k,v in exclusive.items()}
previous_exclusive=dict(exact=205396,human=132028,bio=243056,conflict=5724,unknown=6599)
assert sum(exclusive_totals.values())==592803 and exclusive_totals["unknown"]==6599
assert all(sum(v[i] for v in exclusive.values())==audit["monthly"][m] for i,m in enumerate(months))
incidence={k:nodes[k]["works"] for k in ["exact","human","bio"]}
assert all(exclusive_totals[k]<=incidence[k]<=586204 for k in incidence)
print("BETA04_MACROAREA_COMPARISON",json.dumps(dict(current=exclusive_totals,previous=previous_exclusive,incidence=incidence)),flush=True)
for n in nodes.values():
    if n["parent"]:
        assert all(x<=y for x,y in zip(n["monthly"],nodes[n["parent"]]["monthly"]))
out=pathlib.Path("public/observatorio/beta04")
out.mkdir(parents=True,exist_ok=True)
samples=out/"publications";samples.mkdir(exist_ok=True)
def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
summary=dict(version="0.4",status="reconciled_native_topic_incidence",sourceRevision="0166254701111240000000350a9cca1",taxonomySha256=digest,taxonomyPolicy="pinned_official_hierarchy",previousMacroareas=previous_exclusive,previousTopicCounts=previous_topics,topicCounts=dict(topic_counts),months=months,monthly=[audit["monthly"][m] for m in months],works=592803,institutions=48,topics=4389,keywords=699800,exclusive=exclusive,withTopics=586204,nodes=sorted(nodes.values(),key=lambda n:(n["level"],n["id"])))
save(out/"hierarchy.json",summary)
# Only a bounded subset of public bibliographic metadata is exposed; never the raw Silver.
# Two records per topic and month, deterministically sorted, with an original DOI/OpenAlex link.
sql="""SELECT topic,month,title,publication_date,doi,openalex_id,canonical_url
FROM (SELECT l.topic,l.month,a.title,a.publication_date,a.doi,a.openalex_id,a.canonical_url,
row_number() OVER(PARTITION BY l.topic,l.month ORDER BY a.publication_date DESC,a.publication_id) AS rn
FROM links l JOIN annual a USING(publication_id,month)) WHERE rn<=2 ORDER BY topic,month DESC,rn"""
grouped=collections.defaultdict(list)
for topic,month,title,date,doi,oid,url in db.execute(sql).fetchall():
    if doi and doi.startswith("10."):link="https://doi.org/"+doi
    elif oid and re.search(r"W[0-9]+$",oid,re.I):link="https://openalex.org/"+re.search(r"W[0-9]+$",oid,re.I).group().upper()
    elif url and url.startswith("https://"):link=url
    else:link=None
    grouped[topic].append(dict(month=month,title=title,date=date,url=link))
assert set(grouped)=={r["topic"] for r in rows}
for key,items in grouped.items():save(samples/(key+".json"),items)
assert len(list(samples.glob("*.json")))==4389
assert all(len(items)<=24 for items in grouped.values())
print("BETA04_HIERARCHY_RECONCILED",json.dumps(dict(works=592803,topics=4389,levels=dict(collections.Counter(n["level"] for n in nodes.values())),exclusive={k:sum(v) for k,v in exclusive.items()},sampleRecords=sum(map(len,grouped.values())))),flush=True)
