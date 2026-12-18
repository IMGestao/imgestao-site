import unittest
from hub.market.copyright_enrichment import extract_jsonld, enrich, normalize_holder

class CopyrightEnrichmentTests(unittest.TestCase):
    def test_graph_and_names(self):
        html = '<script type="application/ld+json">{"@graph":[{"@type":"NewsArticle","copyrightHolder":{"@type":"Organization","name":"Thomson Reuters"}},{"copyrightHolder":"Reuters"}]}</script>'
        result = enrich("https://example.org/news", html)
        self.assertEqual(result["copyright_holder_normalized"], ["Thomson Reuters", "Reuters"])
        self.assertEqual(result["copyright_holder_status"], "found")

    def test_absent_is_not_inferred_from_author(self):
        html = '<script type="application/ld+json">{"author":{"name":"Reuters"}}</script>'
        result = enrich("https://example.org/news", html)
        self.assertEqual(result["copyright_holder_status"], "absent")
        self.assertEqual(result["copyright_holder_normalized"], [])

    def test_invalid_json_ignored(self):
        self.assertEqual(extract_jsonld('<script type="application/ld+json">{oops}</script>'), [])

    def test_exact_identity(self):
        self.assertEqual(normalize_holder("Reuters"), "Reuters")
        self.assertEqual(normalize_holder("Thomson Reuters"), "Thomson Reuters")
        self.assertIsNone(normalize_holder("Not Reuters News"))

    def test_reject_http(self):
        with self.assertRaises(ValueError):
            enrich("http://example.org/news", "")

if __name__ == "__main__":
    unittest.main()
