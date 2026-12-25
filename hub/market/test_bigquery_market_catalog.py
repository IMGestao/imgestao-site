import unittest
from hub.market import bigquery_market_catalog as m

def row(host,hits=2,weeks=2):
    r={"host":host,"indexed_rows":8,"distinct_urls":5,"with_title":5,"any_topic":hits,
       "axis_1":0,"axis_2":0,"axis_3":hits,"observed_days":10,"candidate_days":weeks,
       "observed_weeks":4,"candidate_weeks":weeks}
    r.update({f"t{i:02}":hits if i==13 else 0 for i in range(1,20)})
    return r

class CatalogTests(unittest.TestCase):
    def test_query_month_and_week_buckets(self):
        sql,params=m.query_spec()
        self.assertEqual((m.END-m.START).days,30)
        self.assertIn("DATE_TRUNC(index_day,WEEK(MONDAY))",sql)
        self.assertIn("COUNT(DISTINCT url)",sql)
        self.assertEqual(len(params),23)
        self.assertNotIn("LIMIT",sql)
    def test_no_activation(self):
        r=m.assess([row("siliconangle.com"),row("unknown.example"),row("other.example",0,0)])
        self.assertEqual(len(r["candidates"]),2)
        self.assertEqual(len(r["all_hosts"]),3)
        self.assertEqual(r["approved_sources"],[])
        self.assertTrue(all(not x["monitoring_enabled"] for x in r["candidates"]))
        self.assertTrue(all(0<=x["score_partial_85"]<=85 for x in r["candidates"]))
    def test_exact_exclusion_and_suffix_hint(self):
        r=m.assess([row("link.springer.com"),row("other.gov")])
        by={x["host"]:x for x in r["candidates"]}
        self.assertEqual(by["link.springer.com"]["status"],"excluded_nonjournalism")
        self.assertEqual(by["other.gov"]["status"],"editorial_review_pending")
        self.assertIsNone(by["other.gov"]["country"])
    def test_no_cap_on_candidates(self):
        r=m.assess([row(f"domain{i}.example") for i in range(200)])
        self.assertEqual(len(r["candidates"]),200)
    def test_invalid_weeks(self):
        with self.assertRaises(ValueError):
            m.assess([row("a",2,7)])
    def test_rare_sources_preserved(self):
        r=m.assess([row("a",1,1),row("b",2,2)])
        self.assertEqual(r["priority_counts"],{"recurrent":1,"occasional":1})

if __name__=="__main__": unittest.main()
