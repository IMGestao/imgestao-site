import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "etl"))
from audit_openalex_annual import reconcile_run_id
from openalex_silver import stable, utc


class CheckpointReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bronze = Path(self.tmp.name) / "bronze.sqlite"
        self.silver = Path(self.tmp.name) / "silver.sqlite"
        self.stamp = utc("2026-01-01T00:00:00Z")
        self.rows = [("W2", self.stamp, "b"*64), ("W1", self.stamp, "a"*64)]
        with sqlite3.connect(self.bronze) as db:
            db.execute("CREATE TABLE openalex_progress(id INTEGER,signature TEXT)")
            db.execute("INSERT INTO openalex_progress VALUES(1,'signature')")
            db.execute("CREATE TABLE openalex_records(openalex_id TEXT,collected_at TEXT,sha256 TEXT)")
            db.executemany("INSERT INTO openalex_records VALUES(?,?,?)", self.rows)
        self.legacy = "openalex:" + stable("signature", self.rows)
        self.verified = {"source":"INST-032","run_id":"openalex:"+stable("signature",sorted(self.rows))}
        with sqlite3.connect(self.silver) as db:
            db.execute("CREATE TABLE observations(run_id TEXT,external_id TEXT,collected_at TEXT,artifact_hash TEXT)")
            db.executemany("INSERT INTO observations VALUES(?,?,?,?)", [(self.legacy,*row) for row in self.rows])

    def test_reconciles_legacy_order(self):
        result = reconcile_run_id(self.bronze,self.silver,self.verified,self.legacy)
        self.assertEqual(result["run_id"],self.legacy)
        self.assertEqual(result["canonical_run_id"],self.verified["run_id"])
        self.assertEqual(result["reconciled_records"],2)

    def test_rejects_unknown_fingerprint(self):
        with self.assertRaises(ValueError):
            reconcile_run_id(self.bronze,self.silver,self.verified,"invalid")

    def test_rejects_changed_hash(self):
        with sqlite3.connect(self.silver) as db:
            db.execute("UPDATE observations SET artifact_hash='wrong' WHERE external_id='W1'")
        with self.assertRaises(ValueError):
            reconcile_run_id(self.bronze,self.silver,self.verified,self.legacy)

    def test_rejects_missing_record(self):
        with sqlite3.connect(self.silver) as db:
            db.execute("DELETE FROM observations WHERE external_id='W1'")
        with self.assertRaises(ValueError):
            reconcile_run_id(self.bronze,self.silver,self.verified,self.legacy)

    def test_rejects_changed_timestamp(self):
        with sqlite3.connect(self.silver) as db:
            db.execute("UPDATE observations SET collected_at='wrong' WHERE external_id='W1'")
        with self.assertRaises(ValueError):
            reconcile_run_id(self.bronze,self.silver,self.verified,self.legacy)
