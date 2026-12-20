import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from hub.storage import academic_migration as m


class MigrationTests(unittest.TestCase):
    def test_stream_hash_multiple_blocks_and_short_reads(self):
        class Short(io.BytesIO):
            def read(self, n=-1):
                return super().read(min(3, n))
        data = b"0123456789"
        with tempfile.TemporaryDirectory() as d, patch.object(m, "BLOCK", 4):
            path = Path(d) / "data"
            sha, bh = m.copy_hash(Short(data), path, len(data))
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(sha, hashlib.sha256(data).hexdigest())
            self.assertEqual(bh, hashlib.sha256(b"".join(
                hashlib.sha256(data[i:i+4]).digest() for i in range(0, len(data), 4))).hexdigest())

    def test_size_guard(self):
        with tempfile.TemporaryDirectory() as d:
            for size in (1, 3):
                with self.assertRaises(RuntimeError):
                    m.copy_hash(io.BytesIO(b"xx"), Path(d)/"data", size)

    def test_reuse_checks_actual_bytes(self):
        data = b"academic"
        sha = hashlib.sha256(data).hexdigest()
        bh = hashlib.sha256(hashlib.sha256(data).digest()).hexdigest()
        meta = {"size": len(data), "rev": "r", "content_hash": bh}
        c = Mock()
        c.get_object.return_value = {"Body": io.BytesIO(data), "Metadata": {"sha256": sha}}
        db = Mock()
        with tempfile.TemporaryDirectory() as d:
            receipt, _ = m.recover_or_copy(db, c, "private", meta, "academic/test", Path(d)/"data")
            self.assertEqual(receipt["sha256"], sha)
            db.download.assert_not_called()
            c.put_object.assert_not_called()
            c.get_object.return_value = {"Body": io.BytesIO(data), "Metadata": {"sha256": "bad"}}
            with self.assertRaises(RuntimeError):
                m.recover_or_copy(db, c, "private", meta, "academic/test", Path(d)/"data")

    def test_reject_source_hash_conflict(self):
        data = b"academic"
        c = Mock()
        c.get_object.return_value = {"Body": io.BytesIO(data), "Metadata": {"sha256": hashlib.sha256(data).hexdigest()}}
        with tempfile.TemporaryDirectory() as d, self.assertRaises(RuntimeError):
            m.recover_or_copy(Mock(), c, "private", {"size": len(data), "rev": "r", "content_hash": "bad"},
                              "academic/test", Path(d)/"data")


if __name__ == "__main__":
    unittest.main()
