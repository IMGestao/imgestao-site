import unittest
from datetime import date, datetime, timezone
from dataclasses import replace
from hub.market.observed_corpus import build_observed
from hub.market.test_news_corpus import article, CATALOG
MONTH="2026-11"
COV={"a":{"status":"observed","days":[date(2026,11,1)],"evidence":"synthetic query","rights_evidence":"synthetic rights"},
     "b":{"status":"observed","days":[date(2026,11,1)],"evidence":"synthetic query","rights_evidence":"synthetic rights"}}
def observed(**kw):
    return replace(article(**kw), detected_at=datetime(2026,11,1,tzinfo=timezone.utc))
class ObservedTests(unittest.TestCase):
    def test_same_story_across_publishers_counts_individually(self):
        a=observed()
        b=observed(source="b",url="https://two.example/story")
        replay=replace(a,url=a.url+"?utm_source=feed")
        r=build_observed(MONTH,CATALOG,COV,[a,b,replay])
        self.assertEqual([x["total"] for x in r["rows"]],[1,1])
        self.assertEqual(len(r["publications"]),2)
    def test_distinct_articles_same_title(self):
        a=observed()
        r=build_observed(MONTH,CATALOG,COV,[a,replace(a,url="https://one.example/other")])
        self.assertEqual(r["rows"][0]["total"],2)
    def test_partial_coverage_not_zero(self):
        r=build_observed(MONTH,CATALOG,{"a":COV["a"]},[observed()])
        self.assertEqual(r["rows"][0]["total"],1)
        self.assertIsNone(r["rows"][1]["total"])
        self.assertFalse(r["publishable"])
    def test_observed_zero_distinguished(self):
        r=build_observed(MONTH,CATALOG,COV,[])
        self.assertEqual([x["total"] for x in r["rows"]],[0,0])
    def test_rights_pending_does_not_block(self):
        r=build_observed(MONTH,CATALOG,{"a":COV["a"],"b":{"status":"observed","days":[date(2026,11,1)],"evidence":"query"}},[observed()])
        self.assertEqual(r["rows"][1]["coverage"],"rights_or_evidence_pending")
        self.assertIsNone(r["rows"][1]["total"])
    def test_index_date_not_publication_date(self):
        a=observed(published_on=None,publication_basis="unknown")
        self.assertEqual(build_observed(MONTH,CATALOG,COV,[a])["rows"][0]["total"],1)
        self.assertEqual(build_observed(MONTH,CATALOG,COV,[a],date_basis="publication_month")["rows"][0]["total"],0)
    def test_exclusions_and_unclassified(self):
        a=observed(title="Municipal library opens")
        b=replace(a,url="https://one.example/ad",content_kind="sponsored")
        c=replace(a,url="https://fake-one.example/story")
        r=build_observed(MONTH,CATALOG,COV,[a,b,c])
        self.assertEqual(r["rows"][0]["unclassified"],1)
        self.assertEqual(r["rows"][0]["excluded_records"],2)
    def test_multitheme(self):
        a=observed(title="Inteligência artificial aplicada à cibersegurança",editorial_tags=("IA generativa",))
        r=build_observed(MONTH,CATALOG,COV,[a])
        self.assertEqual(sum(r["rows"][0]["themes"].values()),2)
        self.assertEqual(r["rows"][0]["total"],1)

    def test_one_day_does_not_imply_full_month(self):
        a=observed()
        b=replace(a,url="https://one.example/other",detected_at=datetime(2026,11,2,tzinfo=timezone.utc))
        r=build_observed(MONTH,CATALOG,COV,[a,b])
        self.assertEqual(r["rows"][0]["observedDays"],["2026-11-01"])
        self.assertEqual(r["rows"][0]["total"],1)
        self.assertEqual(r["rows"][0]["excluded_records"],1)
