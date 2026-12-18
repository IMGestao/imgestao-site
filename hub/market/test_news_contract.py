"""Tests for source-first market reference retention."""
import unittest
from hub.market.news_contract import process

class ContractTests(unittest.TestCase):
    def row(self, **changes):
        data = dict(source_id="gdelt", publisher="news.example", url="https://news.example/a",
                    title="  A   headline ", observed_at="2026-12-18",
                    strategic_topics=["TOP-001"])
        data.update(changes)
        return data

    def test_reference_survives_ingestion(self):
        valid, bad, report = process([self.row()])
        self.assertEqual((len(valid),len(bad)),(1,0))
        self.assertEqual(valid[0]["url"],"https://news.example/a")
        self.assertEqual(valid[0]["title"],"A headline")
        self.assertEqual(valid[0]["strategic_topics"],["TOP-001"])
        self.assertEqual(report["verified"],1)

    def test_bad_url_does_not_abort(self):
        valid,bad,report=process([self.row(url="javascript:bad"),self.row()])
        self.assertEqual((len(valid),len(bad)),(1,1))
        self.assertEqual(bad[0]["quarantine_reason"],"invalid_url")
        self.assertEqual(report["input"],2)

    def test_distinct_publishers_count_individually(self):
        valid,bad,report=process([self.row(),self.row(publisher="other.example")])
        self.assertEqual(len(valid),2)

    def test_technical_duplicate_only_once(self):
        valid,bad,report=process([self.row(),self.row()])
        self.assertEqual(len(valid),1)
        self.assertEqual(report["technical_duplicates"],1)

if __name__=="__main__":
    unittest.main()
