"""Gera candidatos temáticos mensais para a carga OpenAlex anual completa.

Não aceita classificações nem altera a Silver. Os resultados são experimentais
e não substituem indicadores publicados.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from itertools import groupby
import json
from pathlib import Path
import sqlite3
import tempfile

from pilot import rules, suggest, rank, safe_text

ROOT = Path(__file__).resolve().parents[2]
START, END = "2025-12-01", "2026-11-30"
OLD_START, OLD_END = "2025-12-07", "2026-12-07"
GAP_END = "2025-12-06"
VERSION = "im-openalex-annual-candidate-v1"
CANDIDATE_TYPES = frozenset(("article", "review", "preprint", "book", "book-chapter",
                             "dissertation", "report", "conference-paper"))


def validate_scope(db, manifest, catalog):
    enabled = {x["id"]: x for x in catalog if x.get("enabled") is True}
    if len(enabled) != 48 or "INST-011" in enabled:
        raise ValueError("Catálogo fora do escopo de 48 instituições")
    if (manifest.get("status"), manifest.get("start"), manifest.get("end"),
            manifest.get("baseline_run")) != ("complete", START, END, 47795501380):
        raise ValueError("Carga anual completa obrigatória")
    sources = manifest.get("sources", {})
    if set(sources) != set(enabled):
        raise ValueError("Cobertura institucional incompleta")
    baseline = db.execute("SELECT count(*) FROM collection_runs WHERE source_id='openalex' AND status='complete' AND window_start=? AND window_end=?", (OLD_START, OLD_END)).fetchone()[0]
    if baseline != 11:
        raise ValueError("Baseline nacional incompleta")
    runs = set()
    for source, item in sources.items():
        expected_end = GAP_END if enabled[source]["country"] == "BR" else END
        report = item.get("silver", {})
        if (item.get("status"), item.get("start"), item.get("end")) != ("complete", START, expected_end):
            raise ValueError("Janela incompleta para " + source)
        if (report.get("status"), report.get("source"), report.get("institution"), report.get("records")) != (
                "complete", source, enabled[source]["openalex_id"], item.get("records")):
            raise ValueError("Silver incompatível para " + source)
        if item.get("quarantined",0)!=report.get("quarantined",0):
            raise ValueError("Quarentena não reconciliada para " + source)
        run_id = report.get("run_id")
        if not run_id or run_id in runs:
            raise ValueError("ID de execução inválido")
        runs.add(run_id)
        row = db.execute("SELECT status,window_start,window_end FROM collection_runs WHERE id=? AND source_id='openalex'", (run_id,)).fetchone()
        count = db.execute("SELECT count(*) FROM observations WHERE run_id=?", (run_id,)).fetchone()[0]
        conflicts = report.get("identity_conflicts", 0)
        if conflicts:
            stored_conflicts = db.execute("SELECT count(*) FROM openalex_identity_conflicts WHERE run_id=?", (run_id,)).fetchone()[0]
            if stored_conflicts != conflicts:
                raise ValueError("Quarentena de identidade divergente para " + source)
        if row != ("complete", START, expected_end) or count + conflicts != report["records"]:
            raise ValueError("Observações Silver divergentes para " + source)
    if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute("PRAGMA quick_check").fetchone() != ("ok",):
        raise ValueError("Integridade Silver divergente")


def classify_fields(patterns, documentary, title, work_type, keywords, topics):
    if work_type not in CANDIDATE_TYPES:
        return "revisao_documental", {}
    status, evidence = suggest(patterns, documentary, title, None, keywords, None)
    if status == "revisao_documental":
        return status, evidence
    _, topic_hits = suggest(patterns, documentary, "", None, topics, None)
    for topic, fields in topic_hits.items():
        if fields.get("palavra_chave"):
            evidence.setdefault(topic, {})["topico_openalex"] = fields["palavra_chave"]
    return ("candidato" if evidence else "sem_correspondencia"), evidence


def months():
    return ["2025-12"] + [f"2026-{month:02d}" for month in range(1, 12)]


def generate(db, folder, sample_size=8, quarantined=0):
    patterns, documentary = rules(db)
    series = {month: dict(total=0, candidates=0, topics={topic:0 for topic in patterns})
              for month in months()}
    counts = Counter()
    types = Counter()
    samples = defaultdict(list)
    sql = """SELECT p.publication_id,p.title,p.canonical_url,p.publication_date,p.publication_type,
                    t.kind,t.label
             FROM publications p
             LEFT JOIN publication_terms pt ON pt.publication_id=p.publication_id
             LEFT JOIN terms t ON t.id=pt.term_id AND t.vocabulary='OpenAlex'
             WHERE p.publication_date BETWEEN ? AND ?
               AND EXISTS (SELECT 1 FROM observations o JOIN collection_runs r ON r.id=o.run_id
                           WHERE o.publication_id=p.publication_id AND r.source_id='openalex')
             ORDER BY p.publication_id,t.kind,t.label"""
    def keep_sample(group, row):
        bucket = samples[group]
        bucket.append((rank(group + ":" + row[0]),row))
        bucket.sort(key=lambda pair: pair[0])
        del bucket[sample_size:]

    with (folder/"candidatos.jsonl").open("w",encoding="utf-8") as output:
        for pid, rows in groupby(db.execute(sql,(START,END)),key=lambda row:row[0]):
            first = next(rows)
            _, title, url, published, work_type, kind, label = first
            month = published[:7]
            if len(published)!=10 or month not in series:
                raise ValueError("Data OpenAlex sem precisão diária: " + pid)
            terms = defaultdict(set)
            if kind and label:
                terms[kind].add(label)
            for row in rows:
                if row[5] and row[6]:
                    terms[row[5]].add(row[6])
            status, evidence = classify_fields(patterns,documentary,title,work_type,
                sorted(terms["keyword"]),sorted(terms["topic"]))
            counts[status] += 1
            types[work_type or "desconhecido"] += 1
            series[month]["total"] += 1
            if evidence:
                series[month]["candidates"] += 1
                for topic in evidence:
                    series[month]["topics"][topic] += 1
            record = dict(id=pid, fonte="openalex", mes=month, estado=status, evidencias=evidence, versao=VERSION)
            output.write(json.dumps(record,ensure_ascii=False,sort_keys=True)+"\n")
            sample=(pid,safe_text(title),safe_text(url or ""),work_type or "",month,
                    status,",".join(sorted(evidence)),"","")
            for group in (list(evidence) if evidence else [status]):
                keep_sample(group,sample)
    expected = db.execute("""SELECT count(*) FROM publications p WHERE publication_date BETWEEN ? AND ?
        AND EXISTS (SELECT 1 FROM observations o JOIN collection_runs r ON r.id=o.run_id
        WHERE o.publication_id=p.publication_id AND r.source_id='openalex')""",(START,END)).fetchone()[0]
    if sum(counts.values()) != expected:
        raise ValueError("Contagem de obras não reconciliada")
    reviewed = {row[0]:row for bucket in samples.values() for _,row in bucket}
    with (folder/"revisao.csv").open("w",encoding="utf-8-sig",newline="") as output:
        writer=csv.writer(output,delimiter=";")
        writer.writerow(["publication_id","titulo","link","tipo","mes","estado","temas_sugeridos","temas_revisados","observacao"])
        writer.writerows(sorted(reviewed.values(),key=lambda row:rank(row[0])))
    report=dict(version=VERSION,status="experimental",start=START,end=END,source="openalex",
                institutions=48,uniqueWorks=expected,candidates=counts["candidato"],
                quarantinedObservations=quarantined,
                classificationStatus=dict(counts),documentTypes=dict(types),
                candidateTypes=sorted(CANDIDATE_TYPES),reviewSample=len(reviewed),
                monthly=series,topics={topic:sum(row["topics"][topic] for row in series.values()) for topic in patterns})
    (folder/"monthly-candidates.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--silver",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        parser.error("Indique uma pasta de saída nova")
    catalog=json.loads((ROOT/"hub/catalog/institutions.json").read_text())
    manifest=json.loads(args.manifest.read_text())
    with closing(sqlite3.connect(args.silver.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        validate_scope(db,manifest,catalog)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
            folder=Path(temporary)/"edition"
            folder.mkdir()
            result=generate(db,folder,quarantined=sum(x.get('quarantined',0) for x in manifest['sources'].values()))
            folder.rename(args.output)
    print(json.dumps({k:v for k,v in result.items() if k!="monthly"},ensure_ascii=False))


if __name__=="__main__":
    main()
