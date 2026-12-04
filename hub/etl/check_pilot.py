"""Ensaio reproduzível em diretório temporário usando duas bases Bronze reais."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator, FormatChecker

from pilot import ROOT, bronze, pilot


def inspect(path):
    schema = json.loads((ROOT / "docs/data-model/publication-v1.schema.json").read_text())
    validate = Draft202012Validator(schema, format_checker=FormatChecker()).validate
    with bronze(path) as db:
        rows = list(db.execute("""SELECT document FROM publication_export_v1
                                  ORDER BY publication_date DESC, publication_id"""))
        docs = [json.loads(row[0]) for row in rows]
        for doc in docs:
            validate(doc)
        ids = [doc["publication_id"] for doc in docs]
        dates = [doc["publication_date"] or "" for doc in docs]
        assert dates == sorted(dates, reverse=True)
        assert len(set(ids)) == len(ids) == db.execute("SELECT count(*) FROM publications").fetchone()[0]
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        observations = db.execute("SELECT * FROM observations ORDER BY run_id,external_id").fetchall()
        return hashlib.sha256(json.dumps([docs,observations],sort_keys=True).encode()).hexdigest()


def check(cr, news):
    with TemporaryDirectory() as folder:
        silver = Path(folder) / "silver.sqlite"
        first = pilot(cr, news, silver)
        before = inspect(silver)
        replay = pilot(cr, news, silver)
        assert first["total"] == first["crossref"] + first["rss"] == first["observations"]
        assert replay["inserted"] == 0 and replay["observations"] == first["observations"]
        assert before == inspect(silver)
        damaged = Path(folder) / "damaged.sqlite"
        with bronze(news) as src, closing(sqlite3.connect(damaged)) as dest:
            src.backup(dest)
            with dest:
                dest.execute("UPDATE rss_runs SET sha256=? WHERE id=(SELECT max(id) FROM rss_runs)", ("0"*64,))
        fresh = Path(folder) / "rollback.sqlite"
        try:
            pilot(cr, damaged, fresh)
        except ValueError as exc:
            assert "Hash divergente" in str(exc), exc
        else:
            raise AssertionError("Lote corrompido aceito")
        with bronze(fresh) as db:
            for table in ("publications", "observations", "collection_runs"):
                assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        pilot(cr, news, fresh)
        assert before == inspect(fresh)
        print(json.dumps({"first":first, "replay":replay, "documents_and_lineage_sha256":before,
                          "rollback_and_recovery":"passed"}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("crossref", type=Path)
    cli.add_argument("rss", type=Path)
    args = cli.parse_args()
    check(args.crossref, args.rss)
