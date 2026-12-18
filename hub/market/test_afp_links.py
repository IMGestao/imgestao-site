"""Regression tests for AFP reference quarantine and reconciliation."""
import unittest
from unittest.mock import patch
from hub.market import afp_links

class AFPQuarantineTest(unittest.TestCase):
    def sample(self, url):
        row={"url":url,"host":"example.org","headline":"Example headline","first_day":"2026-08-02","scope":afp_links.pilot.SCOPES[0]}
        row.update({name:i==0 for i,name in enumerate(afp_links.pilot.NAMES)})
        return row

    def test_invalid_url_is_quarantined_without_dropping_good_article(self):
        good,bad=afp_links.partition_rows([self.sample("https://example.org/news"),self.sample("javascript:alert(1)")])
        self.assertEqual(len(good),1)
        self.assertEqual(len(bad),1)
        self.assertEqual(bad[0]["reason"],"url")
        self.assertEqual(len(bad[0]["id"]),64)

    def test_quarantined_rows_remain_in_reconciliation(self):
        good,bad=afp_links.partition_rows([self.sample("https://example.org/news"),self.sample("javascript:alert(1)")])
        month=[["2026-08",0,2,2,2,0,0]+[2]+[0]*18]
        report=afp_links.reconcile_with_quarantine(good,bad,month)
        self.assertEqual(report,{"verified":1,"quarantined":1,"expected":2,"complete":False})
        with self.assertRaises(ValueError):
            afp_links.validate(good,month)

    def test_duplicate_records_cannot_pass_reconciliation(self):
        good,_=afp_links.partition_rows([self.sample("https://example.org/news")]*2)
        month=[["2026-08",0,2,2,2,0,0]+[2]+[0]*18]
        with self.assertRaises(ValueError):
            afp_links.reconcile_with_quarantine(good,[],month)

if __name__=="__main__":
    unittest.main()
