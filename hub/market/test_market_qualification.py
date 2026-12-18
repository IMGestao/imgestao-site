import unittest
from hub.market import market_qualification as q

def row(host, hits=2, priority="recurrent", **kw):
    return {"host":host,"candidate_urls":hits,"priority":priority,
            "score_partial_85":40,"status":"editorial_review_pending",
            "rights_status":"pending","editorial_type":"unknown","monitoring_enabled":False,**kw}

def data(rows):
    return {"candidates":rows,"publishable":False,"catalog_approved":False,"attribution":"GDELT"}

def group(kind,records):
    return {"group":kind,"status":"ok","records":records}

class QualificationTests(unittest.TestCase):
    def test_all_rows_preserved_without_activation(self):
        rows=[row("a.example"),row("b.example",priority="occasional")]
        r=q.qualify(data(rows),[],2,4)
        self.assertEqual(r["candidate_domains"],2)
        self.assertEqual(r["status_counts"]["unresolved"]["occasional"],1)
        self.assertFalse(r["publishable"])
        self.assertEqual(r["approved_sources"],[])
        self.assertTrue(all(not x["monitoring_enabled"] for x in r["candidates"]))
    def test_exact_host_and_www_only(self):
        rows=[row("news.example"),row("www.news.example"),row("other.news.example")]
        g=group("news",[["news.example","Q1","Q17232649","https://news.example",True]])
        r=q.qualify(data(rows),[g],3,6)
        self.assertEqual(r["status_counts"]["editorial_directory_evidence"]["domains"],2)
        self.assertEqual(r["status_counts"]["unresolved"]["domains"],1)
    def test_shared_host_path_not_positive(self):
        r=q.qualify(data([row("platform.example")]),[group("news",[
            ["platform.example","Q1","Q11032","https://platform.example/blog",False]])],1,2)
        self.assertEqual(r["status_counts"]["institutional_or_path_signal"]["domains"],1)
    def test_consultancy_priority(self):
        r=q.qualify(data([row("mckinsey.com")]),[group("news",[
            ["mckinsey.com","Q1","Q11032","https://mckinsey.com",True]])],1,2)
        self.assertEqual(r["status_counts"]["excluded_verified_consultancy"]["domains"],1)
    def test_consultancy_subdomain_only_signal(self):
        self.assertEqual(q.decision(row("insights.mckinsey.com"),[])[0],"blocked_consultancy_signal")
    def test_open_consultancy_signal_is_blocked_not_verified(self):
        r=q.qualify(data([row("agency.example")]),[group("consulting",[
            ["agency.example","Q2","Q2089936","https://agency.example",True]])],1,2)
        self.assertEqual(r["status_counts"]["blocked_consultancy_signal"]["domains"],1)
    def test_preserve_prior_exclusion(self):
        r=row("excluded.example")
        r.update(status="excluded_nonjournalism",editorial_evidence="validated")
        self.assertEqual(q.decision(r,[]),("excluded_verified_nonjournalism","validated"))
    def test_conflict_requires_review(self):
        r=q.qualify(data([row("mixed.example")]),[group("news",[
            ["mixed.example","Q1","Q11032","https://mixed.example",True]]),
            group("academic",[["mixed.example","Q2","Q3918","https://mixed.example",True]])],1,2)
        self.assertEqual(r["status_counts"]["conflicting_identity_review"]["domains"],1)
    def test_prior_editorial_evidence_does_not_approve(self):
        r=q.qualify(data([row("reuters.com")]),[],1,2)
        self.assertEqual(r["status_counts"]["editorial_direct_evidence"]["domains"],1)
        self.assertEqual(r["active_sources"],0)
    def test_fail_closed_reconciliation(self):
        with self.assertRaises(ValueError):
            q.qualify(data([row("a.example")]),[],2,2)
        with self.assertRaises(ValueError):
            q.qualify(data([row("a.example")]),[],1,999)
    def test_no_tld_or_path_country_inference(self):
        self.assertEqual(q.website_key("https://www.media.example/"),("media.example",True))
        self.assertEqual(q.website_key("https://example.org/news"),("example.org",False))
        self.assertEqual(q.website_key("https://someone@example.org/"),(None,False))
        r=q.qualify(data([row("example.gov.br")]),[],1,2)
        self.assertEqual(r["candidates"][0]["country_status"],"pending")
    def test_public_queries_use_only_types(self):
        for classes in q.GROUPS.values():
            s=q.query(classes)
            self.assertIn("wdt:P31",s)
            self.assertIn("wdt:P856",s)
            self.assertNotIn("LIMIT",s)
            self.assertNotIn("candidate",s)

if __name__=="__main__":
    unittest.main()
