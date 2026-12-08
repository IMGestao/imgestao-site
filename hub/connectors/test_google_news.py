import sqlite3
import unittest

from google_news import CollectionError, collect


def feed(entries):
    items = []
    for key, day in entries:
        items.append(f"<item><guid>{key}</guid><link>https://example.org/{key}</link>"
                     f"<title>{key} - Jornal</title><source>Jornal</source>"
                     f"<pubDate>{day} Dec 2026 10:00:00 GMT</pubDate></item>")
    return ("<rss><channel>" + "".join(items) + "</channel></rss>").encode()


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_repeat_reorder_and_backfill(self):
        collect(self.db, "sample", feed([("A", "02"), ("B", "01")]))
        before = dict(self.db.execute("SELECT title,id FROM rss_records"))
        report = collect(self.db, "sample", feed([("B", "01"), ("D", "03"), ("A", "02"),
                                                  ("C", "04"), ("D", "03"), ("E", "bad")]))
        self.assertEqual((report["new"], report["repeated"], report["undated"]), (3, 2, 1))
        after = dict(self.db.execute("SELECT title,id FROM rss_records"))
        for title in before:
            self.assertEqual(before[title], after[title])
        self.assertEqual(list(self.db.execute("SELECT title FROM rss_latest")),
                         [(key,) for key in "CDABE"])

    def test_rejected_snapshot(self):
        with self.assertRaises(CollectionError):
            collect(self.db, "sample", b"<!DOCTYPE rss><rss/>")
        self.assertFalse(self.db.execute("SELECT name FROM sqlite_master").fetchall())
