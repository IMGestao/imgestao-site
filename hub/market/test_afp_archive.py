import unittest
from hub.market import afp_archive as a

class ArchiveTests(unittest.TestCase):
    def test_scope(self):
        sql,params=a.query()
        self.assertNotIn("WHERE any_topic",sql)
        self.assertIn("GROUP BY scope,host,url",sql)
        self.assertIn("COUNT(*) AS raw_count",sql)
        self.assertEqual(len(params),23)
    def test_secrets(self):
        self.assertTrue(a.clean_url("https://a.com/a?token=abc").startswith("redacted:"))
        self.assertEqual(a.clean_url("https://a.com/b"),"https://a.com/b")
    def test_empty_forbidden(self):
        with self.assertRaises(ValueError): a.partition([],{"monthly":[]},set())
        with self.assertRaises(ValueError): a.verify(None,[],set())
