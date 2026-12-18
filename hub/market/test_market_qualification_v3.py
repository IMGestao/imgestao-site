import unittest
from unittest.mock import Mock,patch
from hub.market import market_qualification_v2 as v2
from hub.market import market_qualification_v3 as m

def source(sid,host="source.example",**kw):
    r={"id":sid,"platform":"online_news","name":host,"homepage":"https://"+host}
    r.update(kw); return r

def candidate(host,state="unresolved"):
    return {"host":host,"qualification_status":state,"priority":"recurrent","candidate_urls":2,
            "score_partial_85":40,"monitoring_enabled":False,"editorial_reliability_status":"not_assessed"}

def report(rows):
    return dict(edition=v2.EDITION,candidates=rows,publishable=False,catalog_approved=False,
                active_sources=0,approved_sources=[])

def directory(rows):
    return {"source":"mediacloud_directory","complete":True,"directory_count":len(rows),"records":rows}

def page(total,rows,nxt):
    return {"count":total,"results":rows,"next":nxt}

class MediaCloudV3Tests(unittest.TestCase):
    def test_probe_only_one_call(self):
        f=Mock(return_value=(page(2,[source(1),source(2)],None),"hash"))
        r=m.probe(f,"test")
        self.assertEqual(r["available_sources"],2)
        self.assertEqual(r["estimated_requests"],1)
        f.assert_called_once_with("test",0,m.PAGE_LIMIT)
    def test_complete_collection_pagination_and_throttle(self):
        f=Mock(side_effect=[(page(3,[source(1),source(2)],m.ENDPOINT+"?offset=2&limit=2&platform=online_news"),"a"),
                            (page(3,[source(3)],None),"b")])
        sleeper=Mock()
        r=m.collect(f,"test",sleep=sleeper)
        self.assertEqual(r["directory_count"],3)
        self.assertEqual(r["api_requests"],2)
        self.assertEqual(r["response_page_hashes"],["a","b"])
        sleeper.assert_called_once_with(m.MIN_INTERVAL)
        self.assertEqual([x.args[1] for x in f.call_args_list],[0,2])
    def test_reject_untrusted_or_skipping_next(self):
        for link in ("https://attacker.example/api/sources/sources/?offset=2",
                     m.ENDPOINT+"?offset=3",m.ENDPOINT+"?offset=2&platform=reddit"):
            with self.subTest(link=link),self.assertRaises(ValueError):
                m.checked_page(page(4,[source(1),source(2)],link),0)
    def test_incomplete_page_blocked(self):
        with self.assertRaises(ValueError): m.checked_page(page(5,[source(1)],None),0)
    def test_duplicate_ids_blocked(self):
        f=Mock(side_effect=[(page(2,[source(1)],m.ENDPOINT+"?offset=1"),"a"),
                            (page(2,[source(1)],None),"b")])
        with self.assertRaises(ValueError): m.collect(f,"test",sleep=lambda _:None)
    def test_drift_blocked(self):
        f=Mock(side_effect=[(page(2,[source(1)],m.ENDPOINT+"?offset=1"),"a"),
                            (page(3,[source(2),source(3)],None),"b")])
        with self.assertRaises(ValueError): m.collect(f,"test",sleep=lambda _:None)
    def test_quota_plan_cap(self):
        f=Mock(return_value=(page(m.MAX_CALLS+1,[source(1)],m.ENDPOINT+"?offset=1"),"a"))
        with self.assertRaisesRegex(RuntimeError,"PLAN_EXCEEDS"): m.collect(f,"test",sleep=lambda _:None)
        f.assert_called_once()
    def test_excludes_notes_and_content(self):
        row=m.compact_record(source(1,notes="private note",story_text="not metadata",pub_country="BRA"))
        self.assertNotIn("notes",row)
        self.assertNotIn("story_text",row)
        self.assertEqual(row["pub_country"],"BRA")
    def test_root_only_and_no_alias_merge(self):
        rows=[candidate("news.example"),candidate("sub.news.example")]
        r=m.enrich(report(rows),directory([source(1,"news.example")]),2,4)
        self.assertEqual(r["new_editorial_signals_v3"],1)
        self.assertEqual(r["status_counts"]["unresolved"]["domains"],1)
    def test_child_path_is_weak(self):
        r=m.enrich(report([candidate("shared.example")]),directory([source(1,"shared.example",
            homepage="https://shared.example/local",url_search_string="shared.example/local/*")]),1,2)
        self.assertEqual(r["mediacloud_weak_matches"],1)
        self.assertEqual(r["candidates"][0]["qualification_status"],"institutional_or_path_signal")
    def test_exclusion_and_consultancy_are_not_overturned(self):
        rows=[candidate("a.example","excluded_verified_consultancy"),
              candidate("b.example","blocked_consultancy_signal")]
        r=m.enrich(report(rows),directory([source(1,"a.example"),source(2,"b.example")]),2,4)
        self.assertEqual(r["new_editorial_signals_v3"],0)
        self.assertEqual(r["status_counts"]["excluded_verified_consultancy"]["domains"],1)
        self.assertEqual(r["status_counts"]["blocked_consultancy_signal"]["domains"],1)
    def test_conflict_and_country_are_pending(self):
        r=m.enrich(report([candidate("news.example","noneditorial_directory_signal")]),
            directory([source(1,"news.example",pub_country="BRA")]),1,2)
        self.assertEqual(r["status_counts"]["conflicting_identity_review"]["domains"],1)
        self.assertEqual(r["candidates"][0]["country_status"],"pending")
        self.assertEqual(r["mediacloud_country_hints"],1)
        self.assertFalse(r["candidates"][0]["monitoring_enabled"])
        self.assertFalse(r["publishable"])
    def test_missing_directory_blocks(self):
        d=directory([source(1)])
        d["complete"]=False
        with self.assertRaises(ValueError): m.enrich(report([candidate("source.example")]),d,1,2)
    @patch.dict("os.environ",{},clear=True)
    def test_missing_credential(self):
        with self.assertRaisesRegex(RuntimeError,"CREDENTIAL_MISSING"): m.credential()

    def test_active_probe_declares_scope_not_global_count(self):
        f=Mock(return_value=(page(10,[source(1,stories_per_week=8),source(2,stories_per_week=3)],
            m.ENDPOINT+"?offset=2"),"a"))
        r=m.active_probe(f,"test")
        self.assertEqual(r["global_directory_count"],10)
        self.assertEqual(r["positive_weekly_rows"],2)
        self.assertFalse(r["first_page_boundary_seen"])
        f.assert_called_once_with("test",0,m.ACTIVE_PAGE_LIMIT)
    def test_active_boundary_preserves_only_positive_rows(self):
        f=Mock(side_effect=[
            (page(8,[source(1,stories_per_week=8),source(2,stories_per_week=3)],m.ENDPOINT+"?offset=2"),"a"),
            (page(8,[source(3,stories_per_week=1),source(4,stories_per_week=0)],m.ENDPOINT+"?offset=4"),"b")])
        sleeper=Mock()
        r=m.collect_active(f,"test",sleeper)
        self.assertEqual(r["directory_count"],3)
        self.assertEqual(r["global_directory_count"],8)
        self.assertEqual(r["rows_examined"],4)
        self.assertTrue(r["active_scope_boundary_seen"])
        self.assertFalse(r["global_directory_complete"])
        self.assertEqual(r["scope"],"positive_stories_per_week_ordered_prefix")
        self.assertEqual([x["id"] for x in r["records"]],[1,2,3])
        self.assertEqual(f.call_count,2)
        sleeper.assert_called_once_with(m.MIN_INTERVAL)
    def test_active_invalid_order_or_missing_metric_blocks(self):
        for rows in ([source(1,stories_per_week=0),source(2,stories_per_week=1)],
                     [source(1),source(2,stories_per_week=0)]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):
                m.active_probe(Mock(return_value=(page(2,rows,None),"a")),"test")
    def test_active_ordering_across_pages(self):
        f=Mock(side_effect=[
            (page(3,[source(1,stories_per_week=2)],m.ENDPOINT+"?offset=1"),"a"),
            (page(3,[source(2,stories_per_week=3),source(3,stories_per_week=0)],None),"b")])
        with self.assertRaises(ValueError):
            m.collect_active(f,"test",sleep=lambda _:None)

if __name__=="__main__": unittest.main()
