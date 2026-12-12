"""Audita os checkpoints anuais e exporta volumes institucionais reconciliados."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from openalex_silver import verify_bronze, verify_quarantine, stable, utc, external_id, WORK
from openalex_annual import START, END, validate_scope


def connect(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def audit_bronze(path):
    with connect(path) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Integridade Bronze: " + path.name)
        source, institution, start, end, run_id, stamps, records = verify_bronze(db)
        quarantine = verify_quarantine(db, start, end)
        revisions = 0
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='openalex_revisions'").fetchone():
            for raw, digest in db.execute("SELECT payload,sha256 FROM openalex_revisions"):
                if hashlib.sha256(raw.encode()).hexdigest() != digest:
                    raise ValueError("Hash de revisao divergente: " + path.name)
                json.loads(raw)
                revisions += 1
        result = dict(source=source, institution=institution, run_id=run_id,
                      records=len(records), quarantined=quarantine, revisions=revisions)
    return result


def reconcile_run_id(bronze_path, silver_path, verified, recorded_id):
    """Accept historical ordering only when every record matches Silver provenance."""
    with connect(bronze_path) as origin, connect(silver_path) as silver:
        signature = origin.execute("SELECT signature FROM openalex_progress WHERE id=1").fetchone()[0]
        rows = origin.execute("SELECT openalex_id,collected_at,sha256 FROM openalex_records ORDER BY rowid").fetchall()
        ordered = [(external_id(oid, WORK, "work"), utc(stamp), sha) for oid, stamp, sha in rows]
        legacy_id = "openalex:" + stable(signature, ordered)
        if recorded_id != legacy_id:
            raise ValueError("Checkpoint diverge da Silver: " + verified["source"] + "; fingerprint legado nao corresponde")
        expected = {oid: sha for oid, stamp, sha in ordered}
        observed = dict(silver.execute("SELECT external_id,artifact_hash FROM observations WHERE run_id=?", (recorded_id,)))
        conflicts = {}
        if silver.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='openalex_identity_conflicts'").fetchone():
            conflicts = dict(silver.execute("SELECT external_id,sha256 FROM openalex_identity_conflicts WHERE run_id=?", (recorded_id,)))
        if set(observed) & set(conflicts) or expected != {**observed, **conflicts}:
            raise ValueError("Proveniencia Bronze/Silver divergente: " + verified["source"])
        stamps = dict(silver.execute("SELECT external_id,collected_at FROM observations WHERE run_id=?", (recorded_id,)))
        if any(stamps[oid] != stamp for oid, stamp, sha in ordered if oid in observed):
            raise ValueError("Instantes de coleta divergentes: " + verified["source"])
    return dict(verified, canonical_run_id=verified["run_id"], run_id=recorded_id,
                reconciliation="legacy_rowid_verified", reconciled_records=len(expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    catalog = json.loads(Path("hub/catalog/institutions.json").read_text())
    enabled = {row["id"]: row for row in catalog if row.get("enabled") is True}
    manifest = json.loads((args.artifacts / "annual-manifest.json").read_text())
    baseline_runs = {}
    audits = []
    for source, institution in sorted(enabled.items()):
        if institution["country"] == "BR":
            verified = audit_bronze(args.baseline / ("openalex-bronze-" + source + ".sqlite"))
            if verified["source"] != source or verified["institution"] != institution["openalex_id"]:
                raise ValueError("Identidade da baseline divergente: " + source)
            baseline_runs[source] = verified["run_id"]
            audits.append(dict(verified, baseline=True))
        verified = audit_bronze(args.artifacts / ("openalex-bronze-" + source + ".sqlite"))
        if verified["source"] != source or verified["institution"] != institution["openalex_id"]:
            raise ValueError("Identidade do checkpoint divergente: " + source)
        recorded_id = manifest["sources"][source]["silver"]["run_id"]
        if verified["run_id"] != recorded_id:
            verified = reconcile_run_id(args.artifacts / ("openalex-bronze-" + source + ".sqlite"),
                                        args.artifacts / "openalex-silver.sqlite", verified, recorded_id)
        audits.append(dict(verified, baseline=False))

    institutions = []
    with connect(args.artifacts / "openalex-silver.sqlite") as db:
        db.execute("BEGIN")
        validate_scope(db, manifest, catalog)
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Integridade Silver divergente")
        for source, institution in sorted(enabled.items()):
            run_ids = [manifest["sources"][source]["silver"]["run_id"]]
            if source in baseline_runs:
                run_ids.append(baseline_runs[source])
            marks = ",".join("?" for _ in run_ids)
            sql = ("SELECT count(DISTINCT p.publication_id) FROM observations o "
                   "JOIN publications p ON p.publication_id=o.publication_id "
                   "WHERE o.run_id IN (" + marks + ") AND p.publication_date BETWEEN ? AND ?")
            count = db.execute(sql, (*run_ids, START, END)).fetchone()[0]
            institutions.append(dict(id=source, name=institution["name"], works=count))
        unique = db.execute("SELECT count(*) FROM publications WHERE publication_date BETWEEN ? AND ?", (START, END)).fetchone()[0]
        monthly = dict(db.execute("SELECT substr(publication_date,1,7),count(*) FROM publications WHERE publication_date BETWEEN ? AND ? GROUP BY substr(publication_date,1,7)", (START, END)))
        observations = db.execute("SELECT count(*) FROM observations o JOIN publications p ON p.publication_id=o.publication_id WHERE p.publication_date BETWEEN ? AND ?", (START, END)).fetchone()[0]
        identity_conflicts = 0
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='openalex_identity_conflicts'").fetchone():
            args.output.mkdir(parents=True, exist_ok=True)
            with (args.output / "identity-conflicts.jsonl").open("w", encoding="utf-8") as output:
                for run_id, external_id, doi, reason, raw, digest in db.execute("SELECT run_id,external_id,doi,reason,payload,sha256 FROM openalex_identity_conflicts ORDER BY run_id,external_id"):
                    if hashlib.sha256(raw.encode()).hexdigest() != digest:
                        raise ValueError("Hash de conflito de identidade divergente")
                    output.write(json.dumps(dict(run_id=run_id,external_id=external_id,doi=doi,reason=reason,payload=json.loads(raw),sha256=digest),ensure_ascii=False) + "\n")
                    identity_conflicts += 1
        accepted = db.execute("SELECT count(*) FROM classifications WHERE status='accepted'").fetchone()[0]
    if sum(monthly.values()) != unique:
        raise ValueError("Serie mensal nao reconciliada")
    candidates = json.loads((args.artifacts / "classification" / "monthly-candidates.json").read_text())
    if candidates.get("uniqueWorks") != unique or {month: row["total"] for month,row in candidates.get("monthly", {}).items() if row["total"]} != {month: total for month,total in monthly.items() if total}:
        raise ValueError("Classificacao experimental diverge da base auditada")
    volumes = dict(start=START, end=END, source="https://github.com/IMGestao/imgestao-site/actions/runs/" + str(manifest["rounds"][-1]["run_id"]),
                   uniqueWorks=unique, institutions=institutions)
    report = dict(status="audited", start=START, end=END, completeInstitutions=len(institutions),
                  uniqueWorks=unique, observations=observations,
                  institutionalLinks=sum(row["works"] for row in institutions),
                  monthly=monthly, acceptedClassifications=accepted,
                  quarantined=sum(row["quarantined"] for row in audits),
                  revisions=sum(row["revisions"] for row in audits), identityConflicts=identity_conflicts, bronze=audits)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "institutional-volumes.json").write_text(json.dumps(volumes, ensure_ascii=False, indent=2) + "\n")
    (args.output / "audit-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("AUDIT_REPORT=" + json.dumps({key:value for key,value in report.items() if key != "bronze"}, ensure_ascii=False))
    print("INSTITUTIONAL_VOLUMES=" + json.dumps(volumes, ensure_ascii=False))


if __name__ == "__main__":
    main()
