import unittest
from hub.market.copyright_enrichment import enrich, extract_roles

class RolesTests(unittest.TestCase):
    def test_jsonld_roles_and_meta_provenance(self):
        markup = '''<meta property="og:site_name" content="Example Portal">
        <meta name="dc.rights" content="Rights reserved">
        <meta property="article:publisher" content="https://example.org">
        <script type="application/ld+json">{"@graph":[
          {"@type":"NewsArticle","author":{"name":"Reuters"},
           "publisher":{"name":"Example Portal"},
           "sourceOrganization":{"name":"Reuters"},
           "copyrightHolder":{"name":"Thomson Reuters"},
           "license":"https://example.org/license"}]}</script>'''
        result=enrich("https://example.org/news",markup)
        claims=result["role_claims"]
        self.assertIn({"role":"source_organization","value":"Reuters","evidence":"jsonld.sourceOrganization"},claims)
        self.assertIn({"role":"site_name","value":"Example Portal","evidence":"meta.og:site_name"},claims)
        self.assertIn({"role":"rights_notice","value":"Rights reserved","evidence":"meta.dc.rights"},claims)
        self.assertEqual(result["copyright_holder_normalized"],["Thomson Reuters"])

    def test_byline_not_copyright(self):
        result=enrich("https://example.org/news",'<meta name="author" content="Reuters">')
        self.assertEqual(result["copyright_holder_status"],"absent")
        self.assertEqual(result["copyright_holder_normalized"],[])
        self.assertTrue(any(c["role"]=="author" for c in result["role_claims"]))

    def test_malformed_jsonld_and_duplicates(self):
        markup='''<script type="application/ld+json">{broken</script>
        <meta name="author" content="Jane"><meta name="author" content="Jane">'''
        claims=extract_roles(markup)
        self.assertEqual(claims,[{"role":"author","value":"Jane","evidence":"meta.author"}])

if __name__=="__main__":
    unittest.main()
