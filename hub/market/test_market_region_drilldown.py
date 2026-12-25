import unittest
from hub.market.market_region_drilldown import public_link, public_title

class PublicProjectionTests(unittest.TestCase):
    def test_links(self):
        for url in ("https://noticias.example.com/jornal/artigo-1","http://a.com.br/story?id=123&utm_source=rss"):
            self.assertEqual(public_link(url),url)
    def test_unsafe(self):
        for url in (None,"javascript:alert(1)","https://u:p@news.com/a","https://127.0.0.1/a",
                    "https://news.local/a","https://intranet.news.com/a","https://news.com/a?token=abc",
                    "https://news.com/a?x=secret","https://news.com/u/joe%40example.com",
                    "https://news.com/a#private","https://news.com/a?ref=https%3A%2F%2Flocalhost"):
            self.assertIsNone(public_link(url),url)
    def test_titles(self):
        self.assertEqual(public_title("  Notícia pública  "), "Notícia pública")
        for value in (None,"","a"*301,"contato joe@example.com"):
            self.assertIsNone(public_title(value))

if __name__=="__main__":
    unittest.main()
