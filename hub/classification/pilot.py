"""Classificação candidata offline e amostra cega de revisão (F06)."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata
from html.parser import HTMLParser

HERE = Path(__file__).resolve().parent
VERSION = "im-f06-v1"
FIELDS = ["publication_id", "fonte", "titulo", "link", "temas_revisados", "observacao"]


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def normalize(text):
    parser = Text()
    parser.feed(text or "")
    parser.close()
    text = unicodedata.normalize("NFKC", " ".join(parser.parts))
    return " ".join(re.sub("[‐-―−]", "-", text).split())


def database(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("BEGIN")
    return closing(db)


def rules(db, experimental=False):
    poc = json.loads((HERE / "poc04.json").read_text())
    terms = json.loads((HERE / "terms-pt.json").read_text())
    labels = dict((i,(t,a)) for i,t,a in db.execute(
        "SELECT t.id,t.label,a.label FROM im_topics t JOIN im_axes a ON a.id=t.axis_id"))
    patterns = {}
    for row in poc["regras"]:
        topic = row["topic_id"]
        if labels[topic] != (row["tema"],row["eixo"]) or topic in patterns:
            raise ValueError("Taxonomia incompatível")
        pt = "|".join(map(re.escape, terms[topic]))
        patterns[topic] = re.compile(row["regex"] + r"|\b(?:" + pt + r")\b", re.I)
    if set(patterns) != set(labels) or len(labels) != 19 or set(terms) != set(labels):
        raise ValueError("Conjunto de temas divergente")
    if experimental:
        supplements = json.loads((HERE / "experimental-v2.json").read_text())
        for topic, expression in supplements.items():
            patterns[topic] = re.compile(patterns[topic].pattern + "|" + expression, re.I)
    return patterns, re.compile(poc["revisao_documental_regex"],re.I)


def supplements(db, path):
    fields = {}
    if path:
        with database(path) as bronze:
            if bronze.execute("SELECT finished FROM progress WHERE id=1").fetchone() != (1,):
                raise ValueError("Lote Bronze incompleto")
            for doi, raw, sha in bronze.execute("SELECT doi,payload,sha256 FROM records"):
                if hashlib.sha256(raw.encode()).hexdigest() != sha:
                    raise ValueError("Hash do registro Bronze divergente")
                pid = "doi:" + doi
                linked = db.execute("""SELECT 1 FROM observations o JOIN publications p USING(publication_id)
                    WHERE o.publication_id=? AND o.artifact_hash=? AND o.collected_at=p.updated_at""",(pid,sha))
                if linked.fetchone():
                    item = json.loads(raw)
                    fields[pid] = (item.get("abstract"),item.get("subject") or [])
    return fields


def suggest(patterns, review_pattern, title, abstract, keywords, eligible):
    normalized = normalize(title)
    if eligible == 0:
        return "inelegivel", {}
    if review_pattern.fullmatch(normalized):
        return "revisao_documental", {}
    fields = [("titulo",normalized),("resumo",normalize(abstract))]
    fields.extend(("palavra_chave",normalize(k)) for k in keywords)
    topics = {}
    for topic, pattern in patterns.items():
        evidence = {}
        for field, value in fields:
            hits = [m.group() for m in pattern.finditer(value)]
            if hits:
                evidence[field] = sorted(set(evidence.get(field, []) + hits))
        if evidence:
            topics[topic] = evidence
    return ("candidato" if topics else "sem_correspondencia"), topics


def safe_text(value):
    return "'" + value if value.lstrip().startswith(("=","+","-","@")) else value


def classify(db, bronze, out, size, experimental=False):
    version = "im-f06-v2-experimental" if experimental else VERSION
    patterns, documentary = rules(db, experimental)
    extra = supplements(db, bronze)
    groups = defaultdict(list)
    counts = defaultdict(Counter)
    topics_count = Counter()
    quality = Counter()
    sql = """SELECT p.publication_id,p.title,p.canonical_url,
        (SELECT group_concat(source_id,'+') FROM (SELECT DISTINCT r.source_id FROM observations o
         JOIN collection_runs r ON r.id=o.run_id WHERE o.publication_id=p.publication_id ORDER BY r.source_id)),
        (SELECT eligible FROM observations o WHERE o.publication_id=p.publication_id AND eligible IS NOT NULL
         ORDER BY collected_at DESC,run_id DESC LIMIT 1)
        FROM publications p ORDER BY p.publication_id"""
    with (out / "candidatos.jsonl").open("w") as file:
        for pid,title,url,provider,eligible in db.execute(sql):
            abstract, keywords = extra.get(pid,(None,[]))
            status, topics = suggest(patterns,documentary,title,abstract,keywords,eligible)
            counts[provider][status] += 1
            topics_count.update(topics.keys())
            quality["multitematicas"] += len(topics) > 1
            quality["resumos_disponiveis"] += bool(abstract)
            quality["palavras_chave_disponiveis"] += bool(keywords)
            quality["somente_resumo"] += bool(topics) and all(set(v)=={"resumo"} for v in topics.values())
            record = dict(id=pid, fonte=provider, estado=status, evidencias=topics, versao=version)
            file.write(json.dumps(record,ensure_ascii=False,sort_keys=True)+"\n")
            groups[provider,status].append((pid,provider,safe_text(title),safe_text(url or ""),"",""))
    chosen = []
    for group in groups.values():
        chosen.extend(sorted(group,key=lambda row: rank(row[0]))[:size])
    with (out / "revisao.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer = csv.writer(file,delimiter=";")
        writer.writerow(FIELDS)
        writer.writerows(sorted(chosen,key=lambda row: rank("review:"+row[0])))
    report = dict(versao=version, fontes=counts, qualidade=quality, amostra=len(chosen),
                  temas={t:topics_count[t] for t in sorted(patterns)})
    (out / "resumo.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    return report


def rank(key):
    return hashlib.sha256((VERSION+":"+key).encode()).digest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--silver",required=True,type=Path)
    cli.add_argument("--crossref-bronze",type=Path)
    cli.add_argument("--output",required=True,type=Path)
    cli.add_argument("--experimental", action="store_true", help="Testar vocabulário v2 em edição separada")
    cli.add_argument("--per-group",default=8,type=int)
    args = cli.parse_args()
    if args.per_group < 1 or args.output.exists():
        cli.error("Indique pasta nova e amostra positiva")
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp, database(args.silver) as db:
        folder = Path(tmp)/"edicao"
        folder.mkdir()
        report = classify(db,args.crossref_bronze,folder,args.per_group,args.experimental)
        folder.rename(args.output)
    print(json.dumps(report,ensure_ascii=False))


if __name__ == "__main__":
    main()
