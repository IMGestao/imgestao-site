import hashlib
import gzip
import io
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock

from hub.storage.academic_history import latest_checkpoint, restore_checkpoint, months, checkpoint_summary


class CheckpointTests(unittest.TestCase):
    def test_latest_numeric_and_pagination(self):
        c = Mock()
        p = "academic/history/checkpoints/INST-001/"
        c.get_paginator.return_value.paginate.return_value = [
            {"Contents": [{"Key": p + "9.sqlite"}, {"Key": p + "100-1.sqlite"}]},
            {"Contents": [{"Key": p + "100-2.sqlite.gz"}, {"Key": p + "z.json"}]}]
        self.assertEqual(latest_checkpoint(c, "private", p), p + "100-2.sqlite.gz")

    def test_empty_partition(self):
        c = Mock()
        c.get_paginator.return_value.paginate.return_value = [{}]
        self.assertIsNone(latest_checkpoint(c, "private", "academic/history/checkpoints/INST-001/"))

    def test_missing_months_preserve_annual_edition(self):
        windows = list(months(date(2026, 12, 20)))
        self.assertEqual(len(windows), 24)
        self.assertEqual(windows[0], ("2024-01-01", "2024-01-31"))
        self.assertEqual(windows[1], ("2024-02-01", "2024-02-29"))
        self.assertEqual(windows[-1], ("2026-12-01", "2026-12-20"))
        self.assertNotIn(("2026-11-01", "2026-11-30"), windows)

    def test_restore_integrity_and_quarantine(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sample.sqlite"
            with sqlite3.connect(path) as db:
                db.executescript("""
                  CREATE TABLE openalex_progress (id,expected,finished,pages);
                  INSERT INTO openalex_progress VALUES(1,2,1,1);
                  CREATE TABLE openalex_records (id);
                  INSERT INTO openalex_records VALUES('sample');
                  CREATE TABLE openalex_quarantine (reason);
                  INSERT INTO openalex_quarantine VALUES('Title absent');
                """)
            db.close()
            data = path.read_bytes()
            c = Mock()
            c.get_object.return_value = {"Body": io.BytesIO(data), "ContentLength": len(data),
                                         "Metadata": {"sha256": hashlib.sha256(data).hexdigest()}}
            restored = Path(d) / "restored.sqlite"
            restore_checkpoint(c, "private", "academic/test", restored)
            with sqlite3.connect(restored) as db:
                result = checkpoint_summary(db)
                self.assertFalse(result["reconciled"])
                self.assertEqual(result["quarantined"], 1)
            db.close()
            gz = gzip.compress(data, mtime=0)
            c.get_object.return_value = {"Body": io.BytesIO(gz), "ContentLength": len(gz),
                                         "Metadata": {"sha256": hashlib.sha256(gz).hexdigest()}}
            restore_checkpoint(c, "private", "academic/test.sqlite.gz", restored)
            self.assertEqual(restored.read_bytes(), data)
            c.get_object.return_value = {"Body": io.BytesIO(data), "ContentLength": len(data),
                                         "Metadata": {"sha256": "bad"}}
            with self.assertRaises(RuntimeError):
                restore_checkpoint(c, "private", "academic/test", restored)


if __name__ == "__main__":
    unittest.main()
