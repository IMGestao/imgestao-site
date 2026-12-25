import unittest
from hub.market.afp_references_r2 import check_url, verified_metadata

class RecoveryR2Test(unittest.TestCase):
    def test_preserve_original_url_with_www_alias(self):
        self.assertIsNone(check_url("https://www.afp.com/news/123", "afp.com"))
        self.assertIsNone(check_url("https://afp.com/news/123", "www.afp.com"))
    def test_reject_unsafe_urls(self):
        for url, host in [
            ("javascript:alert(1)", "afp.com"), ("https://afp.com.evil.org/news", "afp.com"),
            ("https://afp.com@evil.org/news", "afp.com"), ("https://afp.com:123/news", "afp.com"),
            ("https://afp.com/news?token=private", "afp.com"), ("https://127.0.0.1/news", "127.0.0.1"),
            ("https://afp.com/"+chr(92)+"evil", "afp.com"), ("https://afp.com/news\n", "afp.com"),
        ]:
            self.assertIsNotNone(check_url(url, host))
    def test_no_title_in_quarantine(self):
        row = {"host":"afp.com", "url":"https://www.afp.com/story", "date":"2026-02-01", "channel":0,"topics":[0,18]}
        result, problem = verified_metadata(row)
        self.assertIsNone(problem)
        self.assertIsNone(result["title"])
        self.assertEqual(result["url"], row["url"])
        self.assertEqual(result["topics"], ["TOP-001","TOP-019"])
    def test_reject_invalid_dimensions(self):
        base = {"host":"afp.com","url":"https://afp.com/news","date":"2026-02-01","channel":0,"topics":[0]}
        for bad in (dict(base, date="2027-01-01"), dict(base, topics=[19]), dict(base, channel=True), dict(base, topics=[0,0])):
            with self.assertRaises(ValueError):
                verified_metadata(bad)

if __name__ == "__main__":
    unittest.main()
