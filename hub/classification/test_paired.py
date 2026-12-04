import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from paired import evaluate_pair, title_key
from pilot import FIELDS


class PairedTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"labels.csv"
        self.manifest = {"topics":["TOP-013"],"selected":{
            "a":{"v1":[],"v2":["TOP-013"],"weight":1},
            "b":{"v1":["TOP-013"],"v2":["TOP-013"],"weight":3}}}

    def write(self, second):
        with self.path.open("w",newline="") as f:
            w = csv.writer(f,delimiter=";")
            w.writerow(FIELDS)
            for pid,label in (("a","TOP-013"),("b",second)):
                w.writerow([pid,"test","test","",label,""])

    def test_paired_weighting(self):
        self.write("SEM_TEMA")
        result = evaluate_pair(self.manifest,self.path)
        self.assertEqual(result["v1"]["revocacao_micro_estimada"],0)
        self.assertEqual(result["v2"]["revocacao_micro_estimada"],1)
        self.assertEqual(result["v2"]["precisao_micro_estimada"],0.25)

    def test_partial_review(self):
        self.write("")
        with self.assertRaises(ValueError):
            evaluate_pair(self.manifest,self.path)

    def test_title_exclusion(self):
        self.assertEqual(title_key("GESTÃO—digital!"),title_key("Gestão digital"))
