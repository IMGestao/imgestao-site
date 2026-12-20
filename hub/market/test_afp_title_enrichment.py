import unittest
from hub.market.afp_title_enrichment import extract_title, enrich

URL="https://news.example.org/article/1"
class TestAfpTitle(unittest.TestCase):
    def test_jsonld(self):
        html='<script type="application/ld+json">{"@type":"NewsArticle","url":"'+URL+'","headline":"Original headline"}</script>'
        self.assertEqual(extract_title(URL,html),("Original headline","jsonld_headline"))
    def test_og_requires_matching_identity_and_article(self):
        html='<meta property="og:url" content="'+URL+'"><meta property="og:type" content="article"><meta property="og:title" content="Original headline">'
        self.assertEqual(extract_title(URL,html),("Original headline","og_article_title"))
        self.assertIsNone(extract_title(URL,html.replace("/article/1","/article/2"))[0])
        self.assertIsNone(extract_title(URL,html.replace('content="article"','content="website"'))[0])
    def test_no_guess_or_homepage(self):
        self.assertIsNone(extract_title(URL,"<title>Homepage</title>")[0])
        self.assertIsNone(extract_title(URL,'<script type="application/ld+json">{"@type":"NewsArticle","headline":"Wrong story"}</script>')[0])
    def test_reconciliation(self):
        refs=[{"id":str(i),"url":URL+str(i),"title":None if i<454 else "Initial title","topics":["TOP-001"]} for i in range(499)]
        payload={"status":"ready","complete":True,"references":refs}
        def worker(items,deadline):
            return [(r["id"],"Recovered headline" if r["id"]=="0" else None,"test") for r in items]
        result,report=enrich(payload,worker=worker)
        self.assertEqual(report["new_titles"],1)
        self.assertEqual(report["missing_titles"],453)
        self.assertEqual(result["references"][454],refs[454])
        self.assertEqual(result["references"][0]["url"],refs[0]["url"])

    def test_http_only_preserves_https_missing_and_original_url(self):
        refs=[{"id":str(i),"url":("http" if i==0 else "https")+"://news.example.org/article/"+str(i),"title":None if i<2 else "Initial title","topics":["TOP-001"]} for i in range(499)]
        result,report=enrich({"status":"ready","complete":True,"references":refs},http_only=True,expected_missing=1,worker=lambda rows,deadline: [(r["id"],"Recovered headline","test") for r in rows])
        self.assertEqual(report["new_titles"],1)
        self.assertEqual(result["references"][0]["url"],refs[0]["url"])
        self.assertIsNone(result["references"][1]["title"])
