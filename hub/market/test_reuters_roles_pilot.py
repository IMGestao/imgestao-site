import unittest
from hub.market.reuters_roles_pilot import analyze

class ReutersRolesPilotTests(unittest.TestCase):
    def test_reuses_only_accessible_urls_and_counts_unique_roles_per_page(self):
        original={"date":"2026-11-01","records":[
            {"source":{"url":"https://example.org/a"},"fetch_status":"ok"},
            {"source":{"url":"https://example.org/b"},"fetch_status":"inaccessible"}]}
        calls=[]
        def fetcher(url):
            calls.append(url)
            return "<html></html>","ok"
        def extractor(url,html):
            return {"role_claims":[
                {"role":"author","value":"Reuters","evidence":"jsonld.author"},
                {"role":"author","value":"Reuters","evidence":"meta.author"}]}
        result=analyze(original,fetcher=fetcher,extractor=extractor)
        self.assertEqual(calls,["https://example.org/a"])
        self.assertEqual(result["roles_per_page"],{"author":1})
        self.assertEqual(result["evidence_per_page"],{"jsonld.author":1,"meta.author":1})

if __name__=="__main__":
    unittest.main()
