import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from academic_r2 import persist_file, validated_key


class AcademicR2Tests(unittest.TestCase):
    def test_invalid_keys(self):
        for key in ("market/file", "academic/../secret", "academic/"):
            with self.assertRaises(ValueError):
                validated_key(key)

    def test_reuse_verified_object(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample"
            path.write_bytes(b"academic")
            client = Mock()
            client.head_object.return_value = {
                "ContentLength": 8,
                "Metadata": {"sha256": hashlib.sha256(b"academic").hexdigest()},
            }
            result = persist_file(client, "private", path, "academic/edition/sample")
            self.assertEqual(result["status"], "reused")
            client.put_object.assert_not_called()

    def test_reject_conflicting_object(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample"
            path.write_bytes(b"academic")
            client = Mock()
            client.head_object.return_value = {"ContentLength": 9, "Metadata": {}}
            with self.assertRaises(RuntimeError):
                persist_file(client, "private", path, "academic/edition/sample")


if __name__ == "__main__":
    unittest.main()
