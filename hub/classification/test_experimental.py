from pathlib import Path
import sqlite3
import unittest

from pilot import rules, suggest


class ExperimentalRulesTest(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        model = Path(__file__).resolve().parents[2] / "docs/data-model"
        for name in ("001-initial.sql", "taxonomy-v1.sql"):
            db.executescript((model / name).read_text())
        self.baseline = rules(db)
        self.experimental = rules(db, True)

    def topics(self, title):
        return suggest(*self.experimental, title, "", [], None)[1]

    def test_acronym_and_verb(self):
        self.assertIn("TOP-013", self.topics("Auditoria de IA"))
        self.assertNotIn("TOP-013", self.topics("O conselho ia votar a proposta"))
        self.assertNotIn("TOP-013", suggest(*self.baseline, "Auditoria de IA", "", [], None)[1])

    def test_portfolios(self):
        self.assertIn("TOP-006", self.topics("Selecting new product development portfolios"))
        self.assertNotIn("TOP-006", self.topics("Optimal financial portfolio choice"))

    def test_governance(self):
        self.assertIn("TOP-007", self.topics("Governança de estatais"))
        self.assertNotIn("TOP-007", self.topics("Governança de um festival"))
