import json
import unittest
from pathlib import Path
from hub.market.bigquery_source_discovery import IDS, AXES, terms, pattern, query_spec, summarize

def row(host, total=10, hits=2):
    result = {"host":host,"indexed_rows":total+1,"distinct_urls":total,"with_title":total,
              "any_topic":hits,"axis_1":0,"axis_2":0,"axis_3":hits}
    result.update({f"t{i:02}":hits if i in (13,15) else 0 for i in range(1,20)})
    return result

class DiscoveryTests(unittest.TestCase):
    def test_taxonomy_matches_ui(self):
        text=(Path(__file__).resolve().parents[2]/"src/features/observatorio/topics.js").read_text(encoding="utf-8")
        ui=json.JSONDecoder().raw_decode(text.split("export const topics = ",1)[1])[0]
        self.assertEqual(tuple(t["id"] for t in ui),IDS)
        self.assertEqual(tuple(tuple(t["id"] for t in ui if t["axis"]==i) for i in range(3)),tuple(AXES.values()))
        self.assertEqual(set(terms()),set(IDS))
    def test_sql_all_hosts_partition_parameterized(self):
        sql, params=query_spec()
        self.assertEqual(len(params),23)
        self.assertIn("GROUP BY host",sql)
        self.assertIn("date >= TIMESTAMP(@day)",sql)
        self.assertIn("COUNT(DISTINCT IF",sql)
        self.assertNotIn("reuters.com",sql)
        self.assertNotIn("LIMIT",sql)
        self.assertTrue(all("@"+name in sql for name in params))
    def test_re2_space_and_literal_metacharacters(self):
        result=pattern(["artificial intelligence","a+b"])
        self.assertIn("artificial intelligence",result)
        self.assertIn(r"a\+b",result)
        self.assertNotIn(r"\ ",result)
    def test_overlap_and_cross_host_preserved(self):
        result=summarize([row("a.example"),row("b.example"),row("other.example",hits=0)])
        self.assertEqual(result["hosts_with_valid_urls"],3)
        self.assertEqual(result["hosts_with_candidates"],2)
        self.assertEqual(result["totals"]["any_topic"],4)
        self.assertEqual(result["totals"]["t13"]+result["totals"]["t15"],8)
        self.assertFalse(result["publishable"])
        self.assertFalse(result["catalog_approved"])
    def test_rank_volume_and_share(self):
        result=summarize([row("low",100,3),row("high",10,3),row("large",100,4)])
        self.assertEqual([r["host"] for r in result["candidates"]],["large","high","low"])
    def test_unknown_host_not_candidate(self):
        result=summarize([row(None)])
        self.assertEqual(result["hosts_with_candidates"],0)
        self.assertEqual(result["unnamed_host_totals"]["any_topic"],2)
    def test_impossible_counts_rejected(self):
        bad=row("a")
        bad["any_topic"]=11
        with self.assertRaises(ValueError):
            summarize([bad])
    def test_duplicate_host_rejected(self):
        with self.assertRaises(ValueError):
            summarize([row("a"),row("a")])

if __name__=="__main__":
    unittest.main()
