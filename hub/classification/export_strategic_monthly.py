"""Project only verified monthly aggregates from the previously replayed candidate corpus.
No new collection; no individual publication or review data is exported."""
import argparse
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "src/features/observatorio"
STATES = ("candidato", "sem_correspondencia", "revisao_documental")

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def generate(original, validation, output):
    d = read(ROOT / "strategic-academic-edition.json")
    summary = read(ROOT / "beta04-summary.json")
    annual = read(original / "monthly-candidates.json")
    replay = read(validation / "validation-report.json")
    c = d["classification"]
    topics = sorted(c["topics"])
    months = summary["months"]
    if (d["sourceRevision"] != summary["sourceRevision"] or
            (annual["start"], annual["end"]) != (d["period"]["start"], d["period"]["end"]) or
            annual["source"] != "openalex" or annual["version"] != c["version"] or
            annual["uniqueWorks"] != summary["works"] or annual["institutions"] != summary["institutions"] or
            annual["candidates"] != c["candidateWorks"] or annual["classificationStatus"] != c["statusCounts"] or
            annual["topics"] != c["topics"] or
            replay["status"] != d["status"] or replay["semantic_acceptance"] is not False or
            replay["publications"] != summary["works"] or replay["candidates"] != c["candidateWorks"] or
            replay["topic_assignments"] != c["topics"] or replay["sample_unique"] != c["reviewSample"] or
            replay["assignments_without_title_evidence"] != c["assignmentsWithoutTitleEvidence"]):
        raise ValueError("Annual evidence does not match the audited dashboard")
    rows = {m: {"month": m, "works": 0, "statusCounts": dict.fromkeys(STATES, 0),
                "topics": dict.fromkeys(topics, 0)} for m in months}
    seen = set()
    weak = Counter()
    with (original / "candidatos.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            pid, month, state = record["id"], record["mes"], record["estado"]
            evidence = record["evidencias"]
            if (not pid or pid in seen or month not in rows or state not in STATES or
                    record["fonte"] != "openalex" or record["versao"] != c["version"] or
                    (state == "candidato") != bool(evidence) or set(evidence) - set(topics)):
                raise ValueError("Invalid or duplicate classification record")
            seen.add(pid)
            row = rows[month]
            row["works"] += 1
            row["statusCounts"][state] += 1
            for topic, fields in evidence.items():
                row["topics"][topic] += 1
                weak[topic] += int("titulo" not in fields)
    if len(seen) != summary["works"] or dict(weak) != replay["assignments_without_title_evidence"]:
        raise ValueError("Classification replay totals differ")
    for i, month in enumerate(months):
        row = rows[month]
        old = annual["monthly"][month]
        if (row["works"] != summary["monthly"][i] or row["works"] != old["total"] or
                row["statusCounts"]["candidato"] != old["candidates"] or row["topics"] != old["topics"]):
            raise ValueError("Monthly reconciliation failed: " + month)
    if any(sum(r["statusCounts"][k] for r in rows.values()) != c["statusCounts"][k] for k in STATES):
        raise ValueError("Status counts differ")
    if any(sum(r["topics"][k] for r in rows.values()) != c["topics"][k] for k in topics):
        raise ValueError("Topic counts differ")
    result = {"status": "ready", "sourceRevision": d["sourceRevision"],
              "evidence": {"collectionRun": 48450537694, "replayRun": 48475314434, "auditRun": 48475833055},
              "rows": list(rows.values())}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
    print("STRATEGIC_MONTHLY_VERIFIED " + json.dumps(result, ensure_ascii=False, separators=(",", ":")), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "validation", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    generate(args.original, args.validation, args.output)
