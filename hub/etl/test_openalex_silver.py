"""Testes Silver OpenAlex com registros sintéticos; sem acesso à API externa."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from openalex_silver import import_openalex

ROOT = Path(__file__).resolve().parents[2]


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def work(ident, published, doi=None, title=None):
    return {
        "id": "https://openalex.org/" + ident,
        "doi": "https://doi.org/" + doi if doi else None,
        "title": title or "Publicação " + ident,
        "publication_date": published,
        "type": "article",
        "language": "pt",
        "cited_by_count": 7,
        "open_access": {"is_oa": True},
        "primary_location": {"source": {
            "id": "https://openalex.org/S123", "display_name": "Revista de Gestão",
            "host_organization": "https://openalex.org/P456",
            "host_organization_name": "Editora Exemplo"
        }},
        "authorships": [{
            "author": {"id": "https://openalex.org/A123", "display_name": "Ana Pesquisadora",
                       "orcid": "https://orcid.org/0000-0002-1825-0097"},
            "institutions": [{"id": "https://openalex.org/I17974374",
                              "display_name": "Universidade de São Paulo",
                              "ror": "https://ror.org/036rp1748", "country_code": "BR"}],
            "countries": ["BR"]
        }],
        "topics": [{"id": "https://openalex.org/T123", "display_name": "Organizational strategy"}],
        "keywords": [{"id": "https://openalex.org/keywords/management", "display_name": "Management"}]
    }


class OpenAlexSilverTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bronze = self.root / "openalex.sqlite"
        self.silver = self.root / "silver.sqlite"
        self.catalog = self.root / "catalog.json"
        self.catalog.write_text(json.dumps([{
            "id": "INST-002", "name": "Universidade de São Paulo", "country": "BR",
            "openalex_id": "I17974374", "ror": "036rp1748", "enabled": False
        }]), encoding="utf-8")
        with sqlite3.connect(self.silver) as db:
            db.executescript((ROOT / "docs/data-model/001-initial.sql").read_text())
            db.executescript((ROOT / "docs/data-model/taxonomy-v1.sql").read_text())

    def write_bronze(self, items, completed=True, corrupt_hash=False, expected=None):
        signature = ["openalex-v1", "INST-002", "I17974374", "2025-01-01", "2026-12-31",
                     {"filter": "authorships.institutions.lineage:I17974374,from_publication_date:2025-01-01,to_publication_date:2026-12-31",
                      "sort": "publication_date:desc", "per-page": 100}]
        with sqlite3.connect(self.bronze) as db:
            db.executescript("""
                CREATE TABLE openalex_progress(id INTEGER PRIMARY KEY,signature TEXT,expected INTEGER,finished INTEGER);
                CREATE TABLE openalex_records(openalex_id TEXT PRIMARY KEY,doi TEXT,publication_date TEXT,
                    collected_at TEXT,payload TEXT,sha256 TEXT);
            """)
            db.execute("INSERT INTO openalex_progress VALUES(1,?,?,?)", (json.dumps(signature), len(items) if expected is None else expected, int(completed)))
            for index, item in enumerate(items):
                raw = canonical(item)
                ident = item["id"].rsplit("/", 1)[-1]
                doi = item.get("doi")
                doi = doi.removeprefix("https://doi.org/").lower() if doi else None
                sha = hashlib.sha256(raw.encode()).hexdigest()
                if corrupt_hash and index == 0:
                    sha = "0" * 64
                db.execute("INSERT INTO openalex_records VALUES(?,?,?,?,?,?)",
                           (ident, doi, item["publication_date"], "2026-12-06T10:00:00Z", raw, sha))

    def test_merges_by_doi_preserves_crossref_values_and_replay_is_idempotent(self):
        item = work("W100", "2026-05-10", "10.1234/test")
        self.write_bronze([item])
        with sqlite3.connect(self.silver) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("INSERT INTO collection_sources VALUES('crossref','Crossref')")
            db.execute("INSERT INTO collection_runs VALUES('cr-run','crossref','2026-01-01T00:00:00Z',NULL,NULL,NULL,'complete')")
            db.execute("INSERT INTO publications(publication_id,doi,title,publication_date,updated_at) "
                       "VALUES('doi:10.1234/test','10.1234/test','Título Crossref','2026-05-10','2026-12-05T00:00:00Z')")
            db.execute("INSERT INTO authors VALUES('orcid:0000-0002-1825-0097','Ana Pesquisadora','0000-0002-1825-0097')")
            db.execute("INSERT INTO publication_authors VALUES('doi:10.1234/test','orcid:0000-0002-1825-0097',1)")
            db.execute("INSERT INTO observations VALUES('cr-run','10.1234/test','doi:10.1234/test','2026-12-05T00:00:00Z',?,'records/test',NULL,NULL)",
                       ("a" * 64,))
        first = import_openalex(self.bronze, self.silver, self.catalog)
        second = import_openalex(self.bronze, self.silver, self.catalog)
        self.assertEqual(first["inserted"], 0)
        self.assertEqual(second["inserted"], 0)
        with sqlite3.connect(self.silver) as db:
            row = db.execute("SELECT publication_id,title,openalex_id,cited_by_count,open_access FROM publications").fetchone()
            self.assertEqual(row, ("doi:10.1234/test", "Título Crossref", "W100", 7, 1))
            self.assertEqual(db.execute("SELECT count(*) FROM observations WHERE publication_id='doi:10.1234/test'").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM publication_authors WHERE publication_id='doi:10.1234/test'").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM publication_institutions").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM publication_countries").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM publication_terms").fetchone()[0], 2)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_openalex_only_work_without_doi_is_inserted_with_provenance(self):
        self.write_bronze([work("W200", "2026-04-01")])
        result = import_openalex(self.bronze, self.silver, self.catalog)
        self.assertEqual(result["inserted"], 1)
        with sqlite3.connect(self.silver) as db:
            row = db.execute("SELECT publication_id,doi,openalex_id FROM publications").fetchone()
            self.assertEqual(row, ("openalex:W200", None, "W200"))
            self.assertEqual(db.execute("SELECT record_locator FROM observations").fetchone()[0], "records/openalex/W200")

    def test_hash_mismatch_rolls_back_source_and_records(self):
        self.write_bronze([work("W300", "2026-03-01")], corrupt_hash=True)
        with self.assertRaisesRegex(ValueError, "Hash OpenAlex divergente"):
            import_openalex(self.bronze, self.silver, self.catalog)
        with sqlite3.connect(self.silver) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM publications").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM collection_runs").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM collection_sources").fetchone()[0], 0)

    def test_conflicting_doi_and_openalex_ids_are_rejected_atomically(self):
        self.write_bronze([work("W400", "2026-02-01", "10.1234/ambiguous")])
        with sqlite3.connect(self.silver) as db:
            db.execute("INSERT INTO publications(publication_id,doi,title,updated_at) VALUES('doi:10.1234/ambiguous','10.1234/ambiguous','Registro A','2026-01-01T00:00:00Z')")
            db.execute("INSERT INTO publications(publication_id,openalex_id,title,updated_at) VALUES('openalex:W400','W400','Registro B','2026-01-01T00:00:00Z')")
        with self.assertRaisesRegex(ValueError, "Identidade ambígua"):
            import_openalex(self.bronze, self.silver, self.catalog)
        with sqlite3.connect(self.silver) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM collection_runs").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM observations").fetchone()[0], 0)

    def test_complete_bronze_accepts_total_drift_after_cursor_exhaustion(self):
        self.write_bronze([work("W600", "2026-01-15")], expected=2)
        result = import_openalex(self.bronze, self.silver, self.catalog)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["records"], 1)

    def test_incomplete_or_unsorted_bronze_is_rejected(self):
        self.write_bronze([work("W500", "2026-01-01")], completed=False)
        with self.assertRaisesRegex(ValueError, "incompleto"):
            import_openalex(self.bronze, self.silver, self.catalog)
        self.bronze.unlink()
        self.write_bronze([work("W501", "2026-01-01"), work("W502", "2026-02-01")])
        with self.assertRaisesRegex(ValueError, "ordem decrescente"):
            import_openalex(self.bronze, self.silver, self.catalog)



    def test_revision_checkpoint_uses_canonical_date_order(self):
        self.write_bronze([work("W701", "2026-01-01"), work("W702", "2026-02-01")])
        with sqlite3.connect(self.bronze) as db:
            db.executescript("""CREATE TABLE openalex_revisions(
                openalex_id TEXT,doi TEXT,publication_date TEXT,
                collected_at TEXT,payload TEXT,sha256 TEXT,
                PRIMARY KEY(openalex_id,sha256));""")
        first = import_openalex(self.bronze, self.silver, self.catalog)
        second = import_openalex(self.bronze, self.silver, self.catalog)
        self.assertEqual(first["records"], 2)
        self.assertEqual(first["run_id"], second["run_id"])
        self.assertEqual(second["inserted"], 0)
        with sqlite3.connect(self.silver) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM observations").fetchone()[0], 2)



    def test_identity_quarantine_preserves_payload_and_replay(self):
        first = work("W801", "2026-02-01", "10.1234/shared")
        second = work("W802", "2026-02-01", "10.1234/shared")
        self.write_bronze([first, second])
        report = import_openalex(self.bronze, self.silver, self.catalog, quarantine_conflicts=True)
        self.assertEqual(report["records"], 2)
        self.assertEqual(report["identity_conflicts"], 1)
        replay = import_openalex(self.bronze, self.silver, self.catalog, quarantine_conflicts=True)
        self.assertEqual(replay["identity_conflicts"], 1)
        self.assertEqual(replay["inserted"], 0)
        with sqlite3.connect(self.silver) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM publications").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM observations").fetchone()[0], 1)
            raw, digest = db.execute("SELECT payload,sha256 FROM openalex_identity_conflicts").fetchone()
            self.assertEqual(json.loads(raw), second)
            self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(), digest)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
