import unittest
from hub.academic_taxonomy import map_topics

class AcademicTaxonomyTests(unittest.TestCase):
    def test_candidate_and_unmapped(self):
        r=map_topics([{"kind":"topic","term_id":"T1","label":"Artificial intelligence"},
                      {"kind":"topic","term_id":"T2","label":"Unknown subject"},
                      {"kind":"keyword","term_id":"K1","label":"software"}])
        self.assertEqual((r["total"],r["candidate"],r["unmapped"],r["validated"]),(2,1,1,0))
        self.assertEqual(r["mappings"][0]["general_ids"],["exatas/tecnologia"])
        self.assertIsNone(r["publication_coverage"])
        self.assertIsNone(r["semantic_precision"])
    def test_academic_only(self):
        from hub.market.topic_discovery import classify
        r=map_topics([{"kind":"topic","term_id":"T3","label":"Astronomy and astrophysics"}])
        self.assertEqual(r["mappings"][0]["general_ids"],["exatas/astronomia"])
        self.assertEqual(classify("Astronomy and astrophysics")["topics"],[])
    def test_duplicate(self):
        row={"kind":"topic","term_id":"T1","label":"software"}
        with self.assertRaises(ValueError):
            map_topics([row,row])
