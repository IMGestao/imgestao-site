import json
import tempfile
import unittest
from pathlib import Path
from hub.market.recover_afp_references import recover

class RecoveryTest(unittest.TestCase):
    def test_recovers_and_reconciles_without_inventing_urls(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "private.jsonl"
            item = {"url":"https://example.org/story","month":"2025-12","channel":1,"topics":["TOP-013"],"date":"2025-12-01"}
            p.write_text(json.dumps(item)+"\n"+json.dumps(item)+"\n",encoding="utf-8")
            rows = [["2025-12",1,1,1,0,0,1]+[1 if i==12 else 0 for i in range(19)]]
            payload, report = recover(p, {"rows":rows})
            self.assertTrue(report["complete"])
            self.assertEqual(report["recovered"],1)
            self.assertEqual(report["rejected"]["technical_duplicate"],1)
            self.assertEqual(payload["references"][0]["url"],item["url"])
    def test_partial_export_is_never_marked_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "empty.jsonl"
            p.write_text("",encoding="utf-8")
            payload, report = recover(p, {"rows":[["2025-12",1,2,2,0,0,2]+[0]*19]})
            self.assertFalse(payload["complete"])
            self.assertEqual(report["missing_by_month_channel"]["2025-12/1"],2)
    def test_rejects_unverified_topic(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "private.jsonl"
            p.write_text(json.dumps({"url":"https://example.org/x","month":"2025-12","channel":1,"topics":["TOP-999"]}),encoding="utf-8")
            payload, report = recover(p, {"rows":[["2025-12",1,1,1,0,0,1]+[0]*19]})
            self.assertEqual(payload["references"],[])
            self.assertFalse(report["complete"])
    def test_equal_total_with_missing_topic_is_partial(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "private.jsonl"
            p.write_text(json.dumps({"url":"https://example.org/story","month":"2025-12","channel":1,"topics":["TOP-013"]}),encoding="utf-8")
            rows = [["2025-12",1,1,1,0,0,1]+[1 if i in (12,13) else 0 for i in range(19)]]
            payload, report = recover(p, {"rows":rows})
            self.assertFalse(report["complete"])
            self.assertEqual(payload["status"],"partial")
if __name__=="__main__":
    unittest.main()
