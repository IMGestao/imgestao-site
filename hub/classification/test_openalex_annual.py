import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from openalex_annual import ROOT, START, END, classify_fields, generate, months, validate_scope
from pilot import rules


class OpenAlexAnnualTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript((ROOT/"docs/data-model/001-initial.sql").read_text())
        self.db.executescript((ROOT/"docs/data-model/taxonomy-v1.sql").read_text())
        self.patterns,self.documentary=rules(self.db)

    def test_calendar(self):
        self.assertEqual(len(months()),12)
        self.assertEqual(months()[0],"2025-12")
        self.assertEqual(months()[-1],"2026-11")

    def test_separate_evidence_and_documentary(self):
        status,evidence=classify_fields(self.patterns,self.documentary,"Corporate governance","article",
                                         ["Digital transformation"],["Artificial intelligence"])
        self.assertEqual(status,"candidato")
        self.assertEqual(set(evidence["TOP-007"]),{"titulo"})
        self.assertEqual(set(evidence["TOP-014"]),{"palavra_chave"})
        self.assertEqual(set(evidence["TOP-013"]),{"topico_openalex"})
        self.assertEqual(classify_fields(self.patterns,self.documentary,"Artificial intelligence","editorial",[],[]),
                         ("revisao_documental",{}))

    def test_partial_manifest_rejected(self):
        catalog=[dict(id=f"INST-{i:03}",enabled=True) for i in range(1,50) if i!=11]
        with self.assertRaisesRegex(ValueError,"Carga anual completa"):
            validate_scope(self.db,dict(status="partial",start=START,end=END),catalog)

    def test_window_and_distinct_counts(self):
        db=self.db
        db.execute("INSERT INTO collection_sources VALUES('openalex','OpenAlex')")
        for run in ("a","b"):
            db.execute("INSERT INTO collection_runs VALUES(?, 'openalex', '2026-12-09', '2026-12-09', ?, ?, 'complete')",(run,START,END))
        for pid,published,title,kind in (
            ("W1",START,"Artificial intelligence","article"),
            ("W2",END,"Corporate governance","article"),
            ("W3","2026-12-01","Artificial intelligence","article"),
            ("W4",END,"Artificial intelligence","editorial"),
            ("W5",END,"Marine biology","article")):
            db.execute("INSERT INTO publications(publication_id,openalex_id,title,publication_date,publication_type,updated_at) VALUES(?,?,?,?,?,'2026-12-09')",(pid,pid,title,published,kind))
            for run in ("a","b"):
                db.execute("INSERT INTO observations(run_id,external_id,publication_id,collected_at,artifact_hash,record_locator) VALUES(?,?,?,'2026-12-09',?,?)",(run,pid,pid,"a"*64,pid))
        with tempfile.TemporaryDirectory() as tmp:
            result=generate(db,Path(tmp))
            records=[json.loads(line) for line in (Path(tmp)/"candidatos.jsonl").read_text().splitlines()]
            self.assertEqual(len(records),4)
            self.assertEqual(result["uniqueWorks"],4)
            self.assertEqual(result["candidates"],2)
            self.assertEqual(result["monthly"]["2025-12"]["topics"]["TOP-013"],1)
            self.assertEqual(result["monthly"]["2026-11"]["topics"]["TOP-007"],1)
            self.assertEqual(result["monthly"]["2026-11"]["total"],3)
            self.assertEqual(result["status"],"experimental")


if __name__=="__main__":
    unittest.main()
