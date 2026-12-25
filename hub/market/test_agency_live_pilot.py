import unittest
from hub.market.agency_query import query_spec
from hub.market.agency_live_pilot import valid_reference,reconcile
class PilotTests(unittest.TestCase):
    def test_query_has_single_scan_and_bounded_links(self):
        sql,_=query_spec(include_links=True)
        self.assertEqual(sql.count("gdelt-bq.gdeltv2.gal"),1)
        self.assertIn("AS headline",sql)
        self.assertIn("LIMIT 2000",sql)
    def test_publisher_match(self):
        ref={"publisher":"example.org","url":"https://www.example.org/story","observed_at":"2026-11-01","title":"Headline","topics":["TOP-001"]}
        self.assertIsNotNone(valid_reference(ref))
        self.assertIsNone(valid_reference(dict(ref,url="https://other.org/story")))
        self.assertIsNone(valid_reference(dict(ref,url="https://example.org/story?token=private")))
    def test_consolidated_membership(self):
        ref={"publisher":"example.org","url":"https://www.example.org/story","observed_at":"2026-11-01","title":"Headline","topics":["TOP-001"]}
        group=dict(agency="afp",scope="explicit_credit",month="2026-11-01",distinct_urls=1,with_title=1,any_topic=1,observed_hosts=1,links=[ref],**{f"t{i:02d}":int(i==1) for i in range(1,20)})
        report=reconcile([group,dict(group,agency="reuters"),dict(group,agency="all",scope="all",links=[])])
        self.assertEqual(report["reference_audit"]["valid_memberships"],2)
        self.assertEqual(report["reference_audit"]["unique_valid_references"],1)
        self.assertEqual(len(report["references"][0]["memberships"]),2)
