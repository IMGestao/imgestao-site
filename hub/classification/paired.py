"""Prepara ou avalia uma amostra cega comum a duas versões congeladas."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import re
import tempfile

from evaluate import metrics, read_labels
from pilot import database, FIELDS, normalize, rank, safe_text


def title_key(value):
    return " ".join(re.findall(r"\w+", normalize(value).casefold()))


def predictions(folder, version):
    result = {}
    for line in (folder / "candidatos.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["versao"] != version or row["id"] in result:
            raise ValueError("Versão ou ID incompatível")
        result[row["id"]] = row
    return result


def prepare(args, folder):
    with database(args.previous) as old:
        excluded = dict(old.execute("SELECT publication_id,title FROM publications"))
    titles = {title_key(title) for title in excluded.values()}
    profiles = [predictions(args.v1,"im-f06-v1"), predictions(args.v2,"im-f06-v2-experimental")]
    with database(args.silver) as db:
        rows = list(db.execute("SELECT publication_id,title,canonical_url FROM publications ORDER BY publication_id"))
        topics = [i for i, in db.execute("SELECT id FROM im_topics ORDER BY id")]
    ids = {r[0] for r in rows}
    if any(set(profile) != ids for profile in profiles):
        raise ValueError("Predições e base não correspondem")
    groups = defaultdict(list)
    kept_titles = set()
    skipped = Counter()
    coverage = Counter()
    for pid,title,url in rows:
        key = title_key(title)
        if pid in excluded or key in titles:
            skipped["base_anterior"] += 1
            continue
        if key in kept_titles:
            skipped["titulo_repetido_no_lote"] += 1
            continue
        kept_titles.add(key)
        a,b = [p[pid] for p in profiles]
        if a["fonte"] != b["fonte"]:
            raise ValueError("Fonte divergente")
        labels = [sorted(r["evidencias"]) for r in (a,b)]
        coverage["v1"] += bool(labels[0])
        coverage["v2"] += bool(labels[1])
        group = "divergente" if labels[0] != labels[1] else ("com_tema" if labels[0] else "sem_tema")
        stratum = a["fonte"]+"/"+group
        groups[stratum].append((pid,a["fonte"],safe_text(title),safe_text(url or ""),labels))
    blind = []
    selected = {}
    population = {}
    for stratum, members in groups.items():
        population[stratum] = len(members)
        sample = sorted(members,key=lambda row:rank("paired-v1:"+row[0]))[:4]
        for pid,provider,title,url,labels in sample:
            blind.append((pid,provider,title,url,"",""))
            selected[pid] = dict(v1=labels[0],v2=labels[1],stratum=stratum,weight=len(members)/len(sample))
    if not blind:
        raise ValueError("Sem publicações novas para revisão")
    with (folder/"revisao.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f,delimiter=";")
        writer.writerow(FIELDS)
        writer.writerows(sorted(blind,key=lambda row:rank("blind-paired:"+row[0])))
    manifest = dict(topics=topics,selected=selected,population=population,coverage=coverage,excluded=skipped)
    (folder/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,ensure_ascii=False))
    print(json.dumps(dict(selected=len(selected),population=population,coverage=coverage,excluded=skipped)))


def evaluate_pair(manifest, reviewed):
    selected = manifest["selected"]
    reference = read_labels(reviewed,set(selected),manifest["topics"])
    weights = {pid:r["weight"] for pid,r in selected.items()}
    return {version:metrics(reference,{pid:r[version] for pid,r in selected.items()},weights)
            for version in ("v1","v2")}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command",required=True)
    prep = sub.add_parser("prepare")
    for key in ("previous","silver","v1","v2","output"):
        prep.add_argument("--"+key,type=Path,required=True)
    score = sub.add_parser("score")
    score.add_argument("manifest",type=Path)
    score.add_argument("reviewed",type=Path)
    args = cli.parse_args()
    os.umask(0o077)
    if args.command == "score":
        print(json.dumps(evaluate_pair(json.loads(args.manifest.read_text()),args.reviewed)))
    else:
        if args.output.exists():
            cli.error("Indique uma pasta nova")
        with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
            stage = Path(tmp)/"paired"
            stage.mkdir()
            prepare(args, stage)
            stage.rename(args.output)
