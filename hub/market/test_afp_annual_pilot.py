import unittest
import datetime as dt
from hub.market import afp_annual_pilot as p

class PilotTest(unittest.TestCase):
    def test_year_and_separate_scopes(self):
        sql,patterns=p.query_spec()
        self.assertEqual(len(p.month_keys()),12)
        self.assertEqual(len(patterns),23)
        self.assertIn("GROUP BY scope,host,url",sql)
        self.assertIn("ENDS_WITH(host,'.afp.com')",sql)
        self.assertIn("author IN ('afp'",sql)
        self.assertIn("date >= TIMESTAMP(@start) AND date < TIMESTAMP(@end)",sql)
    def test_zero_groups_are_explicit(self):
        r=p.summarize([])
        self.assertEqual(len(r["monthly"]),24)
        self.assertTrue(all(x["distinct_urls"]==0 for x in r["monthly"]))
    def test_nonoverlapping_month_reconciliation(self):
        row={k:0 for k in p.METRICS}
        row.update(scope=p.SCOPES[0],month=dt.date(2026,1,1),distinct_urls=2,indexed_rows=3,observed_hosts=1,with_title=2,any_topic=1,axis_1=1,t01=1)
        r=p.summarize([row])
        self.assertEqual(r["totals"][p.SCOPES[0]]["distinct_urls"],2)
        self.assertEqual(r["totals"][p.SCOPES[1]]["distinct_urls"],0)
        with self.assertRaises(ValueError): p.summarize([row,row])
        with self.assertRaises(ValueError): p.summarize([{**row,"any_topic":0}])

if __name__=="__main__": unittest.main()
