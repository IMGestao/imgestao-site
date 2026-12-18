"""Avalia os rótulos humanos da amostra estratificada da F06."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from pilot import FIELDS


def evaluate(folder, reviewed):
    summary = json.loads((folder/"resumo.json").read_text())
    with (folder/"revisao.csv").open(encoding="utf-8-sig",newline="") as f:
        expected = {r["publication_id"] for r in csv.DictReader(f,delimiter=";")}
    predictions = {}
    for line in (folder/"candidatos.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["id"] in expected:
            predictions[row["id"]] = row
    if set(predictions) != expected:
        raise ValueError("Edição sem todas as predições")
    labels = read_labels(reviewed, expected, summary["temas"])
    strata = Counter((r["fonte"],r["estado"]) for r in predictions.values())
    weights = {pid: summary["fontes"][r["fonte"]][r["estado"]] / strata[r["fonte"],r["estado"]]
               for pid,r in predictions.items()}
    return metrics(labels, {pid:r["evidencias"] for pid,r in predictions.items()}, weights)


def read_labels(reviewed, expected, topics):
    with reviewed.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.DictReader(f,delimiter=";")
        if reader.fieldnames != FIELDS:
            raise ValueError("Cabeçalho de revisão incompatível")
        labels = {}
        for row in reader:
            pid = row["publication_id"]
            if pid in labels or pid not in expected:
                raise ValueError("Amostra incorreta ou duplicada")
            value = (row["temas_revisados"] or "").strip().upper()
            assigned = set() if value == "SEM_TEMA" else {t.strip() for t in value.split(",")}
            if not assigned.issubset(topics):
                raise ValueError("Concluir a revisão com IDs válidos ou SEM_TEMA")
            labels[pid] = assigned
    if set(labels) != expected or not labels:
        raise ValueError("Amostra incompleta")
    return labels


def metrics(labels, predictions, weights):
    tp = fp = fn = 0.0
    for pid, reference in labels.items():
        predicted = set(predictions[pid])
        weight = weights[pid]
        tp += weight * len(predicted & reference)
        fp += weight * len(predicted - reference)
        fn += weight * len(reference - predicted)
    return dict(revisados=len(labels), precisao_micro_estimada=tp/(tp+fp) if tp+fp else None,
                revocacao_micro_estimada=tp/(tp+fn) if tp+fn else None)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("edicao",type=Path)
    cli.add_argument("revisao",type=Path)
    args = cli.parse_args()
    print(json.dumps(evaluate(args.edicao,args.revisao)))
