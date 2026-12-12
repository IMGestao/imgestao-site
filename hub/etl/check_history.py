"""Compara replay, ordem inversa e correções controladas no piloto histórico."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from check_pilot import inspect
from pilot import HISTORICAL_SHA, bronze, crossref_date, digest, pilot


def overlap(history, cr_path, rss_path, root):
    combined = root / "combined.sqlite"
    first = pilot(cr_path, rss_path, combined, history=history)
    fingerprint = inspect(combined)
    replay = pilot(cr_path, rss_path, combined, history=history)
    assert replay["inserted"] == 0 and inspect(combined) == fingerprint
    reversed_db = root / "reversed.sqlite"
    pilot(cr_path, rss_path, reversed_db)
    pilot(cr_path, rss_path, reversed_db, history=history)
    assert inspect(reversed_db) == fingerprint
    with bronze(combined) as db:
        observed = db.execute("""SELECT count(*), sum(eligible), sum(window_status='LIMITE_INCERTO')
                                 FROM observations WHERE artifact_hash=?""", (HISTORICAL_SHA,)).fetchone()
        repeated = db.execute("""SELECT count(*) FROM observations a JOIN observations b
                                 USING(publication_id) WHERE a.artifact_hash=? AND b.run_id!=a.run_id""",
                              (HISTORICAL_SHA,)).fetchone()[0]
        assert observed == (1923, 1790, 58)
        assert first["total"] == first["historical"] + first["crossref"] + first["rss"] - repeated
        assert first["observations"] == sum(first[k] for k in ("historical","crossref","rss"))
    archive = {r["DOI"].strip().lower(): r for r in json.loads(history.read_text(encoding="utf-8-sig"))}
    differences = {"title": 0, "date": 0, "citations": 0}
    with bronze(cr_path) as cr:
        for doi, payload in cr.execute("SELECT doi,payload FROM records"):
            if doi in archive:
                old, item = archive[doi], json.loads(payload)
                differences["title"] += old["Titulo"].split() != item["title"][0].split()
                differences["date"] += old["Data"] != crossref_date(item)
                differences["citations"] += old["Citacoes"] != item.get("is-referenced-by-count")
    return combined, dict(first=first, repeated=repeated, differences=differences, eligible=observed[1],
                          uncertain=observed[2], hash=fingerprint)


def corrected_copy(source, dest):
    with bronze(source) as src, closing(sqlite3.connect(dest)) as db:
        src.backup(db)
        doi, raw = db.execute("SELECT doi,payload FROM records ORDER BY doi LIMIT 1").fetchone()
        item = json.loads(raw)
        item.update(title=["Título de ensaio"], published={"date-parts": [[2025, 11]]})
        payload = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        with db:
            db.execute("UPDATE records SET payload=?,sha256=?,collected_at=? WHERE doi=?",
                       (payload, digest(payload.encode()), "2099-01-01T00:00:00.000000Z", doi))
    return doi


def check(history, cr, rss):
    with TemporaryDirectory() as path:
        root = Path(path)
        db_path, report = overlap(history, cr, rss, root)
        # Exercita uma correção posterior em cópia privada, fora das contagens reais.
        fixture = root / "fixture.sqlite"
        doi = corrected_copy(cr, fixture)
        amended = pilot(fixture, rss, db_path)
        assert amended["inserted"] == 0
        pilot(cr, rss, db_path, history=history)
        with bronze(db_path) as db:
            assert db.execute("SELECT title,publication_date FROM publications WHERE doi=?",
                              (doi,)).fetchone() == ("Título de ensaio","2025-11")
        print(json.dumps(dict(**report, controlled_correction="passed")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("history","crossref","rss"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    check(args.history,args.crossref,args.rss)
