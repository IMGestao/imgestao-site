import json
import tempfile
import unittest
from pathlib import Path
from hub.market.topic_discovery import classify,run,CATALOG,VOCAB

class TopicDiscoveryTest(unittest.TestCase):
    def test_catalog_integrity(self):
        nodes=CATALOG["nodes"]
        ids={n["id"] for n in nodes}
        self.assertEqual(len(ids),len(nodes))
        self.assertEqual(set(VOCAB),{"humanas","exatas","biologicas"})
        for n in nodes:
            self.assertTrue(n["label"])
            if n["parent"] is not None:
                self.assertIn(n["parent"],VOCAB)
                self.assertTrue(n["id"].startswith(n["parent"]+"/"))
                self.assertTrue(n["market_terms"] or n.get("academic_terms"))
        self.assertEqual(classify("software")["taxonomy_version"],CATALOG["version"])
    def test_three_areas(self):
        self.assertEqual(classify("Election results in parliament")["primary"],"humanas")
        self.assertEqual(classify("Artificial intelligence and software")["primary"],"exatas")
        self.assertEqual(classify("New vaccine tested in hospital")["primary"],"biologicas")
    def test_multidisciplinary(self):
        r=classify("Artificial intelligence improves vaccine research")
        self.assertEqual(r["primary"],"multidisciplinar")
        self.assertEqual(set(r["areas"]),{"exatas","biologicas"})
    def test_unknown(self):
        self.assertEqual(classify("Unexpected developments today")["primary"],"nao_classificado")
    def test_dedup_and_totals(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.jsonl"
            rows=[{"url":"https://afp.com/1","title":"Election results","date":"2026-01-01","channel":0},
                  {"url":"https://afp.com/1","title":"Election results","date":"2026-01-01","channel":0},
                  {"url":"https://afp.com/2","title":"Vaccine and software","date":"2026-01-02","channel":0},
                  {"url":"not-a-url","title":"Vaccine"}]
            p.write_text("\n".join(map(json.dumps,rows)),encoding="utf-8")
            report=run(p)
            self.assertEqual(report["total"],2)
            self.assertEqual(report["classification_quality"]["classification_rate"],1.0)
            self.assertIsNone(report["classification_quality"]["semantic_precision"])
            self.assertEqual(report["invalid_urls"],1)
            self.assertEqual(sum(report["primary_areas"].values()),2)
            self.assertEqual(report["primary_areas"]["multidisciplinar"],1)
if __name__=="__main__":unittest.main()
