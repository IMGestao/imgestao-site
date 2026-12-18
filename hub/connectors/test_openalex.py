import io
import json
import sqlite3
import unittest
from urllib.parse import parse_qs, urlsplit

from openalex import CollectionError, OpenAlexClient, build_query, run


class OpenAlexTest(unittest.TestCase):
    def setUp(self):
        self.institution = {"id": "INST-002", "name": "Universidade de São Paulo",
                            "country": "BR", "openalex_id": "I17974374", "enabled": True}
        self.query = build_query(self.institution, "2025-11-29", "2026-11-28", 1)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.requests = []

    def client(self, replies, budget=10, key="token-de-test"):
        def request(req, timeout):
            self.requests.append((parse_qs(urlsplit(req.full_url).query), req.headers, timeout))
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return io.BytesIO(json.dumps(reply).encode())
        return OpenAlexClient(budget, key, request, lambda _: None)

    @staticmethod
    def page(*ids, next_cursor=None, count=None):
        data = [{"id": f"https://openalex.org/{ident}", "doi": "https://doi.org/10.1234/"+ident.lower(),
                 "title": "Título " + ident, "publication_date": "2026-02-01"} for ident in ids]
        return {"meta": {"count": len(data) if count is None else count, "next_cursor": next_cursor},
                "results": data}

    def test_query_uses_institution_lineage_and_window(self):
        self.assertIn("authorships.institutions.lineage:I17974374", self.query["filter"])
        self.assertIn("from_publication_date:2025-11-29", self.query["filter"])
        self.assertIn("to_publication_date:2026-11-28", self.query["filter"])

    def test_paginated_collection_and_checkpoint(self):
        client = self.client(iter([self.page("W1", next_cursor="c2", count=2),
                                   self.page("W2", count=2)]))
        result = run(self.db, self.query, client, "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        self.assertEqual(result, {"pages": 2, "records": 2, "status": "complete"})
        self.assertEqual(self.requests[0][0]["cursor"], ["*"])
        self.assertEqual(self.requests[1][0]["cursor"], ["c2"])
        self.assertEqual(self.db.execute("select count(*) from openalex_records").fetchone()[0], 2)
        self.assertEqual(self.db.execute("select doi from openalex_records where openalex_id='W1'").fetchone()[0],
                         "10.1234/w1")

    def test_resume_accepts_changed_total(self):
        first = self.client(iter([self.page("W1", next_cursor="c2", count=2)]), budget=1)
        partial = run(self.db, self.query, first, "INST-002", "I17974374",
                      "2025-11-29", "2026-11-28")
        self.assertEqual(partial["status"], "partial")
        self.assertEqual(partial["records"], 1)

        resumed = self.client(iter([self.page("W2", next_cursor="c3", count=3),
                                    self.page("W3", count=3)]), budget=2)
        result = run(self.db, self.query, resumed, "INST-002", "I17974374",
                     "2025-11-29", "2026-11-28")
        self.assertEqual(result, {"pages": 3, "records": 3, "status": "complete"})

    def test_cursor_exhaustion_handles_total_drift_below_collected_records(self):
        client = self.client(iter([
            self.page("W1", next_cursor="c2", count=3),
            self.page("W2", next_cursor="c3", count=2),
            self.page("W3", count=2),
        ]), budget=3)
        result = run(self.db, self.query, client, "INST-002", "I17974374",
                     "2025-11-29", "2026-11-28")
        self.assertEqual(result, {"pages": 3, "records": 3, "status": "complete"})
        self.assertEqual(self.db.execute(
            "select finished from openalex_progress where id=1").fetchone()[0], 1)

    def test_completed_query_is_not_refetched(self):
        first = self.client(iter([self.page("W1")]))
        run(self.db, self.query, first, "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        second = self.client(iter([]))
        result = run(self.db, self.query, second, "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(second.calls, 0)

    def test_keyless_collection_stops_after_first_page(self):
        client = self.client(iter([self.page("W1", next_cursor="c2", count=2)]), key=None)
        result = run(self.db, self.query, client, "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["records"], 1)
        self.assertEqual(client.calls, 1)

    def test_bad_window_item_rolls_back_page(self):
        with self.assertRaises(CollectionError):
            run(self.db, self.query, self.client(iter([self.page("W1")])), "INST-002", "I17974374",
                "2026-03-01", "2026-03-31")
        self.assertEqual(self.db.execute("select count(*) from openalex_records").fetchone()[0], 0)

    def test_quarantine_missing_title_preserves_cursor_and_payload(self):
        bad = self.page("W1", next_cursor="c2", count=2)
        bad["results"][0]["title"] = None
        client = self.client(iter([bad,self.page("W2",count=2)]))
        result = run(self.db,self.query,client,"INST-002","I17974374","2025-11-29","2026-11-28")
        self.assertEqual(result,{"pages":2,"records":1,"status":"complete","quarantined":1})
        reason, payload = self.db.execute("SELECT reason,payload FROM openalex_quarantine").fetchone()
        self.assertIn("Título",reason)
        self.assertEqual(json.loads(payload),bad["results"][0])
        replay=run(self.db,self.query,self.client(iter([])),"INST-002","I17974374","2025-11-29","2026-11-28")
        self.assertEqual(replay,result)

    def test_quarantine_invalid_id_and_keep_strict_window(self):
        bad=self.page("invalid")
        result=run(self.db,self.query,self.client(iter([bad])),"INST-002","I17974374","2025-11-29","2026-11-28")
        self.assertEqual(result,{"pages":1,"records":0,"status":"complete","quarantined":1})
        self.assertIn("ID",self.db.execute("SELECT reason FROM openalex_quarantine").fetchone()[0])

    def test_build_query_accepts_200_rows_and_rejects_more(self):
        query = build_query(self.institution, "2025-11-29", "2026-11-28", 200)
        self.assertEqual(query["per-page"], 200)
        with self.assertRaises(ValueError):
            build_query(self.institution, "2025-11-29", "2026-11-28", 201)

    def test_build_query_accepts_international_institutions(self):
        for country in ("BR", "US", "GB", "DE", "JP"):
            with self.subTest(country=country):
                institution = dict(self.institution, country=country, openalex_id="I123")
                query = build_query(institution, "2025-11-29", "2026-11-28", 100)
                self.assertEqual(query["filter"],
                                 "authorships.institutions.lineage:I123,"
                                 "from_publication_date:2025-11-29,"
                                 "to_publication_date:2026-11-28")

    def test_build_query_rejects_invalid_country(self):
        for country in (None, "", "us", "USA", "UK", "ZZ", " US", 123, []):
            with self.subTest(country=country):
                with self.assertRaisesRegex(ValueError, "Código de país"):
                    build_query(dict(self.institution, country=country),
                                "2025-11-29", "2026-11-28", 100)
        missing = dict(self.institution)
        del missing["country"]
        with self.assertRaisesRegex(ValueError, "Código de país"):
            build_query(missing, "2025-11-29", "2026-11-28", 100)

    def test_build_query_requires_resolved_openalex_id(self):
        bad = dict(self.institution, openalex_id=None)
        with self.assertRaises(ValueError):
            build_query(bad, "2025-11-29", "2026-11-28", 100)



    def test_resume_deduplicates_repeated_work(self):
        first = self.client(iter([self.page("W1", next_cursor="c2", count=2)]), budget=1)
        run(self.db, self.query, first, "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        resumed = self.client(iter([self.page("W1", next_cursor="c3", count=2),
                                    self.page("W2", count=2)]), budget=2)
        result = run(self.db, self.query, resumed, "INST-002", "I17974374",
                     "2025-11-29", "2026-11-28")
        self.assertEqual(result, {"pages": 3, "records": 2, "status": "complete"})
        self.assertEqual(self.db.execute("SELECT count(*) FROM openalex_revisions").fetchone()[0], 0)

    def test_resume_preserves_changed_work_revision(self):
        original = self.page("W1", next_cursor="c2", count=1)
        run(self.db, self.query, self.client(iter([original]), budget=1),
            "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        updated = self.page("W1", count=1)
        updated["results"][0]["title"] = "Titulo corrigido"
        result = run(self.db, self.query, self.client(iter([updated]), budget=1),
                     "INST-002", "I17974374", "2025-11-29", "2026-11-28")
        self.assertEqual(result["records"], 1)
        current = json.loads(self.db.execute("SELECT payload FROM openalex_records").fetchone()[0])
        prior = json.loads(self.db.execute("SELECT payload FROM openalex_revisions").fetchone()[0])
        self.assertEqual(current["title"], "Titulo corrigido")
        self.assertEqual(prior, original["results"][0])


if __name__ == "__main__":
    unittest.main()
