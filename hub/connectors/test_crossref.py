import io
import json
import sqlite3
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from crossref import BudgetReached, CollectionError, CrossrefClient, build_query, run


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.source = {"issns": ["0143-2095", "1097-0266"]}
        self.query = build_query(self.source, "2025-11-29", "2026-11-28", "historical", 1)
        self.cursors = []
        self.waits = []

    def client(self, replies, budget=10):
        def transport(request, timeout):
            self.cursors.append(parse_qs(urlsplit(request.full_url).query)["cursor"][0])
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return io.BytesIO(json.dumps({"status": "ok", "message": reply}).encode())
        return CrossrefClient(budget, transport, self.waits.append)

    def collect(self, replies, budget=10):
        return run(self.db, self.query, self.client(iter(replies), budget), "PUB-003")

    def page(self, *dois, cursor="next", total=1):
        return {"items": [{"DOI": doi} for doi in dois], "next-cursor": cursor, "total-results": total}

    def test_resume_and_no_refetch(self):
        with self.assertRaises(BudgetReached):
            self.collect([self.page("10.1234/ABC")], 1)
        self.assertEqual(self.collect([self.page()]), 2)
        self.assertEqual(self.collect([]), 2)
        self.assertEqual(self.cursors, ["*", "next"])
        self.assertEqual(self.db.execute("select doi from records").fetchone()[0], "10.1234/abc")

    def test_bad_item_rolls_back_whole_page(self):
        self.query["rows"] = 3
        with self.assertRaises(CollectionError):
            self.collect([self.page("10.1234/ok", "missing", total=2)])
        self.assertEqual(self.db.execute("select count(*) from records").fetchone()[0], 0)

    def test_duplicate_with_same_cursor(self):
        with self.assertRaises(CollectionError):
            self.collect([self.page("10.1234/a", total=2), self.page("10.1234/a", total=2)])
        self.assertEqual(self.db.execute("select pages,finished from progress").fetchone(), (1, 0))

    def test_changed_total(self):
        with self.assertRaises(CollectionError):
            self.collect([self.page("10.1234/a"), self.page(total=0)])
        self.assertEqual(self.db.execute("select pages from progress").fetchone()[0], 1)

    def test_incremental_and_signature(self):
        self.collect([self.page(total=0)])
        self.query = build_query(self.source, "2025-11-29", "2026-11-28", "incremental", 1)
        self.assertIn("from-index-date:", self.query["filter"])
        with self.assertRaisesRegex(CollectionError, "outra consulta"):
            self.collect([])

    def test_retry_after(self):
        limited = HTTPError("", 429, "", {"Retry-After": "3"}, None)
        self.assertEqual(self.collect([limited, self.page(total=0)], 2), 1)
        self.assertIn(3, self.waits)

    def test_http_permanent(self):
        with self.assertRaisesRegex(CollectionError, "HTTP 403"):
            self.collect([HTTPError("", 403, "", {}, None)])
        self.assertEqual(len(self.cursors), 1)

    def test_no_cursor(self):
        with self.assertRaisesRegex(CollectionError, "Cursor"):
            self.collect([self.page("10.1234/example", cursor=None)])


if __name__ == "__main__":
    unittest.main()
